"""Tag & Album management — flexible image organization with custom tags and virtual albums.

Tags live in the library index (``library/index_tag_collection``), the same
store as the hierarchical tags, so a tag set anywhere shows everywhere; a tag
path ``a/b`` is a sub-tag. They used to be a separate flat list in the
settings file: that list is moved into the library the first time any tag
function runs (a copy stays under ``image_tags_before_library``). Albums are
still kept in the settings file.
"""

from __future__ import annotations

import logging

logger = logging.getLogger("Imervue.tags")

JSON_TAGS_KEY = "image_tags"
JSON_TAGS_BACKUP_KEY = "image_tags_before_library"


def migrate_json_tags() -> int:
    """Move the settings file's flat tags into the library; return how many links moved."""
    from Imervue.library import image_index
    from Imervue.user_settings.user_setting_dict import schedule_save, user_setting_dict
    stored = user_setting_dict.get(JSON_TAGS_KEY)
    if not isinstance(stored, dict) or not stored:
        return 0
    moved = 0
    for name, paths in stored.items():
        if not isinstance(name, str) or not name.strip():
            continue
        image_index.create_tag_path(name)
        for path in paths if isinstance(paths, list) else []:
            if isinstance(path, str):
                image_index.add_image_tag(path, name)
                moved += 1
    backup = user_setting_dict.get(JSON_TAGS_BACKUP_KEY)
    merged = {**(backup if isinstance(backup, dict) else {}), **stored}
    user_setting_dict[JSON_TAGS_BACKUP_KEY] = merged
    user_setting_dict[JSON_TAGS_KEY] = {}
    schedule_save()
    logger.info("Moved %d tag(s) with %d image link(s) into the library", len(stored), moved)
    return moved


def _library_ready() -> bool:
    """Move old flat tags in, and say whether a library exists to read tags from.

    Reading tags never creates the library file: with none there are no tags.
    """
    from Imervue.library.index_connection import library_exists
    migrate_json_tags()
    return library_exists()


def get_all_tags() -> dict[str, list[str]]:
    """Return {tag_path: [image_path, ...]} (direct images of each tag, sorted by tag)."""
    from Imervue.library.index_tag_collection import tag_collection
    return tag_collection() if _library_ready() else {}


def get_tags_for_image(path: str) -> list[str]:
    """Return list of tag names attached to *path*."""
    from Imervue.library import image_index
    return image_index.tags_of_image(path) if _library_ready() else []


def add_tag(tag_name: str, path: str) -> bool:
    """Tag *path* with *tag_name*; False when it already was."""
    from Imervue.library import image_index
    migrate_json_tags()
    if tag_name in image_index.tags_of_image(path):
        return False
    image_index.add_image_tag(path, tag_name)
    return True


def remove_tag(tag_name: str, path: str) -> bool:
    """Untag *path*; a tag left with no image and no sub-tag goes away, as before."""
    from Imervue.library import image_index
    from Imervue.library.index_tag_collection import prune_if_empty
    migrate_json_tags()
    if not image_index.remove_image_tag(path, tag_name):
        return False
    prune_if_empty(tag_name)
    return True


def create_tag(tag_name: str) -> bool:
    """Create an empty tag; False when it exists or the name is empty."""
    from Imervue.library import image_index
    migrate_json_tags()
    if not tag_name.strip() or tag_name in image_index.all_tag_paths():
        return False
    image_index.create_tag_path(tag_name)
    return True


def delete_tag(tag_name: str) -> bool:
    """Delete a tag with its sub-tags and links (the images themselves stay)."""
    from Imervue.library import image_index
    migrate_json_tags()
    return image_index.delete_tag_path(tag_name)


def rename_tag(old_name: str, new_name: str) -> bool:
    """Rename a tag; False when *old_name* is missing or *new_name* is taken."""
    from Imervue.library.index_tag_collection import rename_tag_path
    migrate_json_tags()
    return rename_tag_path(old_name, new_name)


def replace_tags(collection: dict[str, list[str]]) -> None:
    """Make the tags match *collection* (the Tags & Albums dialog's Clean Up)."""
    from Imervue.library.index_tag_collection import replace_tag_collection
    migrate_json_tags()
    replace_tag_collection(collection)


def get_all_albums() -> dict[str, list[str]]:
    """Return {album_name: [image_path, ...]}."""
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    return user_setting_dict.get("albums", {})


def create_album(album_name: str) -> bool:
    from Imervue.user_settings.user_setting_dict import user_setting_dict, schedule_save
    albums = user_setting_dict.setdefault("albums", {})
    if album_name in albums:
        return False
    albums[album_name] = []
    schedule_save()
    return True


def delete_album(album_name: str) -> bool:
    from Imervue.user_settings.user_setting_dict import user_setting_dict, schedule_save
    albums = user_setting_dict.setdefault("albums", {})
    if album_name in albums:
        del albums[album_name]
        schedule_save()
        return True
    return False


def rename_album(old_name: str, new_name: str) -> bool:
    from Imervue.user_settings.user_setting_dict import user_setting_dict, schedule_save
    albums = user_setting_dict.setdefault("albums", {})
    if old_name not in albums or new_name in albums:
        return False
    albums[new_name] = albums.pop(old_name)
    schedule_save()
    return True


def add_to_album(album_name: str, path: str) -> bool:
    from Imervue.user_settings.user_setting_dict import user_setting_dict, schedule_save
    albums = user_setting_dict.setdefault("albums", {})
    paths = albums.setdefault(album_name, [])
    if path in paths:
        return False
    paths.append(path)
    schedule_save()
    return True


def remove_from_album(album_name: str, path: str) -> bool:
    from Imervue.user_settings.user_setting_dict import user_setting_dict, schedule_save
    albums = user_setting_dict.setdefault("albums", {})
    paths = albums.get(album_name, [])
    if path in paths:
        paths.remove(path)
        schedule_save()
        return True
    return False


def get_album_images(album_name: str) -> list[str]:
    from Imervue.user_settings.user_setting_dict import user_setting_dict
    albums = user_setting_dict.get("albums", {})
    return list(albums.get(album_name, []))
