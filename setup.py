"""Build hook for the optional C++ kernels (``Imervue.native._core``).

All project metadata lives in ``pyproject.toml`` (``dev.toml`` for the dev
channel); this file only declares the extension module. The extension is
built when ``IMERVUE_BUILD_NATIVE=1`` is set, so the published wheels stay
pure Python until the release workflows build one wheel per platform. It is
``optional``: a machine without a C++ compiler still installs Imervue, which
then runs the NumPy implementations.

Build in place for development and tests::

    IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace
"""
from __future__ import annotations

import os
import sys

from setuptools import Extension, setup

_SOURCES = ["Imervue/native/_core.cpp", "Imervue/native/_develop.cpp"]


def _native_extensions() -> list[Extension]:
    """The C++ extension, when its build is switched on."""
    if os.environ.get("IMERVUE_BUILD_NATIVE") != "1":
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
        extra_compile_args=flags, extra_link_args=link, optional=True,
    )]


setup(ext_modules=_native_extensions())
