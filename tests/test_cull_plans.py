"""One auto-cull planner for the three methods, run off the GUI thread by the dialog."""
from __future__ import annotations

import numpy as np
import pytest

from Imervue.library import cull_plans


def _flat(value):
    return np.full((64, 64, 3), value, dtype=np.uint8)


def _sharp():
    image = np.zeros((64, 64, 3), dtype=np.uint8)
    image[::2, :] = 255                       # strong edges everywhere
    return image


def test_blurry_photos_are_rejected_and_sharp_ones_kept():
    images = {"sharp.png": _sharp(), "flat.png": _flat(128)}
    picks, rejects = cull_plans.plan_auto_cull(cull_plans.METHOD_BLURRY, list(images),
                                               loader=images.__getitem__)
    assert picks == [] and rejects == ["flat.png"]


def test_low_quality_rejects_the_weakest_fraction():
    images = {f"{i}.png": (_sharp() if i else _flat(3)) for i in range(4)}
    picks, rejects = cull_plans.plan_auto_cull(cull_plans.METHOD_LOW_QUALITY, list(images),
                                               loader=images.__getitem__)
    assert picks == [] and rejects == ["0.png"]


def test_similar_shots_go_through_the_group_planner(monkeypatch):
    from Imervue.library import group_cull
    seen: list = []
    monkeypatch.setattr(group_cull, "plan_cull_for_paths",
                        lambda paths, **kw: seen.append(paths) or (["a"], ["b"]))
    assert cull_plans.plan_auto_cull(cull_plans.METHOD_SIMILAR, ["a", "b"]) == (["a"], ["b"])
    assert seen == [["a", "b"]]


def test_an_unknown_method_is_refused():
    with pytest.raises(ValueError, match="Unknown auto-cull method"):
        cull_plans.plan_auto_cull("sharpen", [])


def test_the_worker_reports_the_plan_and_survives_a_failure(qapp, monkeypatch):
    from Imervue.gui import culling_dialog
    results: list = []
    monkeypatch.setattr(culling_dialog, "plan_auto_cull", lambda method, paths: ([], [method]))
    worker = culling_dialog._AutoCullWorker(["x"], cull_plans.METHOD_BLURRY)
    worker.done.connect(lambda p, r: results.append((p, r)))
    worker.run()

    def boom(method, paths):
        raise OSError("disk gone")

    monkeypatch.setattr(culling_dialog, "plan_auto_cull", boom)
    worker.run()
    assert results == [([], ["blurry"]), ([], [])]
