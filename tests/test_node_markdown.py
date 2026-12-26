"""Markdown of nodes with several / nested children, badges and install guides."""

import argparse
from html import escape, unescape
from typing import TYPE_CHECKING

import markdown
import pytest

import mknodes as mk
from mknodes.basenodes.mkfootnotes import MkFootNote
from mknodes.build import DocBuilder
from mknodes.info import contexts
from mknodes.rendering.mdbook import MdbookRenderer


if TYPE_CHECKING:
    import pathlib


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


@pytest.mark.parametrize(
    ("text", "html"),
    [
        ("<class 'int'>, <T> & </b>", "&lt;class 'int'&gt;, &lt;T&gt; &amp; &lt;/b&gt;"),
        ("`<T>` <T>", "<code>&lt;T&gt;</code> &lt;T&gt;"),
        ("```\n<T>\n```\n\n<U>", "<code>&lt;T&gt;\n</code></pre>\n<p>&lt;U&gt;</p>"),
        ("Code:\n\n    <T>\n\n    <U>\n\n<V>", "<code>&lt;T&gt;\n\n&lt;U&gt;\n</code>"),
        ("!!! note\n\n    <T>", "<p>&lt;T&gt;</p>"),
        ("a < b, **c**", "a &lt; b, <strong>c</strong>"),
        ("<https://x.org/a>", '<a href="https://x.org/a">https://x.org/a</a>'),
        ("[a](<b c>)", '<a href="b c">a</a>'),
    ],
)
def test_speech_bubble_shows_tags_in_plain_text(text: str, html: str):
    extensions = ["admonition", "fenced_code", "md_in_html"]
    assert html in markdown.markdown(mk.MkSpeechBubble(text).to_markdown(), extensions=extensions)


@pytest.mark.parametrize("text", ["<class 'int'>", "`<T>` & <https://x.org>", "a\n\n    <T>"])
def test_html_table_shows_plain_text(text: str):
    table = mk.MkHtmlTable({"A": [text]})
    assert f"<td>\n{escape(text, quote=False)}\n</td>" in table.to_html()


def test_html_table_keeps_code_blocks_of_text():
    markdown = mk.MkHtmlTable({"A": ["<T>\n\n```\n<T>\n```"]}).to_markdown()
    assert "&lt;T&gt;\n\n```\n<T>\n```" in markdown


def test_tags_of_nodes_are_not_escaped(tmp_path: pathlib.Path):
    path = tmp_path / "a.md"
    path.write_text("<u>z</u>", "utf-8")
    nodes = [
        mk.MkInclude(str(path)),
        mk.MkHtmlBlock("<b>x</b>"),
        mk.MkText("{{ '<i>y</i>' }}", render_jinja=True),
    ]
    for node in (mk.MkSpeechBubble(nodes), mk.MkHtmlTable({"A": nodes})):
        assert "<b>x</b>" in node.to_markdown()
        assert "<i>y</i>" in node.to_markdown()
        assert "<u>z</u>" in node.to_markdown()


def test_commented_code_shows_tags():
    node = mk.MkCommentedCode("# returns <T>\nx = 1 < 2")
    assert "returns &lt;T&gt;" in node.to_html()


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


def test_badge_keeps_zero():
    assert mk.MkBadge("foo", 0).get_data() == mk.MkBadge("foo", "0").get_data()
    assert "foo-0-" in mk.MkBadge(("foo", 0)).to_markdown(flavor="github")


def test_definition_list_with_several_entries():
    node = mk.MkDefinitionList({"A": "one", "B": ["two", "three"], "C": "four"})
    html = "".join(node.to_html().split())
    assert html == (
        "<dl><dt>A</dt><dd>one</dd><dt>B</dt><dd><p>two</p><p>three</p></dd>"
        "<dt>C</dt><dd>four</dd></dl>"
    )


@pytest.mark.parametrize(("ordered", "tag"), [(False, "ul"), (True, "ol")])
def test_list_items_with_blocks(ordered: bool, tag: str):
    def convert(*items: object) -> str:
        node = mk.MkContainer([mk.MkList(list(items), ordered=ordered)])
        return "".join(node.to_html().split("\n"))

    admonition = (
        '<div class="admonition info"><p class="admonition-title">Info</p><p>Nested!</p></div>'
    )
    html = convert("first", mk.MkAdmonition("Nested!"), "last")
    assert html == (
        f"<{tag}><li><p>first</p></li><li>{admonition}</li><li><p>last</p></li></{tag}>"
    )
    html = convert(mk.MkCode("x\n\ny", language="text", linenums=None), "last")
    assert "<pre>" in html
    assert html.endswith(f"</code></pre></div></li><li><p>last</p></li></{tag}>")
    html = convert(mk.MkContainer(["Step:", mk.MkAdmonition("Nested!")]), mk.MkList(["a", "b"]))
    assert html == (
        f"<{tag}><li><p>Step:</p>{admonition}</li><li><ul><li>a</li><li>b</li></ul></li></{tag}>"
    )


def test_list_items_without_blocks_stay_together():
    assert mk.MkList(["a", "b\nc", "d"]).to_markdown() == "  * a\n  * b\n    c\n  * d\n"
    node = mk.MkList([mk.MkAdmonition("Nested!"), "b"])  # CommonMark needs another layout
    assert node.to_markdown(flavor="github") == "  * > [!NOTE]\n    > Nested!\n  * b\n"


def test_compact_admonition_content_is_markdown():
    node = mk.MkCompactAdmonition("Some **bold** text, `a < b` and <T>")
    html = node.to_html()
    assert "<p>Some <strong>bold</strong> text, <code>a &lt; b</code> and &lt;T&gt;</p>" in html
    node = mk.MkCompactAdmonition(mk.MkSpeechBubble("hi *you*"))
    assert '<div class="speech bottom">\n<p>hi <em>you</em></p>\n</div>' in node.to_html()
    css = [i.filename for i in mk.MkContainer([node]).get_content().resources.css]
    assert len(css) == 2  # noqa: PLR2004
    assert node.get_text() is node.get_items()[0]
    assert "> hi *you*" in node.to_markdown(flavor="github")


@pytest.mark.parametrize("flavor", ["material", "github", "mdbook", "myst", "admonish"])
def test_compact_admonition_with_several_items(flavor: str):
    renderer = MdbookRenderer(admonish=True) if flavor == "admonish" else flavor
    node = mk.MkCompactAdmonition("first")
    node += "second"
    text = node.to_markdown(flavor=renderer)
    assert "first" in text
    assert "second" in text


@pytest.mark.parametrize("flavor", ["material", "github"])
def test_html_block_with_attributes(flavor: str):
    attributes = {"class": "foo bar", "title": 'a: "b"', "data-x": 1, "attrs": {"id": "y"}}
    node = mk.MkHtmlBlock("**x**", attributes=attributes, markdown_mode="block")
    html = node.to_html(flavor=flavor)
    assert "<strong>x</strong>" in html
    tag = html[: html.index(">")]
    assert 'class="foo bar"' in tag
    assert 'title="a: &quot;b&quot;"' in tag
    assert 'data-x="1"' in tag
    assert 'id="y"' in tag


@pytest.mark.parametrize(
    ("node", "start"),
    [
        (mk.MkText("Hello **you**"), '<p class="wide">Hello <strong>you'),
        (mk.MkText("a\n\nb"), '<div class="wide">\n<p>a</p>\n<p>b</p>'),
        (mk.MkHeader("Head"), '<h2 class="wide" id="head">'),
        (mk.MkLink("https://a.b", "x"), '<p><a class="wide" href="https://a.b">'),
        (mk.MkImage("x.png"), '<p><img alt="" class="wide" src="x.png">'),
        (mk.MkImage("x.png", caption="Foo"), '<div class="wide">\n<figure>'),
        (mk.MkTable({"a": ["1"]}), '<div class="wide">\n<table>\n<thead>'),
        (mk.MkContainer([mk.MkList(["a"])]), '<div class="wide">\n<ul>\n<li>a</li>'),
        (mk.MkTabbed({"Tab": "x"}), '<div class="wide">\n<div class="tabbed-set"'),
        (mk.MkDetailsBlock("x", title="T"), '<div class="wide">\n<details'),
        (mk.MkSpeechBubble("x"), '<div class="wide">\n<div class="speech bottom">\n<p>x</p>'),
        (mk.MkBadge("a", "b"), '<span class="wide">'),
        (mk.MkList(["a"]), '<ul class="wide"><li>a</li></ul>'),
    ],
    ids=lambda x: type(x).__name__ if isinstance(x, mk.MkNode) else "",
)
def test_css_classes(node: mk.MkNode, start: str):
    node.add_css_class("wide")
    html = node.to_html()
    assert html.startswith(start) or (isinstance(node, mk.MkBadge) and start in html)
    assert "{:" not in html
    assert "wide" not in node.to_markdown(flavor="github")


def test_css_class_of_text_in_table_cell():
    text = mk.MkText("x")
    text.add_css_class("wide")
    assert '<td class="wide">x</td>' in mk.MkTable({"a": [text]}).to_html()


def test_css_classes_of_list_on_page():
    node = mk.MkList(["a", "b"])
    node.add_css_class("wide")
    html = mk.MkContainer([node]).to_html()
    assert html.startswith('<div class="wide">\n<ul>\n<li>a</li>')


def test_effect_in_template():
    text = "{{ 'text' | MkText | apply_mod('ParallaxEffect') }}"
    html = mk.MkText(text, render_jinja=True).to_html()
    assert html.startswith('<p class="parallax_')
    assert "{:" not in html


@pytest.mark.parametrize(("optional", "label"), [(True, "no"), (False, "yes"), (None, None)])
def test_config_setting(optional: bool | None, label: str | None):
    node = mk.MkConfigSetting("path", "Some *text*", setting={"a": 1}, optional=optional)
    html = node.to_html()
    assert "<dt><strong><code>path</code></strong></dt>" in html
    assert "<p>Some <em>text</em></p>" in html
    assert (f"Required: <code>{label}</code>" in html) is (label is not None)
    assert ("Required" in html) is (label is not None)
    assert "def_list" in node.get_content().resources.markdown_extensions


@pytest.mark.parametrize("flavor", ["github", "myst", "mdbook"])
def test_image_outside_of_material(flavor: str):
    image = mk.MkImage(
        "http://a/x.png", target="http://b", title="My <T>", width=20, align="right", lazy=True
    )
    html = image.to_html(flavor=flavor)
    assert '<a href="http://b"><picture>' in html
    tag = '<img alt="My &lt;T&gt;" src="http://a/x.png" title="My &lt;T&gt;" width="20"'
    assert f'{tag} align="right" loading="lazy">' in html
    html = mk.MkImage("x.png", caption="Foo", path_dark_mode="d.png").to_html(flavor=flavor)
    assert '<img alt="Foo" src="x.png">' in html
    assert 'media="(prefers-color-scheme: dark)" srcset="d.png">' in html


def test_image_links_to_page():
    root = mk.MkNav()
    target = root.add_page("Target")
    page = root.add_nav("Section").add_page("Page")
    page += mk.MkImage("http://a/x.png", target=target)
    markdown = DocBuilder(flavor="github").build(root).pages["Section/page.md"]
    assert "</picture>](../target.md)" in markdown


def test_shields_have_links_outside_of_material():
    node = mk.MkShields(["version", "status"], user="acme", project="demo")
    html = node.to_html(flavor="github")
    assert html.count('<a href="https://pypi.org/project/demo/"><picture>') == 2  # noqa: PLR2004
    assert html.count("<p>") == 1


def test_size_of_card():
    html = mk.MkCard("Title", "x.png", size=300).to_html()
    assert 'style="width:300px;height:300px"' in html


def test_include_without_front_matter(tmp_path: pathlib.Path):
    text = "---\ntitle: Foo\n---\n# Hi\n"
    for name in ("page.md", "page.txt"):
        (tmp_path / name).write_text(text, newline="\n")
    assert mk.MkInclude(str(tmp_path / "page.md")).to_markdown() == "# Hi\n"
    assert mk.MkInclude(tmp_path / "page.txt").to_markdown() == text
    (tmp_path / "windows.md").write_bytes(text.replace("\n", "\r\n").encode())
    assert mk.MkInclude(str(tmp_path / "windows.md")).to_markdown() == "# Hi\r\n"
    assert mk.MkPage.from_file(tmp_path / "windows.md").metadata.title == "Foo"


def test_cli_doc_of_positional_argument():
    parser = argparse.ArgumentParser("tool")
    parser.add_argument("name", help="Name of the file")
    markdown = mk.MkCliDoc(parser).to_markdown()
    assert "\n### name\n\n" in markdown
    assert "\n### `--help`, `-h`\n" in markdown


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("a.py", "a.py"),
        (r"C:\dir\new", r"C:\dir\new"),
        ("it's", "it's"),
        ("""it's "x".""", "it's 'x'."),
        ('say "x"', 'say "x"'),
    ],
)
def test_code_title(title: str, expected: str):
    html = unescape(mk.MkCode("x", title=title).to_html())
    assert f'<span class="filename">{expected}</span>' in html


def test_commented_code_keeps_comments_and_line_numbers():
    code = "# one\n\na = 1\n\nb = 2\n\n#two\nc = 3\n"
    sections = list(mk.MkCommentedCode(code, linenums=1).iter_code_sections())
    assert [(i.typ, i.code, i.start_line) for i in sections] == [
        ("comment", "one", None),
        ("code", "a = 1\n\nb = 2", 3),
        ("comment", "two", None),
        ("code", "c = 3", 8),
    ]


@pytest.mark.parametrize(
    ("kwargs", "lines"),
    [
        ({"include_patterns": "*.py"}, ["├── sub", "│   ╰── b.py", "╰── a.py"]),
        ({"exclude_patterns": ["*.py", "s?b"]}, ["├── a.pyc", "╰── c++.txt"]),
        (
            {"exclude_patterns": "c++.txt", "style": "ascii"},
            ["|-- sub", "|   +-- b.py", "|-- a.py", "+-- a.pyc"],
        ),
        ({"include_patterns": "b*", "style": ("| ", "> ", "L ")}, ["L sub", "    L b.py"]),
    ],
)
def test_tree_view_of_folder(tmp_path: pathlib.Path, kwargs: dict, lines: list[str]):
    (tmp_path / "sub").mkdir()
    for name in ("a.py", "a.pyc", "c++.txt", "sub/b.py"):
        (tmp_path / name).touch()
    node = mk.MkTreeView(str(tmp_path), show_size=False, show_icons=False, **kwargs)
    assert node.get_text().splitlines() == [tmp_path.name, *lines]
    text = mk.MkTreeView(str(tmp_path), include_patterns="b*").get_text()
    assert text.endswith(" b.py (0 Bytes)")


@pytest.mark.parametrize("flavor", ["github", "myst", "mdbook"])
def test_annotations_of_tabs(flavor: str):
    tab = mk.MkTab("Some text (1)", title="Tab")
    tab.annotations[1] = "The annotation"
    for node in (tab, mk.MkTabbed([tab])):
        markdown = node.to_markdown(flavor=flavor)
        assert markdown.count("Some text (1)\n\n1.  The annotation") == 1


def test_search_exclusion_of_header():
    header = mk.MkHeader("Head", exclude_from_search=True)
    assert header.to_markdown() == "## Head { data-search-exclude }"
    for flavor in ("github", "myst", "mdbook"):
        assert header.to_markdown(flavor=flavor) == "## Head"
