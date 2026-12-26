"""Entries of a nav with the same title or path: every page has to be written and listed."""

import json
import time
from typing import TYPE_CHECKING

from jinjarope import textfilters
import pytest

import mknodes as mk
from mknodes.build import BuildOutput, DocBuilder, NavItem
from mknodes.site import GeneratorSettings, generate_output
from mknodes.site.generator import resolve_url_collisions


if TYPE_CHECKING:
    import pathlib


def _menu(items: list[NavItem]) -> list:
    return [(i.title, i.target if i.target is not None else _menu(i.children)) for i in items]


def _build(nav: mk.MkNav) -> BuildOutput:
    """Build the nav: no page may get lost, all of them have to be in the menu."""
    pages = [n for _, n in nav.iter_nodes() if isinstance(n, mk.MkPage)]
    output = DocBuilder().build(nav)
    assert not output.diagnostics
    assert len(output.pages) == len(pages)
    assert {t for item in output.nav for t in item.iter_targets()} == set(output.pages)
    return output


def _add_page(nav: mk.MkNav, title: str, **kwargs) -> None:
    nav.add_page(title, **kwargs).append(f"text of {kwargs.get('path') or title}")


def test_entries_with_the_same_title():
    nav = mk.MkNav()
    _add_page(nav, "Overview", is_index=True)
    _add_page(nav, "Overview", path="a")
    _add_page(nav, "Overview", path="b")
    _add_page(nav.add_nav("Guide"), "Start")
    _add_page(nav, "Guide", path="g")
    output = _build(nav)
    assert _menu(output.nav) == [
        ("Overview", "index.md"),
        ("Overview", "a.md"),
        ("Overview", "b.md"),
        ("Guide", [("Start", "Guide/start.md")]),
        ("Guide", "g.md"),
    ]
    assert "text of a" in output.pages["a.md"]
    assert "text of b" in output.pages["b.md"]
    assert nav.nav.to_nav_dict() == {
        "Overview": "index.md",
        "Overview (2)": "a.md",
        "Overview (3)": "b.md",
        "Guide": {"Start": "Guide/start.md"},
        "Guide (2)": "g.md",
    }
    lines = nav.nav.to_literate_nav().splitlines()
    assert lines[:3] == ["* [Overview](index.md)", "* [Overview](a.md)", "* [Overview](b.md)"]


def test_adding_an_entry_again_and_replacing_it():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    nav += page
    assert nav.nav.get_pages() == [page]
    nav["Page"] = other = mk.MkPage("Other", parent=nav)  # an explicit replacement
    assert [id(i) for i in nav.nav.get_pages()] == [id(other)]


def test_summary_with_the_same_titles(tmp_path: pathlib.Path):
    for name in ("p1", "p2", "p3"):
        (tmp_path / f"{name}.md").write_text(name, "utf-8")
    text = "* [Intro](p1.md)\n* [Intro](p2.md)\n* Intro\n    * [Intro](p3.md)\n"
    nav = mk.MkNav()
    nav.parse.text(text, path=tmp_path / "SUMMARY.md")
    expected = [("Intro", "p1.md"), ("Intro", "p2.md"), ("Intro", [("Intro", "Intro/p3.md")])]
    assert _menu(_build(nav).nav) == expected


def test_folder_with_the_same_file_names(tmp_path: pathlib.Path):
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide" / "page.md").write_text("page", "utf-8")
    (tmp_path / "guide.md").write_text("guide", "utf-8")
    (tmp_path / "my-page.md").write_text("1", "utf-8")
    (tmp_path / "my_page.md").write_text("2", "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    assert set(_build(nav).pages) == {
        "guide/page.md",
        "guide.md",
        "my_page.md",
        "my_page_1.md",
    }


@pytest.mark.parametrize("page_first", [True, False])
def test_routed_pages_of_a_routed_section(page_first: bool):
    nav = mk.MkNav()

    def add_page() -> None:
        @nav.route.page("Guide", "Intro")
        def _(page: mk.MkPage):
            page += "intro"

    if page_first:
        add_page()

    @nav.route.nav("Guide")
    def _(guide: mk.MkNav):
        _add_page(guide, "Guide", is_index=True)
        _add_page(guide, "Start")

    if not page_first:
        add_page()

    intro, start = ("Intro", "intro.md"), ("Start", "Guide/start.md")
    entries = [intro, start] if page_first else [start, intro]
    assert _menu(_build(nav).nav) == [("Guide", [("Guide", "Guide/index.md"), *entries])]


def test_routes_with_the_same_path():
    nav = mk.MkNav()

    @nav.route.page("Guide")
    def _page(page: mk.MkPage):
        page += "1"

    @nav.route.page("Guide")
    def _other(page: mk.MkPage):
        page += "2"

    @nav.route.page("Guide", "Intro")
    def _intro(page: mk.MkPage):
        page += "3"

    assert _menu(_build(nav).nav) == [
        ("Guide", "guide.md"),
        ("Guide", "guide_1.md"),
        ("Guide", [("Intro", "intro.md")]),
    ]


def test_order_of_routes_with_the_same_path():
    """The order of the route functions counts, not which one is done first."""
    nav = mk.MkNav()

    @nav.route.page("Guide", path="first")
    def _first(page: mk.MkPage):
        end = time.monotonic() + 10
        while not nav.nav.items() and time.monotonic() < end:  # until the second one is done
            time.sleep(0.001)
        page += "1"

    @nav.route.page("Guide", path="second")
    def _second(page: mk.MkPage):
        page += "2"

    assert nav.nav.to_literate_nav() == "* [Guide](first.md)\n* [Guide](second.md)\n"
    assert nav.nav["Guide"].path == "first.md"
    assert _menu(_build(nav).nav) == [("Guide", "first.md"), ("Guide", "second.md")]


def test_sections_with_the_same_title_and_an_index_page():
    nav = mk.MkNav()
    home = nav.add_page("Home", is_index=True)
    for text in ("first", "second", "third"):
        section = nav.add_nav("Guide")
        section.add_page("Guide", is_index=True).append(text)
        page = section.add_page("Page")
        page += text
        home += mk.MkLink(page, text)
    output = _build(nav)
    assert output.pages["Guide/index.md"].endswith("first")
    assert output.pages["Guide_1/index.md"].endswith("second")
    assert output.pages["Guide_2/page.md"].rstrip().endswith("third")
    assert "[third](Guide_2/page.md)" in output.pages["index.md"]


def test_two_index_pages_in_a_section():
    nav = mk.MkNav()
    _add_page(nav, "Home", is_index=True)
    nav += mk.MkPage("Other", is_index=True, content="other")
    nav += mk.MkPage(is_index=True, content="untitled")
    assert set(_build(nav).pages) == {"index.md", "other.md", "index_1.md"}


@pytest.mark.parametrize("slug", [None, "same", ""])
def test_titles_without_ascii_letters(slug: str | None, monkeypatch: pytest.MonkeyPatch):
    """Whatever file names the titles get, all pages have to be there."""
    if slug is not None:
        monkeypatch.setattr(textfilters, "slugify", lambda _text: slug)
    nav = mk.MkNav()
    titles = ["日本語", "中国語", "Привет", "Привёт", "C#", "C+"]
    for title in titles:
        _add_page(nav, title)
        _add_page(nav.add_nav(title), title, is_index=True)
    output = _build(nav)
    assert [item.title for item in output.nav] == [t for t in titles for _ in range(2)]


def test_class_pages_with_the_same_name():
    first, second = (type("Same", (), {"__module__": mod}) for mod in ("json", "json.decoder"))
    doc = mk.MkNav().add_doc(json)
    pages = [doc.add_class_page(first), doc.add_class_page(second)]
    assert [id(p) for p in doc.nav.get_pages()] == [id(p) for p in pages]
    page = doc.add_class_page(second)  # the same class again
    assert [id(p) for p in doc.nav.get_pages()] == [id(pages[0]), id(page)]


def test_links_to_pages_with_the_url_of_a_section():
    """`guide.md` and `guide/index.md` are both served at `guide/`."""
    nav = mk.MkNav()
    home = nav.add_page("Home", is_index=True)
    _add_page(nav.add_nav("guide"), "Index", is_index=True)
    page = nav.add_page("Guide")
    page += "text"
    _add_page(nav, "guide-1", path="other")
    home += mk.MkLink(page, "link")
    home += mk.MkText("{{ page | get_link('template') }}", render_jinja=True)
    home.get_items()[-1].variables["page"] = page
    pages = DocBuilder(unique_urls=True).build(nav).pages
    assert set(pages) == {"index.md", "guide/index.md", "guide-1.md", "other.md"}
    assert "[link](./guide-1.md)" in pages["index.md"]
    assert "[template](./guide-1.md)" in pages["index.md"]


def test_generator_renames_pages_before_rendering(tmp_path: pathlib.Path):
    script = """
import mknodes as mk

def build(root, theme):
    home = root.add_page("Home", is_index=True)
    root.add_nav("guide").add_page("Index", is_index=True).append("x")
    page = root.add_page("Guide")
    page += "x"
    home += mk.MkLink(page, "link")
"""
    (tmp_path / "build.py").write_text(script, "utf-8")
    settings = GeneratorSettings.load(tmp_path, build_fn="build.py:build")
    output = generate_output(settings)
    assert "[link](./guide-1.md)" in output.pages["index.md"]
    assert _menu(output.nav)[2] == ("Guide", "guide-1.md")


@pytest.mark.parametrize("page_first", [True, False])
def test_page_named_like_an_index_page(page_first: bool):
    """`my_index.md` isn't the index page of `my_index/`."""
    nav = mk.MkNav()
    if page_first:
        _add_page(nav, "my_index")
    _add_page(nav.add_nav("my_index"), "Index", is_index=True)
    if not page_first:
        _add_page(nav, "my_index")
    pages = DocBuilder(unique_urls=True).build(nav).pages
    assert set(pages) == {"my_index/index.md", "my_index-1.md"}
    names = ["my_index.md", "my_index/index.md"]
    output = BuildOutput(pages=dict.fromkeys(names if page_first else reversed(names), ""))
    resolve_url_collisions(output)
    assert set(output.pages) == {"my_index/index.md", "my_index-1.md"}
