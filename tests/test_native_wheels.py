"""The release path of the C++ kernels: ``scripts/native_wheels.py``, setup.py and the workflows.

The wheel checks run on synthetic wheels; one smoke test loads the extension built in this checkout.
The workflows are read as text (PyYAML is not installed on CI), the way
tests/test_workflow_actions.py reads them.
"""
from __future__ import annotations

import importlib.util
import io
import re
import runpy
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ROOT / ".github" / "workflows"
REQUIREMENTS = ROOT / ".github" / "requirements"
SCRIPT = ROOT / "scripts" / "native_wheels.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("native_wheels", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


nw = _load_script()

PLATFORM_TAGS = {
    "windows-x64": "win_amd64",
    "linux-x86_64": "manylinux_2_27_x86_64.manylinux_2_28_x86_64",
    "macos-x86_64": "macosx_10_13_x86_64",
    "macos-arm64": "macosx_11_0_arm64",
}


def _wheel(path: Path, *, extension: str | None = "Imervue/native/_core.cp312-win_amd64.pyd",
           payload: bytes = b"binary") -> Path:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("Imervue/__init__.py", "")
        if extension:
            archive.writestr(extension, payload)
    path.write_bytes(buffer.getvalue())
    return path


def _full_release(directory: Path, version: str = "1.0.10", name: str = "imervue") -> None:
    (directory / f"{name}-{version}.tar.gz").write_bytes(b"sdist")
    _wheel(directory / f"{name}-{version}-py3-none-any.whl", extension=None)
    for python in nw.PYTHONS:
        for tag in PLATFORM_TAGS.values():
            _wheel(directory / f"{name}-{version}-{python}-{python}-{tag}.whl")


# ---------------------------------------------------------------------------
# File names and platform families
# ---------------------------------------------------------------------------
def test_parse_wheel_reads_every_field():
    fields = nw.parse_wheel("imervue_dev-1.0.10-cp312-cp312-win_amd64.whl")
    assert fields == {"name": "imervue_dev", "version": "1.0.10", "python": "cp312",
                      "abi": "cp312", "platform": "win_amd64"}
    with pytest.raises(nw.WheelError):
        nw.parse_wheel("imervue-1.0.10.tar.gz")


@pytest.mark.parametrize(("family", "tag"), list(PLATFORM_TAGS.items()))
def test_platform_family_recognises_the_supported_platforms(family, tag):
    assert nw.platform_family(tag) == family


@pytest.mark.parametrize("tag", ["win32", "musllinux_1_2_x86_64", "manylinux_2_28_aarch64", "any"])
def test_platform_family_rejects_the_rest(tag):
    assert nw.platform_family(tag) is None


# ---------------------------------------------------------------------------
# check: one runner's wheelhouse
# ---------------------------------------------------------------------------
def test_check_accepts_wheels_that_carry_the_extension(tmp_path, monkeypatch):
    monkeypatch.setattr(nw, "own_wheel", lambda wheels: None)
    _wheel(tmp_path / "imervue-1.0.10-cp312-cp312-win_amd64.whl")
    _wheel(tmp_path / "imervue-1.0.10-cp313-cp313-win_amd64.whl",
           extension="Imervue/native/_core.cp313-win_amd64.pyd")
    report = nw.check_wheelhouse(tmp_path)
    assert len(report) == 2 and all("_core" in line for line in report)


@pytest.mark.parametrize(("name", "extension", "message"), [
    ("imervue-1.0.10-py3-none-any.whl", None, "pure-Python"),
    ("imervue-1.0.10-cp312-cp312-win_amd64.whl", None, "0 copies"),
    ("imervue-1.0.10-cp312-cp312-win_amd64.whl", "Imervue/native/other.pyd", "0 copies"),
])
def test_check_refuses_a_wheel_without_the_extension(tmp_path, name, extension, message):
    _wheel(tmp_path / name, extension=extension)
    with pytest.raises(nw.WheelError, match=message):
        nw.check_wheelhouse(tmp_path)


def test_check_refuses_an_empty_wheelhouse(tmp_path):
    with pytest.raises(nw.WheelError, match="no wheels"):
        nw.check_wheelhouse(tmp_path)


def test_own_wheel_picks_this_interpreter_and_machine(tmp_path, monkeypatch):
    python = f"cp{sys.version_info.major}{sys.version_info.minor}"
    monkeypatch.setattr(nw.platform, "machine", lambda: "AMD64")
    mine = tmp_path / f"imervue-1-{python}-{python}-win_amd64.whl"
    other = tmp_path / "imervue-1-cp30-cp30-win_amd64.whl"
    arm = tmp_path / f"imervue-1-{python}-{python}-macosx_11_0_arm64.whl"
    assert nw.own_wheel([other, arm, mine]) == mine
    assert nw.own_wheel([other, arm]) is None


def test_smoke_test_loads_the_extension_and_runs_two_kernels(tmp_path):
    """Pack the extension built in this checkout into a wheel and load it the way CI does."""
    from Imervue import native
    if not native.available():
        pytest.skip("build the extension first: IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace")
    built = Path(native._load().__file__)
    wheel = _wheel(tmp_path / "imervue-1-cp312-cp312-win_amd64.whl",
                   extension=f"Imervue/native/{built.name}", payload=built.read_bytes())
    assert nw.smoke_test(wheel) == "label4 and flood_fill4 answer correctly"


def test_smoke_test_reports_missing_kernels(tmp_path, monkeypatch):
    from Imervue import native
    if not native.available():
        pytest.skip("build the extension first: IMERVUE_BUILD_NATIVE=1 python setup.py build_ext --inplace")
    built = Path(native._load().__file__)
    wheel = _wheel(tmp_path / "imervue-1-cp312-cp312-win_amd64.whl",
                   extension=f"Imervue/native/{built.name}", payload=built.read_bytes())
    monkeypatch.setattr(nw, "KERNELS", (*nw.KERNELS, "not_a_kernel"))
    with pytest.raises(nw.WheelError, match="not_a_kernel"):
        nw.smoke_test(wheel)


# ---------------------------------------------------------------------------
# verify: the whole release before upload
# ---------------------------------------------------------------------------
def test_verify_accepts_a_complete_release(tmp_path):
    _full_release(tmp_path, name="imervue_dev")
    report = nw.verify_dist(tmp_path)
    assert "17 wheels" in report[0] and "1.0.10" in report[0]
    assert report[2].endswith("(4 Pythons x 4 platforms)")


@pytest.mark.parametrize(("breakage", "message"), [
    (lambda d: (d / "imervue-1.0.10-cp314-cp314-macosx_11_0_arm64.whl").unlink(), "missing"),
    (lambda d: (d / "imervue-1.0.10-py3-none-any.whl").unlink(), "py3-none-any"),
    (lambda d: (d / "imervue-1.0.10.tar.gz").unlink(), "one sdist"),
    (lambda d: (d / "imervue-1.0.11.tar.gz").write_bytes(b""), "one sdist"),
    (lambda d: _wheel(d / "imervue-1.0.11-cp312-cp312-win_amd64.whl"), "more than one version"),
    (lambda d: _wheel(d / "imervue-1.0.10-cp310-cp310-win_amd64.whl"), "unexpected"),
    (lambda d: _wheel(d / "imervue-1.0.10-cp312-cp312-win32.whl"), "unexpected"),
])
def test_verify_refuses_an_incomplete_or_mixed_release(tmp_path, breakage, message):
    _full_release(tmp_path)
    breakage(tmp_path)
    with pytest.raises(nw.WheelError, match=message):
        nw.verify_dist(tmp_path)


def test_main_exit_codes(tmp_path, capsys):
    assert nw.main(["verify", str(tmp_path)]) == 1
    assert "error:" in capsys.readouterr().err
    _full_release(tmp_path)
    assert nw.main(["verify", str(tmp_path)]) == 0
    assert nw.main(["publish", str(tmp_path)]) == 2


# ---------------------------------------------------------------------------
# setup.py: which build the variable asks for
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(("mode", "optional"), [(None, None), ("", None), ("0", None),
                                                ("1", True), ("require", False)])
def test_setup_builds_the_extension_only_when_asked(mode, optional, monkeypatch):
    import setuptools
    captured = {}
    monkeypatch.setattr(setuptools, "setup", lambda **kwargs: captured.update(kwargs))
    if mode is None:
        monkeypatch.delenv("IMERVUE_BUILD_NATIVE", raising=False)
    else:
        monkeypatch.setenv("IMERVUE_BUILD_NATIVE", mode)
    runpy.run_path(str(ROOT / "setup.py"))
    extensions = captured["ext_modules"]
    if optional is None:
        assert extensions == []
        return
    (extension,) = extensions
    assert extension.name == "Imervue.native._core"
    assert extension.optional is optional
    assert sorted(extension.sources) == _cpp_sources()


def _cpp_sources() -> list[str]:
    """Every C++ source of the extension, as setup.py names them."""
    return sorted(f"Imervue/native/{path.name}"
                  for path in (ROOT / "Imervue" / "native").glob("*.cpp"))


def test_the_sdist_carries_every_native_source():
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    sources = {path.name for path in (ROOT / "Imervue" / "native").iterdir()
               if path.suffix in {".cpp", ".hpp"}}
    assert {"_core.cpp", "_common.hpp"} <= sources
    for name in sources:
        assert f"Imervue/native/{name}" in manifest


# ---------------------------------------------------------------------------
# The workflows and their locks
# ---------------------------------------------------------------------------
def _text(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def _classifier_pythons() -> set[str]:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    return {f"cp3{minor}" for minor in re.findall(r'"Programming Language :: Python :: 3\.(\d+)"',
                                                  text)}


def test_native_wheels_build_every_supported_python_and_platform():
    text = _text("native-wheels.yml")
    built = set(re.findall(r"(cp3\d+)-\*", re.search(r'CIBW_BUILD: "([^"]+)"', text).group(1)))
    assert built == _classifier_pythons() == set(nw.PYTHONS)
    assert "os: [windows-latest, ubuntu-latest, macos-latest]" in text
    assert 'CIBW_ARCHS_MACOS: "x86_64 arm64"' in text
    assert "CIBW_ENVIRONMENT: IMERVUE_BUILD_NATIVE=require" in text


def test_native_wheels_install_only_hash_locked_tooling():
    text = _text("native-wheels.yml")
    installs = [found.rstrip('"') for found in re.findall(r"pip install (.*)", text)]
    assert installs == [
        "--require-hashes --only-binary :all: -r .github/requirements/native-wheels.txt",
        "--require-hashes --only-binary :all: -r {project}/.github/requirements/native-build.txt",
    ]
    assert 'CIBW_BUILD_FRONTEND: "build; args: --no-isolation"' in text
    assert "delvewheel repair" in text
    assert "secrets." not in text


def test_native_wheels_check_and_upload_every_runner():
    text = _text("native-wheels.yml")
    assert text.index("python -m cibuildwheel") < text.index("native_wheels.py check wheelhouse") \
        < text.index("name: native-wheels-${{ runner.os }}")
    assert "if-no-files-found: error" in text


@pytest.mark.parametrize("name", ["native-wheels", "native-build"])
def test_the_native_locks_are_generated_with_hashes(name):
    lock = (REQUIREMENTS / f"{name}.txt").read_text(encoding="utf-8")
    command = lock.splitlines()[1]
    assert f"uv pip compile .github/requirements/{name}.in --generate-hashes" in command
    assert "--only-binary :all:" in command and "--universal" in command
    assert "--hash=sha256:" in lock
    assert command.strip("# ") in (REQUIREMENTS / f"{name}.in").read_text(encoding="utf-8")


def test_the_native_backend_is_the_setuptools_the_publish_jobs_use():
    def setuptools_pin(name: str) -> str:
        text = (REQUIREMENTS / name).read_text(encoding="utf-8")
        return re.search(r"^setuptools==(\S+)", text, re.MULTILINE).group(1)
    assert setuptools_pin("native-build.txt") == setuptools_pin("publish.txt")
    assert f"setuptools=={setuptools_pin('publish.txt')}" in (
        REQUIREMENTS / "native-build.in").read_text(encoding="utf-8")


def test_both_channels_publish_the_native_wheels_after_checking_the_set():
    release = _text("release.yml")
    dev = _text("test.yml")
    assert "uses: ./.github/workflows/native-wheels.yml" in release
    assert "ref: v${{ needs.release.outputs.new }}" in release
    assert "needs: [release, native-wheels]" in release
    assert "needs: [release, publish-pypi, build-exe-windows]" in release
    assert "uses: ./.github/workflows/native-wheels.yml" in dev
    assert "pyproject-artifact: ${{ github.event_name == 'push' && 'dev-pyproject' || '' }}" in dev
    for text in (release, dev):
        assert text.index("pattern: native-wheels-*") < text.index(
            "native_wheels.py verify dist") < text.index("twine upload")


def test_pull_requests_build_the_native_wheels_too():
    dev = _text("test.yml")
    job = dev.split("\n  native-wheels:", 1)[1].split("\n  publish-dev:", 1)[0]
    assert "github.event_name == 'pull_request'" in job
    assert "needs.dev-version.result == 'success'" in job


def test_the_exe_is_built_with_the_kernels_and_checked_for_them():
    release = _text("release.yml")
    job = release.split("\n  build-exe-windows:", 1)[1].split("\n  publish-release:", 1)[0]
    build = job.index("python setup.py build_ext --inplace")
    assert "IMERVUE_BUILD_NATIVE: require" in job
    assert job.index("-r .github/requirements/native-build.txt") < build
    assert build < job.index("python -m nuitka") < job.index('-Filter "_core*.pyd"')


def test_the_test_jobs_require_the_extension():
    dev = _text("test.yml")
    assert dev.count("IMERVUE_BUILD_NATIVE: require") == 2
    assert dev.count('python -c "from Imervue.native import _core"') == 2


def test_load_needs_a_wheel_for_this_interpreter_and_machine(tmp_path, monkeypatch):
    python = f"cp{sys.version_info.major}{sys.version_info.minor}"
    monkeypatch.setattr(nw.platform, "machine", lambda: "x86_64")
    _wheel(tmp_path / f"imervue-1-{python}-{python}-macosx_11_0_arm64.whl")
    with pytest.raises(nw.WheelError, match="no wheel"):
        nw.load_own(tmp_path)
    mine = _wheel(tmp_path / f"imervue-1-{python}-{python}-macosx_10_13_x86_64.whl")
    monkeypatch.setattr(nw, "smoke_test", lambda wheel: f"ran {wheel.name}")
    assert nw.load_own(tmp_path) == [f"loaded from {mine.name}: ran {mine.name}"]


def test_load_is_a_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(nw, "load_own", lambda directory: [f"loaded {directory.name}"])
    assert nw.main(["load", str(tmp_path)]) == 0
    assert capsys.readouterr().out.strip() == f"loaded {tmp_path.name}"


def test_an_intel_mac_loads_every_python_s_x86_64_wheel():
    text = _text("native-wheels.yml")
    job = text[text.index("  intel-mac:"):]
    assert "needs: wheels" in job and "runs-on: macos-15-intel" in job
    versions = re.findall(r'"3\.(\d+)"', re.search(r"python: \[([^\]]+)\]", job).group(1))
    assert {f"cp3{minor}" for minor in versions} == set(nw.PYTHONS)
    assert "name: native-wheels-macOS" in job
    assert job.index("download-artifact") < job.index("native_wheels.py load wheelhouse")
    assert "secrets." not in job
