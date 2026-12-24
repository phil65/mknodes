"""Links to pages, navs and headers of the tree."""

import pytest

import mknodes as mk
from mknodes.build import DocBuilder
from mknodes.info import contexts
from mknodes.info.linkprovider import LinkProvider


def _create_root(base_url: str = "") -> mk.MkNav:
    ctx = contexts.ProjectContext(links=LinkProvider(base_url=base_url))
    root = mk.MkNav(context=ctx)
    home = root.add_page("Home", is_index=True)
    home += "home"
    target = root.add_nav("Guide").add_page("Target")
    target += mk.MkHeader("Some head")
    return root


@pytest.mark.parametrize("flavor", ["material", "github"])
@pytest.mark.parametrize("base_url", ["", "https://example.org/docs/"])
def test_links_are_relative_to_the_page(base_url: str, flavor: str):
    root = _create_root(base_url)
    guide = root.nav["Guide"]
    target = guide.nav["Target"]
    page = root.add_nav("Other").add_page("Src")
    page += mk.MkLink(target, "page")
    page += mk.MkLink(root.index_page, "home")
    page += mk.MkLink(target.get_items()[0], "head")
    page += mk.MkLink(guide, "nav")
    page += mk.MkText("{{ target | get_link('template') }}", render_jinja=True)
    page.get_items()[-1].variables["target"] = target
    markdown = DocBuilder(flavor=flavor).build(root).pages["Other/src.md"]
    for link in (
        "[page](../Guide/target.md)",
        "[home](../index.md)",
        "[head](../Guide/target.md#some-head)",
        "[nav](../Guide/target.md)",
        "[template](../Guide/target.md)",
    ):
        assert link in markdown


def test_image_links_are_relative_to_the_page():
    root = _create_root()
    image = mk.MkImage("https://example.org/a.png", target=root.nav["Guide"].nav["Target"])
    page = root.add_nav("Other").add_page("Src")
    page += image
    assert image.to_markdown() == "[![](https://example.org/a.png)](../Guide/target.md)"


def test_links_without_page_are_final_urls():
    root = _create_root("https://example.org/docs/")
    target = root.nav["Guide"].nav["Target"]
    url = "https://example.org/docs/Guide/target/"
    assert target.get_url() == url
    assert str(mk.MkLink(target, "page", parent=root)) == f"[page]({url})"
    # The title of a link stays the final URL, too.
    link = mk.MkLink(target, parent=root.index_page)
    assert str(link) == f"[{url}](Guide/target.md)"


def test_base_url_without_trailing_slash():
    root = _create_root("https://example.org/docs")
    links = root.ctx.links
    assert links.get_url(root.nav["Guide"].nav["Target"]) == (
        "https://example.org/docs/Guide/target/"
    )
    assert links.get_url("/x") == "https://example.org/docs/x"


def test_links_to_navs():
    nav = mk.MkNav()
    section = nav.add_nav("Section")
    links = LinkProvider(base_url="https://example.org/")
    assert links.get_link(section, "Section") == "Section"  # no page to link to
    assert str(mk.MkLink(section, "Section")) == "Section"
    assert mk.MkLink(section, "Section").to_markdown(flavor="github") == "Section"
    section += mk.MkPage("Hidden", inclusion_level=False)
    section.add_nav("Sub").add_page("First")
    section.add_page("Second")
    assert links.get_link(section, "Section") == "[Section](https://example.org/Section/Sub/first/)"
    index = section.add_page("Index", is_index=True)
    index += "index"
    assert links.get_link(section, "Section") == "[Section](https://example.org/Section/)"


def test_link_to_module_documentation():
    nav = mk.MkNav()
    doc = nav.add_doc("json", section_name="API")
    assert LinkProvider(base_url="https://example.org/").get_url(doc) == "https://example.org/API/"


def test_special_characters_get_encoded():
    nav = mk.MkNav()
    page = nav.add_nav("C# (x)").add_page("Target")
    links = LinkProvider(base_url="https://example.org/")
    assert links.get_url(page) == "https://example.org/C%23%20%28x%29/target/"
    home = nav.add_page("Home", is_index=True)
    assert links.get_url(page, from_page=home) == "C%23%20%28x%29/target.md"
