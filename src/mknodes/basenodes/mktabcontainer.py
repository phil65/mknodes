from typing import TYPE_CHECKING, Any, ClassVar

from mknodes import rendering
from mknodes.basenodes import mkcontainer, mknode, mktabs, mktext
from mknodes.utils import log, reprhelpers, resources


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


logger = log.get_logger(__name__)


class MkTabContainer(mkcontainer.MkContainer):
    """Base class for nodes containing tabs."""

    Tab: ClassVar[type[mktabs.MkTab]] = mktabs.MkTab
    ICON = "material/tab"

    def __init__(
        self,
        tabs: Mapping[str, str | mknode.MkNode | list[Any]] | list[mktabs.MkTab] | None = None,
        *,
        select_tab: int | str | None = None,
        block: bool | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            tabs: Tab data
            select_tab: Tab which should be selected initially
            block: Render using `pymdownx.blocks.tab` (`///`) syntax in Material flavour
                   (None follows `MaterialRenderer.blocks`)
            kwargs: Keyword arguments passed to parent
        """
        match tabs:
            case None:
                items: Sequence[mktabs.MkTab] = []
            case list():
                items = tabs
            case _:
                items = [self.Tab(title=k, content=v) for k, v in tabs.items()]
        self.select_tab: int | str | None = select_tab
        self.block = block
        super().__init__(content=list(items), **kwargs)
        self.block_separator = "\n"

    @property
    def uses_block_syntax(self) -> bool:
        """Whether Material rendering uses `pymdownx.blocks.tab` (`///`) syntax."""
        if self.block is not None:
            return self.block
        r = rendering.current()
        return isinstance(r, rendering.MaterialRenderer) and r.blocks

    def _build_node_resources(self) -> resources.Resources:
        reqs = super()._build_node_resources()
        if self.uses_block_syntax:
            for ext in ("pymdownx.tabbed", "pymdownx.superfences"):
                reqs.markdown_extensions.pop(ext, None)
            reqs.markdown_extensions["pymdownx.blocks.tab"] = {}
        return reqs

    def get_items(self) -> list[mktabs.MkTab]:  # type: ignore[override]
        """Return the list of tab items."""
        return self._items  # type: ignore[return-value]

    def __getitem__(self, item: int | str) -> mktabs.MkTab:
        items = self.get_items()
        return items[item if isinstance(item, int) else self._get_tab_pos(item)]

    def __contains__(self, tab: str | mktabs.MkTab) -> bool:
        items = self.get_items()
        match tab:
            case mktabs.MkTab():
                return tab in items
            case str():
                return any(i.title == tab for i in items)
            case _:  # pyright: ignore[reportUnnecessaryComparison]
                raise TypeError(tab)

    def add_tab(
        self,
        title: str,
        content: str | mknode.MkNode | list[str] | list[mknode.MkNode],
        *,
        select: bool = False,
    ) -> mktabs.MkTab:
        """Append a tab to existing ones.

        Args:
            title: Title of the new tab
            content: content of the new tab
            select: Whether new tab should get selected initially
        """
        tab = self.Tab(title=title, content=content, select=select)
        self.append(tab)
        return tab

    def _get_tab_pos(self, tab_title: str) -> int:
        items = self.get_items()
        for i, item in enumerate(items):
            if item.title == tab_title:
                return i
        raise KeyError(tab_title)

    def set_selected(self, index: int | str) -> None:
        """Set tab with given index as selected.

        Args:
            index: Index or title of the tab which should be selected
        """
        self.select_tab = self._get_tab_pos(index) if isinstance(index, str) else index
        for i, item in enumerate(self.get_items()):
            item.select = i == self.select_tab

    def __setitem__(self, index: str, value: mknode.MkNode | str) -> None:
        match value:
            case str():
                item = mktext.MkText(value)
                tab = self.Tab(title=index, content=item, parent=self)
            case mktabs.MkTab():
                tab = value
                tab.parent = self
            case mknode.MkNode():
                tab = self.Tab(title=index, content=value, parent=self)
        items = self.get_items()
        if index in self:
            pos = self._get_tab_pos(index)
            items[pos] = tab
        else:
            items.append(tab)

    def __repr__(self) -> str:
        return reprhelpers.get_repr(
            self,
            tabs=self.get_items(),
            select_tab=self.select_tab,
            _filter_empty=True,
        )

    def get_content(self) -> resources.NodeContent:
        """Single-pass: get content from tabs and resources."""
        items = self.get_items()
        if not items:
            return resources.NodeContent(
                markdown="",
                resources=self._build_node_resources(),
            )

        if self.select_tab is not None:
            self.set_selected(self.select_tab)
        items[0].new = True

        # Collect content from children
        renderer = rendering.current()
        child_contents = [renderer.render_child(item) for item in items]
        child_markdowns = [content.markdown for content in child_contents]

        md = self.block_separator.join(child_markdowns)

        # Aggregate resources
        aggregated = self._build_node_resources()
        for child_content in child_contents:
            aggregated.merge(child_content.resources)

        return resources.NodeContent(markdown=md, resources=aggregated)

    def to_md_unprocessed(self) -> str:
        content = self.get_content()
        return content.markdown


if __name__ == "__main__":
    tabs = dict(Tab1="Some text", Tab2="Another text")
    tabblock = MkTabContainer(tabs)
    print(tabblock)
