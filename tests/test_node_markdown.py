"""Markdown of nodes with several / nested children, badges and install guides."""

import pytest

import mknodes as mk
from mknodes.basenodes.mkfootnotes import MkFootNote
from mknodes.info import contexts


@pytest.mark.parametrize("block", [False, True])
def test_admonition_children_are_separate_blocks(block: bool):
    node = mk.MkAdmonition(["First.", "Steps:", mk.MkList(["one", "two"])], block=block)
    html = node.to_html()
    assert "<p>First.</p>" in html
    assert "<p>Steps:</p>" in html
    assert "<li>one</li>" in html


def test_admonition_uses_block_separator():
    node = mk.MkAdmonition(["First.", "Second."], block_separator="\n")
    assert node.to_markdown() == "!!! info\n    First.\n    Second.\n"


def test_footnote_children_are_separate_blocks():
    node = MkFootNote(1, ["First.", mk.MkList(["one"])])
    assert node.to_markdown().rstrip() == "[^1]:\n    First.\n\n      * one"


def test_html_table_cells_are_not_escaped():
    cells = [mk.MkCode("a < b && c"), mk.MkSpeechBubble("hi")]
    table = mk.MkHtmlTable({"A & B": cells})
    markdown = table.to_markdown()
    assert "a < b && c" in markdown
    assert '<div class="speech bottom" markdown="1">' in markdown
    assert "A &amp; B" in markdown  # headers are plain text
    html = table.to_html()
    assert "&amp;lt;" not in html
    assert '<div class="speech bottom">' in html


def test_speech_bubble_content_is_not_escaped():
    assert "<code>a &lt; b</code>" in mk.MkSpeechBubble("`a < b`").to_html()
    bubble = mk.MkSpeechBubble("x", arrow=None)
    assert bubble.to_markdown() == '<div class="speech" markdown="1">\nx\n</div>'


def _project() -> contexts.ProjectContext:
    from mknodes.data import installmethods

    repos = [installmethods.PipInstall("demo"), installmethods.HomebrewInstall("demo")]
    metadata = contexts.PackageContext(distribution_name="demo", package_repos=repos)
    return contexts.ProjectContext(metadata=metadata)


def test_install_guide_for_another_distribution():
    markdown = mk.MkInstallGuide("otherpkg", context=_project()).to_markdown()
    assert "pip install otherpkg" in markdown
    assert "demo" not in markdown
    assert "brew" not in markdown


@pytest.mark.parametrize("name", [None, "demo"])
def test_install_guide_for_the_project(name: str | None):
    markdown = mk.MkInstallGuide(name, context=_project()).to_markdown()
    assert "pip install demo" in markdown
    assert "brew install demo" in markdown


def test_badge_without_value():
    assert mk.MkBadge("foo").get_data() == mk.MkBadge("foo", "").get_data()
