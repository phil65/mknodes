"""LinkProvider class to get links from a central registry."""

# Lazy on Python 3.15+ (PEP 810; a no-op before): griffe is only used inside functions.
__lazy_modules__ = ["griffe"]

from importlib import metadata
import posixpath
import re
import sys
import types
from typing import TYPE_CHECKING
import urllib.parse

import griffe

from mknodes import paths
from mknodes.info import packageregistry
from mknodes.utils import helpers, inventorymanager, linkreplacer, log


logger = log.get_logger(__name__)

HEADING_RE = re.compile(r" {0,3}#{1,6}[ \t]+(.+?)[ \t#]*$")

if TYPE_CHECKING:
    from collections.abc import Sequence
    import os

    import mknodes as mk

    LinkableType = str | mk.MkPage | mk.MkNav | mk.MkHeader | types.ModuleType | type
    """A type which can get linked by the LinkProvider."""


def homepage_for_distro(dist_name: str) -> str | None:
    """Return a link for given distribution from metadata.

    Used if no better link was found.

    Args:
        dist_name: Name of the distribution to get a link for
    """
    if dist_name in sys.stdlib_module_names:
        return None
    try:
        dist = packageregistry.get_info(dist_name)
    except metadata.PackageNotFoundError:
        logger.debug("Could not get package info for %s", dist_name)
        return None
    else:
        return dist.homepage


def linked(identifier: str, title: str | None = None) -> str:
    """Create a markdown link.

    Args:
        identifier: Target url
        title: Title to show as label
    """
    url = identifier if helpers.is_url(identifier) else _page_path(identifier)
    return f"[{title or identifier}]({url})"


def find_page(nav: mk.MkNav) -> mk.MkPage | None:
    """Return the page to show for a nav: its index page, else the first page below it."""
    import mknodes as mk

    items = nav.get_children()  # (an `MkDoc` creates its pages now)
    if nav.index_page:  # an index page without content doesn't get built
        return nav.index_page
    for item in items:
        match item:
            case mk.MkNav():
                if (page := find_page(item)) is not None:  # (pages without content are falsy)
                    return page
            case mk.MkPage() if item.resolved_metadata.inclusion_level is not False:
                return item
    return None


def _get_headings(page: mk.MkPage, header: mk.MkHeader) -> list[str]:
    """Return the headings of a page up to the given one (their ids depend on each other).

    Headings created by templates are not included: rendering them here could end in an
    endless recursion (the link may be in one).

    Returns:
        The Markdown text of the headings, empty if the header wasn't found
    """
    import mknodes as mk
    from mknodes import rendering
    from mknodes.build import refcheck
    from mknodes.jinja.rendercache import TemplateRenderMixin
    from mknodes.navs.folderpages import MkFileText

    headings: list[str] = []

    def add_text(text: str) -> None:
        lines = text.split("\n")
        for lineno, _line in refcheck.iter_markdown_lines(text):
            if match := HEADING_RE.match(lines[lineno - 1]):
                headings.append(match[1])

    def walk(node: mk.MkNode) -> bool:
        if isinstance(node.header, str) and node.header:
            headings.append(node.header.lstrip("# "))
        match node:
            case mk.MkHeader():
                headings.append(node.get_text())
                return node is header
            case mk.MkText() if type(node) in {mk.MkText, MkFileText} and not node.render_jinja:
                add_text(node._text)
                return False
            case TemplateRenderMixin():
                return False
            case _:
                return any(walk(child) for child in node.get_children())

    if not walk(page):
        return []
    if page.metadata.title and rendering.current().shows_title:
        match page.get_children()[0]:
            case mk.MkHeader(level=1):
                pass
            case mk.MkText() as node if node._text.lstrip().startswith("# "):
                pass
            case _:
                headings.insert(0, page.metadata.title)
    return headings


def _page_path(target: str) -> str:
    """Return the link for a page name / path: `page` -> `page.md`, `page#a` -> `page.md#a`.

    Targets with a scheme (`mailto:`), anchors of the same page, folders and `.md` /
    `.html` paths are used as they are.
    """
    path, sep, anchor = target.partition("#")
    if not path or path.endswith((".md", ".html", "/")) or urllib.parse.urlsplit(path).scheme:
        return target
    return f"{path}.md{sep}{anchor}"


class LinkProvider:
    def __init__(
        self,
        base_url: str = "",
        use_directory_urls: bool = True,
        include_stdlib: bool = False,
    ) -> None:
        """Constructor.

        Args:
            base_url: Base URL of the website (a missing trailing slash gets added)
            use_directory_urls: Use directory-style URLS
            include_stdlib: Load the stdlib inventory file on init
        """
        self.inv_manager = inventorymanager.InventoryManager()
        self.base_url = f"{base_url.rstrip('/')}/" if base_url else ""
        self.excludes: set[str] = set()
        self.use_directory_urls = use_directory_urls
        self.object_pages: dict[str, mk.MkPage] = {}
        """Dotted path of a class / module -> page documenting it (filled by MkDoc)."""
        if include_stdlib:
            self.add_inv_file(
                paths.RESOURCES / "python_objects.inv",
                base_url="https://docs.python.org/3/",
            )

    def set_excludes(self, excludes: Sequence[str]) -> None:
        """Set terms which should not get picked up by the linkprovider.

        That way handling of linking can be done by Markdown extensions.

        Args:
            excludes: list of terms to exclude from linking
        """
        self.excludes.update(excludes)

    def register_object_page(self, dotted_path: str, page: mk.MkPage) -> None:
        """Register the page documenting given class / module.

        Links to the object then point to that page instead of an external URL.

        Args:
            dotted_path: Dotted path of the object (`module.path.ClassName`)
            page: The page documenting the object
        """
        self.object_pages[dotted_path] = page

    def page_link_for(self, dotted_path: str, from_page: mk.MkPage | None = None) -> str | None:
        """Return a link to the registered page for given dotted path, if any.

        Relative to `from_page` (as a `.md` path the site engine resolves) if given,
        otherwise the final URL of the page.

        Args:
            dotted_path: Dotted path of the object
            from_page: The page the link will be placed on
        """
        if (page := self.object_pages.get(dotted_path)) is None:
            return None
        return self.url_for_page(page, from_page)

    def add_inv_file(self, path: str | os.PathLike[str], base_url: str | None = None) -> None:
        """Add an inventory file to the inventory manager.

        Args:
            path: Path or URL to the inventory file
            base_url: Base URL (required when inventory file is local)
        """
        self.inv_manager.add_inv_file(path, base_url=base_url)

    def url_for_module(
        self,
        mod: types.ModuleType | str | griffe.Module,
        fallback_to_homepage: bool = True,
        from_page: mk.MkPage | None = None,
    ) -> str | None:
        """Return a url for given module.

        Args:
            mod: Module to get a url for
            fallback_to_homepage: Whether to get a link from Metadata if no other found
            from_page: Page the link is for (to create relative links to own pages)
        """
        match mod:
            case types.ModuleType():
                dotted_path = mod.__name__
            case str():
                dotted_path = mod
            case griffe.Module():
                dotted_path = mod.canonical_path
        if url := self.page_link_for(dotted_path, from_page):
            return url
        if dotted_path in self.inv_manager:
            return self.inv_manager[dotted_path]
        module = dotted_path.split(".")[0]
        return homepage_for_distro(module) if fallback_to_homepage else None

    def link_for_module(
        self,
        mod: types.ModuleType | str | griffe.Module,
        from_page: mk.MkPage | None = None,
    ) -> str:
        """Return a markdown link for given module.

        Args:
            mod: Module to get a link for
            from_page: Page the link is for (to create relative links to own pages)
        """
        match mod:
            case types.ModuleType():
                dotted_path = mod.__name__
            case str():
                dotted_path = mod
            case griffe.Module():
                dotted_path = mod.canonical_path
        fallback = dotted_path not in self.excludes
        if url := self.url_for_module(mod, fallback_to_homepage=fallback, from_page=from_page):
            return linked(url, dotted_path)
        return linked(dotted_path)

    def url_for_klass(
        self,
        kls: type | str | griffe.Class,
        fallback_to_homepage: bool = True,
        from_page: mk.MkPage | None = None,
    ) -> str | None:
        """Return a url for given class.

        Args:
            kls: Klass to get a url for
            fallback_to_homepage: Whether to get a link from Metadata if no other found
            from_page: Page the link is for (to create relative links to own pages)
        """
        match kls:
            case type():
                module_path = kls.__module__
                qual_name = kls.__qualname__.split("[")[0]  # to split off generics part
                module = module_path.split(".")[0]
                is_builtin = module_path == "builtins"
                dotted_path = qual_name if is_builtin else f"{module_path}.{qual_name}"
            case griffe.Class():
                dotted_path = kls.canonical_path
                module = dotted_path.split(".")[0]
            case str():
                dotted_path = kls
                module = dotted_path.split(".")[0]
        if url := self.page_link_for(dotted_path, from_page):
            return url
        if dotted_path in self.inv_manager:
            return self.inv_manager[dotted_path]
        return homepage_for_distro(module) if fallback_to_homepage else None

    def link_for_klass(
        self,
        kls: type | str | griffe.Class,
        from_page: mk.MkPage | None = None,
    ) -> str:
        """Return a markdown link for given class.

        Args:
            kls: Klass to get a link for
            from_page: Page the link is for (to create relative links to own pages)
        """
        match kls:
            case type():
                qual_name = kls.__qualname__.split("[")[0]  # to split off generics part
            case griffe.Class():
                prefix = f"{kls.module.canonical_path}."
                qual_name = kls.canonical_path.removeprefix(prefix)
            case str():
                qual_name = kls
        fallback = qual_name not in self.excludes
        if url := self.url_for_klass(kls, fallback_to_homepage=fallback, from_page=from_page):
            return linked(url, qual_name)
        return linked(qual_name)

    def url_for_nav(self, nav: mk.MkNav, from_page: mk.MkPage | None = None) -> str:
        """Return the URL of the index page of given MkNav (else of its first page).

        Returns an empty string for a nav without pages.

        Args:
            nav: The Nav to link to
            from_page: The page the link will be placed on (see `url_for_page`)
        """
        page = find_page(nav)
        return self.url_for_page(page, from_page) if page is not None else ""

    def url_for_page(self, page: mk.MkPage, from_page: mk.MkPage | None = None) -> str:
        """Return the URL for given MkPage.

        Relative to `from_page` (as a `.md` path the site engine resolves) if given,
        otherwise the final URL of the page. Links which the engine doesn't resolve
        (`rendering.needs_page_urls()`) also get the URL, relative without a base URL.

        Args:
            page: The Page to link to
            from_page: The page the link will be placed on (as a Markdown link)
        """
        from mknodes import rendering

        if from_page is not None and rendering.needs_page_urls():
            if not self.base_url:
                return self._relative_url(self._site_path(page), self._site_path(from_page))
        elif from_page is not None:
            start = posixpath.dirname(from_page.resolved_file_path)
            path = posixpath.relpath(page.resolved_file_path, start or ".")
            # always include a folder part, bare `file.md` links get rewritten by link replacers
            return linkreplacer.quote_path(path if "/" in path else f"./{path}")
        return f"{self.base_url}{self._site_path(page)}" or "./"

    def _site_path(self, page: mk.MkPage) -> str:
        """Return the path of a page on the website (empty for the start page)."""
        stem = linkreplacer.quote_path(page.resolved_file_path.removesuffix(".md"))
        if not self.use_directory_urls:
            return f"{stem}.html"
        # Index pages are served at their folder (`Section/index.md` -> `Section/`).
        folder, _, name = stem.rpartition("/")
        if name in {"index", "README"}:
            return f"{folder}/" if folder else ""
        return f"{stem}/"

    @staticmethod
    def _relative_url(path: str, from_path: str) -> str:
        """Return the URL for a link from one path of the website to another one."""
        folder = from_path.rpartition("/")[0]
        url = posixpath.relpath(path or ".", folder or ".")
        return f"{url}/" if not path or path.endswith("/") else url

    def url_for_header(self, header: mk.MkHeader, from_page: mk.MkPage | None = None) -> str:
        """Return the URL for given MkHeader.

        Args:
            header: The Header to link to
            from_page: The page the link will be placed on (see `url_for_page`)
        """
        page = header.parent_page
        if page is None:
            msg = "Need a parent page for MkHeader in order to link to it"
            raise RuntimeError(msg)
        from mknodes import rendering

        headings = _get_headings(page, header) or [header.get_text()]
        anchor = rendering.current().heading_anchors(headings)[-1]
        return f"{self.url_for_page(page, from_page)}#{anchor}"

    def get_link(
        self,
        target: LinkableType,
        title: str | None = None,
        from_page: mk.MkPage | None = None,
    ):
        """Return a markdown link for given target (the title only if there is no URL).

        Target can be a class, a module, a MkPage, MkNav or a string.

        Args:
            target: The thing to link to
            title: The title to use for the link
            from_page: Page the link is for (to create relative links to own pages)
        """
        if isinstance(target, type) and not title:
            return self.link_for_klass(target, from_page=from_page)
        if isinstance(target, types.ModuleType) and not title:
            return self.link_for_module(target, from_page=from_page)
        url = self.get_url(target, from_page=from_page)
        title = title or self.get_url(target)
        return linked(url, title) if url else title

    def get_url(  # noqa: PLR0911
        self,
        target: LinkableType,
        from_page: mk.MkPage | None = None,
    ) -> str:
        """Get a url for given target.

        Target can be a class, a module, a MkPage, MkNav or a string.
        Without `from_page`, own pages have their final URL. With it, it is a path
        relative to that page which only works in Markdown links: the site engine turns
        it into the URL.

        Args:
            target: The thing to link to
            from_page: Page the link is for (to create relative links to own pages)
        """
        import mknodes as mk

        match target:
            case mk.MkPage():
                return self.url_for_page(target, from_page)
            case mk.MkNav():
                return self.url_for_nav(target, from_page)
            case mk.MkHeader():
                return self.url_for_header(target, from_page)
            case type():
                return self.url_for_klass(target, from_page=from_page) or ""
            case types.ModuleType():
                return self.url_for_module(target, from_page=from_page) or ""
            case str() if target.startswith("/"):
                return self.base_url.rstrip("/") + target
            case str() if helpers.is_url(target):
                return target
            case str() if target in mk.MkNode._name_registry:
                node = mk.MkNode.get_node(target)
                if isinstance(node, mk.MkPage | mk.MkNav):
                    return self.get_url(node, from_page)
                msg = f"Cannot get link for {node!r}"
                raise TypeError(msg)
            case str() if target:
                return _page_path(target)
            case _:
                raise TypeError(target)


if __name__ == "__main__":
    provider = LinkProvider()
    provider.add_inv_file("https://docs.python.org/3/objects.inv")
    link = provider.link_for_klass(LinkProvider)
    print(link)
