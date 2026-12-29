"""Tests for Imervue.image.recipe_store."""
from __future__ import annotations

import json
import os
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from Imervue.image import file_stat, recipe_file_identity
from Imervue.image.recipe import Recipe, clear_identity_cache
from Imervue.image.recipe_store import RecipeStore


@pytest.fixture
def store(tmp_path):
    return RecipeStore(store_path=tmp_path / "recipes.json")


@pytest.fixture
def sample_image(tmp_path):
    """Create a real-ish file on disk so file_identity returns a stable hash."""
    p = tmp_path / "sample.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"x" * 1000)
    clear_identity_cache()
    return p


@pytest.mark.parametrize(("before", "after"), [((0, 1), (0, 2)), ((0, 1), None), (None, (0, 2))])
def test_replacement_with_identical_size_and_time_keeps_edits_separate(
        store, tmp_path, monkeypatch, before, after):
    path, replacement = tmp_path / "photo.png", tmp_path / "next.png"
    path.write_bytes(b"red")
    replacement.write_bytes(b"sky")
    stamp = path.stat().st_mtime_ns
    os.utime(replacement, ns=(stamp, stamp))
    original = tmp_path / "original.png"
    observed = before
    monkeypatch.setattr(recipe_file_identity, "file_id_from_stat", lambda _st: observed)
    sample = Mock(wraps=recipe_file_identity._identity_chunks)
    monkeypatch.setattr(recipe_file_identity, "_identity_chunks", sample)
    store.set_for_path(str(path), Recipe(exposure=-1))
    assert store.get_for_path(str(path)).exposure == -1
    assert sample.call_count == 1
    path.rename(original)
    replacement.rename(path)
    observed = after
    assert store.get_for_path(str(path)) is None
    store.set_for_path(str(path), Recipe(exposure=0.5))
    assert sample.call_count == 2
    reopened = RecipeStore(store.path)
    assert reopened.get_for_path(str(original)).exposure == -1
    assert reopened.get_for_path(str(path)).exposure == 0.5


def test_explicit_refresh_replaces_only_the_requested_cached_sample(tmp_path, monkeypatch):
    first, second = tmp_path / "a.png", tmp_path / "b.png"
    first.write_bytes(b"red")
    second.write_bytes(b"sky")
    sample = Mock(wraps=recipe_file_identity._identity_chunks)
    monkeypatch.setattr(recipe_file_identity, "_identity_chunks", sample)
    old, before = recipe_file_identity.observed_file_identities(first)
    expected = recipe_file_identity.file_identities(second)
    assert expected != old and recipe_file_identity.file_identities(first) == old
    first.write_bytes(b"sky")
    os.utime(first, ns=(before.st_mtime_ns, before.st_mtime_ns))
    new, after = recipe_file_identity.observed_file_identities(first, refresh=True)
    assert new == expected
    assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
    assert recipe_file_identity.file_identities(first) == expected
    assert recipe_file_identity.file_identities(second) == expected
    assert [call.args[0] for call in sample.call_args_list] == [first, second, first]


def test_recipe_samples_keep_only_the_most_recent_paths(tmp_path, monkeypatch):
    a, b, c = (tmp_path / name for name in ("a.png", "b.png", "c.png"))
    for path in (a, b, c):
        path.write_bytes(b"photo")
    clear_identity_cache()
    monkeypatch.setattr(recipe_file_identity, "_IDENTITY_CACHE_LIMIT", 2)
    sample = Mock(wraps=recipe_file_identity._identity_chunks)
    monkeypatch.setattr(recipe_file_identity, "_identity_chunks", sample)
    for path in (a, b, a, c, a, b):
        assert recipe_file_identity.file_identity(path)
    assert [call.args[0] for call in sample.call_args_list] == [a, b, c, b]


@pytest.mark.parametrize("edited", [False, True])
def test_decode_lookup_returns_its_own_observation_even_if_the_cache_changes(
        store, sample_image, monkeypatch, edited):
    path = str(sample_image)
    if edited:
        store.set_for_path(path, Recipe(exposure=0.5))
    before = sample_image.stat()
    get = store.get
    keys = []

    def replace(identity):
        assert keys == [identity]
        sample_image.write_bytes(b"replacement")
        store.identity_for(path)
        return get(identity)

    monkeypatch.setattr(store, "get", replace)
    recipe, observed = store.get_for_decode(path, on_identity=keys.append)
    assert keys and keys[0] != store.identity_for(path)
    assert observed.st_size == before.st_size
    assert (recipe.exposure if recipe else None) == (0.5 if edited else None)


@pytest.mark.parametrize("difference", ["id", "mtime", "size"])
def test_sampling_a_swapped_handle_cannot_cache_another_files_edits(
        store, tmp_path, monkeypatch, difference):
    path, other = tmp_path / "photo.png", tmp_path / "other.png"
    path.write_bytes(b"red")
    other.write_bytes(b"blue" if difference == "size" else b"sky")
    expected = recipe_file_identity.file_identities(path)
    clear_identity_cache()
    named = path.stat()
    opened = SimpleNamespace(st_dev=0, st_ino=2, st_size=other.stat().st_size,
                             st_mtime_ns=named.st_mtime_ns + (difference == "mtime"))

    def identify(info):
        if difference == "id":
            return (0, 2) if info is opened else (0, 1)
        return None

    with monkeypatch.context() as patch:
        patch.setattr(file_stat, "file_id_from_stat", identify)
        patch.setattr(recipe_file_identity, "file_id_from_stat", identify)
        patch.setattr(recipe_file_identity, "open", lambda *_a: other.open("rb"), raising=False)
        patch.setattr(recipe_file_identity, "os", SimpleNamespace(fstat=lambda _fd: opened))
        assert recipe_file_identity.file_identities(path) == ("", "")
        assert store.identity_for(path) == ""
    assert recipe_file_identity.file_identities(path) == expected


# ======================================================================
# Basic get/set/delete
# ======================================================================

class TestStoreBasic:
    def test_empty_store_returns_none(self, store):
        assert store.get("nonexistent") is None
        assert len(store) == 0

    def test_set_and_get_by_identity(self, store):
        r = Recipe(brightness=0.3)
        store.set("abc123", r)
        got = store.get("abc123")
        assert got is not None
        assert got.brightness == pytest.approx(0.3)

    def test_identity_recipe_is_not_stored(self, store):
        store.set("abc123", Recipe())
        assert store.get("abc123") is None
        assert len(store) == 0

    def test_setting_identity_recipe_removes_existing_entry(self, store):
        store.set("abc123", Recipe(brightness=0.3))
        assert len(store) == 1
        store.set("abc123", Recipe())
        assert len(store) == 0

    def test_delete_removes_entry(self, store):
        store.set("abc123", Recipe(brightness=0.3))
        store.delete("abc123")
        assert store.get("abc123") is None

    def test_delete_nonexistent_is_noop(self, store):
        store.delete("nonexistent")  # must not raise
        assert len(store) == 0

    def test_empty_identity_is_rejected(self, store):
        store.set("", Recipe(brightness=0.3))
        assert len(store) == 0
        assert store.get("") is None


# ======================================================================
# Persistence
# ======================================================================

class TestStorePersistence:
    def test_write_creates_file(self, store):
        assert not store.path.exists()
        store.set("abc123", Recipe(brightness=0.3))
        assert store.path.exists()

    def test_file_content_is_valid_json(self, store):
        store.set("abc123", Recipe(brightness=0.3))
        data = json.loads(store.path.read_text(encoding="utf-8"))
        assert "abc123" in data
        assert "recipe" in data["abc123"]
        assert data["abc123"]["recipe"]["brightness"] == pytest.approx(0.3)

    def test_survives_reload(self, tmp_path):
        path = tmp_path / "r.json"
        s1 = RecipeStore(store_path=path)
        s1.set("abc123", Recipe(brightness=0.3, contrast=-0.2))

        s2 = RecipeStore(store_path=path)
        got = s2.get("abc123")
        assert got is not None
        assert got.brightness == pytest.approx(0.3)
        assert got.contrast == pytest.approx(-0.2)

    def test_corrupt_file_is_tolerated(self, tmp_path):
        path = tmp_path / "r.json"
        path.write_text("not valid json{{{", encoding="utf-8")
        s = RecipeStore(store_path=path)
        assert s.get("anything") is None
        assert len(s) == 0

    def test_non_dict_file_is_tolerated(self, tmp_path):
        path = tmp_path / "r.json"
        path.write_text("[1, 2, 3]", encoding="utf-8")
        s = RecipeStore(store_path=path)
        assert len(s) == 0

    def test_atomic_write_no_tmp_leftover(self, store):
        store.set("abc", Recipe(brightness=0.1))
        tmp = store.path.with_suffix(store.path.suffix + ".tmp")
        assert not tmp.exists()

    def test_last_path_persisted(self, store):
        store.set("abc123", Recipe(brightness=0.3), last_path="C:/foo/bar.png")
        data = json.loads(store.path.read_text(encoding="utf-8"))
        assert data["abc123"]["last_path"] == "C:/foo/bar.png"


# ======================================================================
# Path-based convenience wrappers
# ======================================================================

class TestStorePathBased:
    def test_set_and_get_for_path(self, store, sample_image):
        store.set_for_path(str(sample_image), Recipe(brightness=0.4))
        got = store.get_for_path(str(sample_image))
        assert got is not None
        assert got.brightness == pytest.approx(0.4)

    def test_missing_file_returns_none(self, store, tmp_path):
        result = store.get_for_path(str(tmp_path / "missing.png"))
        assert result is None

    def test_delete_for_path(self, store, sample_image):
        store.set_for_path(str(sample_image), Recipe(brightness=0.4))
        store.delete_for_path(str(sample_image))
        assert store.get_for_path(str(sample_image)) is None

    def test_identity_follows_content_not_path(self, store, tmp_path):
        """Recipe follows the file bytes, not the filename."""
        src = tmp_path / "src.png"
        src.write_bytes(b"\x89PNG\r\n\x1a\n" + b"content-a" * 100)
        clear_identity_cache()

        store.set_for_path(str(src), Recipe(brightness=0.5))

        # Rename — identity is stable because content is unchanged
        dst = tmp_path / "renamed.png"
        src.rename(dst)
        clear_identity_cache()

        got = store.get_for_path(str(dst))
        assert got is not None
        assert got.brightness == pytest.approx(0.5)

    def test_identity_invalidates_on_content_change(self, store, sample_image):
        store.set_for_path(str(sample_image), Recipe(brightness=0.5))

        # Write different content
        sample_image.write_bytes(b"\x89PNG\r\n\x1a\n" + b"different" * 200)
        clear_identity_cache()

        # Old recipe no longer matches (stored under different identity)
        assert store.get_for_path(str(sample_image)) is None


# ======================================================================
# Unknown field handling
# ======================================================================

class TestStoreUnknownFields:
    def test_unknown_recipe_field_survives_reload(self, tmp_path):
        path = tmp_path / "r.json"
        s1 = RecipeStore(store_path=path)
        r = Recipe(brightness=0.3, extra={"panel_v": 5})
        s1.set("abc", r)

        s2 = RecipeStore(store_path=path)
        got = s2.get("abc")
        assert got is not None
        assert got.extra.get("panel_v") == 5

    def test_entries_without_recipe_key_are_dropped(self, tmp_path):
        path = tmp_path / "r.json"
        path.write_text(json.dumps({
            "abc": {"last_path": "/foo"},  # missing recipe key
            "def": {"recipe": {"brightness": 0.2}},
        }), encoding="utf-8")
        s = RecipeStore(store_path=path)
        assert s.get("abc") is None
        assert s.get("def") is not None


# ======================================================================
# Malformed stored recipes — known decode errors are dropped, bugs propagate
# ======================================================================

_BAD_RECIPES = [
    {"crop": ["a", 0, 1, 1]},                     # ValueError: int("a")
    {"tone_curve_rgb": [[0.5]]},                  # IndexError: short curve point
    {"extra": 5},                                 # TypeError: non-mapping extra
    {"crop": [0, 0, float("inf"), 5]},
    {"tone_curve_rgb": [{"x": 0, "y": 1}]},
]


def _write_store(path, entries):
    path.write_text(json.dumps(entries), encoding="utf-8")


@pytest.mark.parametrize(("entries", "exposure"), [
    ({"now": {"recipe": {"exposure": 1}}, "old": {"recipe": {"exposure": 2}}}, 1),
    ({"now": {"recipe": {"exposure": 1}}, "old": None}, 1),
    ({"now": None, "old": {"recipe": {"exposure": 2}}}, None),
    ({"old": {"recipe": {"exposure": 2}}}, 2),
    ({"old": {"recipe": {"tone_curve_b": [[0]]}}}, None),
    ({"unrelated": {"recipe": "invalid"}}, 0),
])
def test_preset_source_lookup_is_read_only_and_prefers_the_current_entry(
        store, entries, exposure):
    _write_store(store.path, entries)
    before = store.path.read_bytes()
    recipe = store.get_for_preset("now", "old")
    assert (recipe.exposure if recipe is not None else None) == exposure
    assert store.path.read_bytes() == before
    if "now" not in entries:
        assert store.get("now") is None


def test_preset_source_distinguishes_a_new_store_from_an_unreadable_store(store):
    assert store.get_for_preset("now", "old") == Recipe()
    assert not store.path.exists()
    store.path.write_bytes(b"broken")
    reopened = RecipeStore(store.path)
    assert reopened.get_for_preset("now", "old") is None
    assert store.path.read_bytes() == b"broken"
    assert not list(store.path.parent.glob("recipes.json.unreadable-*"))


@pytest.mark.parametrize("bad", _BAD_RECIPES)
def test_undecodable_entry_is_dropped_on_load(tmp_path, bad):
    path = tmp_path / "recipes.json"
    _write_store(path, {"id1": {"recipe": bad, "last_path": ""}})
    assert RecipeStore(store_path=path).get("id1") is None


@pytest.mark.parametrize("bad", _BAD_RECIPES)
def test_an_undecodable_entry_is_written_back_as_it_was(tmp_path, bad):
    """Saving another photo's recipe used to drop it from the file for good."""
    path = tmp_path / "recipes.json"
    _write_store(path, {"id1": {"recipe": bad, "last_path": "/a.jpg"}})
    store = RecipeStore(store_path=path)
    store.set("id2", Recipe(exposure=0.5))
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["id1"] == {"recipe": bad, "last_path": "/a.jpg"}
    assert saved["id2"]["recipe"]["exposure"] == pytest.approx(0.5)


def test_a_new_recipe_replaces_an_undecodable_one(tmp_path):
    path = tmp_path / "recipes.json"
    _write_store(path, {"id1": {"recipe": _BAD_RECIPES[0]}})
    store = RecipeStore(store_path=path)
    store.set("id1", Recipe(exposure=0.25))
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["id1"]["recipe"]["exposure"] == pytest.approx(0.25)


class TestUnreadableStoreFile:
    """A recipes.json that could not be read was replaced by the next save."""

    @staticmethod
    def _copies(path):
        return sorted(path.parent.glob(f"{path.name}.unreadable-*"))

    @pytest.mark.parametrize("content", [b"not valid json{{{", b"[1, 2, 3]", b"\xff\xfe{}"])
    def test_a_copy_is_kept_before_the_first_save(self, tmp_path, content):
        path = tmp_path / "recipes.json"
        path.write_bytes(content)
        store = RecipeStore(store_path=path)
        store.set("id1", Recipe(exposure=0.5))
        (copy,) = self._copies(path)
        assert copy.read_bytes() == content
        saved = json.loads(path.read_text(encoding="utf-8"))
        assert saved["id1"]["recipe"]["exposure"] == pytest.approx(0.5)

    def test_a_readable_store_keeps_no_copy(self, store):
        store.set("id1", Recipe(exposure=0.5))
        RecipeStore(store_path=store.path).set("id2", Recipe(exposure=0.1))
        assert self._copies(store.path) == []

    def test_the_file_is_left_alone_while_no_copy_can_be_made(self, tmp_path, monkeypatch):
        import shutil
        path = tmp_path / "recipes.json"
        path.write_text("not valid json{{{", encoding="utf-8")

        def refuse(*_args, **_kwargs):
            raise PermissionError("disk full")

        monkeypatch.setattr(shutil, "copy2", refuse)
        RecipeStore(store_path=path).set("id1", Recipe(exposure=0.5))
        assert path.read_text(encoding="utf-8") == "not valid json{{{"

    def test_reset_forgets_the_failed_read(self, tmp_path):
        path = tmp_path / "recipes.json"
        path.write_text("not valid json{{{", encoding="utf-8")
        store = RecipeStore(store_path=path)
        assert len(store) == 0
        path.write_text("{}", encoding="utf-8")
        store._reset_for_tests()  # noqa: SLF001
        store.set("id1", Recipe(exposure=0.5))
        assert self._copies(path) == []


@pytest.mark.parametrize("bad", _BAD_RECIPES)
def test_undecodable_variant_returns_none(store, bad):
    store.save_variant("id1", "v", Recipe(exposure=0.5))
    store._entries["id1"]["variants"]["v"] = bad  # noqa: SLF001 - corrupt it in place
    assert store.get_variant("id1", "v") is None


def test_unexpected_decode_error_is_not_swallowed(store, monkeypatch):
    store.set("id1", Recipe(exposure=0.5))

    def boom(_data):
        raise RuntimeError("bug")

    monkeypatch.setattr(Recipe, "from_dict", staticmethod(boom))
    with pytest.raises(RuntimeError):
        store.get("id1")


class TestRekey:
    def test_the_recipe_and_its_variants_move(self, store):
        store.set("old", Recipe(exposure=1.0), last_path="a.jpg")
        store.save_variant("old", "bw", Recipe(saturation=-1.0))
        assert store.rekey("old", "new") is True
        assert store.get("old") is None
        assert store.get("new").exposure == pytest.approx(1.0)
        assert store.get_variant("new", "bw").saturation == pytest.approx(-1.0)

    def test_a_transform_applies_to_every_recipe(self, store):
        store.set("old", Recipe(exposure=1.0))
        store.save_variant("old", "v", Recipe(exposure=0.5))
        store.rekey("old", "new", lambda r: Recipe(exposure=r.exposure * 2))
        assert store.get("new").exposure == pytest.approx(2.0)
        assert store.get_variant("new", "v").exposure == pytest.approx(1.0)

    def test_nothing_moves_when_one_recipe_cannot_follow(self, store):
        store.set("old", Recipe(exposure=1.0))
        store.save_variant("old", "masked", Recipe(exposure=0.5))
        assert store.rekey("old", "new", lambda r: None if r.exposure < 1 else r) is False
        assert store.get("old").exposure == pytest.approx(1.0) and store.get("new") is None

    @pytest.mark.parametrize(("old", "new"), [("", "new"), ("old", ""), ("old", "old"), ("gone", "new")])
    def test_nothing_to_move(self, store, old, new):
        store.set("old", Recipe(exposure=1.0))
        assert store.rekey(old, new) is False
        assert store.get("old") is not None

    def test_the_move_is_saved(self, store, tmp_path):
        store.set("old", Recipe(exposure=1.0))
        store.rekey("old", "new")
        reloaded = RecipeStore(store._path)  # noqa: SLF001
        assert reloaded.get("new").exposure == pytest.approx(1.0)


class TestCarryRecipe:
    """An EXIF rewrite or a lossless turn changed the identity and orphaned the edits."""

    @pytest.fixture
    def jpeg(self, tmp_path):
        from PIL import Image
        path = tmp_path / "p.jpg"
        Image.new("RGB", (60, 40), (10, 120, 200)).save(path, quality=95)
        clear_identity_cache()
        return str(path)

    def test_a_gps_write_keeps_the_recipe(self, jpeg):
        from Imervue.image.gps_geotag import write_gps
        from Imervue.image.recipe_store import recipe_store
        recipe_store.set_for_path(jpeg, Recipe(exposure=0.8, crop=(1, 2, 30, 20)))
        assert write_gps(jpeg, 25.03, 121.56)
        kept = recipe_store.get_for_path(jpeg)
        assert kept is not None and kept.crop == (1, 2, 30, 20)

    def test_a_lossless_turn_turns_the_recipe(self, jpeg):
        from Imervue.gpu_image_view.actions.lossless_rotate import lossless_rotate
        from Imervue.image.recipe_store import recipe_store
        recipe_store.set_for_path(jpeg, Recipe(exposure=0.8, crop=(0, 0, 30, 20)))
        assert lossless_rotate(jpeg, clockwise=True)
        turned = recipe_store.get_for_path(jpeg)
        assert turned is not None and turned.exposure == pytest.approx(0.8)
        assert turned.crop == (20, 0, 20, 30)           # the top-left box, now top-right

    def test_a_recipe_with_masks_stays_under_the_old_identity(self, jpeg):
        from Imervue.gpu_image_view.actions.lossless_rotate import lossless_rotate
        from Imervue.image.recipe import file_identity
        from Imervue.image.recipe_store import recipe_store
        recipe = Recipe(exposure=0.8)
        recipe.extra["masks"] = [{"type": "radial", "params": {"cx": 5}}]
        recipe_store.set_for_path(jpeg, recipe)
        before = file_identity(jpeg)
        lossless_rotate(jpeg, clockwise=True)
        assert recipe_store.get(before) is not None       # turning back finds it again
        assert recipe_store.get_for_path(jpeg) is None

    def test_a_change_that_did_nothing_moves_nothing(self, jpeg):
        from Imervue.image.recipe_store import carry_recipe, recipe_store
        recipe_store.set_for_path(jpeg, Recipe(exposure=0.8))
        assert carry_recipe(jpeg, lambda: False) is False
        assert recipe_store.get_for_path(jpeg) is not None


class TestPre2Identities:
    """Recipes stored under the old first-4-KB identity move to the new one on first use."""

    @staticmethod
    def _legacy_store(tmp_path, image, recipe):
        from Imervue.image.recipe import file_identities
        legacy = file_identities(image)[1]
        path = tmp_path / "recipes.json"
        path.write_text(json.dumps({legacy: {"recipe": recipe.to_dict(), "last_path": str(image)}}),
                        encoding="utf-8")
        return RecipeStore(store_path=path), legacy

    @pytest.mark.parametrize("decoding", [True, False])
    def test_an_old_entry_is_found_and_moved(self, tmp_path, sample_image, decoding):
        from Imervue.image.recipe import file_identity
        store, legacy = self._legacy_store(tmp_path, sample_image, Recipe(exposure=0.4))
        if decoding:
            recipe, observed = store.get_for_decode(str(sample_image))
            assert observed.st_mtime_ns == sample_image.stat().st_mtime_ns
        else:
            recipe = store.get_for_path(str(sample_image))
        assert recipe.exposure == pytest.approx(0.4)
        on_disk = json.loads((tmp_path / "recipes.json").read_text(encoding="utf-8"))
        assert list(on_disk) == [file_identity(sample_image)]
        assert legacy not in on_disk

    def test_a_reset_after_the_move_stays_reset(self, tmp_path, sample_image):
        store, _legacy = self._legacy_store(tmp_path, sample_image, Recipe(exposure=0.4))
        store.delete_for_path(str(sample_image))
        assert store.get_for_path(str(sample_image)) is None

    def test_variants_move_with_it(self, tmp_path, sample_image):
        store, _legacy = self._legacy_store(tmp_path, sample_image, Recipe(exposure=0.4))
        store.save_variant_for_path(str(sample_image), "bw", Recipe(saturation=-1.0))
        store._reset_for_tests()  # noqa: SLF001
        assert store.list_variants_for_path(str(sample_image)) == ["bw"]

    def test_two_files_that_shared_it_part_ways(self, tmp_path):
        """Scans that collided: the first looked up takes the recipe, the other starts clean."""
        from Imervue.image.recipe import file_identities
        first, second = tmp_path / "p1.bin", tmp_path / "p2.bin"
        first.write_bytes(b"H" * 4096 + b"page one" + b"." * 5000)
        second.write_bytes(b"H" * 4096 + b"page two" + b"." * 5000)
        clear_identity_cache()
        assert file_identities(first)[1] == file_identities(second)[1]
        store, _legacy = self._legacy_store(tmp_path, first, Recipe(exposure=0.4))
        assert store.get_for_path(str(first)) is not None
        assert store.get_for_path(str(second)) is None
        store.set_for_path(str(second), Recipe(exposure=-0.2))
        assert store.get_for_path(str(first)).exposure == pytest.approx(0.4)

    def test_carry_recipe_moves_an_old_entry_before_the_file_changes(self, tmp_path, monkeypatch):
        from Imervue.image import recipe_store as module
        image = tmp_path / "a.bin"
        image.write_bytes(b"before" * 1000)
        clear_identity_cache()
        store, _legacy = self._legacy_store(tmp_path, image, Recipe(exposure=0.4))
        monkeypatch.setattr(module, "recipe_store", store)

        def rewrite():
            image.write_bytes(b"after!" * 1000)
            clear_identity_cache()
            return True

        assert module.carry_recipe(image, rewrite) is True
        assert store.get_for_path(str(image)).exposure == pytest.approx(0.4)


def test_a_store_file_with_a_bom_is_read(tmp_path):
    path = tmp_path / "recipes.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(
        {"id1": {"recipe": {"exposure": 0.5}}}).encode("utf-8"))
    store = RecipeStore(store_path=path)
    assert store.get("id1").exposure == pytest.approx(0.5)
    store.set("id2", Recipe(exposure=0.1))
    assert sorted(tmp_path.glob("recipes.json.unreadable-*")) == []
