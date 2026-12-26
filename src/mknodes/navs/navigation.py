import concurrent.futures
import inspect
import pathlib
import threading
from typing import TYPE_CHECKING, Any

from mknodes.basenodes import mklink
from mknodes.navs import navbuilder
from mknodes.pages import mkpage
from mknodes.utils import coroutines


if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from mknodes.build.output import NavItem
    from mknodes.navs import mknav

    type NavSubType = mknav.MkNav | mkpage.MkPage | mklink.MkLink
    type PendingFn = Callable[[], None] | Callable[[], Awaitable[None]]


# (navigation, index of the pending route function) of the route function running.
_registration = threading.local()


class Navigation:
    """An object representing a website structure.

    Contains a mapping of path-tuple -> NavSubType (navs, pages, links).
    Supports lazy execution of decorated route functions (sync and async).
    """

    def __init__(self, *, max_workers: int | None = None) -> None:
        self._data: dict[tuple[Any, ...], mknav.MkNav | mkpage.MkPage | mklink.MkLink] = {}
        self._index_page: mkpage.MkPage | None = None
        self._pending: list[PendingFn] = []
        self._materialized: bool = True
        self._max_workers: int | None = max_workers
        self._ranks: dict[tuple[Any, ...], int] = {}
        # Entries whose title is taken by another entry: unique key -> title to show.
        self._titles: dict[tuple[Any, ...], Any] = {}

    def materialize(self) -> None:
        """Execute all pending route registrations."""
        self._ensure_materialized()

    def _ensure_materialized(self) -> None:
        """Execute all pending route registrations."""
        if self._materialized:
            return
        pending = self._pending
        self._pending = []
        self._materialized = True

        def run_fn(fn: PendingFn) -> None:
            result = fn()
            if inspect.iscoroutine(result):  # async route function (user code)
                coroutines.run_sync(result)

        def run_ranked(rank: int, fn: PendingFn) -> None:
            _registration.current = (self, rank)
            try:
                run_fn(fn)
            finally:
                _registration.current = None

        # Route functions run in parallel, but the entries they register get sorted by
        # the order of the route functions afterwards (thread timing must not decide).
        before = set(self._data)
        self._ranks = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=self._max_workers) as executor:
            futures = [executor.submit(run_ranked, i, fn) for i, fn in enumerate(pending)]
            concurrent.futures.wait(futures)
            for future in futures:
                future.result()
        new = [k for k in self._data if k not in before]
        new.sort(key=lambda k: self._ranks.get(k, len(pending)))
        # Add them again in this order: the first one with a title gets it as its key.
        paths = [(*k[:-1], self._titles.pop(k)) if k in self._titles else k for k in new]
        nodes = [self._data.pop(k) for k in new]
        for path, node in zip(paths, nodes):
            self.add(path, node)

    def add_pending(self, register_fn: PendingFn) -> None:
        """Add a pending registration to be executed lazily."""
        self._pending.append(register_fn)
        self._materialized = False

    @property
    def index_page(self) -> mkpage.MkPage | None:
        return self._index_page

    @index_page.setter
    def index_page(self, value: mkpage.MkPage | None) -> None:
        self._index_page = value

    def __setitem__(
        self,
        index: tuple[Any, ...] | str,
        node: mknav.MkNav | mkpage.MkPage | mklink.MkLink,
    ) -> None:
        """Put a Navigation-type instance into the registry."""
        if isinstance(index, str):
            index = (index,)
        current = getattr(_registration, "current", None)
        if current and current[0] is self:
            self._ranks.setdefault(index, current[1])
        self._data[index] = node

    def __getitem__(
        self, index: tuple[Any, ...] | str
    ) -> mknav.MkNav | mkpage.MkPage | mklink.MkLink:
        self._ensure_materialized()
        if isinstance(index, str):
            index = (index,)
        return self._data[index]

    def __delitem__(self, index: tuple[Any, ...] | str) -> None:
        self._ensure_materialized()
        if isinstance(index, str):
            index = (index,)
        del self._data[index]
        self._titles.pop(index, None)

    def __contains__(self, index: tuple[Any, ...] | str) -> bool:
        self._ensure_materialized()
        if isinstance(index, str):
            index = (index,)
        return index in self._data

    def __bool__(self) -> bool:
        self._ensure_materialized()
        return bool(self._data) or self._index_page is not None

    def register(self, node: mknav.MkNav | mkpage.MkPage | mklink.MkLink) -> None:
        """Add an entry under its title (see `add`)."""
        from mknodes.navs import mknav as mknav_module

        match node:
            case mknav_module.MkNav() | mkpage.MkPage():
                self.add(node.title, node)
            case mklink.MkLink():
                self.add(node.get_title(), node)
            case _:
                raise TypeError(node)

    def add(
        self,
        index: tuple[Any, ...] | str | None,
        node: mknav.MkNav | mkpage.MkPage | mklink.MkLink,
    ) -> None:
        """Add an entry, other entries with the same title stay.

        The second one with a title gets another key (`Title (2)`), menus show its title.
        An entry which is also listed at another place gets replaced.

        Args:
            index: Title of the entry (with the titles of the sections it is in)
            node: The page, nav or link
        """
        path = index if isinstance(index, tuple) else (index,)
        key = path
        i = 1
        # (`setdefault`: route functions run in parallel)
        while (other := self._data.setdefault(key, node)) is not node:
            if any(item is other and k != key for k, item in list(self._data.items())):
                break
            i += 1
            key = (*path[:-1], f"{path[-1]} ({i})")
        if key != path:
            self._titles[key] = path[-1]
        self[key] = node

    def items(self) -> list[tuple[tuple[Any, ...], NavSubType]]:
        """Return the entries (without the index page) with their keys."""
        self._ensure_materialized()
        return list(self._data.items())

    def get_all_items(self) -> list[mknav.MkNav | mkpage.MkPage | mklink.MkLink]:
        self._ensure_materialized()
        nodes: list[mknav.MkNav | mkpage.MkPage | mklink.MkLink] = (
            [self._index_page] if self._index_page else []
        )
        nodes += list(self._data.values())
        return nodes

    def get_navs(self) -> list[mknav.MkNav]:
        """Return all registered navs."""
        from mknodes.navs import mknav as mknav_module

        self._ensure_materialized()
        return [node for node in self._data.values() if isinstance(node, mknav_module.MkNav)]

    def get_pages(self) -> list[mkpage.MkPage]:
        """Return all registered pages."""
        self._ensure_materialized()
        return [node for node in self._data.values() if isinstance(node, mkpage.MkPage)]

    @property
    def links(self) -> list[mklink.MkLink]:
        """Return all registered links."""
        self._ensure_materialized()
        return [node for node in self._data.values() if isinstance(node, mklink.MkLink)]

    def to_nav_items(self) -> list[NavItem]:
        """Return the menu: the index page, then all entries in their order."""
        from mknodes.build import output
        from mknodes.navs import mknav as mknav_module

        self._ensure_materialized()
        items: list[NavItem] = []
        if idx := self._index_page:
            target = pathlib.Path(idx.resolved_file_path).as_posix()
            items.append(output.NavItem(str(idx.title), target))
        # Sections by path: routed entries like `("Section", "Page")` belong to one, too.
        sections: dict[tuple[Any, ...], NavItem] = {}

        def get_section(path: tuple[Any, ...]) -> list[NavItem]:
            if not path:
                return items
            if path not in sections:
                sections[path] = output.NavItem(str(self._titles.get(path, path[-1])))
                get_section(path[:-1]).append(sections[path])
            return sections[path].children

        for path, item in self._data.items():
            title = str(self._titles.get(path, path[-1]))
            match item:
                case mknav_module.MkNav():
                    children = item.nav.to_nav_items()
                    section = get_section(path)
                    if section and item.index_page:  # routed entries of the section came first
                        section.insert(0, children.pop(0))
                    section += children
                case mkpage.MkPage():
                    target = pathlib.PurePath(item.resolved_file_path).as_posix()
                    get_section(path[:-1]).append(output.NavItem(title, target))
                case mklink.MkLink():
                    if target := _get_link_target(item):
                        get_section(path[:-1]).append(output.NavItem(title, target))
        return items

    def to_nav_dict(self) -> dict[str, str | dict[str, Any]]:
        """Return a nested dictionary for the MkDocs nav section.

        The second entry with the same title gets the title `Title (2)`.
        """
        return _items_to_dict(self.to_nav_items())

    def to_literate_nav(self) -> str:
        """Return a literate-nav-style str representation of the nav."""
        from mknodes.navs import mknav as mknav_module

        self._ensure_materialized()
        nav = navbuilder.NavBuilder()
        lines: list[str] = []
        if idx := self._index_page:
            nav[idx.title] = pathlib.Path(idx.path).as_posix()
            lines += nav.build_literate_nav()
            nav = navbuilder.NavBuilder()
        for path, item in self._data.items():
            if path in self._titles:  # the title is taken
                lines += nav.build_literate_nav()
                nav = navbuilder.NavBuilder()
            index = (*path[:-1], self._titles.get(path, path[-1]))
            match item:
                case mkpage.MkPage():
                    nav[index] = pathlib.Path(item.path).as_posix()
                case mknav_module.MkNav():
                    nav[index] = f"{item.title}/"
                case mklink.MkLink():
                    nav[index] = _get_link_target(item)
                case _:
                    raise TypeError(item)
        return "".join([*lines, *nav.build_literate_nav()])


def _get_link_target(link: mklink.MkLink) -> str:
    """Return the URL / page path for a menu entry (empty: a nav without pages)."""
    from mknodes.build import output
    from mknodes.info import linkprovider
    from mknodes.navs import mknav as mknav_module

    target: Any = link.target
    if isinstance(target, mknav_module.MkNav):
        target = linkprovider.find_page(target)
    match target:
        case None:
            return ""
        case mkpage.MkPage():
            return pathlib.PurePath(target.resolved_file_path).as_posix()
        case str() if output.is_external(target):
            return target
        case str():
            return pathlib.PurePath(target).as_posix()
        case _:
            return link.get_url()


def _items_to_dict(items: list[NavItem]) -> dict[str, str | dict[str, Any]]:
    result: dict[str, str | dict[str, Any]] = {}
    for item in items:
        title = item.title
        i = 1
        while title in result:
            i += 1
            title = f"{item.title} ({i})"
        result[title] = _items_to_dict(item.children) if item.target is None else item.target
    return result


if __name__ == "__main__":
    import mknodes as mk

    nav_tree_path = pathlib.Path(__file__).parent.parent.parent / "tests/data/nav_tree/"
    nav_file = nav_tree_path / "SUMMARY.md"
    nav = mk.MkNav()
    nav.parse.file(nav_file)
    print(nav.nav.to_nav_dict())
