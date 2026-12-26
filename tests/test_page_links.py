"""Links to pages, navs and headers of the tree."""

import re
import urllib.parse

import markdown as python_markdown
import pytest

import mknodes as mk
from mknodes.build import DocBuilder
from mknodes.info import contexts
from mknodes.info.linkprovider import LinkProvider
from mknodes.site.settings import GeneratorSettings
from mknodes.site.writers import get_writer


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


@pytest.mark.parametrize(
    ("base_url", "use_directory_urls", "prefix", "page_path", "home_path"),
    [
        ("https://x.org/", True, "https://x.org/", "Guide/target/", ""),
        ("https://x.org/", False, "https://x.org/", "Guide/target.html", "index.html"),
        ("", True, "../../", "Guide/target/", ""),
        ("", False, "../", "Guide/target.html", "index.html"),
    ],
)
def test_links_in_html_are_urls(
    base_url: str,
    use_directory_urls: bool,
    prefix: str,
    page_path: str,
    home_path: str,
):
    """The site engine doesn't resolve `.md` paths if mknodes writes the HTML itself."""
    root = _create_root(base_url)
    root.ctx.links.use_directory_urls = use_directory_urls
    home = root.index_page
    target = root.nav["Guide"].nav["Target"]
    page = root.add_nav("Other").add_page("Src")
    timeline = mk.MkTimeline()
    timeline.add_item("Link", mk.MkLink(target, "timeline"))
    timeline.add_item("Header", mk.MkLink(target.get_items()[0], "header"))
    # Jinja text as Markdown and as HTML: every kind of output needs its own link.
    text = "{{ target | get_link('template') }}"
    template = mk.MkText(text, render_jinja=True, variables={"target": target})
    timeline.add_item("Template", template)
    page += template
    page += timeline
    page += mk.MkText("{{ link | to_html }}", render_jinja=True)
    page.get_items()[-1].variables["link"] = mk.MkLink(target, "filter", parent=page)
    page.template.announcement_bar = mk.MkLink(target, "bar")
    page.template.hero.content = mk.MkLink(home, "hero")
    output = DocBuilder().build(root)
    markdown = output.pages["Other/src.md"]
    assert "[template](../Guide/target.md)" in markdown
    for title in ("timeline", "template", "filter"):
        assert f'<a href="{prefix}{page_path}">{title}</a>' in markdown
    assert f'<a href="{prefix}{page_path}#some-head">header</a>' in markdown
    html = output.templates["Other/src.html"]
    assert f'<a href="{prefix}{page_path}">bar</a>' in html
    assert f'<a href="{prefix}{home_path}">hero</a>' in html


@pytest.mark.parametrize("engine", ["zensical", "mkdocs", "mdbook", "markdown", "sphinx"])
def test_links_in_html_for_engine(engine: str):
    renderer = get_writer(engine)(GeneratorSettings()).get_renderer()
    root = _create_root()
    target = root.nav["Guide"].nav["Target"]
    page = root.add_nav("Other").add_page("Src")
    page += mk.MkText("{{ link | to_html }}", render_jinja=True)
    page.get_items()[-1].variables["link"] = mk.MkLink(target, "html", parent=page)
    page.template.announcement_bar = mk.MkLink(target, "bar")
    output = DocBuilder(flavor=renderer).build(root)
    resolves = engine in {"zensical", "mdbook", "markdown"}
    url = "../Guide/target.md" if resolves else "../../Guide/target/"
    assert f'<a href="{url}">html</a>' in output.pages["Other/src.md"]
    assert '<a href="../../Guide/target/">bar</a>' in output.templates["Other/src.html"]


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


@pytest.mark.parametrize(
    ("base_url", "use_directory_urls", "prefix", "page_path", "home_path"),
    [
        ("https://x.org/", True, "https://x.org/", "Guide/target/", ""),
        ("https://x.org/", False, "https://x.org/", "Guide/target.html", "index.html"),
        ("", True, "../../", "Guide/target/", ""),
        ("", False, "../", "Guide/target.html", "index.html"),
    ],
)
def test_card_badge_and_get_url_filter_links(
    base_url: str,
    use_directory_urls: bool,
    prefix: str,
    page_path: str,
    home_path: str,
):
    root = _create_root(base_url)
    root.ctx.links.use_directory_urls = use_directory_urls
    home = root.index_page
    target = root.nav["Guide"].nav["Target"]
    page = root.add_nav("Other").add_page("Src")
    page += mk.MkCard("Target", "https://example.org/a.png", target=target)
    page += mk.MkCard("Home", "https://example.org/a.png", target=home)
    page += mk.MkBadge("docs", "target", target=target)
    page += mk.MkText(
        "[url-filter]({{ target | get_url }})", render_jinja=True, variables={"target": target}
    )
    page.template.announcement_bar = mk.MkText(
        '<a href="{{ target | get_url }}">bar</a>',
        render_jinja=True,
        variables={"target": target},
    )
    output = DocBuilder().build(root)
    markdown = output.pages["Other/src.md"]
    assert f'<a href="{prefix}{page_path}">' in markdown
    assert f'<a href="{prefix}{home_path}">' in markdown
    assert f"<body><a href='{prefix}{page_path}'>" in markdown
    assert f"[url-filter]({prefix}{page_path})" in markdown
    html = output.templates["Other/src.html"]
    assert f'<a href="{prefix}{page_path}">bar</a>' in html


@pytest.mark.parametrize("engine", ["zensical", "mkdocs", "mdbook", "markdown", "sphinx"])
def test_card_and_badge_links_for_engine(engine: str):
    renderer = get_writer(engine)(GeneratorSettings()).get_renderer()
    root = _create_root()
    target = root.nav["Guide"].nav["Target"]
    page = root.add_nav("Other").add_page("Src")
    page += mk.MkCard("Target", "https://example.org/a.png", target=target)
    page += mk.MkBadge("docs", "target", target=target)
    output = DocBuilder(flavor=renderer).build(root)
    markdown = output.pages["Other/src.md"]
    resolves = engine in {"zensical", "mdbook", "markdown"}
    url = "../Guide/target.md" if resolves else "../../Guide/target/"
    assert f'<a href="{url}">' in markdown
    if engine in {"zensical", "mkdocs"}:
        assert f"<body><a href='{url}'>" in markdown
    else:
        assert "](../Guide/target.md)" in markdown


@pytest.mark.parametrize("engine", ["zensical", "mkdocs"])
@pytest.mark.parametrize("base_url", ["", "https://x.org/"])
def test_get_url_filter_works_in_html(engine: str, base_url: str):
    renderer = get_writer(engine)(GeneratorSettings()).get_renderer()
    root = _create_root(base_url)
    page = root.add_nav("Other").add_page("Src")
    text = '<a href="{{ target | get_url }}">html</a> [text]({{ target | get_url }})'
    variables = {"target": root.nav["Guide"].nav["Target"]}
    page += mk.MkText(text, render_jinja=True, variables=variables)
    markdown = DocBuilder(flavor=renderer).build(root).pages["Other/src.md"]
    url = f"{base_url or '../../'}Guide/target/" if engine == "mkdocs" else "../Guide/target.md"
    assert f'<a href="{url}">html</a> [text]({url})' in markdown


HEADINGS = ["Same", "Same", "A :smile: b", "x <b>y</b> z", "`code` **bold**", "日本語", "[a](https://x.org) b", "Same 1", "Same", "Page"]  # fmt: skip


def _get_heading_ids(markdown: str, flavor: str) -> list[str]:
    """Return the ids which the Markdown processor gives the headings."""
    if flavor != "material":
        mkconvert = pytest.importorskip("mkconvert")
        options = mkconvert.MarkdownOptions.gfm(raw_html=True, heading_ids=True)
        html = mkconvert.to_html(markdown, options=options, parser="comrak")
        return [urllib.parse.unquote(i) for i in re.findall(r'<h\d[^>]* id="([^"]*)"', html)]
    return re.findall(
        r'<h\d id="([^"]*)"',
        python_markdown.markdown(
            markdown,
            extensions=["meta", "toc", "attr_list", "pymdownx.emoji", "pymdownx.superfences"],
        ),
    )


@pytest.mark.parametrize("flavor", ["material", "github"])
def test_links_to_headings(flavor: str):
    """Headings with the same text, HTML, icons, Markdown or without ASCII letters."""
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += mk.MkText("text\n\n## Same\n\n```\n## No heading\n```\n")
    page += mk.MkText("text", header="Same")
    headers = [mk.MkHeader(text) for text in HEADINGS]
    page += mk.MkContainer(headers[:2])
    for header in headers[2:]:
        page += header
    links = nav.add_page("Links")
    for header in headers:
        links += mk.MkLink(header, "link")
    pages = DocBuilder(flavor=flavor).build(nav).pages
    anchors = [urllib.parse.unquote(i) for i in re.findall(r"\.md#([^)]+)\)", pages["links.md"])]
    assert len(set(anchors)) == len(headers)
    assert anchors == _get_heading_ids(pages["page.md"], flavor)[-len(headers) :]


def test_heading_with_an_icon():
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += (header := mk.MkHeader("A :mdi-file: b: c :d"))
    assert nav.ctx.links.url_for_header(header).endswith("#a-b-c-d")


def test_link_to_heading_from_a_template_on_the_same_page():
    """Templates are not rendered to find the headings (the link may be in one)."""
    nav = mk.MkNav()
    page = nav.add_page("Page")
    header = mk.MkHeader("Same")
    template = "## Same\n\n{{ header | get_link('link') }}"
    page += mk.MkText(template, render_jinja=True, variables={"header": header})
    page += mk.MkHeader("Same")
    page += header
    assert "[link](./page.md#same_1)" in DocBuilder().build(nav).pages["page.md"]
