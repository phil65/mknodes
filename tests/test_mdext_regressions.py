"""Regression tests for the Markdown extensions (`/// mknodes`, `python exec`, codeinclude)."""

from typing import TYPE_CHECKING

import markdown

from mknodes.mdext import execute_ext, makeCodeIncludeExtension


if TYPE_CHECKING:
    import pathlib


def _exec_markdown() -> markdown.Markdown:
    fence = {
        "name": "python",
        "class": "python",
        "validator": execute_ext.validator,
        "format": execute_ext.formatter,
    }
    return markdown.Markdown(
        extensions=["pymdownx.superfences"],
        extension_configs={"pymdownx.superfences": {"custom_fences": [fence]}},
    )


def test_mknodes_block_keeps_template_structure():
    md = markdown.Markdown(extensions=["mknodes.mdext"])
    text = (
        '/// mknodes\n{% set items = ["a", "b"] %}\n\n- {{ items | join(", ") }}\n\n'
        "Para one\n\nPara two\n///\n"
    )
    html = md.convert(text)
    assert "<li>a, b</li>" in html
    assert "<p>Para one</p>" in html
    assert "<p>Para two</p>" in html


def test_exec_error_output_is_not_corrupted():
    html = _exec_markdown().convert('```python exec="true"\nraise ValueError("boom")\n```\n')
    assert "Execution Error: ValueError" in html
    assert "None" not in html
    assert "<p><p>" not in html


def test_exec_print_honours_sep_and_end():
    html = _exec_markdown().convert(
        '```python exec="true"\nprint("a", "b", sep="-", end="!")\n```\n'
    )
    assert "a-b!" in html


def test_exec_tabbed_source():
    html = _exec_markdown().convert(
        '```python exec="true" source="tabbed-left"\nprint("hi")\n```\n'
    )
    assert "tabbed-set" in html
    assert '=== "Source"' not in html


def test_exec_printed_node_renders():
    html = _exec_markdown().convert(
        '```python exec="true"\nprint(MkAdmonition("text", typ="warning"))\n```\n'
    )
    assert 'class="admonition warning"' in html


def test_codeinclude_markdown_file_with_fences(tmp_path: pathlib.Path):
    (tmp_path / "doc.md").write_text("Intro\n\n```py\nx = 1\n```\n\nOutro\n", encoding="utf-8")
    md = markdown.Markdown(
        extensions=["pymdownx.superfences", makeCodeIncludeExtension(base_path=[str(tmp_path)])]
    )
    html = md.convert('@@@codeinclude "doc.md"')
    # the whole file stays inside one code block
    assert html.count("<pre") == 1
    assert "Outro" in html.split("</pre>")[0]


def test_codeinclude_keeps_indentation(tmp_path: pathlib.Path):
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    md = markdown.Markdown(
        extensions=[
            "admonition",
            "pymdownx.superfences",
            makeCodeIncludeExtension(base_path=[str(tmp_path)]),
        ]
    )
    html = md.convert('!!! note\n\n    @@@codeinclude "a.py"\n')
    admonition = html.split('<div class="admonition note">')[1]
    assert -1 < admonition.find("<pre") < admonition.find("</div>")


def _convert_block(text: str) -> str:
    extensions = ["pymdownx.superfences", "toc", "mknodes.mdext"]
    md = markdown.Markdown(extensions=extensions)
    return md.convert(f"/// mknodes\n{text}\n///\n") + md.toc  # ty: ignore[unresolved-attribute]


def test_mknodes_block_with_svg():
    svg = '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">'
    html = _convert_block(f'a {svg}<use xlink:href="#a"></use></svg> b')
    assert '<p>a <svg><use xlink:href="#a"></use></svg> b</p>' in html


def test_mknodes_block_with_html_which_is_no_xml():
    html = _convert_block('a<br>`*x*`\n\n```python\ns = "**b**"\n```')
    assert "<p>a<br><code>*x*</code></p>" in html
    assert "**b**" in html


def test_mknodes_block_does_not_format_code_twice():
    html = _convert_block('## The *head*\n\n`a_*x*_` *b*\n\n```python\ns = "**b** [a](b)"\n```')
    assert "<code>a_*x*_</code> <em>b</em>" in html
    assert "**b** [a](b)" in html
    assert '<a href="#the-head">The head</a>' in html
