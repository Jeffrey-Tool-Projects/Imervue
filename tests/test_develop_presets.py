"""Tests for the develop-preset store and batch recipe sync."""
from __future__ import annotations

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from Imervue.image import recipe_store as store_module
from Imervue.image.develop_presets import (
    PRESETS_KEY,
    DevelopPresetStore,
    apply_recipe_to_paths,
    merge_recipe_into_paths,
    write_preset,
)
from Imervue.image.recipe import Recipe, file_identities
from Imervue.image.recipe_store import RecipeStore


class _FakeStore:
    """Records set_for_path calls in place of the real recipe store."""

    def __init__(self):
        self.calls: list[tuple[str, Recipe]] = []

    def set_for_path(self, path, recipe):
        self.calls.append((path, recipe))


class _DictStore:
    """Read/write recipe store backed by a dict (for merge tests)."""

    def __init__(self, initial=None):
        self._data: dict[str, Recipe] = dict(initial or {})

    def get_for_path(self, path):
        return self._data.get(path)

    def set_for_path(self, path, recipe):
        self._data[path] = recipe


class TestDevelopPresetStore:
    def test_save_and_get_round_trip(self):
        store = DevelopPresetStore({})
        assert store.save("Warm", Recipe(exposure=1.5)) is True
        assert store.get("Warm").exposure == pytest.approx(1.5)

    def test_names_are_sorted(self):
        store = DevelopPresetStore({})
        store.save("Zebra", Recipe())
        store.save("Alpha", Recipe())
        assert store.names() == ["Alpha", "Zebra"]

    def test_empty_name_is_rejected(self):
        settings: dict = {}
        store = DevelopPresetStore(settings)
        assert store.save("  ", Recipe()) is False
        assert store.names() == []

    def test_save_overwrites_existing_name(self):
        store = DevelopPresetStore({})
        store.save("p", Recipe(exposure=0.5))
        store.save("p", Recipe(exposure=-0.5))
        assert store.get("p").exposure == -0.5
        assert store.names() == ["p"]

    @pytest.mark.parametrize("invalid", [
        Recipe(extra={"layers": True}), Recipe(extra={"masks": "bad"}),
        Recipe(tone_curve_rgb=None), Recipe(exposure=float("inf")),
    ])
    def test_save_validates_before_creating_or_replacing_entries(self, invalid):
        settings = {}
        store = DevelopPresetStore(settings)
        assert not store.save("Warm", invalid) and not settings
        assert store.save("Warm", Recipe(exposure=1))
        assert not store.save("Warm", invalid)
        assert store.get("Warm").exposure == 1

    def test_get_missing_returns_none(self):
        assert DevelopPresetStore({}).get("nope") is None

    def test_snapshot_distinguishes_missing_null_and_later_nested_edits(self):
        entries = {"Empty": None, "Warm": {"extra": {"strength": 1}}}
        store = DevelopPresetStore({PRESETS_KEY: entries})
        assert store.snapshot("Empty") != store.snapshot("Missing")
        warm = store.snapshot("Warm")
        entries["Warm"]["extra"]["strength"] = 2
        assert warm != store.snapshot("Warm")

    def test_delete(self):
        store = DevelopPresetStore({})
        store.save("p", Recipe())
        assert store.delete("p") is True
        assert store.delete("p") is False

    @pytest.mark.parametrize("old,new,ok", [
        ("p", "q", True),
        ("p", "", False),
        ("p", "p", False),
        ("missing", "q", False),
    ])
    def test_rename_rules(self, old, new, ok):
        store = DevelopPresetStore({})
        store.save("p", Recipe(exposure=0.3))
        store.save("taken", Recipe())
        assert store.rename(old, new) is ok

    def test_rename_into_existing_name_is_rejected(self):
        store = DevelopPresetStore({})
        store.save("p", Recipe())
        store.save("q", Recipe())
        assert store.rename("p", "q") is False

    def test_corrupt_table_is_replaced(self):
        settings = {PRESETS_KEY: "not-a-dict"}
        store = DevelopPresetStore(settings)
        assert store.names() == []
        store.save("p", Recipe())
        assert isinstance(settings[PRESETS_KEY], dict)

    @pytest.mark.parametrize("entry", [
        "garbage", {"tone_curve_rgb": [[0]]}, {"tone_curve_rgb": None}, {"crop": [0]},
        {"exposure": "bad"}, {"brightness": "0.25"},
        {"crop": [5, 5, 0]}, {"crop": [0, 0, 1, 1, 5]}, {"crop": [0, 0, float("inf"), 5]},
        {"rotate_steps": 1, "tint": "2.1"}, {"contrast": 1, "vibrance": "0"},
        {"rotate_steps": float("nan")}, {"exposure": float("inf")},
        {"brightness": float("nan")}, {"whites": float("-inf")}, {"blacks": True},
        {"lut_intensity": float("inf")}, {"lut_intensity": float("nan")},
        {"lut_intensity": "0.3"}, {"tone_curve_r": [[0, 0], [1, float("inf")]]},
        {"tone_curve_b": [[float("nan"), 0]]}, {"tone_curve_g": [[0, float("-inf")]]},
        {"tone_curve_rgb": [[0, "invalid"]]}, {"extra": {"layers": True}},
        {"extra": {"masks": True}}, {"extra": {"layers": {"opacity": 1}}},
        {"extra": {"masks": "mask"}},
    ])
    def test_corrupt_entry_get_returns_none(self, entry):
        settings = {PRESETS_KEY: {"p": entry}}
        assert DevelopPresetStore(settings).get("p") is None
        assert settings[PRESETS_KEY]["p"] is entry

    def test_validation_keeps_original_editable_values(self):
        store = DevelopPresetStore({})
        store.save("Warm", Recipe(rotate_steps=-1, crop=(1, 2, 0, 0), extra={"active": [1]}))
        read = store.get("Warm")
        assert read.rotate_steps == -1 and read.crop == (1, 2, 0, 0)
        read.extra["active"].append(2)
        assert store.get("Warm").extra == {"active": [1]}

    def test_legacy_preset_retains_curves_lists_and_future_fields_on_resave(self):
        entry = {
            "rotate_steps": -5, "crop": [2, 3, 0, 8], "exposure": 3.25, "lut_intensity": 1.25,
            "tone_curve_r": [[0, 0], [1, 0.8]], "future": {"mode": "auto"},
            "extra": {"layers": [{"opacity": 0.4}], "masks": [{"enabled": False}]},
        }
        store = DevelopPresetStore({PRESETS_KEY: {"Legacy": entry}})
        recipe = store.get("Legacy")
        assert recipe.rotate_steps == -5 and recipe.crop == (2, 3, 0, 8)
        assert recipe.exposure == 3.25 and recipe.lut_intensity == 1.25
        assert recipe.tone_curve_r == [(0, 0), (1, 0.8)]
        assert recipe.extra == {**entry["extra"], "future": entry["future"]}
        assert not recipe.exif_oriented
        assert store.save("Copy", recipe) and store.get("Copy") == recipe


class TestApplyRecipeToPaths:
    def test_writes_to_every_path_and_counts(self):
        store = _FakeStore()
        n = apply_recipe_to_paths(Recipe(exposure=1.0), ["a", "b", "c"], store)
        assert n == 3
        assert [p for p, _ in store.calls] == ["a", "b", "c"]

    def test_each_path_gets_an_independent_clone(self):
        store = _FakeStore()
        apply_recipe_to_paths(Recipe(exposure=1.0), ["a", "b"], store)
        first, second = store.calls[0][1], store.calls[1][1]
        assert first is not second
        assert first.exposure == pytest.approx(1.0) and second.exposure == pytest.approx(1.0)

    def test_empty_paths_applies_nothing(self):
        store = _FakeStore()
        assert apply_recipe_to_paths(Recipe(), [], store) == 0
        assert store.calls == []


class TestMergeRecipeIntoPaths:
    def test_overlays_active_fields_keeping_existing(self):
        store = _DictStore({"a": Recipe(crop=(0, 0, 10, 10), contrast=0.2)})
        n = merge_recipe_into_paths(Recipe(exposure=1.0), ["a"], store)
        assert n == 1
        merged = store.get_for_path("a")
        assert merged.exposure == pytest.approx(1.0)   # from the preset
        assert merged.crop == (0, 0, 10, 10)           # kept from existing
        assert merged.contrast == pytest.approx(0.2)   # kept from existing

    def test_applies_to_path_without_existing_recipe(self):
        store = _DictStore()
        merge_recipe_into_paths(Recipe(exposure=0.5), ["new"], store)
        assert store.get_for_path("new").exposure == pytest.approx(0.5)

    def test_preset_does_not_clobber_with_its_defaults(self):
        # The preset leaves brightness at default -> existing brightness survives.
        store = _DictStore({"a": Recipe(brightness=0.4)})
        merge_recipe_into_paths(Recipe(exposure=1.0), ["a"], store)
        assert store.get_for_path("a").brightness == pytest.approx(0.4)

    def test_empty_paths_merges_nothing(self):
        store = _DictStore()
        assert merge_recipe_into_paths(Recipe(exposure=1.0), [], store) == 0


@pytest.fixture
def photos(tmp_path):
    first, second, alias = (tmp_path / name for name in ("z.bmp", "a.bmp", "副本.bmp"))
    first.write_bytes(bytes(4096) + b"1")
    second.write_bytes(bytes(4096) + b"2")
    alias.write_bytes(first.read_bytes())
    return first, second, alias


@pytest.fixture(params=[apply_recipe_to_paths, merge_recipe_into_paths])
def batch(request):
    return request.param


@pytest.fixture
def store(tmp_path):
    return RecipeStore(tmp_path / "recipes.json")


def test_editing_loaded_presets_masters_and_variants_does_not_leak_into_a_save(photos, store, batch):
    first, second, _ = photos
    original = Recipe(exposure=.5, extra={"layers": [{"opacity": .5}]})
    presets = DevelopPresetStore({})
    presets.save("warm", original)
    batch(original, [first], store)
    store.save_variant_for_path(second, "warm", original)
    for loaded in (presets.get("warm"), store.get_for_path(first),
                   store.get_variant_for_path(second, "warm")):
        loaded.extra["layers"][0]["opacity"] = 0
        loaded.tone_curve_b.append((.1, .2))
    store.set("unrelated", Recipe(contrast=.2))
    reopened = RecipeStore(store.path)
    assert presets.get("warm") == original
    assert reopened.get_for_path(first) == original
    assert reopened.get_variant_for_path(second, "warm") == original


def test_custom_store_edits_are_independent_of_siblings_and_preset(batch):
    store = _DictStore()
    preset = Recipe(tone_curve_rgb=[(.1, .2)], extra={"levels": {"enabled": True}})
    assert batch(preset, ["first", "second"], store) == 2
    edited = store.get_for_path("first")
    edited.tone_curve_rgb.clear()
    edited.extra["levels"]["enabled"] = False
    for other in (preset, store.get_for_path("second")):
        assert other.extra["levels"]["enabled"] is True
        assert other.tone_curve_rgb == [(.1, .2)]


def test_recipe_store_subclass_keeps_its_virtual_paths(batch, tmp_path):
    saved = {}

    class VirtualStore(RecipeStore):
        def get_for_path(self, path):
            return Recipe(contrast=.2)

        def set_for_path(self, path, recipe):
            saved[path] = recipe

    store = VirtualStore(tmp_path / "unused.json")
    path = str(tmp_path / "virtual.png")
    assert batch(Recipe(exposure=1), [path], store) == 1
    contrast = .2 if batch is merge_recipe_into_paths else 0
    assert saved == {path: Recipe(exposure=1, contrast=contrast)}
    assert not store.path.exists()


@pytest.mark.parametrize("native", [True, False])
def test_preset_is_captured_before_consuming_the_selection(batch, store, photos, native):
    target = store if native else _DictStore()
    first, second = map(str, photos[:2])
    preset = Recipe(exposure=1, extra={"levels": {"enabled": True}})

    def paths():
        yield first
        preset.exposure = 0
        preset.extra["levels"]["enabled"] = False
        yield second

    assert batch(preset, paths(), target) == 2
    expected = Recipe(exposure=1, extra={"levels": {"enabled": True}})
    assert target.get_for_path(first) == target.get_for_path(second) == expected


def test_batch_samples_in_order_once_and_publishes_once(store, photos, monkeypatch, batch):
    first, second, alias = photos
    key, old = file_identities(first)
    second_key, second_old = file_identities(second)
    assert old == second_old and key != second_key
    store.set(old, Recipe(contrast=.4))
    store.save_variant(old, "draft", Recipe(brightness=.2))
    paths = [first, second, first, alias]
    reads, writes = [], []
    stat, replace = Path.stat, os.replace

    def record_stat(path, *args, **kwargs):
        if path in paths:
            reads.append(path)
        return stat(path, *args, **kwargs)

    def publish(src, dst):
        writes.append(dst)
        replace(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "stat", record_stat)
        patch.setattr(os, "replace", publish)
        assert batch(Recipe(exposure=.5), iter(paths), store) == len(paths)
    assert reads == paths
    assert writes == [store.path]
    saved = json.loads(store.path.read_text(encoding="utf-8"))
    assert old not in saved and saved[key]["last_path"] == str(alias)
    reopened = RecipeStore(store.path)
    assert reopened.get_variant(key, "draft") == Recipe(brightness=.2)
    assert reopened.get(key).contrast == (.4 if batch is merge_recipe_into_paths else 0)
    assert reopened.get_for_path(second) == Recipe(exposure=.5)


@pytest.mark.parametrize("merge", [False, True])
def test_changes_report_only_accepted_master_keys_and_the_original_mask(store, photos, merge):
    first, second, alias = photos
    key = file_identities(first)[0]
    rejected = file_identities(second)[0]
    store.path.write_text(json.dumps({rejected: {"future": 1}}), encoding="utf-8")
    preset = Recipe(exposure=1)

    def selection():
        yield first
        preset.exposure, preset.contrast = 0, .5
        yield second
        yield alias
        yield first

    changes = write_preset(preset, selection(), store, merge=merge)
    assert changes.paths == list(map(str, (first, alias, first)))
    assert changes.identities == {key}
    assert changes.merge_fields == ({"exposure"} if merge else None)


def test_completed_master_is_resolved_by_the_same_sample_that_selects_writes(
        store, photos, monkeypatch):
    first, second, alias = photos
    completed = store.identity_for(first)
    store.set(completed, Recipe(exposure=.4))
    samples = []

    def observe(path):
        samples.append(path)
        return file_identities(path)

    monkeypatch.setattr(store_module, "file_identities", observe)
    changes = write_preset(Recipe(exposure=-1), [alias, second], store,
                           completed_identities={completed})
    assert samples == [str(alias), str(second)]
    assert changes.already_applied == {str(alias)}
    assert changes.paths == [str(second)] and changes.identities == {store.identity_for(second)}
    assert store.get(completed) == Recipe(exposure=.4)


def test_batch_skips_unreadable_entries_and_missing_photos(tmp_path, photos, batch, store):
    first, second, _ = photos
    key, _ = file_identities(first)
    unknown = {"future": [1, 2]}
    store.path.write_text(json.dumps({key: unknown}), encoding="utf-8")
    assert batch(Recipe(exposure=.5), [first, tmp_path / "missing", second], store) == 1
    assert json.loads(store.path.read_text(encoding="utf-8"))[key] == unknown
    assert store.get_for_path(second) == Recipe(exposure=.5)


def test_reset_after_a_deliberate_replacement_does_not_restore_unknown_data(store, photos):
    first = photos[0]
    key, _ = file_identities(first)
    store.path.write_text(json.dumps({key: {"future": 5}}), encoding="utf-8")
    store.set_for_path(first, Recipe(exposure=.5))
    assert RecipeStore(store.path).get(key) == Recipe(exposure=.5)
    assert store.apply_preset([first], Recipe()) == [str(first)]
    assert key not in json.loads(store.path.read_text(encoding="utf-8"))
    assert store.apply_preset([first], Recipe(exposure=.25)) == [str(first)]


def test_batch_rejects_a_non_json_preset_without_partial_output(store, photos, batch):
    invalid = Recipe(exposure=.5, extra={"invalid": object()})
    with pytest.raises(ValueError, match="serializable"):
        batch(invalid, photos, store)
    assert len(store) == 0 and not store.path.exists()
    assert not store.path.with_suffix(".json.tmp").exists()


def test_batch_reset_writes_only_when_needed_and_keeps_variants(store, photos):
    first, second, _ = photos
    assert apply_recipe_to_paths(Recipe(), photos, store) == 3
    assert not store.path.exists()
    store.set_for_path(first, Recipe(exposure=.5))
    store.set_for_path(second, Recipe(exposure=.5))
    store.save_variant_for_path(second, "draft", Recipe(contrast=.2))
    assert apply_recipe_to_paths(Recipe(), photos, store) == 3
    reopened = RecipeStore(store.path)
    assert reopened.get_for_path(first) is None
    assert reopened.get_for_path(second) == Recipe()
    assert reopened.get_variant_for_path(second, "draft") == Recipe(contrast=.2)


def test_merge_uses_the_latest_master_after_collecting_the_selection(store, photos):
    first, second, _ = photos

    def paths():
        yield first
        store.set_for_path(first, Recipe(contrast=.5))
        yield second

    assert merge_recipe_into_paths(Recipe(exposure=.5), paths(), store) == 2
    assert store.get_for_path(first) == Recipe(exposure=.5, contrast=.5)


def _rewrite_photo(store, photo):
    old, _ = file_identities(photo)
    photo.write_bytes(photo.read_bytes() + b"!")
    store.rekey(old, file_identities(photo)[0])
    return old


def test_collecting_the_selection_can_rekey_an_earlier_photo(store, photos, monkeypatch):
    first, second, _ = photos
    store.set_for_path(first, Recipe(contrast=.4))
    old, _ = file_identities(first)
    reads = []

    def paths():
        yield first
        _rewrite_photo(store, first)
        yield second

    def sample(path):
        reads.append(path)
        return file_identities(path)

    monkeypatch.setattr(store_module, "file_identities", sample)
    assert merge_recipe_into_paths(Recipe(exposure=.5), paths(), store) == 2
    assert store.get(old) is None
    assert store.get_for_path(first) == Recipe(contrast=.4, exposure=.5)
    assert reads == [str(first), str(second)]


@pytest.mark.parametrize(("changes", "seeded"), [(1, False), (1, True), (2, True)])
def test_rekey_during_sampling_retries_once_then_aborts(store, photos, monkeypatch, changes, seeded):
    first, second, _ = photos
    paths = [str(first), str(second)]
    if seeded:
        store.set_for_path(first, Recipe(contrast=.4))
    reads, obsolete = [], []

    def sample(path):
        reads.append(path)
        keys = file_identities(path)
        if path == str(second) and len(obsolete) < changes:
            obsolete.append(pool.submit(_rewrite_photo, store, first).result(timeout=5))
        return keys

    with ThreadPoolExecutor(max_workers=1) as pool:
        monkeypatch.setattr(store_module, "file_identities", sample)
        if changes == 1:
            assert merge_recipe_into_paths(Recipe(exposure=.5), iter(paths), store) == 2
        else:
            with pytest.raises(RuntimeError, match="changed"):
                merge_recipe_into_paths(Recipe(exposure=.5), iter(paths), store)
    assert reads == paths * 2
    for view in (store, RecipeStore(store.path)):
        assert all(view.get(key) is None for key in obsolete)
        assert view.get_for_path(first) == Recipe(
            contrast=.4 if seeded else 0, exposure=.5 if changes == 1 else 0)
        assert view.get_for_path(second) == (Recipe(exposure=.5) if changes == 1 else None)


@pytest.mark.parametrize("failure", ["input", "encode", "replace"])
def test_failed_batch_does_not_leak_edits_or_migrations(store, photos, batch, monkeypatch, failure):
    first, second, _ = photos
    key, old = file_identities(first)
    store.set(old, Recipe(contrast=.4))
    before = store.path.read_bytes()

    def paths():
        yield first
        if failure == "input":
            raise RuntimeError("failed input")
        yield second

    def refuse(*args, **kwargs):
        if failure == "encode":
            raise ValueError("failed encoding")
        raise PermissionError("failed replace")

    with monkeypatch.context() as patch:
        if failure == "encode":
            patch.setattr(json, "dump", refuse)
        elif failure == "replace":
            patch.setattr(os, "replace", refuse)
        with pytest.raises((OSError, ValueError, RuntimeError), match="failed"):
            batch(Recipe(exposure=.5), paths(), store)
    assert store.path.read_bytes() == before
    assert not store.path.with_suffix(".json.tmp").exists()
    assert store.get(key) is None and store.get(old) == Recipe(contrast=.4)
    store.set("unrelated", Recipe(brightness=.2))
    assert RecipeStore(store.path).get(key) is None


def test_failed_backup_prevents_a_batch_and_can_be_retried(tmp_path, photos, monkeypatch, store):
    store.path.write_bytes(b"{broken")

    def refuse(*_args):
        raise PermissionError("locked")

    with monkeypatch.context() as patch:
        patch.setattr(shutil, "copy2", refuse)
        with pytest.raises(OSError):
            apply_recipe_to_paths(Recipe(contrast=.5), photos, store)
    assert len(store) == 0 and store.path.read_bytes() == b"{broken"
    assert apply_recipe_to_paths(Recipe(exposure=.5), photos, store) == 3
    backup, = tmp_path.glob("*.unreadable-*")
    assert backup.read_bytes() == b"{broken"
