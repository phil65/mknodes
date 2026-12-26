"""The `mknodes render` / `render-folder` commands."""

import os
import sys
from typing import TYPE_CHECKING

import pytest
from typer.testing import CliRunner

from mknodes.cli import cli


if TYPE_CHECKING:
    import pathlib


runner = CliRunner()


def test_render_to_stdout(tmp_path: pathlib.Path):
    src = tmp_path / "t.md"
    src.write_text("Hello {{ 1 + 1 }}", encoding="utf-8")
    result = runner.invoke(cli, ["render", "-i", str(src)])
    assert result.exit_code == 0, result.output
    assert result.stdout == "Hello 2"  # no log lines in the rendered output


def test_render_from_stdin_to_file(tmp_path: pathlib.Path):
    out = tmp_path / "out.md"
    result = runner.invoke(cli, ["render", "-i", "-", "-o", str(out)], input="{{ 'x' | upper }}")
    assert result.exit_code == 0, result.output
    assert out.read_text(encoding="utf-8") == "X"


def test_render_missing_input(tmp_path: pathlib.Path):
    result = runner.invoke(cli, ["render", "-i", str(tmp_path / "missing.md")])
    assert result.exit_code == 1


def test_render_folder(tmp_path: pathlib.Path):
    src = tmp_path / "src"
    (src / "sub").mkdir(parents=True)
    (src / "index.md").write_text("{{ 2 * 3 }}", encoding="utf-8")
    (src / "sub" / "page.md").write_text("{{ 'a' ~ 'b' }}", encoding="utf-8")
    (src / "sub" / "image.png").write_bytes(b"\x89PNG")
    out = tmp_path / "out"
    result = runner.invoke(cli, ["render-folder", "-i", str(src), "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert (out / "index.md").read_text(encoding="utf-8") == "6"
    assert (out / "sub" / "page.md").read_text(encoding="utf-8") == "ab"
    assert (out / "sub" / "image.png").read_bytes() == b"\x89PNG"


def test_render_folder_without_copying_others(tmp_path: pathlib.Path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "index.md").write_text("x", encoding="utf-8")
    (src / "data.txt").write_text("y", encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(
        cli, ["render-folder", "-i", str(src), "-o", str(out), "--no-copy-other"]
    )
    assert result.exit_code == 0, result.output
    assert sorted(p.name for p in out.iterdir()) == ["index.md"]


def test_render_folder_missing_input(tmp_path: pathlib.Path):
    result = runner.invoke(
        cli, ["render-folder", "-i", str(tmp_path / "nope"), "-o", str(tmp_path / "out")]
    )
    assert result.exit_code == 1


@pytest.fixture
def project(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    for name in [name for name in os.environ if name.startswith("GIT_")]:  # set by git hooks
        monkeypatch.delenv(name)
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo-x"\nversion = "0.1"\n')
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pages").mkdir()
    text = "Name: {{ metadata.distribution_name }}\n"
    (tmp_path / "pages" / "page.md").write_text(text, encoding="utf-8")
    return tmp_path


def test_render_with_project_of_current_folder(project: pathlib.Path):
    result = runner.invoke(cli, ["render", "-i", "pages/page.md"])
    assert result.exit_code == 0, result.output
    assert result.stdout == "Name: demo-x\n"
    result = runner.invoke(cli, ["render-folder", "-i", "pages", "-o", "out"])
    assert result.exit_code == 0, result.output
    assert (project / "out" / "page.md").read_text(encoding="utf-8") == "Name: demo-x\n"


def test_render_in_project_which_cannot_be_imported(
    project: pathlib.Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(sys, "path", list(sys.path))
    package = project / "src" / "demo_x"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("import no_such_module_y\n")
    result = runner.invoke(cli, ["render", "-i", "pages/page.md"])
    assert result.exit_code == 0, result.output
    assert result.stdout == "Name: \n"
