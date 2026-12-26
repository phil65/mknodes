"""Paths, nav entries, templates and resources of the pages of a build."""

import logging

import jinjarope
import pytest

import mknodes as mk
from mknodes.build import DocBuilder, NavItem
from mknodes.build.builder import BASE_EXTENSIONS
from mknodes.info import contexts


def test_pages_with_the_same_path_are_all_written(caplog: pytest.LogCaptureFixture):
    nav = mk.MkNav()
    for section in ("Usage", "Advanced", "Internals"):
        page = nav.add_page("Intro")
        page += f"{section} text"
        nav[section, "Intro"] = page
    del nav["Intro"]
    with caplog.at_level(logging.WARNING):
        output = DocBuilder().build(nav)
    assert output.nav == [
        NavItem("Usage", children=[NavItem("Intro", "intro.md")]),
        NavItem("Advanced", children=[NavItem("Intro", "intro_1.md")]),
        NavItem("Internals", children=[NavItem("Intro", "intro_2.md")]),
    ]
    assert "Usage text" in output.pages["intro.md"]
    assert "Advanced text" in output.pages["intro_1.md"]
    assert "Internals text" in output.pages["intro_2.md"]
    assert "same path intro.md" in caplog.text
    assert output.diagnostics == []


def test_index_page_keeps_its_path():
    nav = mk.MkNav()
    page = nav.add_page("Index")
    page += "page"
    index = nav.add_page("Home", is_index=True)
    index += "index"
    output = DocBuilder().build(nav)
    assert "page" in output.pages["index_1.md"]
    assert "index" in output.pages["index.md"]


def test_templates_link_to_renamed_pages():
    nav = mk.MkNav()
    pages = {title: mk.MkPage("Intro", parent=nav) for title in ("A", "B")}
    for title, page in pages.items():
        nav[title, "Intro"] = page
    links = nav.add_page("Links")
    links += mk.MkText("{{ page.resolved_file_path }}", render_jinja=True)
    links.get_items()[0].variables["page"] = pages["B"]
    assert "intro_1.md" in DocBuilder().build(nav).pages["links.md"]


def test_replaced_index_page_gets_reported():
    nav = mk.MkNav()
    index = nav.add_page("Index", is_index=True)
    index += "index"
    homepage = nav.add_nav("Section").add_page("Homepage", is_homepage=True)
    homepage += "homepage"
    output = DocBuilder().build(nav)
    assert [(d.kind, d.page) for d in output.diagnostics] == [("page", "index.md")]


def test_page_in_two_navs_is_no_duplicate():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    nav["Other", "Page"] = page
    output = DocBuilder().build(nav)
    assert list(output.pages) == ["page.md"]
    assert output.diagnostics == []


def test_excluded_pages_are_not_in_the_nav():
    nav = mk.MkNav()
    nav += mk.MkPage("Hidden", inclusion_level=False)
    nav.add_page("Visible")
    section = nav.add_nav("Section")
    section += mk.MkPage("Hidden too", inclusion_level=False)
    output = DocBuilder().build(nav)
    assert list(output.pages) == ["visible.md"]
    assert output.nav == [NavItem("Visible", "visible.md")]


def test_page_template_of_the_closest_nav():
    root = mk.MkNav()
    section = root.add_nav("Sec")
    sub = section.add_nav("Sub")
    plain = sub.add_nav("Plain")
    for nav in (root, section, sub, plain):
        nav.add_page("Page")
    page = plain.add_page("Own")
    root.page_template.announcement_bar = "ROOT"
    section.page_template.announcement_bar = "SECTION"
    sub.page_template.announcement_bar = "SUB"
    page.template.announcement_bar = "PAGE"
    output = DocBuilder().build(root)
    templates = {
        path: next(line for line in md.splitlines() if line.startswith("template: "))
        for path, md in output.pages.items()
    }
    assert templates == {
        "page.md": "template: SUMMARY.html",
        "Sec/page.md": "template: Sec/SUMMARY.html",
        "Sec/Sub/page.md": "template: Sec/Sub/SUMMARY.html",
        "Sec/Sub/Plain/page.md": "template: Sec/Sub/SUMMARY.html",
        "Sec/Sub/Plain/own.md": "template: Sec/Sub/Plain/own.html",
    }
    extends = {path: html.splitlines()[0] for path, html in output.templates.items()}
    assert extends == {
        "SUMMARY.html": '{% extends "main.html" %}',
        "Sec/SUMMARY.html": '{% extends "SUMMARY.html" %}',
        "Sec/Sub/SUMMARY.html": '{% extends "Sec/SUMMARY.html" %}',
        "Sec/Sub/Plain/own.html": '{% extends "Sec/Sub/SUMMARY.html" %}',
    }


def test_page_annotations_keep_the_front_matter():
    nav = mk.MkNav()
    page = nav.add_page("Ann", description="About it")
    page += "text (1)[^1]"
    page.annotations[1] = "note"
    page.footnotes[1] = "foot"
    markdown = DocBuilder().build(nav).pages["ann.md"]
    header, _, body = markdown.removeprefix("---\n").partition("---\n")
    assert markdown.startswith("---\n")
    assert "description: About it\n" in header
    assert body.strip().startswith('<div class="annotate" markdown>\ntext (1)[^1]\n</div>')
    assert body.index("1.  note") < body.index("[^1]:\n    foot")


def _annotated_text() -> mk.MkText:
    text = mk.MkText("text (1)")
    text.annotations[1] = mk.MkAdmonition("in the annotation")
    return text


def test_resources_of_annotations():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += _annotated_text()
    extensions = DocBuilder().build(nav).markdown_extensions
    assert {"admonition", "pymdownx.superfences"} <= extensions.keys()


def test_resources_of_annotations_in_templates():
    text = "{{ 'text (1)' | MkText | add_annotation(1, 'x' | MkAdmonition) }}"
    config = jinjarope.EnvConfig(loader=jinjarope.DictLoader({"page.jinja": text}))
    nav = mk.MkNav(context=contexts.ProjectContext(env_config=config))
    page = nav.add_page("Page")
    page += mk.MkTemplate("page.jinja")
    output = DocBuilder().build(nav)
    assert "!!! info" in output.pages["page.md"]
    assert {"admonition", "pymdownx.superfences"} <= output.markdown_extensions.keys()


def test_resources_of_footnotes():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += "text[^1]"
    page.footnotes[1] = _annotated_text()
    output = DocBuilder().build(nav)
    assert {"footnotes", "admonition"} <= output.markdown_extensions.keys()
    assert "footnotes" in output.page_resources["page.md"].markdown_extensions


def test_only_base_extensions_without_notes():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += "text"
    assert DocBuilder().build(nav).markdown_extensions == BASE_EXTENSIONS
    assert DocBuilder(flavor="github").build(nav).markdown_extensions == {}


def test_template_name_of_page_wins_over_nav_template():
    root = mk.MkNav()
    root.page_template.announcement_bar = "News"
    root.add_page("Landing", template="home.html")
    page = root.add_nav("Nav").add_page("Page")
    for _ in range(2):
        output = DocBuilder().build(root)
        assert "\ntemplate: home.html\n" in output.pages["landing.md"]
        assert "\ntemplate: SUMMARY.html\n" in output.pages["Nav/page.md"]
    page.template.announcement_bar = "Other"
    page.metadata.template = "home.html"
    assert "\ntemplate: Nav/page.html\n" in DocBuilder().build(root).pages["Nav/page.md"]


@pytest.mark.parametrize("title", ["Main", "Base", "404"])
def test_page_templates_do_not_replace_theme_templates(title: str):
    root = mk.MkNav()
    page = root.add_page(title)
    page.template.announcement_bar = "hello"
    section = root.add_nav("Partials")
    section.page_template.announcement_bar = "section"
    section.add_page("Header").template.announcement_bar = "page"
    output = DocBuilder().build(root)
    name = f"mknodes/{title.lower()}.html"
    assert output.templates.keys() == {
        name,
        "mknodes/Partials/SUMMARY.html",
        "mknodes/Partials/header.html",
    }
    assert '{% extends "main.html" %}' in output.templates[name]
    assert f"\ntemplate: {name}\n" in output.pages[f"{title.lower()}.md"]
    extends = '{% extends "mknodes/Partials/SUMMARY.html" %}'
    assert extends in output.templates["mknodes/Partials/header.html"]
