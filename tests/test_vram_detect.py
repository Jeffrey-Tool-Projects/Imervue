"""The vendor VRAM probe reads "unsupported" as 0 and never lets the driver overrun its buffer.

The raw ``glGetIntegerv`` raises ``GLError`` without a context or for an enum
the driver rejects. ``TEXTURE_FREE_MEMORY_ATI`` writes four integers: the
PyOpenGL wrapper used to give the driver room for one, and on Mesa the other
three corrupted the Python heap until garbage collection crashed. Driven with
a patched raw entry point that writes like a driver, so no GL context is needed.
"""
from __future__ import annotations

import pytest
from OpenGL.error import GLError

from Imervue.gpu_image_view import vram_detect


def _driver_writing(*values):
    """A raw ``glGetIntegerv`` that writes *values* and checks they fit the buffer."""
    def write(_enum, buffer):
        assert len(buffer) >= len(values), "the driver would write past the buffer"
        for index, value in enumerate(values):
            buffer[index] = value
    return write


def _driver_raising(exc):
    def fail(_enum, _buffer):
        raise exc
    return fail


@pytest.mark.parametrize(("values", "expected"), [
    ((4096,), 4096),                 # NVX total: one integer
    ((2048, 1, 2, 3), 2048),         # ATI free memory: four integers, the first is the pool
    ((), 0),                         # the driver wrote nothing
])
def test_probe_reads_the_first_integer(monkeypatch, values, expected):
    monkeypatch.setattr(vram_detect, "_raw_glGetIntegerv", _driver_writing(*values))
    assert vram_detect._probe_gl_integer(0x9048) == expected


def test_the_buffer_holds_the_four_integers_the_ati_query_writes(monkeypatch):
    seen = []
    monkeypatch.setattr(vram_detect, "_raw_glGetIntegerv",
                        lambda _enum, buffer: seen.append(len(buffer)))
    vram_detect._probe_gl_integer(vram_detect._ATI_TEXTURE_FREE)
    assert seen == [4]


def test_unsupported_enum_reads_as_zero(monkeypatch):
    monkeypatch.setattr(vram_detect, "_raw_glGetIntegerv", _driver_raising(GLError(1282, None)))
    assert vram_detect._probe_gl_integer(0x12345) == 0


def test_unexpected_error_propagates(monkeypatch):
    monkeypatch.setattr(vram_detect, "_raw_glGetIntegerv", _driver_raising(TypeError("bad")))
    with pytest.raises(TypeError):
        vram_detect._probe_gl_integer(0x9048)


def test_vendor_probe_falls_back_from_nvidia_to_amd(monkeypatch):
    def driver(enum, buffer):
        if enum == vram_detect._NVX_TOTAL_AVAILABLE:
            raise GLError(1280, None)   # GL_INVALID_ENUM on a non-NVIDIA driver
        _driver_writing(8192, 0, 0, 0)(enum, buffer)

    monkeypatch.setattr(vram_detect, "_raw_glGetIntegerv", driver)
    assert vram_detect._probe_vendor_vram_kb() == 8192
