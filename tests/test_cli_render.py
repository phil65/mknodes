"""The `mknodes render` / `render-folder` commands."""

from typing import TYPE_CHECKING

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
