"""Index pages from templates."""

import jinja2
import jinjarope
import pytest

import mknodes as mk
from mknodes.build import DocBuilder
from mknodes.info import contexts
from mknodes.pages.mktemplatepage import MkTemplatePage


TEMPLATES = {
    "text.jinja": "Only text",
    "empty.jinja": "{# nothing #}\n",
    "node.jinja": "{{ 'a' | MkHeader }}",
}


@pytest.fixture
def nav() -> mk.MkNav:
    ctx = contexts.ProjectContext()
    ctx.env_config = jinjarope.EnvConfig(loader=jinja2.DictLoader(TEMPLATES))
    return mk.MkNav(context=ctx)


@pytest.mark.parametrize(
    ("template", "included"), [("text.jinja", True), ("node.jinja", True), ("empty.jinja", False)]
)
def test_index_page_from_a_template(nav: mk.MkNav, template: str, included: bool):
    """A template doesn't have to create nodes. Empty index pages are left out."""
    home = nav.add_page("Home", is_index=True)
    section = nav.add_nav("Section")
    section.index_page = MkTemplatePage(template_path=template, title="Start")
    section.add_page("Page").append("text")
    home += mk.MkLink(section, "link")
    output = DocBuilder().build(nav)
    assert ("Section/index.md" in output.pages) is included
    targets = [item.target for item in output.nav[1].children]
    assert targets == ["Section/index.md"] * included + ["Section/page.md"]
    assert f"[link]({targets[0]})" in output.pages["index.md"]


def test_module_page_with_own_template(nav: mk.MkNav):
    nav.add_doc(
        "json", section_name="API", class_template="text.jinja", module_template="text.jinja"
    )
    output = DocBuilder().build(nav)
    assert "Only text" in output.pages["API/index.md"]
    assert output.nav[0].children[0].target == "API/index.md"
