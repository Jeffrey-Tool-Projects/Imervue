"""Whole-collection tag operations on the library index.

The Tags & Albums dialog, the tag filter, macros and XMP import used their own
flat tag list in the settings file, while the library's hierarchical tags lived
here, so a tag set in one place never showed in the other. Every tag is now a
library tag; these helpers give the flat ``{tag path: [image, ...]}`` view and
the rename / prune / replace operations that view needs.
"""
from __future__ import annotations

from collections.abc import Mapping

from Imervue.library import index_connection as db
from Imervue.library.index_snapshot import _query_connection, _read_transaction
from Imervue.library.index_tags import _descendants_of, _tag_id, _tag_parts, create_tag_path


def _paths_by_id(c) -> dict[int, str]:
    """Every tag node's full ``a/b/c`` path, by id, from one query."""
    nodes = {row["id"]: (row["parent_id"], row["name"])
             for row in c.execute("SELECT id, parent_id, name FROM tag_nodes")}
    paths: dict[int, str] = {}

    def path_of(node_id: int) -> str:
        if node_id not in paths:
            parent, name = nodes[node_id]
            paths[node_id] = name if parent not in nodes else f"{path_of(parent)}/{name}"
        return paths[node_id]

    for node_id in nodes:
        path_of(node_id)
    return paths


@_read_transaction
def tag_collection() -> dict[str, list[str]]:
    """Every tag path with the images tagged with it directly, sorted by tag path."""
    c = _query_connection()
    paths = _paths_by_id(c)
    collection: dict[str, list[str]] = {path: [] for path in paths.values()}
    for row in c.execute("SELECT tag_id, path FROM image_tags ORDER BY rowid"):
        tag = paths.get(row["tag_id"])
        if tag is not None:
            collection[tag].append(row["path"])
    return dict(sorted(collection.items()))


def rename_tag_path(old: str, new: str) -> bool:
    """Rename (or move) the tag *old* to *new* with its images and sub-tags.

    False when *old* does not exist, *new* already does, or either is empty.
    """
    old_parts, new_parts = _tag_parts(old), _tag_parts(new)
    if not old_parts or not new_parts or old_parts == new_parts:
        return False
    with db._lock:
        old_id = _tag_id(old_parts, create=False)
        if old_id is None or _tag_id(new_parts, create=False) is not None:
            return False
        c = db.conn()
        if old_parts[:-1] == new_parts[:-1]:
            c.execute("UPDATE tag_nodes SET name = ? WHERE id = ?", (new_parts[-1], old_id))
            return True
        new_id = create_tag_path("/".join(new_parts))
        c.execute("UPDATE OR IGNORE image_tags SET tag_id = ? WHERE tag_id = ?", (new_id, old_id))
        c.execute("DELETE FROM image_tags WHERE tag_id = ?", (old_id,))
        c.execute("UPDATE tag_nodes SET parent_id = ? WHERE parent_id = ?", (new_id, old_id))
        c.execute("DELETE FROM tag_nodes WHERE id = ?", (old_id,))
        return True


def prune_if_empty(tag_path: str) -> bool:
    """Delete *tag_path* when it holds no image and no sub-tag (the flat tags' behaviour)."""
    parts = _tag_parts(tag_path)
    if not parts:
        return False
    with db._lock:
        tag_id = _tag_id(parts, create=False)
        if tag_id is None or _descendants_of(tag_id):
            return False
        c = db.conn()
        if c.execute("SELECT 1 FROM image_tags WHERE tag_id = ? LIMIT 1", (tag_id,)).fetchone():
            return False
        c.execute("DELETE FROM tag_nodes WHERE id = ?", (tag_id,))
        return True


def replace_tag_collection(collection: Mapping[str, list[str]]) -> None:
    """Make the direct images of every tag match *collection* (Clean Up's result).

    A tag missing from *collection* loses its direct images, and goes away
    unless it still has sub-tags; a tag in it is created when needed.
    """
    current = tag_collection()
    with db._lock:
        c = db.conn()
        for tag in current:
            if tag not in collection:
                tag_id = _tag_id(_tag_parts(tag), create=False)
                if tag_id is not None:
                    c.execute("DELETE FROM image_tags WHERE tag_id = ?", (tag_id,))
        for tag, images in collection.items():
            tag_id = create_tag_path(tag)
            c.execute("DELETE FROM image_tags WHERE tag_id = ?", (tag_id,))
            c.executemany("INSERT OR IGNORE INTO image_tags(path, tag_id) VALUES(?, ?)",
                          [(str(image), tag_id) for image in images])
    for tag in current:
        if tag not in collection:
            prune_if_empty(tag)
