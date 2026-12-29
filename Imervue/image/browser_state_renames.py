"""Same-file rename inference and per-path viewer cache migration."""
from __future__ import annotations

from collections.abc import Iterable

from Imervue.image.browser_state_index import ImageMeta, ImageMetadataIndex, read_image_stat

_Signature = tuple[int, int, str, tuple[int, int] | None]


def detect_renamed_paths(old_paths: Iterable[str], new_paths: Iterable[str],
                         index: ImageMetadataIndex | None = None) -> dict[str, str]:
    """Follow unambiguous same-file renames in destination listing order."""
    renames, _ = folder_path_changes(old_paths, new_paths, index)
    return renames


def folder_path_changes(old_paths: Iterable[str], new_paths: Iterable[str],
                        index: ImageMetadataIndex | None = None) -> tuple[dict[str, str], set[str]]:
    """Return verified renames and the paths that disappeared without a match."""
    before, after = dict.fromkeys(old_paths), dict.fromkeys(new_paths)
    if before.keys() <= after.keys():
        return {}, set()
    removed = before.keys() - after.keys()
    if after.keys() <= before.keys():
        return {}, removed
    old = _unique_paths(removed, index, old=True)
    if not old:
        return {}, removed
    new = _unique_paths((p for p in after if p not in before), index, old=False)
    renames = {source: target for key, target in new.items()
               if target is not None and (source := old.get(key)) is not None}
    removed.difference_update(renames)
    return renames, removed


def _unique_paths(paths: Iterable[str], index: ImageMetadataIndex | None,
                  *, old: bool) -> dict[_Signature, str | None]:
    """Index paths once, leaving ambiguous signatures (including hard links) unusable."""
    unique: dict[_Signature, str | None] = {}
    missing_ids = False
    for path in paths:
        meta = _rename_meta(path, index, old=old)
        if meta is None:
            continue
        key = (meta.size, meta.mtime_ns, meta.suffix, meta.file_id)
        unique[key] = None if key in unique else path
        if meta.file_id is None:
            missing_ids = True
    # Two unknown IDs can match only when *no* other path shares the attributes.
    if missing_ids:
        for size, mtime, suffix, file_id in unique:
            weak = (size, mtime, suffix, None)
            if file_id is not None and weak in unique:
                unique[weak] = None
    return unique


def _rename_meta(
    path: str,
    index: ImageMetadataIndex | None,
    *,
    old: bool,
) -> ImageMeta | None:
    # The old path may already be gone. A destination can reuse a previously
    # cached name, so only a live read can justify moving saved data to it.
    if old and index is not None:
        meta = index.previous_stat(path)
        if meta is not None and (meta.size or meta.mtime_ns):
            return meta
    try:
        meta = read_image_stat(path)
    except (OSError, ValueError):
        if index is not None and not old:
            index.discard(path)
        return None
    if index is not None and not old:
        index.refresh_cached_stat(meta)
    return meta


def migrate_view_path_state(view, mapping: dict[str, str]) -> None:
    """Move per-path viewer caches for inferred renames."""
    if not mapping:
        return
    attrs = (
        "tile_cache",
        "tile_errors",
        "_tile_load_times",
        "_tile_file_signatures",
        "_tile_recipe_identities",
        "_filmstrip_thumb_cache",
        "tile_textures",
        "_tile_tex_sizes",
        "_view_memory",
    )
    # A running decode still reports the original path. Its replacement needs a fresh request.
    pending = getattr(view, "_filmstrip_pending", None)
    if isinstance(pending, set):
        pending.difference_update(mapping)
    for old, new in mapping.items():
        for attr in attrs:
            data = getattr(view, attr, None)
            if isinstance(data, dict) and old in data and new not in data:
                data[new] = data.pop(old)
        for attr in (
            "offline_paths", "_tile_error_toasted", "selected_tiles",
        ):
            data = getattr(view, attr, None)
            if isinstance(data, set) and old in data:
                data.discard(old)
                data.add(new)

