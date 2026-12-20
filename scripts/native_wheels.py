"""Checks for the wheels that carry Imervue's C++ kernels (``Imervue.native._core``).

Checkout-only release tooling, run by the workflows:

* ``python scripts/native_wheels.py check wheelhouse`` runs in ``native-wheels.yml`` after
  cibuildwheel. Every wheel must hold the extension module, and the one this runner's Python can
  install is opened and the extension loaded straight from it, without installing the wheel or its
  dependencies. Two kernels are then called on plain ``memoryview`` buffers, with no NumPy.
* ``python scripts/native_wheels.py load wheelhouse`` runs on an Intel Mac for each supported
  Python, on the macOS wheels the arm64 runner cross-built: the x86_64 wheel for that Python must
  be there and load, or the job fails.
* ``python scripts/native_wheels.py verify dist`` runs in the publish jobs before anything is
  uploaded. ``dist`` must hold one sdist, the pure-Python wheel (the fallback for every other
  platform), and a platform wheel for each supported Python on each supported platform, all of one
  version.

Only the standard library is used, so the publish jobs need nothing beyond their locked tooling.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import platform
import re
import sys
import tempfile
import zipfile
from pathlib import Path

PYTHONS = ("cp311", "cp312", "cp313", "cp314")
# Platform families, each matched against a wheel's platform tag.
PLATFORMS = {
    "windows-x64": re.compile(r"win_amd64"),
    "linux-x86_64": re.compile(r"manylinux\w*_x86_64"),
    "macos-x86_64": re.compile(r"macosx_\d+_\d+_x86_64"),
    "macos-arm64": re.compile(r"macosx_\d+_\d+_arm64"),
}
WHEEL_NAME = re.compile(
    r"^(?P<name>[^-]+)-(?P<version>[^-]+)-(?P<python>[^-]+)-(?P<abi>[^-]+)-(?P<platform>[^-]+)\.whl$")
SDIST_NAME = re.compile(r"^(?P<name>[^-]+)-(?P<version>[^-]+)\.tar\.gz$")
EXTENSION = re.compile(r"^Imervue/native/_core\.[^/]+\.(?:pyd|so)$")
KERNELS = ("flood_fill4", "label4", "polygon_fill", "contours", "block_features",
           "min_vertical_seam", "diffuse", "grow_bits", "channel_gain", "highlights_shadows",
           "whites_blacks", "vibrance", "pil_enhance", "apply_luts", "lut3d", "mask_alpha",
           "alpha_blend", "box_blur", "add_noise", "lens_flare", "split_toning", "channel_mixer",
           "threshold", "gradient_map", "brush_normal", "brush_blend", "layer_blend")


class WheelError(Exception):
    """A wheel set that must not be published."""


def parse_wheel(name: str) -> dict[str, str]:
    """Split a wheel file name into its fields; raise :class:`WheelError` for anything else."""
    match = WHEEL_NAME.match(name)
    if match is None:
        raise WheelError(f"not a wheel file name: {name}")
    return match.groupdict()


def platform_family(tag: str) -> str | None:
    """The supported platform a wheel's platform tag belongs to, or None."""
    for family, pattern in PLATFORMS.items():
        if pattern.search(tag):
            return family
    return None


def extension_members(wheel: Path) -> list[str]:
    """The ``Imervue/native/_core`` extension files inside ``wheel``."""
    with zipfile.ZipFile(wheel) as archive:
        return [member for member in archive.namelist() if EXTENSION.match(member)]


def check_wheelhouse(directory: Path) -> list[str]:
    """Check the platform wheels one runner built; return the report lines."""
    wheels = sorted(directory.glob("*.whl"))
    if not wheels:
        raise WheelError(f"no wheels in {directory}")
    report = []
    for wheel in wheels:
        fields = parse_wheel(wheel.name)
        if fields["platform"] == "any":
            raise WheelError(f"{wheel.name} is a pure-Python wheel; the native build was skipped")
        members = extension_members(wheel)
        if len(members) != 1:
            raise WheelError(f"{wheel.name} holds {len(members)} copies of Imervue.native._core")
        report.append(f"{wheel.name}: {members[0]}")
    own = own_wheel(wheels)
    if own is not None:
        report.append(f"loaded from {own.name}: {smoke_test(own)}")
    return report


def own_wheel(wheels: list[Path]) -> Path | None:
    """The wheel built for this interpreter and machine, if the runner built one."""
    python = f"cp{sys.version_info.major}{sys.version_info.minor}"
    arch = platform.machine().lower()        # amd64 (Windows), x86_64, arm64
    for wheel in wheels:
        fields = parse_wheel(wheel.name)
        if fields["python"] == python and fields["platform"].endswith(arch):
            return wheel
    return None


def smoke_test(wheel: Path) -> str:
    """Load the extension from ``wheel`` and run two kernels on memoryview buffers."""
    # Windows cannot delete a loaded DLL, so the scratch folder may outlive the check.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(scratch)
        path = Path(scratch) / extension_members(wheel)[0]
        # delvewheel vendors msvcp140.dll into <name>.libs and makes Imervue/__init__.py add that
        # folder to the DLL search path; loading the module directly has to do the same.
        dll_dirs = [os.add_dll_directory(str(libs)) for libs in Path(scratch).glob("*.libs")
                    if sys.platform == "win32"]
        loader = importlib.machinery.ExtensionFileLoader("Imervue.native._core", str(path))
        spec = importlib.util.spec_from_file_location("Imervue.native._core", path, loader=loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        missing = [name for name in KERNELS if not hasattr(module, name)]
        if missing:
            raise WheelError(f"{wheel.name} lacks kernels: {missing}")
        mask = memoryview(bytearray([1, 0, 1, 1, 0, 0])).cast("B", (2, 3))
        labels = memoryview(bytearray(24)).cast("i", (2, 3))
        regions = module.label4(mask, labels)
        flooded = memoryview(bytearray(6)).cast("B", (2, 3))
        filled = module.flood_fill4(mask, flooded, 0, 0)
        if regions != 2 or filled != 2 or labels.tolist() != [[1, 0, 2], [1, 0, 0]]:
            raise WheelError(f"{wheel.name}: the kernels gave wrong answers")
        for handle in dll_dirs:
            handle.close()
    return "label4 and flood_fill4 answer correctly"


def load_own(directory: Path) -> list[str]:
    """Load the wheel built for this interpreter and machine; fail when there is none.

    ``check`` loads that wheel only when the runner built one. The macOS x86_64
    wheels are cross-built on the arm64 runner, so a later job on an Intel Mac
    downloads them and runs this, which must find and load its own.
    """
    wheels = sorted(directory.glob("*.whl"))
    own = own_wheel(wheels)
    if own is None:
        raise WheelError(f"no wheel in {directory} for cp{sys.version_info.major}"
                         f"{sys.version_info.minor} on {platform.machine()}")
    return [f"loaded from {own.name}: {smoke_test(own)}"]


def verify_dist(directory: Path) -> list[str]:
    """Check a whole release before upload; return the report lines."""
    sdists = [path.name for path in directory.glob("*.tar.gz")]
    wheels = [parse_wheel(path.name) | {"file": path.name} for path in directory.glob("*.whl")]
    if len(sdists) != 1:
        raise WheelError(f"expected one sdist, found {sdists}")
    sdist = SDIST_NAME.match(sdists[0])
    if sdist is None:
        raise WheelError(f"not an sdist file name: {sdists[0]}")
    versions = {sdist["version"]} | {wheel["version"] for wheel in wheels}
    if len(versions) != 1:
        raise WheelError(f"files of more than one version: {sorted(versions)}")
    pure = [wheel for wheel in wheels if wheel["platform"] == "any"]
    if len(pure) != 1 or pure[0]["python"] != "py3":
        raise WheelError(f"expected one py3-none-any wheel, found {[w['file'] for w in pure]}")
    built = {(wheel["python"], platform_family(wheel["platform"]))
             for wheel in wheels if wheel["platform"] != "any"}
    wanted = {(python, family) for python in PYTHONS for family in PLATFORMS}
    missing = sorted(wanted - built)
    unexpected = sorted(pair for pair in built - wanted)
    if missing or unexpected:
        raise WheelError(f"platform wheels missing {missing}, unexpected {unexpected}")
    return [f"{len(wheels)} wheels and {sdists[0]}, version {versions.pop()}",
            f"pure fallback: {pure[0]['file']}",
            f"platform wheels: {len(built)} ({len(PYTHONS)} Pythons x {len(PLATFORMS)} platforms)"]


def main(argv: list[str]) -> int:
    """Run ``check``, ``load`` (both on a wheelhouse) or ``verify <dist>``; return the exit code."""
    commands = {"check": check_wheelhouse, "load": load_own, "verify": verify_dist}
    if len(argv) != 2 or argv[0] not in commands:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        report = commands[argv[0]](Path(argv[1]))
    except WheelError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
