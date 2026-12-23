import pytest

import mknodes as mk


EXPECTED = """!!! info
    This is a test
"""


def test_admonition():
    admonition = mk.MkAdmonition("")
    assert not str(admonition)


def test_markdown():
    admonition = mk.MkAdmonition("This is a test")
    assert str(admonition) == EXPECTED


def test_details_block_is_admonition_subclass():
    node = mk.MkDetailsBlock("Hidden", title="More", typ="tip", expanded=True)
    assert isinstance(node, mk.MkAdmonition)
    assert node.collapsible is True
    assert node.expanded is True
    assert node.block is True
    assert str(node) == ("/// details | More\n    type: tip\n    open: True\n\nHidden\n///\n")
    assert "pymdownx.blocks.details" in node.get_resources().markdown_extensions
    assert "admonition" not in node.get_resources().markdown_extensions


def test_admonition_block_mode():
    node = mk.MkAdmonition("Body", typ="warning", title="Heads up", inline="right", block=True)
    assert str(node) == (
        "/// admonition | Heads up\n"
        "    type: warning\n"
        "    attrs: {class: inline end}\n\n"
        "Body\n"
        "///\n"
    )
    exts = node.get_resources().markdown_extensions
    assert "pymdownx.blocks.admonition" in exts
    assert "admonition" not in exts


@pytest.mark.parametrize("collapsible", [False, True])
@pytest.mark.parametrize("block", [False, True])
def test_empty_title_hides_title(block, collapsible):
    kwargs = {"typ": "note", "collapsible": collapsible, "block": block}
    assert ">Note<" not in mk.MkAdmonition("Body", title="", **kwargs).to_html()
    assert ">Note<" in mk.MkAdmonition("Body", **kwargs).to_html()


def test_admonition_block_nesting():
    inner = mk.MkAdmonition("Inner", typ="note", block=True)
    outer = mk.MkAdmonition(["Outer", inner], typ="info", collapsible=True, block=True)
    md = str(outer)
    assert md.startswith("//// details\n")
    assert "/// admonition\n" in md
    assert md.endswith("////\n")
    html = outer.to_html()
    assert "<details" in html
    assert 'class="admonition note"' in html


if __name__ == "__main__":
    pytest.main([__file__])
