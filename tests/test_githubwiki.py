from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

import mknodes as mk
from mknodes.build import BuildOutput, DocBuilder, GitHubWikiExporter, strip_frontmatter, to_gfm


if TYPE_CHECKING:
    from pathlib import Path


def test_strip_frontmatter() -> None:
    md = "---\ntitle: Hello\nicon: material/home\n---\n\n# Heading\n"
    assert strip_frontmatter(md) == "\n# Heading\n"


def test_to_gfm_code_fences() -> None:
    md = (
        "``` {.python .custom title='example.py' linenums='1' hl_lines='2'}\n"
        "!!! note\n"
        "    not an admonition\n"
        "```\n"
    )
    result = to_gfm(md)
    assert result == ("**example.py**\n\n```python\n!!! note\n    not an admonition\n```\n")


def test_to_gfm_code_fences_without_titles() -> None:
    md = "``` {.python title='example.py'}\nx = 1\n```\n"
    assert to_gfm(md, show_code_titles=False) == "```python\nx = 1\n```\n"


def test_to_gfm_admonitions() -> None:
    md = '!!! warning "Watch out"\n    Line one.\n\n    Line two.\n'
    assert to_gfm(md) == ("> [!WARNING]\n> **Watch out**\n>\n> Line one.\n>\n> Line two.\n")


def test_to_gfm_admonition_default_title() -> None:
    md = "!!! tip\n    Use `uv run`.\n"
    assert to_gfm(md) == "> [!TIP]\n> Use `uv run`.\n"


def test_to_gfm_collapsible_details() -> None:
    md_closed = '??? info "More details"\n    Hidden text.\n'
    assert to_gfm(md_closed) == (
        "<details>\n<summary>More details</summary>\n\nHidden text.\n\n</details>\n"
    )

    md_open = '???+ danger "Critical"\n    Shown by default.\n'
    assert to_gfm(md_open) == (
        "<details open>\n<summary>Critical</summary>\n\nShown by default.\n\n</details>\n"
    )


def test_to_gfm_content_tabs() -> None:
    md = '=== "Python"\n    ``` {.python}\n    print(\'hi\')\n    ```\n\n===+ "Bash"\n    echo hi\n'
    assert to_gfm(md) == ("**Python**\n\n```python\nprint('hi')\n```\n\n**Bash**\n\necho hi\n")


def test_to_gfm_slash_blocks() -> None:
    md = (
        "/// admonition | Custom Alert\n"
        "    type: danger\n"
        "\n"
        "Be careful!\n"
        "///\n\n"
        "/// details | Expand me\n"
        "    open: true\n"
        "\n"
        "Details body.\n"
        "///\n\n"
        "/// tab | Tab One\n"
        "Tab body.\n"
        "///\n"
    )
    expected = (
        "> [!CAUTION]\n"
        "> **Custom Alert**\n"
        ">\n"
        "> Be careful!\n\n"
        "<details open>\n"
        "<summary>Expand me</summary>\n\n"
        "Details body.\n\n"
        "</details>\n\n"
        "**Tab One**\n\n"
        "Tab body.\n"
    )
    assert to_gfm(md) == expected


def test_to_gfm_strips_attr_lists_outside_code() -> None:
    md = (
        "# Heading { #custom-id }\n"
        "[Button](https://example.com){ .md-button }\n"
        "Keep inline `{ .code }` intact.\n"
        "{ .annotate }\n"
    )
    assert to_gfm(md) == (
        "# Heading\n[Button](https://example.com)\nKeep inline `{ .code }` intact.\n"
    )


def test_build_page_map_and_collisions() -> None:
    output = BuildOutput(
        files={
            "index.md": "# Home",
            "SUMMARY.md": "* [Home](index.md)",
            "guide/SUMMARY.md": "* [Install](install.md)",
            "guide/index.md": "# Guide",
            "guide.md": "# Guide flat",
            "guide/install.md": "# Install",
            "assets/logo.png": b"\x89PNG",
        }
    )
    exporter = GitHubWikiExporter()
    page_map = exporter.build_page_map(output)

    assert page_map["index.md"] == "Home"
    assert page_map["guide/install.md"] == "guide-install"
    assert "SUMMARY.md" not in page_map
    assert "guide/SUMMARY.md" not in page_map
    assert "assets/logo.png" not in page_map
    # guide/index.md and guide.md must get distinct slugs
    assert len(set(page_map.values())) == len(page_map)


async def test_export_rewrites_links_and_builds_sidebar(tmp_path: Path) -> None:
    output = BuildOutput(
        files={
            "index.md": (
                "---\ntitle: Home\n---\n\n"
                "# Welcome\n\n"
                "See [Install](guide/install.md#steps) and [API](api/).\n"
                "External: [GitHub](https://github.com).\n"
            ),
            "SUMMARY.md": "* [Home](index.md)\n",
            "guide/index.md": "# Guide Overview\n\nBack to [Home](../index.md).\n",
            "guide/install.md": (
                "# Install\n\n"
                "![Logo](../assets/logo.png)\n\n"
                "See [Overview](index.md) or [ref][home-ref].\n\n"
                "```markdown\n[Keep](index.md)\n```\n\n"
                "Inline `[Keep](index.md)`.\n\n"
                "[home-ref]: ../index.md#top\n"
            ),
            "api/index.md": "# API\n",
            "assets/logo.png": b"PNGDATA",
        },
        nav_structure={
            "Home": "index.md",
            "Guide": {
                "Guide": "guide/index.md",
                "Install": "guide/install.md",
            },
            "API": {
                "Overview": "api/index.md",
            },
            "GitHub": "https://github.com",
        },
    )
    exporter = GitHubWikiExporter(
        header="> Wiki Header\n",
        footer="Generated by MkNodes\n",
    )
    await exporter.export(output, tmp_path)

    assert not (tmp_path / "SUMMARY.md").exists()
    assert (tmp_path / "Home.md").exists()
    assert (tmp_path / "guide.md").exists()
    assert (tmp_path / "guide-install.md").exists()
    assert (tmp_path / "api.md").exists()
    assert (tmp_path / "assets" / "logo.png").read_bytes() == b"PNGDATA"
    assert (tmp_path / "_Header.md").read_text(encoding="utf-8") == "> Wiki Header\n"
    assert (tmp_path / "_Footer.md").read_text(encoding="utf-8") == "Generated by MkNodes\n"

    home_md = (tmp_path / "Home.md").read_text(encoding="utf-8")
    assert "title: Home" not in home_md
    assert "[Install](guide-install#steps)" in home_md
    assert "[API](api)" in home_md
    assert "[GitHub](https://github.com)" in home_md

    install_md = (tmp_path / "guide-install.md").read_text(encoding="utf-8")
    assert "![Logo](assets/logo.png)" in install_md
    assert "[Overview](guide)" in install_md
    assert "[home-ref]: Home#top" in install_md
    # Code fence and inline code links stay untouched
    assert "[Keep](index.md)" in install_md
    assert "`[Keep](index.md)`" in install_md

    sidebar = (tmp_path / "_Sidebar.md").read_text(encoding="utf-8")
    assert sidebar == (
        "- [Home](Home)\n"
        "- [**Guide**](guide)\n"
        "  - [Install](guide-install)\n"
        "- **API**\n"
        "  - [Overview](api)\n"
        "- [GitHub](https://github.com)\n"
    )


async def test_end_to_end_docbuilder_to_github_wiki(tmp_path: Path) -> None:
    root = mk.MkNav()
    home = root.add_page("Home", is_index=True)
    home += mk.MkAdmonition("Hello wiki!", typ="tip", title="Heads up")
    home += mk.MkCode("x = 42", language="python", title="demo.py")

    sub = root.add_nav("Guides")
    sub_page = sub.add_page("Getting Started")
    sub_page += mk.MkText("Back to [Home](../index.md).")

    builder = DocBuilder(render_jinja=False)
    output = await builder.build(root)

    exporter = GitHubWikiExporter()
    await exporter.export(output, tmp_path)

    home_md = (tmp_path / "Home.md").read_text(encoding="utf-8")
    assert "> [!TIP]" in home_md
    assert "> **Heads up**" in home_md
    assert "> Hello wiki!" in home_md
    assert "**demo.py**" in home_md
    assert "```python\nx = 42\n```" in home_md

    getting_started = (tmp_path / "Guides-getting_started.md").read_text(encoding="utf-8")
    assert "[Home](Home)" in getting_started

    sidebar = (tmp_path / "_Sidebar.md").read_text(encoding="utf-8")
    assert "- [Home](Home)" in sidebar
    assert "- **Guides**" in sidebar
    assert "  - [Getting Started](Guides-getting_started)" in sidebar


if __name__ == "__main__":
    pytest.main([__file__])
