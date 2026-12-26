"""Import of the documented project: not installed, broken or unusual modules."""

from importlib import metadata
import itertools
import sys
from typing import TYPE_CHECKING
from unittest import mock

import pytest

import mknodes as mk
from mknodes.info import folderinfo, packageinfo
from mknodes.site import GeneratorSettings, generate_output


if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    import pathlib

    type MakeProject = Callable[..., pathlib.Path]


_numbers = itertools.count()


@pytest.fixture
def package() -> str:
    """The name of an import package no other test uses (Griffe's modules are cached)."""
    return f"demoz{next(_numbers)}"


@pytest.fixture
def make_project(
    package: str, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[MakeProject]:
    """Return a function creating a project (`demo.Z`, not installed) with given modules."""
    monkeypatch.setattr(sys, "path", [*sys.path])
    monkeypatch.setattr(sys, "meta_path", [*sys.meta_path])

    def make(version: str = "1.2.3", folder: str = "project", **files: str) -> pathlib.Path:
        project = tmp_path / folder
        source = project / "src" / package
        source.mkdir(parents=True)
        text = f'[project]\nname = "demo.Z"\nversion = "{version}"\n'
        text += '[build-system]\nbuild-backend = "uv_build"\n'
        text += f'[tool.uv.build-backend]\nmodule-name = "{package}"\n'
        (project / "pyproject.toml").write_text(text, encoding="utf-8")
        for name, code in files.items():
            (source / f"{name}.py").write_text(code.replace("PKG", package), encoding="utf-8")
        return project

    yield make
    for name in list(sys.modules):
        if name.split(".")[0] == package:
            del sys.modules[name]


VERSION_INIT = "from importlib import metadata\n__version__ = metadata.version('Demo-Z')\n"


def test_not_installed_project_reads_its_version(make_project: MakeProject):
    project = make_project(__init__=VERSION_INIT, core="class Foo: pass\n")
    info = folderinfo.FolderInfo(project)
    assert info.module is not None
    assert info.module.__version__ == "1.2.3"
    output = generate_output(GeneratorSettings.load(project))
    assert "API/core/Foo.md" in output.pages


def test_metadata_of_not_installed_projects(make_project: MakeProject):
    names = {dist.name for dist in metadata.distributions()}
    first = folderinfo.FolderInfo(make_project(__init__=VERSION_INIT))
    assert first.context.version == "1.2.3"
    second = folderinfo.FolderInfo(make_project("2.0", "other", __init__=VERSION_INIT))
    assert second.info.version == "2.0"  # not the one of the first folder
    assert metadata.version("demo_z") == "2.0"
    # Everything else is found as before.
    assert metadata.version("mknodes") != "2.0"
    assert {dist.name for dist in metadata.distributions()} == names
    with pytest.raises(metadata.PackageNotFoundError):
        metadata.version("demoz-other")


SCRIPT = """
import sys

try:
    import not_installed_dependency
except ImportError:
    print("This module needs not_installed_dependency")
    sys.exit()

class Bar: pass
"""


def test_modules_which_exit(make_project: MakeProject, package: str, caplog):
    """`sys.exit()` in a module must not end the build (with exit code 0)."""
    project = make_project(__init__="class Foo: pass\n", script=SCRIPT, zlast="class Baz: pass\n")
    output = generate_output(GeneratorSettings.load(project))
    assert {"API/Foo.md", "API/zlast/Baz.md"} <= output.pages.keys()
    assert "API/script/index.md" not in output.pages
    assert f"Could not import {package}.script, skipping it" in caplog.text


def test_exit_of_one_of_several_packages(make_project: MakeProject, package: str, caplog):
    project = make_project(__init__="class Foo: pass\n")
    config = project / "pyproject.toml"
    text = config.read_text("utf-8")
    other = f"{package}_other"
    names = f'module-name = ["{package}", "{other}"]'
    config.write_text(text.replace(f'module-name = "{package}"', names), "utf-8")
    (project / "src" / f"{other}.py").write_text("raise SystemExit(1)\n", "utf-8")
    output = generate_output(GeneratorSettings.load(project))
    assert f"API/{package}/Foo.md" in output.pages
    assert f"Skipping API docs for {other}" in caplog.text


def test_exit_of_the_project_is_an_error(make_project: MakeProject, package: str):
    project = make_project(__init__="raise SystemExit\n")
    with pytest.raises(ImportError, match=rf"{package} calls sys\.exit\(\) when imported"):
        generate_output(GeneratorSettings.load(project))
    nav = mk.MkCliNav(f"{package}:app", parent=mk.MkNav())
    with pytest.raises(ImportError, match="calls sys"):
        nav.get_children()


def test_command_which_exits_when_imported(make_project: MakeProject, package: str):
    folderinfo.FolderInfo(make_project(__init__="", cli="import sys\nsys.exit(0)\n")).module  # noqa: B018
    entry_point = metadata.EntryPoint("demo", f"{package}.cli:app", "console_scripts")
    entry_points = mock.Mock(get_group=lambda _group: [entry_point])
    assert packageinfo.load_command(entry_points) is None


LAZY_INIT = """
from PKG.core import Foo

__all__ = ["Foo", "Plotter", "Script"]

def __getattr__(name):
    if name == "Plotter":
        from PKG.plot import Plotter
        return Plotter
    if name == "Script":
        from PKG.script import Script
        return Script
    raise AttributeError(name)

def __dir__():
    return __all__
"""


def test_lazy_exports_which_cannot_be_loaded(make_project: MakeProject):
    plot = "import not_installed_dependency\nclass Plotter: pass\n"
    core = "class Foo: pass\n"
    project = make_project(__init__=LAZY_INIT, core=core, plot=plot, script=SCRIPT)
    output = generate_output(GeneratorSettings.load(project))
    assert "API/core/Foo.md" in output.pages
    assert "Foo" in output.pages["API/index.md"]
