"""Regression tests for node bugs (basenodes / templatenodes / pages / navs / nodemods)."""

import pathlib

import pytest

import mknodes as mk
from mknodes.basenodes.mkshowcase import MkShowcase
from mknodes.navs import router
from mknodes.nodemods import modmanager, parallax
from mknodes.pages import metadata, pagetemplate
from mknodes.utils import inspecthelpers


def test_binary_image_file_path_is_relative():
    nav = mk.MkNav()
    page = nav.add_page("Home")
    image = mk.MkBinaryImage(b"x", "pic.png", parent=page)
    assert list(image.files) == ["pic.png"]


def test_page_inherits_nav_metadata_for_page_fields():
    nav = mk.MkNav("A", metadata={"hide": ["toc"], "status": "new", "foo": 1})
    page = nav.add_page("P")
    meta = page.resolved_metadata
    assert meta["hide"] == ["toc"]
    assert meta["status"] == "new"
    assert meta["foo"] == 1
    # the page's own values win
    page.metadata.status = "deprecated"
    assert page.resolved_metadata["status"] == "deprecated"


def test_metadata_parse_keeps_horizontal_rules_in_body():
    text = "---\ntitle: T\n---\nabove\n\n---\n\nbelow\n"
    meta, rest = metadata.Metadata.parse(text)
    assert meta["title"] == "T"
    assert rest == "above\n\n---\n\nbelow\n"


def test_metadata_parse_empty_front_matter():
    meta, rest = metadata.Metadata.parse("---\n---\nbody")
    assert dict(meta) == {}
    assert rest == "body"


def test_metadata_badges_with_classifier_type():
    node = mk.MkMetadataBadges("Development Status")
    assert isinstance(node.badge_content, list)


def test_pydeps_module_accepts_pathlike():
    path = pathlib.Path("src/mknodes")
    assert mk.MkPyDeps(path).module == path


@pytest.mark.parametrize(
    ("extends", "expected"),
    [("default.html", "default.html"), ("math", "math.html"), ("main", "main.html")],
)
def test_page_template_extends_suffix(extends: str, expected: str):
    assert pagetemplate.PageTemplate(extends=extends).extends == expected


def test_router_with_true_condition():
    nav = mk.MkNav()
    routes = router.Router()

    @routes.route_page("Page", condition=True)
    def _(page: mk.MkPage):
        page += "text"

    @routes.route_nav("Sub", condition=True)
    def _sub(nav: mk.MkNav):
        nav.add_page("Inner")

    routes.register_nodes(nav)
    assert ("Page",) in nav.nav
    assert ("Sub",) in nav.nav


def test_modmanager_add_mod():
    manager = modmanager.ModManager()
    mod = manager.add_mod("ParallaxEffect")
    assert isinstance(mod, parallax.ParallaxEffect)
    assert manager.mods == [mod]


def test_showcase_sets_card_parent():
    page = mk.MkPage()
    showcase = MkShowcase(parent=page)
    showcase.add_card("Title", image="https://example.org/x.png")
    assert showcase.get_children()[0].parent is showcase
    other = mk.MkCard("Other", image="https://example.org/y.png")
    showcase.append(other)
    assert other.parent is showcase


def test_iter_nodes_max_depth_applies_to_whole_tree():
    root = mk.MkContainer([mk.MkContainer([mk.MkContainer(["deep"])])])
    depths = [depth for depth, _ in root.iter_nodes(max_depth=1)]
    assert max(depths) == 1


def test_pformat_indents_by_depth():
    root = mk.MkContainer(["a"])
    lines = root.pformat().splitlines()
    assert lines[0] == repr(root)
    assert lines[1] == f"    {root.get_children()[0]!r}"


def test_diagram_connection_order_is_stable():
    connections = [("a", "b"), ("b", "c"), ("a", "c"), ("a", "b")]
    diagram = mk.MkDiagram(connections=connections)
    assert diagram.get_mermaid_code().splitlines()[-3:] == [
        "  a --> b",
        "  b --> c",
        "  a --> c",
    ]


def test_str2node_node_kwargs_and_page_metadata():
    from mknodes.navs import navparser

    page = navparser.str2node('-> MkCode("x = 1", language="bash")', name="P", hide=["toc"])
    assert isinstance(page, mk.MkPage)
    assert page.metadata.hide == ["toc"]
    code = page.get_children()[0]
    assert isinstance(code, mk.MkCode)
    assert code.language == "bash"


@pytest.mark.parametrize(
    ("spec", "expected"),
    [("-> MkText()", ""), ('-> MkText("a, b")', "a, b"), ("-> MkText", "")],
)
def test_str2node_arguments(spec: str, expected: str):
    from mknodes.navs import navparser

    page = navparser.str2node(spec, name="P")
    assert page.get_children()[0].to_markdown() == expected


def test_parse_text_index_page_relative_to_summary(tmp_path: pathlib.Path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "index.md").write_text("index text", encoding="utf-8")
    (tmp_path / "sub" / "page.md").write_text("page text", encoding="utf-8")
    summary = tmp_path / "SUMMARY.md"
    summary.write_text("* [Sub](sub/index.md)\n    * [Page](sub/page.md)\n", encoding="utf-8")
    nav = mk.MkNav()
    nav.parse.file(summary)
    sub = nav.nav["Sub"]
    assert "index text" in sub.index_page.to_markdown()


def test_parse_folder_is_sorted(tmp_path: pathlib.Path):
    for name in ["c.md", "a.md", "b.md"]:
        (tmp_path / name).write_text(name, encoding="utf-8")
    nav = mk.MkNav()
    nav.parse.folder(tmp_path)
    assert [p.path for p in nav.nav.get_pages()] == ["a.md", "b.md", "c.md"]


def test_cli_nav_nested_leaf_documents_its_command(tmp_path: pathlib.Path, monkeypatch):
    (tmp_path / "nestedcli.py").write_text(
        "import typer\n"
        "cli = typer.Typer(help='Root.')\n"
        "grp = typer.Typer(help='Group.')\n"
        "cli.add_typer(grp, name='grp')\n"
        "@grp.command()\n"
        "def leaf():\n"
        "    '''Leaf command.'''\n"
        "@grp.command()\n"
        "def other():\n"
        "    '''Other command.'''\n"
        "@cli.command()\n"
        "def top():\n"
        "    '''Top command.'''\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    nav = mk.MkCliNav("nestedcli:cli")
    children = nav.get_children()
    subnav = next(c for c in children if isinstance(c, mk.MkCliNav))
    leaf = next(c for c in subnav.get_children() if c.title == "leaf")
    doc = leaf.get_children()[0]
    assert doc.info.description == "Leaf command."


def test_template_table_rerenders_after_attribute_change():
    table = mk.MkClassTable([mk.MkText])
    assert "MkCode" not in table.to_markdown()
    table.klasses = [mk.MkCode, mk.MkTable]
    md = table.to_markdown()
    assert "MkCode" in md
    assert "MkTable" in md


def test_metadata_search_fields_use_material_search_key():
    meta = metadata.Metadata(search_boost=2.5)
    assert meta.search_boost == 2.5  # noqa: PLR2004
    meta.exclude_from_search = True
    assert meta["search"] == {"boost": 2.5, "exclude": True}
    assert "search_boost" not in str(meta)
    assert "exclude_from_search" not in str(meta)
    meta.search_boost = None
    assert meta["search"] == {"exclude": True}


@pytest.mark.parametrize("table_cls", [mk.MkTable, mk.MkHtmlTable])
def test_table_append_adds_a_row(table_cls):
    """Regression: += / append added to a temporary list, the item was lost."""
    table = table_cls(data={"A": ["1"], "B": ["2"]})
    table += ["3", "4"]
    table.append({"A": "5", "B": "6"})
    assert [len(cells) for cells in table.data.values()] == [3, 3]
    with pytest.raises(TypeError, match="takes rows"):
        table.append("not a row")


def test_definition_list_append_keeps_the_item():
    """Regression: += / append added to a temporary list, the item was lost."""
    deflist = mk.MkDefinitionList(data=["first"])
    deflist += "second"
    assert list(deflist.data) == ["0", "1"]
    assert "second" in deflist.to_markdown()
    named = mk.MkDefinitionList(data={"1": "one"})
    named.append("two")
    assert len(named.get_items()) == 2  # noqa: PLR2004


def _click_cli():
    import click

    @click.group()
    def cli():
        """Tool."""

    @cli.command()
    @click.option("--token", required=True, envvar="TOOL_TOKEN", help="The token.")
    @click.option("--internal", hidden=True, help="Hidden option.")
    def run(token, internal):
        """Run it."""

    @cli.command(hidden=True)
    def secret():
        """Hidden command."""

    return cli


def test_cli_doc_param_details():
    markdown = mk.MkCliDoc(_click_cli(), prog_name="run").to_markdown()
    assert "**REQUIRED**" in markdown
    assert '"**REQUIRED**"' not in markdown
    assert "Environment variable: `TOOL_TOKEN`" in markdown


def test_cli_doc_hides_hidden_params_and_commands():
    cli = _click_cli()
    markdown = mk.MkCliDoc(cli, show_subcommands=True).to_markdown()
    assert "--token" in markdown
    assert "--internal" not in markdown
    assert "secret" not in markdown
    markdown = mk.MkCliDoc(cli, show_subcommands=True, show_hidden=True).to_markdown()
    assert "--internal" in markdown
    assert "secret" in markdown


def test_cli_doc_dynamic_default():
    import click

    @click.command()
    @click.option("--now", default=lambda: "today", help="Date.")
    def cmd(now):
        """Command."""

    markdown = mk.MkCliDoc(cmd).to_markdown()
    assert "**Default:** (dynamic)" in markdown
    assert "<function" not in markdown


@pytest.mark.parametrize(
    ("source", "body", "offset"),
    [
        ("def f(a):\n    x = 1\n\n    return x\n", "    x = 1\n\n    return x", 1),
        ("@a(\n  1)\nasync def f(\n    a: int = 1,\n) -> int:  # x\n    pass\n", "    pass", 5),
        ("    def f(self):\n        '''Doc\nstring'''\n", "        '''Doc\nstring'''", 1),
        ("def f():\n    # one\n\n    # two\n    pass", "    # one\n\n    # two\n    pass", 1),
        ("def f(): return 1\n", "return 1", 0),
        ("class A:\n    @b\n    def c(self): ...\n", "    @b\n    def c(self): ...", 1),
    ],
)
def test_extract_body(source: str, body: str, offset: int):
    assert inspecthelpers.extract_body(source) == (body, offset)


def test_code_of_body():
    import textwrap

    node = mk.MkCode.for_object(textwrap.indent, extract_body=True)
    full = mk.MkCode.for_object(textwrap.indent)
    lines = node.get_text().splitlines()
    assert lines[0].startswith('"""Adds')
    assert len(lines) == len(full.get_text().splitlines()) - 1
    assert node.linenums == full.linenums + 1
