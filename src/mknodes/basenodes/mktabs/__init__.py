import textwrap

from typing import Any, TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkblock, mkcontainer
from mknodes.utils import log, reprhelpers, resources


if TYPE_CHECKING:
    from mknodes.basenodes import mknode


logger = log.get_logger(__name__)


class MkTab(mkcontainer.MkContainer):
    """Node representing a single tab."""

    ICON = "material/tab"
    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.tabbed")]
    ATTR_LIST_SEPARATOR = "    "

    def __init__(
        self,
        content: list[Any] | str | mknode.MkNode | None = None,
        title: str = "",
        *,
        new: bool = False,
        select: bool = False,
        attrs: dict[str, Any] | None = None,
        block: bool | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            content: Tab content
            title: Tab title
            new: Whether tab should start a new tab block
            select: Whether tab should be initially selected
            attrs: Additional attributes for the tab
            block: Render using `pymdownx.blocks.tab` (`///`) syntax in Material flavour
                   (None inherits from parent `MkTabContainer` or `MaterialRenderer.blocks`)
            kwargs: Keyword arguments passed to parent
        """
        self.title = title
        self.select = select
        self.new = new
        self.attrs = attrs
        self.block = block
        super().__init__(content=content, **kwargs)

    @property
    def uses_block_syntax(self) -> bool:
        """Whether Material rendering uses `pymdownx.blocks.tab` (`///`) syntax."""
        if self.block is not None:
            return self.block
        from mknodes.basenodes import mktabcontainer

        if isinstance(self.parent, mktabcontainer.MkTabContainer) and self.parent.block is not None:
            return self.parent.block
        r = rendering.current()
        return isinstance(r, rendering.MaterialRenderer) and r.blocks

    def _build_node_resources(self) -> resources.Resources:
        reqs = super()._build_node_resources()
        if self.uses_block_syntax:
            reqs.markdown_extensions.pop("pymdownx.tabbed", None)
            reqs.markdown_extensions["pymdownx.blocks.tab"] = {}
        return reqs

    def __repr__(self) -> str:
        content: str | list[str]
        items = self.get_items()
        if len(items) == 1:
            content = reprhelpers.to_str_if_textnode(items[0])
        else:
            content = [reprhelpers.to_str_if_textnode(i) for i in items]
        return reprhelpers.get_repr(
            self,
            title=self.title,
            content=content,
            select=self.select,
            new=self.new,
            attrs=self.attrs,
            block=self.block if type(self) is MkTab else None,
            _filter_empty=True,
            _filter_false=True,
        )

    def attach_annotations(self, text: str) -> str:
        # we deal with attaching annotations ourselves.
        return text

    def get_content(self) -> resources.NodeContent:
        """Single-pass: get content with tab formatting and resources."""
        items = self.get_items()

        # Collect content from children
        renderer = rendering.current()
        child_contents = [renderer.render_child(item) for item in items]
        child_markdowns = [content.markdown for content in child_contents]

        text = "\n\n".join(child_markdowns)
        if self.uses_block_syntax:
            block_attrs: dict[str, Any] = {}
            if self.new:
                block_attrs["new"] = True
            if self.select:
                block_attrs["select"] = True
            if self.annotations:
                block_attrs["attrs"] = "{class: annotate}"
            md = mkblock.format_block(
                "tab",
                text,
                argument=self.title,
                attributes=block_attrs,
            )
            if self.annotations:
                md += f"\n{self.annotations}\n"
        else:
            text = text.rstrip("\n")
            if self.annotations:
                annotates = str(self.annotations)
                text = f"{text}\n{{ .annotate }}\n\n{annotates}"
            text = textwrap.indent(text, prefix="    ")
            if self.new:
                mark = "!"
            elif self.select:
                mark = "+"
            else:
                mark = ""
            lines = [f'==={mark} "{self.title}"', text]
            md = "\n".join(lines) + "\n"

        # Aggregate resources
        aggregated = self._build_node_resources()
        for child_content in child_contents:
            aggregated.merge(child_content.resources)

        return resources.NodeContent(markdown=md, resources=aggregated)

    def to_md_unprocessed(self) -> str:
        content = self.get_content()
        return content.markdown


class MkTabBlock(MkTab):
    """Node representing a single tab using `pymdownx.blocks.tab` syntax.

    Equivalent to `MkTab(..., block=True)`.
    """

    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.blocks.tab")]

    def __init__(
        self,
        content: str | mknode.MkNode | list[Any] | None = None,
        title: str = "",
        *,
        new: bool | None = None,
        select: bool | None = None,
        attrs: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            content: Tab content
            title: Tab title
            new: Whether tab should start a new tab block
            select: Whether tab should be initially selected
            attrs: Additional attributes for the tab
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(
            content=content or [],
            title=title,
            new=bool(new),
            select=bool(select),
            attrs=attrs,
            block=True,
            **kwargs,
        )


if __name__ == "__main__":
    tab = MkTabBlock(content="test", title="test", new=True)
    print(tab)
