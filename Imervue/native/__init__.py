"""Native (C++) kernels for the pixel loops that are slow as Python code.

The compiled extension ``Imervue.native._core`` (source ``_core.cpp`` beside
this file, built by ``setup.py``) is optional: every wrapper here returns
``None`` when it is not available, and the caller then runs its own NumPy
implementation, which stays the reference the native result is tested
against. Setting ``IMERVUE_NATIVE=0`` in the environment forces that
fallback, to compare the two or to rule the extension out.

Each wrapper allocates the output array and passes both arrays to the
extension through the buffer protocol; the extension releases the GIL while
it computes, so a worker thread does not stall the UI.
"""
from __future__ import annotations

import logging
import os
from types import ModuleType

import numpy as np

logger = logging.getLogger("Imervue.native")

_DISABLE_ENV = "IMERVUE_NATIVE"
_UNLOADED = object()
_kernels: ModuleType | None | object = _UNLOADED


def _load() -> ModuleType | None:
    """Import the extension once; None when it is missing or switched off."""
    global _kernels
    if _kernels is _UNLOADED:
        if os.environ.get(_DISABLE_ENV, "1") == "0":
            _kernels = None
        else:
            try:
                from Imervue.native import _core as module
            except ImportError as exc:
                logger.debug("Native kernels unavailable, using NumPy: %s", exc)
                module = None
            _kernels = module
    return _kernels  # type: ignore[return-value]


def available() -> bool:
    """True when the compiled kernels are loaded."""
    return _load() is not None


def reset() -> None:
    """Forget the cached import so the next call re-reads ``IMERVUE_NATIVE`` (tests)."""
    global _kernels
    _kernels = _UNLOADED


def _as_u8(mask: np.ndarray) -> np.ndarray:
    """A C-contiguous one-byte view of a bool / uint8 mask (no copy when already so)."""
    if mask.dtype not in (np.bool_, np.uint8):
        mask = mask != 0
    return np.ascontiguousarray(mask).view(np.uint8)


def flood_fill4(candidates: np.ndarray, sx: int, sy: int) -> np.ndarray | None:
    """Bool mask of the 4-connected region of ``candidates`` holding ``(sx, sy)``.

    None when the native kernels are unavailable. The seed must lie inside
    the array; a seed on a closed pixel yields an all-False mask.
    """
    core = _load()
    if core is None:
        return None
    out = np.zeros(candidates.shape, dtype=np.bool_)
    core.flood_fill4(_as_u8(candidates), out.view(np.uint8), int(sx), int(sy))
    return out


def label4(mask: np.ndarray) -> np.ndarray | None:
    """int32 grid labelling ``mask``'s 4-connected components 1..N in raster order.

    0 marks pixels outside the mask. None when the native kernels are unavailable.
    """
    core = _load()
    if core is None:
        return None
    labels = np.zeros(mask.shape, dtype=np.int32)
    core.label4(_as_u8(mask), labels)
    return labels
