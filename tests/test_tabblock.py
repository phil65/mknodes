import pytest

import mknodes as mk


EXPECTED = """/// tab | Tab1
    new: True

Some text
///

/// tab | Tab2

Another text
///
"""


def test_tabblock():
    tabs = dict(Tab1="Some text", Tab2="Another text")
    tabblock = mk.MkTabbedBlocks(tabs)
    assert isinstance(tabblock, mk.MkTabbed)
    assert all(isinstance(tab, mk.MkTab) for tab in tabblock.get_items())
    assert str(tabblock) == EXPECTED


def test_tabbed_block_mode():
    tabs = dict(Tab1="Some text", Tab2="Another text")
    tabbed = mk.MkTabbed(tabs, block=True)
    assert str(tabbed) == EXPECTED
    exts = tabbed.get_resources().markdown_extensions
    assert "pymdownx.blocks.tab" in exts
    assert "pymdownx.tabbed" not in exts
    tabbed["Tab3"] = "Third"
    assert "/// tab | Tab3\n\nThird\n///\n" in str(tabbed)


def test_tabbed_block_nesting():
    inner = mk.MkTabbed({"A": "one", "B": "two"}, block=True)
    outer = mk.MkTabbed({"Outer": inner}, block=True)
    md = str(outer)
    assert md.startswith("//// tab | Outer\n")
    assert "/// tab | A\n" in md
    assert md.endswith("////\n")
    assert 'class="tabbed-set"' in outer.to_html()


if __name__ == "__main__":
    pytest.main([__file__])
