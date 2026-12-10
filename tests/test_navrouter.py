"""Decorator routing (`nav.route`): pages, navs, generic routes, links, async functions."""

import mknodes as mk


def _titles(nav: mk.MkNav) -> list[str]:
    return [item.title for item in nav.nav.get_all_items() if not isinstance(item, mk.MkLink)]


def test_route_page_with_metadata():
    nav = mk.MkNav()

    @nav.route.page("Routed", icon="wrench", hide="toc")
    def _(page: mk.MkPage):
        page += "content"

    page = nav.nav[("Routed",)]
    assert isinstance(page, mk.MkPage)
    assert page.metadata.icon == "material/wrench"
    assert page.metadata.hide == ["toc"]
    assert page.created_by is _
    assert "content" in page.to_markdown()


def test_route_page_returning_new_page():
    nav = mk.MkNav()
    replacement = mk.MkPage("Other")

    @nav.route.page("Routed")
    def _(page: mk.MkPage):
        return replacement

    assert nav.nav[("Routed",)] is replacement
    assert replacement.parent is nav


def test_route_nav_and_async_functions():
    nav = mk.MkNav()

    @nav.route.nav("Section")
    async def _section(section: mk.MkNav):
        section.add_page("Inner")

    @nav.route.page("Async page")
    async def _page(page: mk.MkPage):
        page += "async"

    section = nav.nav[("Section",)]
    assert isinstance(section, mk.MkNav)
    assert [p.title for p in section.nav.get_pages()] == ["Inner"]
    assert "async" in nav.nav[("Async page",)].to_markdown()


def test_generic_route_and_declaration_order():
    nav = mk.MkNav()

    @nav.route("B")
    def _b():
        return mk.MkPage("B")

    @nav.route.page("A")
    def _a(page: mk.MkPage):
        pass

    @nav.route("C")
    def _c():
        sub = mk.MkNav("C")
        sub.add_page("C index", is_index=True)
        return sub

    assert _titles(nav) == ["B", "A", "C"]
    assert nav.nav[("C",)].index_page.created_by is _c


def test_route_link():
    nav = mk.MkNav()
    nav.route.link("Docs", url="https://example.org", title="Docs")
    links = nav.nav.links
    assert [link.target for link in links] == ["https://example.org"]
