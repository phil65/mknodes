"""Docs of the command line tool of a project (CLI nodes without a target)."""

import os
import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

import mknodes as mk
from mknodes.build import DocBuilder
from mknodes.info import contexts


if TYPE_CHECKING:
    import pathlib


CLI = '''\
import typer

app = typer.Typer(help="The demo tool.")
db_tools = typer.Typer(help="Database.")
app.add_typer(db_tools, name="db-tools")


@app.command()
def build_docs(path: str):
    """Build the docs."""


@app.command()
def check():
    """Check it."""


@db_tools.command()
def dump_all():
    """Dump all."""
'''


@pytest.fixture(autouse=True)
def _no_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [name for name in os.environ if name.startswith("GIT_")]:  # set by git hooks
        monkeypatch.delenv(name)


def _create_project(
    path: pathlib.Path, name: str, package: str, cli: str = CLI
) -> contexts.ProjectContext:
    """Create a project (not installed) whose package has another name than itself."""
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    folder = path / "src" / package
    folder.mkdir(parents=True)
    (folder / "__init__.py").touch()
    (folder / "cli.py").write_text(cli)
    (path / "pyproject.toml").write_text(
        f'[project]\nname = "{name}"\nversion = "0.1"\n'
        f'[project.scripts]\ndemo = "{package}.cli:app"\n'
        '[build-system]\nrequires = ["hatchling"]\nbuild-backend = "hatchling.build"\n'
        f'[tool.hatch.build.targets.wheel]\npackages = ["src/{package}"]\n'
    )
    return contexts.ProjectContext.for_project(path)


@pytest.fixture
def ctx(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> contexts.ProjectContext:
    monkeypatch.setattr(sys, "path", list(sys.path))  # creating the context extends it
    return _create_project(tmp_path, "clidemo-a", "clidemo_b")


def test_command_without_target(ctx: contexts.ProjectContext):
    root = mk.MkCliDoc(context=ctx).to_markdown()
    assert "The demo tool." in root
    markdown = mk.MkCliDoc(prog_name="build-docs", context=ctx).to_markdown()
    assert "## build-docs\n\nBuild the docs." in markdown
    assert "Dump all." in mk.MkCliDoc(prog_name="db-tools.dump-all", context=ctx).to_markdown()


def test_nav_without_target(ctx: contexts.ProjectContext):
    root = mk.MkNav(context=ctx)
    root += mk.MkCliNav(section_name="CLI")
    pages = DocBuilder().build(root).pages
    assert "Build the docs." in pages["CLI/build_docs.md"]
    assert "Check it." in pages["CLI/check.md"]
    assert "Dump all." in pages["CLI/db-tools/dump_all.md"]
    assert not any("The demo tool." in md for path, md in pages.items() if "index" not in path)


def test_links_of_command_table(ctx: contexts.ProjectContext):
    root = mk.MkNav(context=ctx)
    root += mk.MkCliNav("clidemo_b.cli:app", section_name="CLI")
    index = DocBuilder().build(root).pages["CLI/index.md"]
    assert "[`build-docs`](build_docs.md)" in index
    assert "[`check`](check.md)" in index
    assert "[`db-tools`](db-tools/)" in index


def test_command_of_project_which_is_not_installed(ctx: contexts.ProjectContext):
    assert ctx.metadata.cli_info is not None
    assert [i.name for i in ctx.metadata.entry_points.get_group("console_scripts")] == ["demo"]
    assert "console_scripts" in ctx.metadata.entry_points
    assert "pipx" in [i.ID for i in ctx.metadata.package_repos]


def test_command_with_missing_dependency(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    monkeypatch.setattr(sys, "path", list(sys.path))
    ctx = _create_project(tmp_path, "clidemo-c", "clidemo_c", cli="import no_such_module_x\n")
    assert ctx.metadata.cli_info is None
    assert "no_such_module_x" in caplog.text
    assert mk.MkCliDoc(context=ctx).to_markdown().strip() == ""
    assert mk.MkCliNav(context=ctx).get_children() == []
