"""Cross-entry output policy: real encoders, conflicts, privacy and retained results."""
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest
from PIL import Image, ImageCms

from Imervue import cli
from Imervue.cli_output import plan_targets, process_output, write_report
from Imervue.image.export_metadata import export_save_options
from Imervue.system.job_state import JobItem


def photo(path, colour="red"):
    path.parent.mkdir(parents=True, exist_ok=True)
    exif = Image.Exif()
    exif[271] = "Camera"
    exif[274] = 6
    exif.get_ifd(34853)[1] = "N"
    exif[34853] = 0
    Image.new("RGB", (8, 4), colour).save(path, exif=exif)
    return path


@pytest.mark.parametrize("jobs", [1, 4])
def test_same_names_partial_failure_report_and_originals(tmp_path, jobs):
    a, b = photo(tmp_path / "a" / "same.png"), photo(tmp_path / "b" / "same.png", "blue")
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"broken")
    report, out = tmp_path / "result.json", tmp_path / "out"
    assert cli.main(["convert", str(a), str(b), str(bad), "--format", "PNG",
                     "--out", str(out), "-j", str(jobs), "--result-report", str(report)]) == 1
    rows = json.loads(report.read_text(encoding="utf-8"))["items"]
    successes = [row for row in rows if row["status"] == "succeeded"]
    assert len(successes) == 2
    assert {Path(row["output"]).name for row in successes} == {"same.png", "same_1.png"}
    assert all(row["output_uri"].startswith("file:///") for row in successes)
    assert rows[-1]["status"] == "failed" and rows[-1]["error"]
    assert Image.open(a).getpixel((0, 0)) == (255, 0, 0)
    assert Image.open(b).getpixel((0, 0)) == (0, 0, 255)
    assert len(list(out.iterdir())) == 2


@pytest.mark.parametrize("policy", ["all", "no_location", "none"])
def test_cli_metadata_matches_gui_options(tmp_path, policy):
    src = photo(tmp_path / "src.png")
    out = tmp_path / "out"
    assert cli.main(["convert", str(src), "--format", "PNG", "--out", str(out),
                     "--export-metadata", policy]) == 0
    with Image.open(out / src.name) as image:
        options = export_save_options(src, policy)
        assert image.info.get("icc_profile") == options.get("icc_profile")
        if policy == "none":
            assert not image.getexif()
        else:
            assert image.getexif()[271] == "Camera" and 274 not in image.getexif()
            assert bool(image.getexif().get_ifd(34853)) == (policy == "all")
            import io
            profile = ImageCms.ImageCmsProfile(io.BytesIO(image.info["icc_profile"]))
            assert "srgb" in ImageCms.getProfileDescription(profile).lower()


def test_cancel_during_encode_keeps_original_and_no_stage(tmp_path):
    src = photo(tmp_path / "src.png")
    before = src.read_bytes()
    cancel = Event()
    args = SimpleNamespace(dry_run=False, overwrite=True, export_metadata=None)
    def encode(_src, stage, _args):
        stage.write_bytes(b"encoded")
        cancel.set()
    item = process_output(src, src, encode, args, cancel.is_set)
    assert item.status == "cancelled" and not item.output
    assert src.read_bytes() == before and list(tmp_path.iterdir()) == [src]


def test_ctrl_c_returns_partial_report_without_new_outputs(tmp_path, monkeypatch):
    a, b = photo(tmp_path / "a.png"), photo(tmp_path / "b.png")
    original = cli.op_resize
    def interrupt(src, stage, args):
        if src == b:
            stage.write_bytes(b"partial")
            raise KeyboardInterrupt
        original(src, stage, args)
    monkeypatch.setattr(cli, "op_resize", interrupt)
    monkeypatch.setitem(cli._WRITE_SPEC, "resize", (interrupt, "_resize", lambda _a: None))
    report = tmp_path / "report.json"
    assert cli.main(["resize", str(a), str(b), "--max", "4", "--out", str(tmp_path / "out"),
                     "--result-report", str(report)]) == 130
    rows = json.loads(report.read_text(encoding="utf-8"))["items"]
    assert [row["status"] for row in rows] == ["succeeded", "cancelled"]
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["a.png"]


def test_report_cannot_replace_source_and_atomic_report_round_trip(tmp_path):
    src = photo(tmp_path / "src.png")
    before = src.read_bytes()
    assert cli.main(["resize", str(src), "--max", "4", "--result-report", str(src)]) == 2
    assert src.read_bytes() == before
    report = tmp_path / "report.json"
    write_report(report, [JobItem(str(src), "failed", error="disk full")])
    row = json.loads(report.read_text(encoding="utf-8"))["items"][0]
    assert row["error"] == "disk full" and not row["output_uri"]
    assert JobItem(**{key: value for key, value in row.items() if key != "output_uri"}) == (
        JobItem(str(src), "failed", error="disk full"))
    assert plan_targets([]) == []
    assert plan_targets([src, src])[1] == src.with_name("src_1.png")


@pytest.mark.parametrize("command", ["collage", "anaglyph"])
def test_composite_rejects_input_as_destination(tmp_path, monkeypatch, capsys, command):
    a = photo(tmp_path / "a.png")
    b = photo(tmp_path / "collage.png", "blue")
    before = b.read_bytes()
    monkeypatch.chdir(tmp_path)
    args = ["."] if command == "collage" else [str(a), str(b), "--out", b.name]
    assert cli.main([command, *args]) == 2
    assert b.name in capsys.readouterr().err
    assert b.read_bytes() == before


@pytest.mark.parametrize("jobs", ["1", "4"])
@pytest.mark.parametrize("policy", [["--overwrite"], ["--output-conflict", "replace"]])
def test_overwrite_refuses_cross_input_collision_before_any_write(tmp_path, jobs, policy, capsys):
    a = photo(tmp_path / "a.png")
    b = photo(tmp_path / "a_resized.png", "blue")
    before = b.read_bytes()
    assert cli.main(["resize", str(a), str(b), "--max", "4", "-j", jobs, *policy]) == 2
    assert b.name in capsys.readouterr().err
    assert b.read_bytes() == before
    assert not (tmp_path / "a_resized_resized.png").exists()


def test_overwrite_still_allows_explicit_in_place_update(tmp_path):
    src = photo(tmp_path / "a.png")
    assert cli.main(["resize", str(src), "--out", str(tmp_path), "--max", "4", "--overwrite"]) == 0
    with Image.open(src) as image:
        assert max(image.size) == 4


def test_named_missing_input_is_a_reported_failure(tmp_path, capsys):
    src = photo(tmp_path / "a.png")
    missing = tmp_path / "missing.png"
    report = tmp_path / "report.json"
    assert cli.main(["resize", str(src), str(missing), "--result-report", str(report)]) == 1
    err = capsys.readouterr().err
    assert missing.name in err and "1 processed, 0 skipped, 1 errors" in err
    rows = json.loads(report.read_text(encoding="utf-8"))["items"]
    assert [row["status"] for row in rows] == ["succeeded", "failed"]
    assert rows[1]["source"] == str(missing) and rows[1]["error"]


def test_dry_run_preserves_report_and_does_not_create_directories(tmp_path):
    src = photo(tmp_path / "a.png")
    report = tmp_path / "report.json"
    report.write_bytes(b"previous")
    out = tmp_path / "out"
    for path in (report, out / "new.json"):
        assert cli.main(["resize", str(src), "--out", str(out), "--dry-run",
                         "--result-report", str(path)]) == 0
    assert report.read_bytes() == b"previous"
    assert not out.exists()


def test_missing_input_cannot_be_satisfied_by_an_earlier_output(tmp_path, capsys):
    src = photo(tmp_path / "a.png")
    missing = tmp_path / "a_resized.png"
    assert cli.main(["resize", str(src), str(missing)]) == 1
    assert missing.name in capsys.readouterr().err
    assert not (tmp_path / "a_resized_resized.png").exists()
