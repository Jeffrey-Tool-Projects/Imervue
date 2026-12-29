"""Upright PNG dimensions without decoding the pixel stream."""
from __future__ import annotations

import pytest
from PIL import Image, ImageOps, PngImagePlugin

from Imervue.image import dimensions
from Imervue.image.dimensions import probe_image

_SIZE = (320, 180)
_XMP = "XML:com.adobe.xmp"
_PORTRAIT = '<x tiff:Orientation="6"/>'


@pytest.fixture
def decodes(monkeypatch):
    decoded = []
    load = PngImagePlugin.PngImageFile.load

    def track(image, *args, **kwargs):
        if image.tile:
            decoded.append(image.filename)
        return load(image, *args, **kwargs)

    monkeypatch.setattr(PngImagePlugin.PngImageFile, "load", track)
    return decoded


def _exif(code):
    exif = Image.Exif()
    exif[0x0112] = code
    return exif.tobytes()


def _append_chunk(path, kind, data):
    with path.open("r+b") as fp:
        fp.seek(-12, 2)  # replace the final IEND
        PngImagePlugin.putchunk(fp, kind, data)
        PngImagePlugin.putchunk(fp, b"IEND")


def _append_exif(path, code=6):
    _append_chunk(path, b"eXIf", _exif(code)[6:])  # PNG omits the Exif prefix


def _check_header(path, expected, decodes):
    with Image.open(path) as source:
        assert ImageOps.exif_transpose(source).size == expected
    assert decodes
    decodes.clear()
    assert probe_image(path) == ("PNG", "RGB", *expected)
    assert decodes == []


@pytest.mark.parametrize("placement", ["absent", "before", "after"])
def test_png_probe_skips_multiple_pixel_chunks(tmp_path, decodes, placement):
    path = tmp_path / "photo.png"
    exif = _exif(7) if placement == "before" else b""
    Image.new("RGB", _SIZE).save(path, exif=exif, compress_level=0)
    assert path.read_bytes().count(b"IDAT") > 1
    if placement == "after":
        _append_exif(path, 7)
    _check_header(path, _SIZE if placement == "absent" else _SIZE[::-1], decodes)


@pytest.mark.parametrize("kind", ["header", "iTXt", "tEXt", "zTXt"])
def test_png_text_orientation(tmp_path, decodes, kind):
    path = tmp_path / "text.png"
    info = PngImagePlugin.PngInfo()
    if kind == "zTXt":
        info.add_text("Raw profile type exif", "\nexif\n32\n" + _exif(8).hex(), zip=True)
    elif kind == "tEXt":
        info.add_text(_XMP, _PORTRAIT)
    else:
        info.add_itxt(_XMP, _PORTRAIT, zip=True)
    Image.new("RGB", _SIZE).save(path, pnginfo=info if kind == "header" else None)
    if kind != "header":
        _append_chunk(path, *info.chunks[0][:2])
    _check_header(path, _SIZE[::-1], decodes)


def test_late_exif_takes_precedence_over_early_xmp(tmp_path, decodes):
    path = tmp_path / "both.png"
    info = PngImagePlugin.PngInfo()
    info.add_itxt(_XMP, _PORTRAIT)
    Image.new("RGB", _SIZE).save(path, pnginfo=info)
    _append_exif(path, 1)
    _check_header(path, _SIZE, decodes)


def test_apng_uses_first_frame_metadata(tmp_path):
    path = tmp_path / "animation.png"
    frame = Image.new("RGB", _SIZE, "red")
    Image.new("RGB", _SIZE).save(path, save_all=True, append_images=[frame])
    _append_exif(path)
    assert probe_image(path) == ("PNG", "RGB", *_SIZE)


def test_missing_end_chunk_still_reads_late_orientation(tmp_path):
    path = tmp_path / "truncated.png"
    Image.new("RGB", _SIZE).save(path)
    _append_exif(path)
    path.write_bytes(path.read_bytes()[:-12])
    assert probe_image(path) == ("PNG", "RGB", *_SIZE[::-1])


@pytest.mark.parametrize("late", [False, True])
def test_truncated_tiff_header_in_exif_defaults_to_upright(tmp_path, decodes, late):
    path = tmp_path / "short-exif.png"
    truncated = b"II*\0"
    Image.new("RGB", _SIZE).save(path, exif=b"" if late else truncated)
    if late:
        _append_chunk(path, b"eXIf", truncated)
    assert probe_image(path) == ("PNG", "RGB", *_SIZE)
    assert decodes == []


@pytest.mark.parametrize("over_limit", [False, True])
@pytest.mark.parametrize("limit", ["chunks", "bytes"])
def test_png_scan_limits_keep_the_orientation(tmp_path, monkeypatch, decodes, limit, over_limit):
    path = tmp_path / "bounded.png"
    Image.new("RGB", _SIZE).save(path)
    comment = b"Comment\0hello"
    _append_chunk(path, b"tEXt", comment)
    _append_exif(path)
    if limit == "chunks":
        # One IDAT, two metadata chunks and IEND.
        monkeypatch.setattr(dimensions, "_MAX_PNG_CHUNKS", 3 if over_limit else 4)
    else:
        total = len(comment) + len(_exif(6)[6:])
        monkeypatch.setattr(PngImagePlugin, "MAX_TEXT_CHUNK", total - 1 if over_limit else total)
    assert probe_image(path) == ("PNG", "RGB", *_SIZE[::-1])
    assert bool(decodes) == over_limit


def test_png_text_memory_limit_includes_header_and_trailer(tmp_path, monkeypatch):
    path = tmp_path / "comments.png"
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", "a")
    Image.new("RGB", _SIZE).save(path, pnginfo=info)
    _append_chunk(path, b"tEXt", (_XMP + "\0" + _PORTRAIT).encode())
    monkeypatch.setattr(PngImagePlugin, "MAX_TEXT_MEMORY", len(_PORTRAIT))
    # Pillow rejects the combined text, so the unreadable orientation defaults to 1.
    assert probe_image(path) == ("PNG", "RGB", *_SIZE)
