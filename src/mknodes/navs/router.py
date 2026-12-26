from typing import TYPE_CHECKING, Any

from mknodes.navs import mknav
from mknodes.pages import mkpage
from mknodes.utils import log


if TYPE_CHECKING:
    from collections.abc import Callable

    from mknodes.basenodes import mklink

    NavSubType = mknav.MkNav | mkpage.MkPage | mklink.MkLink

logger = log.get_logger(__name__)


class Router:
    """Class used for MkNav decorator routing."""

    def __init__(self) -> None:
        self._page_registry: dict[
            tuple[str, ...], tuple[Callable[..., mkpage.MkPage], Any, Any]
        ] = {}

        self._nav_registry: dict[tuple[str, ...], tuple[Callable[..., mknav.MkNav], Any, Any]] = {}
        self._registry: dict[tuple[str, ...], Any] = {}

    def register_nodes(self, nav: mknav.MkNav) -> None:
        for path, fn in self._registry.items():
            node = fn()
            if fn.__name__ != "_":
                node._node_name = fn.__name__
            node.parent = nav
            if isinstance(node, mkpage.MkPage):
                node.created_by = fn
            elif isinstance(node, mknav.MkNav) and node.index_page is not None:
                node.index_page.created_by = fn
            nav.nav.add(path, node)

        for path, (fn, kwargs, condition) in self._nav_registry.items():
            node = mknav.MkNav(path[-1], parent=nav, **kwargs)
            if callable(condition) and not condition(node):
                continue
            result = fn(node)
            node = result if isinstance(result, mknav.MkNav) else node  # empty navs are falsy
            if fn.__name__ != "_":  # ty: ignore[missing-attribute]
                node._node_name = fn.__name__  # ty: ignore[missing-attribute]
            node.parent = nav  # in case a new MkNav was generated
            if node.index_page is not None:
                node.index_page.created_by = fn
            nav.nav.add(path, node)

        for path, (fn, kwargs, condition) in self._page_registry.items():
            p = path[-1] if path else (nav.title or "Home")
            page = mkpage.MkPage(title=p, parent=nav, **kwargs)
            if callable(condition) and not condition(page):
                continue
            returned = fn(page)
            page = returned if isinstance(returned, mkpage.MkPage) else page  # empty pages too
            if fn.__name__ != "_":  # ty: ignore[missing-attribute]
                page._node_name = fn.__name__  # ty: ignore[missing-attribute]
            page.parent = nav  # in case a new MkPage was generated
            page.created_by = fn
            nav.nav.add(path or nav.title or "Home", page)

    def route(
        self,
        *path: str,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator method to use for routing.

        The decorated functions need to return either a MkPage or an MkNav.
        They will get registered to the router-MkNav then.

        In comparison to `route_page()` and `route_nav()`, it is not required
         to know in advance what will be returned.

        Args:
            path: The section path for the returned `MkNav` / `MkPage`
        """

        def decorator(fn: Callable[..., NavSubType], path: tuple[str, ...] = path):
            self._registry[path] = fn
            return fn

        return decorator

    def route_nav(
        self,
        *path: str,
        condition: Callable[..., Any] | bool | None = None,
        **kwargs: Any,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator method to use for routing Navs.

        The decorated functions will get passed an MkNav as an argument which can be
        modified then.
        They will get registered to the router-MkNav afterwards.

        There is also the possibility to create a new MkNav and return it in the
        decorated method, that MkNav takes preference then over the modified one.

        Examples:
            ``` py
            @router.route_nav("Routed nav")
            def _(nav: mk.MkNav):
                nav += ...
            ```

        Args:
            path: The section path for the returned MkNav
            condition: If passed, the nav is only included if the callable returns True
            kwargs: Keyword arguments passed to the MkNav constructor.
        """

        def decorator(
            fn: Callable[..., mknav.MkNav],
            path: tuple[str, ...] = path,
            kwargs: dict[str, Any] = kwargs,
            condition: Callable[..., Any] | bool | None = condition,
        ):
            if condition is not False:
                self._nav_registry[path] = (fn, kwargs, condition)
            return fn

        return decorator

    def route_page(
        self,
        *path: str,
        condition: Callable[..., Any] | bool | None = None,
        **kwargs: Any,
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        """Decorator method to use for routing Pages.

        The decorated functions will get passed an MkPage as an argument which can be
        modified then.
        The resulting page will get registered to the router-MkNav afterwards.

        There is also the possibility to create a new MkPage and return it in the
        decorated method, that MkPage takes preference then over the modified one.

        The keyword arguments can be used to pass metadata-related keyword arguments
        to the MkPage constructor.

        Examples:
            ``` py
            @router.route_page("Routed page", icon=...)
            def _(page: mk.MkPage):
                page += ...
            ```
        Args:
            path: The section path for the returned MkPage
            condition: If passed, the page is only included if the callable returns True
            kwargs: Keyword arguments passed to the MkPage constructor.
        """

        def decorator(
            fn: Callable[..., mkpage.MkPage],
            path: tuple[str, ...] = path,
            kwargs: dict[str, Any] = kwargs,
            condition: Callable[..., Any] | bool | None = condition,
        ):
            if condition is not False:
                self._page_registry[path] = (fn, kwargs, condition)
            return fn

        return decorator


if __name__ == "__main__":
    nav = mknav.MkNav()
    router = Router()

    @router.route_page("Test")
    def _(_page: mkpage.MkPage) -> None:
        pass

    router.register_nodes(nav)
    print(nav.nav.get_pages())
