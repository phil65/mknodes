"""CSS of the themes."""

import mknodes as mk


def _css(theme: mk.Theme) -> str:
    return "\n".join(line.strip() for line in theme.get_resources().css[0].content.splitlines())


def test_default_icons():
    theme = mk.MaterialTheme()
    theme.set_default_icon("footnotes", "<svg/>")
    theme.set_default_icon("next_tab", "<svg/>")
    css = _css(theme)
    assert "--md-footnotes-icon: url(" in css
    assert "--md-tabbed-icon--next: url(" in css
    assert "{k}" not in css


def test_content_area_width():
    theme = mk.MaterialTheme()
    assert ".md-grid" not in _css(theme)
    theme.content_area_width = 1700
    assert ".md-grid {\nmax-width: 1700px;\n}" in _css(theme)


def test_classic_admonition_style():
    theme = mk.MaterialTheme()
    assert "border-left-width" not in _css(theme)
    theme.classic_admonition_style = True
    assert "details {\nborder-width: 0;\nborder-left-width: 4px;\n}" in _css(theme)
