"""Import of the documented project: not installed, broken or unusual modules."""

from importlib import metadata
import itertools
import sys
from typing import TYPE_CHECKING

import pytest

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
