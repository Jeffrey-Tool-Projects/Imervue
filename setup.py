"""Build hook for the optional C++ kernels (``Imervue.native._core``).

All project metadata lives in ``pyproject.toml`` (``dev.toml`` for the dev
channel); this file only declares the extension module. The extension is
built when ``IMERVUE_BUILD_NATIVE`` is set, and then the wheel is a platform
wheel. ``1`` makes it ``optional``: a machine without a C++ compiler still
installs Imervue, which then runs the NumPy implementations. ``require`` (the
release workflows, through ``.github/workflows/native-wheels.yml``) fails the
build instead. Without the variable the build is the pure-Python wheel that
the releases also publish, as the fallback for every other platform.

Build in place for development and tests::

    IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace
"""
from __future__ import annotations

import os
import sys

from setuptools import Extension, setup

_SOURCES = [
    "Imervue/native/_core.cpp",
    "Imervue/native/_develop.cpp",
    "Imervue/native/_effects.cpp",
    "Imervue/native/_blend.cpp",
]


def _native_extensions() -> list[Extension]:
    """The C++ extension, when its build is switched on."""
    mode = os.environ.get("IMERVUE_BUILD_NATIVE", "")
    if mode not in ("1", "require"):
        return []
    # No fused multiply-add: the kernels must round exactly like their Python
    # references (/fp:precise never contracts; clang contracts by default).
    # The kernels split rows across std::thread, which needs -pthread with GCC / older glibc.
    if sys.platform == "win32":
        flags = ["/O2", "/std:c++17", "/EHsc", "/fp:precise"]
        link: list[str] = []
    else:
        flags = ["-O3", "-std=c++17", "-ffp-contract=off", "-pthread"]
        link = ["-pthread"]
    return [Extension(
        "Imervue.native._core", sources=_SOURCES, language="c++",
        extra_compile_args=flags, extra_link_args=link, optional=mode != "require",
    )]


setup(ext_modules=_native_extensions())
