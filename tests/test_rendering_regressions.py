"""Regression tests for rendering, the render cache, refcheck and the Material theme."""

import mknodes as mk
from mknodes import rendering
from mknodes.build import refcheck
from mknodes.info import grifferegistry
from mknodes.rendering import apidocs
from mknodes.rendering.mdbook import MdbookRenderer


def test_material_theme_normalizes_palette_color_names():
    theme = mk.MaterialTheme(data={"palette": {"primary": "Deep-Purple", "accent": "Light Blue"}})
    assert theme.primary_color == "#7e56c2"
    assert theme.get_accent_color() == "#02a6f2"
    assert theme.palettes[0].primary == "deep purple"


def test_material_theme_unknown_color_falls_back_to_indigo():
    theme = mk.MaterialTheme(data={"palette": {"primary": "magenta"}})
    assert theme.primary_color == "#4051b5"


def test_refcheck_lines_with_other_line_separators():
    markdown = "intro\x0cmore\nSee [Foo][mknodes.MkText] here"
    linked = refcheck.ReferenceLinker({}).link(markdown, "index.md")
    assert linked.split("\n")[0] == "intro\x0cmore"
    assert "[" not in linked.split("\n")[1]


def test_refcheck_crlf_fences_still_close():
    markdown = "```py\r\n[a][b.c]\r\n```\r\n[x][mknodes.MkText]\r\n"
    assert [ref[0] for ref in refcheck.find_references(markdown)] == [4]


def test_template_render_cache_respects_renderer_settings():
    node = mk.MkText("{{ 'x' | MkAdmonition(typ='note') }}", render_jinja=True)
    with rendering.use(MdbookRenderer()):
        plain = node.to_markdown()
    with rendering.use(MdbookRenderer(admonish=True)):
        admonish = node.to_markdown()
    assert plain != admonish
    assert "admonish" in admonish


def _member_names(filters: list[str]) -> set[str]:
    mod = grifferegistry.registry.get_module("mknodes.rendering.apidocs")
    md = apidocs.render(mod, {"filters": filters, "show_if_no_docstring": True})
    return {name for name in ("anchor", "render", "_params", "_cell") if f"`{name}`" in md}


def test_api_docs_filters_follow_mkdocstrings():
    # several positive filters: a match of any keeps the member
    assert _member_names(["^anchor$", "^render$"]) == {"anchor", "render"}
    # only negative filters: no match means keep
    assert _member_names(["!^_"]) == {"anchor", "render"}
    # the last matching filter wins; mixed filters keep what matches none
    assert _member_names(["!^anchor$", "^anchor$"]) == {"anchor", "render"}
