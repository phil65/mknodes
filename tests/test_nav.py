import pathlib

import pytest

import mknodes as mk
from mknodes import jinja
from mknodes.basenodes.mknode import IllegalArgumentError
from mknodes.build import DocBuilder
from mknodes.navs import folderpages
from mknodes.navs.navparser import parse_new_style_nav


TREE_NUM_PAGES = 5
TREE_NUM_NAVS = 3
TREE_NUM_TEXT = 5
TREE_TOTAL = TREE_NUM_PAGES + TREE_NUM_NAVS + TREE_NUM_TEXT


def test_nav():
    nav = mk.MkNav()
    nav.add_doc(mk)
    nav.add_page("Test")
    nav.add_page("Test Index page", is_index=True)
    nav.add_nav("sub")


def test_from_folder(test_data_dir):
    nav = mk.MkNav()
    nav.parse.folder(test_data_dir / "nav_tree")
    assert len(list(nav.descendants)) == TREE_TOTAL - 1


def test_from_file(test_data_dir):
    nav_file = test_data_dir / "nav_tree/SUMMARY.md"
    nav = mk.MkNav()
    nav.parse.file(nav_file)
    assert len(list(nav.descendants)) == TREE_TOTAL - 1


@pytest.mark.parametrize("bullet", ["-", "+"])
def test_from_file_with_other_list_markers(test_data_dir, bullet: str):
    """SUMMARY.md files with `-` / `+` lists (like the ones mknodes writes) parse too."""
    nav_file = test_data_dir / "nav_tree/SUMMARY.md"
    text = nav_file.read_text("utf-8").replace("* ", f"{bullet} ")
    nav = mk.MkNav()
    nav.parse.text(text, path=nav_file)
    assert len(list(nav.descendants)) == TREE_TOTAL - 1


def test_resolved_path():
    nav = mk.MkNav()
    subnav = nav.add_nav("subsection")
    subsubnav = subnav.add_nav("subsubsection")
    assert subsubnav.resolved_parts == ("subsection", "subsubsection")


def test_creating_module_document():
    nav = mk.MkNav()
    subnav = nav.add_nav("subsection")
    module_docs = subnav.add_doc(pytest)
    assert module_docs.get_children()


def test_cli_nav():
    nav = mk.MkCliNav("mknodes.cli:cli", section_name="CLI")
    assert nav.cli_info is not None
    assert nav.cli_info.subcommands
    children = nav.get_children()
    assert children


@pytest.fixture
def doc_package(tmp_path, monkeypatch):
    pkg = tmp_path / "docpkg"
    (pkg / "sub").mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "broken.py").write_text("raise ImportError('optional dependency missing')\n")
    (pkg / "sub" / "impl.py").write_text("class Foo:\n    pass\n")
    (pkg / "sub" / "__init__.py").write_text(
        "from docpkg.sub.impl import Foo\n\n__all__ = ['Foo']\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    return "docpkg"


def test_doc_not_recursive_skips_submodules(doc_package):
    nav = mk.MkNav()
    docs = nav.add_doc(doc_package)
    children = docs.get_children()  # must not import docpkg.broken
    assert not [c for c in children if isinstance(c, mk.MkDoc)]


def _targets(items) -> dict[str, str | None]:
    return {item.title: item.target for item in items}


def _page_file(title: str | None, text: str) -> str:
    title_line = f"title: {title}\n" if title else ""
    return f"---\n{title_line}description: About it\nhide:\n  - toc\n---\n\n{text}\n"


def test_folder_uses_front_matter(tmp_path: pathlib.Path):
    (tmp_path / "foo.md").write_text(_page_file("Nice Title", "Foo text"), "utf-8")
    (tmp_path / "bar.md").write_text(_page_file(None, "Bar text"), "utf-8")
    (tmp_path / "index.md").write_text(_page_file("Start", "Index text"), "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path, hide="tags", description=None)
    output = DocBuilder().build(nav)
    expected = {"Start": "index.md", "bar": "bar.md", "Nice Title": "foo.md"}
    assert _targets(output.nav) == expected
    for title, text in [("Nice Title", "Foo text"), ("Start", "Index text")]:
        header, body = output.pages[expected[title]].removeprefix("---\n").split("---\n")
        assert f"title: {title}\n" in header
        assert "description: About it\n" in header
        assert "hide:\n- tags\n" in header  # an explicit argument wins
        assert body.strip() == text


def test_folder_with_unusual_front_matter(tmp_path: pathlib.Path):
    (tmp_path / "index.md").write_text(_page_file("2024", "Index"), "utf-8")
    (tmp_path / "v1.md").write_text(_page_file("1.0", "Version"), "utf-8")
    (tmp_path / "list.md").write_text(_page_file("[a, b]", "List"), "utf-8")
    invalid = "---\ntitle: {{ title }}\n---\n\nText\n"
    (tmp_path / "invalid.md").write_text(invalid, "utf-8")
    rules = "---\n\nNote: read this\n\n---\n\nmore"
    (tmp_path / "rules.md").write_text(rules, "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    output = DocBuilder(render_jinja=False).build(nav)
    assert _targets(output.nav) == {
        "2024": "index.md",
        "invalid": "invalid.md",
        "list": "list.md",
        "rules": "rules.md",
        "1.0": "v1.md",
    }
    assert output.pages["invalid.md"].endswith(invalid)
    assert output.pages["rules.md"].endswith(rules)


def test_folder_index_page_title_without_front_matter(tmp_path: pathlib.Path):
    (tmp_path / "index.md").write_text("Index text", "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    assert nav.index_page.title == "Home"
    nav = mk.MkNav("Section")
    nav.parse.folder(tmp_path)
    assert nav.index_page.title == "Section"


def test_folder_keeps_pages_with_the_same_title(tmp_path: pathlib.Path):
    (tmp_path / "Guide").mkdir()
    (tmp_path / "Guide" / "page.md").write_text("Page", "utf-8")
    titles = {"a.md": "Overview", "b.md": "Overview", "c.md": "Guide", "d.md": "e", "e.md": "x"}
    for name, title in titles.items():
        (tmp_path / name).write_text(_page_file(title, name), "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    output = DocBuilder().build(nav)
    assert set(output.pages) == {*titles, "Guide/page.md"}
    targets = _targets(output.nav)
    assert targets == {
        "Guide": None,
        "Overview": "a.md",
        "b": "b.md",
        "c": "c.md",
        "d": "d.md",
        "x": "e.md",
    }


def test_summary_index_page_uses_front_matter(tmp_path: pathlib.Path):
    (tmp_path / "foo.md").write_text(_page_file("Other title", "Foo text"), "utf-8")
    (tmp_path / "child.md").write_text("Child text", "utf-8")
    summary = tmp_path / "SUMMARY.md"
    summary.write_text("* [Section](foo.md)\n    * [Child](child.md)\n", "utf-8")
    nav = mk.MkNav()
    nav.parse.file(summary)
    page = DocBuilder().build(nav).pages["Section/index.md"]
    header, body = page.removeprefix("---\n").split("---\n")
    assert "title: Section\n" in header  # the title in the SUMMARY.md wins
    assert "description: About it\n" in header
    assert body.strip() == "Foo text"


def test_pages_setting_with_items_of_a_nav():
    nav = mk.MkNav()
    intro = {"type": "MkText", "title": "Intro", "text": "hello"}
    parse_new_style_nav(nav, [{"type": "MkNav", "title": "Guide", "items": [intro]}])
    output = DocBuilder().build(nav)
    assert "hello" in output.pages["Guide/intro.md"]
    assert _targets(output.nav[0].children) == {"Intro": "Guide/intro.md"}


def test_pages_setting_passes_items_to_other_nodes():
    nav = mk.MkNav()
    parse_new_style_nav(nav, [{"type": "MkList", "title": "Things", "items": ["one", "two"]}])
    page = nav.nav["Things"]
    assert "* one\n  * two" in page.to_markdown()
    with pytest.raises(IllegalArgumentError, match="items"):
        parse_new_style_nav(nav, [{"type": "MkText", "title": "Text", "text": "a", "items": ["b"]}])


@pytest.mark.parametrize("as_list", [False, True])
def test_pages_setting_with_several_entries_in_a_table(tmp_path: pathlib.Path, as_list: bool):
    """`[tool.mknodes.pages]` with `Start = "start.md"`, `Guide = "guide.md"`."""
    names = ("start", "guide", "a", "b")
    files = {name: str(tmp_path / f"{name}.md") for name in names}
    for path in files.values():
        pathlib.Path(path).write_text("text", "utf-8")
    sub = {"A": files["a"], "B": files["b"]}
    pages = {"Start": files["start"], "Sub": [sub] if as_list else sub, "Guide": files["guide"]}
    expected = ["start.md", "Sub/a.md", "Sub/b.md", "guide.md"]
    nav = mk.MkNav()
    parse_new_style_nav(nav, [pages] if as_list else pages)
    output = DocBuilder().build(nav)
    assert [t for item in output.nav for t in item.iter_targets()] == expected
    nav = mk.MkNav()
    nav.parse.json([pages] if as_list else pages)
    output = DocBuilder().build(nav)
    assert [t for item in output.nav for t in item.iter_targets()] == expected


def test_links_in_summary_and_navs():
    """Entries with a URL are links, not files."""
    text = (
        "* [GitHub](https://github.com/phil65)\n"
        "* [Mail](mailto:me@example.com)\n"
        "* [Links](https://example.com)\n"
        "    * [Docs](https://example.com/docs/)\n"
    )
    nav = mk.MkNav()
    nav.parse.text(text, path=pathlib.Path("SUMMARY.md"))
    section = nav.add_nav("Section")
    page = section.add_page("Page")
    nav += mk.MkLink("https://example.org", "Added")
    nav += mk.MkLink(page, "Same page")
    nav += mk.MkLink(section, "Same section")
    nav += mk.MkLink(mk.MkNav("Empty"), "No page")
    items = DocBuilder().build(nav).nav
    assert _targets(items) == {
        "GitHub": "https://github.com/phil65",
        "Mail": "mailto:me@example.com",
        "Links": None,
        "Section": None,
        "Added": "https://example.org",
        "Same page": "Section/page.md",
        "Same section": "Section/page.md",
    }
    links = {"Links": "https://example.com", "Docs": "https://example.com/docs/"}
    assert _targets(items[2].children) == links


def test_folder_with_links_between_the_files(tmp_path: pathlib.Path):
    folder = tmp_path / "content"
    files = {
        "index.md": "[a](getting-started.md#top) [b](sub-dir/more-info.md) [c](sub-dir/)\n"
        "![l](images/my%20logo.png) `[x](getting-started.md)`\n\n"
        "[ref]: getting-started.md\n",
        "getting-started.md": "[home](index.md) [gone](gone.md) [web](https://example.com/a-b.md)",
        "sub-dir/index.md": '<img src="../images/my logo.png"> [d](data.csv)',
        "sub-dir/more-info.md": "[up](../getting-started.md) [out](../../secret.txt) [h](.env)",
        "sub-dir/data.csv": "csv",
        "sub-dir/.env": "hidden",
        "images/my logo.png": "png",
        "images/unused.png": "png",
        "../secret.txt": "secret",
    }
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, "utf-8")
    nav = mk.MkNav()
    nav.add_nav("Docs").parse.folder(folder)
    output = DocBuilder().build(nav)
    pages = {
        path.removeprefix("Docs/"): text.split("---\n")[-1].strip()
        for path, text in output.pages.items()
    }
    assert pages == {
        "index.md": "[a](./getting_started.md#top) [b](sub-dir/more_info.md) "
        "[c](sub-dir/index.md)\n![l](images/my%20logo.png) `[x](getting-started.md)`\n\n"
        "[ref]: ./getting_started.md",
        "getting_started.md": "[home](./index.md) [gone](gone.md) [web](https://example.com/a-b.md)",
        "sub-dir/index.md": files["sub-dir/index.md"],
        "sub-dir/more_info.md": "[up](../getting_started.md) [out](../../secret.txt) [h](.env)",
    }
    # Only linked files of the folder are published.
    assert output.assets == {"Docs/images/my logo.png": b"png", "Docs/sub-dir/data.csv": b"csv"}
    section = output.nav[0].children
    assert [item.title for item in section] == ["Docs", "getting_started", "sub-dir"]  # no `images`


def test_folder_with_a_link_through_a_symlink(tmp_path: pathlib.Path):
    """The path leaves the folder, a symlink leads back into it."""
    folder = tmp_path / "content"
    folder.mkdir()
    (folder / "logo.png").write_text("png", "utf-8")
    (folder / "index.md").write_text("![x](../alias/logo.png)", "utf-8")
    try:
        (tmp_path / "alias").symlink_to(folder, target_is_directory=True)
    except OSError:
        pytest.skip("no permission to create symlinks")
    nav = mk.MkNav()
    nav.parse.folder(folder)
    output = DocBuilder().build(nav)
    assert output.pages["index.md"].endswith("![x](../alias/logo.png)")
    assert not output.assets


def test_folder_links_to_renamed_pages(tmp_path: pathlib.Path):
    """`a-b.md` and `a_b.md` give the same path."""
    (tmp_path / "a-b.md").write_text("first [x](a_b.md)", "utf-8")
    (tmp_path / "a_b.md").write_text("second [x](a-b.md)", "utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    pages = DocBuilder().build(nav).pages
    assert pages["a_b.md"].endswith("first [x](./a_b_1.md)")
    assert pages["a_b_1.md"].endswith("second [x](./a_b.md)")


def test_node_for_file_contents_is_internal():
    assert "MkFileText" not in jinja.get_nodes()
    assert issubclass(folderpages.MkFileText, mk.MkText)


def test_module_with_subpackages(tmp_path: pathlib.Path):
    for name in ("sub/deeper/b.py", "data/data.md", "a.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(f"# {name}", "utf-8")
    nav = mk.MkNav()
    nav.parse.module(tmp_path)
    output = DocBuilder().build(nav)
    assert output.pages.keys() == {"a.py.md", "sub/deeper/b.py.md"}
    assert "# sub/deeper/b.py" in output.pages["sub/deeper/b.py.md"]


def test_sections_without_pages_are_not_in_the_menu():
    nav = mk.MkNav()
    nav.add_page("Page").append("text")
    nav.add_nav("Empty").add_nav("Also empty")
    assert _targets(DocBuilder().build(nav).nav) == {"Page": "page.md"}


if __name__ == "__main__":
    pytest.main([__file__])
