"""Tests for MkCommandOutput escaping, argument quoting, and cwd handling."""

import html
import sys
from typing import TYPE_CHECKING

import mknodes as mk
from mknodes.info import contexts
from mknodes.inputs import InputStore


if TYPE_CHECKING:
    import pathlib


def test_mkcommandoutput_escapes_html_in_output_and_call(tmp_path: pathlib.Path):
    script = "print('usage: tool <file> [-x] & <other>')"
    node = mk.MkCommandOutput([sys.executable, "-c", script], cwd=tmp_path)
    md = node.to_markdown()
    assert "&lt;file&gt;" in md
    assert "&amp;" in md
    assert "&lt;other&gt;" in md
    assert "<file>" not in md


def test_mkcommandoutput_preserves_quoting_and_cwd(tmp_path: pathlib.Path):
    target_dir = tmp_path / "dir with spaces"
    target_dir.mkdir()
    marker = target_dir / "hello world.txt"
    marker.write_text("hi")
    node = mk.MkCommandOutput(
        [sys.executable, "-c", "import pathlib; print(pathlib.Path.cwd().name, 'a (b) c')"],
        cwd=target_dir,
    )
    md = node.to_markdown()
    assert "dir with spaces a (b) c" in html.unescape(md)


def test_mkcommandoutput_uses_context_repository_path_as_cwd(tmp_path: pathlib.Path):
    target_dir = tmp_path / "repo_subdir"
    target_dir.mkdir()
    ctx = contexts.ProjectContext(inputs=InputStore())
    ctx.metadata.repository_path = target_dir
    node = mk.MkCommandOutput(
        [sys.executable, "-c", "import pathlib; print(pathlib.Path.cwd().resolve())"],
        context=ctx,
    )
    assert node.output == str(target_dir.resolve())
    md = node.to_markdown()
    assert str(target_dir.resolve()) in html.unescape(md)


def test_check_output_filter_preserves_quoting_and_cwd(tmp_path: pathlib.Path):
    target_dir = tmp_path / "filter cwd"
    target_dir.mkdir()
    ctx = contexts.ProjectContext(inputs=InputStore())
    node = mk.MkText(
        "{{ cmd | check_output(cwd=cwd) }}",
        render_jinja=True,
        context=ctx,
        variables={
            "cmd": [sys.executable, "-c", "import pathlib; print(pathlib.Path.cwd().name, '(ok)')"],
            "cwd": target_dir,
        },
    )
    assert node.to_markdown().strip() == "filter cwd (ok)"
