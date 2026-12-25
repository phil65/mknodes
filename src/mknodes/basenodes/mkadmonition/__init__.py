import textwrap

from typing import Any, Literal, TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkblock, mkcontainer, mknode
from mknodes.utils import log, resources

if TYPE_CHECKING:
    from mknodes.basenodes import mknode
    from mknodes.data import datatypes


logger = log.get_logger(__name__)


class MkAdmonition(mkcontainer.MkContainer):
    """Admonition info box."""

    ICON = "octicons/info-16"
    ATTR_LIST_SEPARATOR = "    "
    REQUIRED_EXTENSIONS = [
        resources.Extension("admonition"),
        resources.Extension("pymdownx.details"),
        resources.Extension("pymdownx.superfences"),
    ]

    def __init__(
        self,
        content: str | list[mknode.MkNode] | mknode.MkNode,
        *,
        typ: datatypes.AdmonitionTypeStr | str = "info",
        title: str | None = None,
        collapsible: bool = False,
        expanded: bool = False,
        inline: Literal["left", "right"] | None = None,
        block: bool | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            content: Admonition content
            typ: Admonition type
            title: Optional Admonition title
            collapsible: Whether Admonition can get collapsed by user
            expanded: Initial state if collapsible is set
            inline: Whether admonition should rendered as inline block
            block: Render using `pymdownx.blocks` (`///`) syntax in Material flavour
                   (None follows `MaterialRenderer.blocks`)
            kwargs: Keyword arguments passed to parent
        """
        self.typ = typ
        self.title = title
        self.collapsible = collapsible
        self.inline = inline
        self.expanded = expanded
        self.block = block
        super().__init__(content=content, **kwargs)

    @property
    def uses_block_syntax(self) -> bool:
        """Whether Material rendering uses `pymdownx.blocks` (`///`) syntax."""
        if self.block is not None:
            return self.block
        r = rendering.current()
        return isinstance(r, rendering.MaterialRenderer) and r.blocks

    def _build_node_resources(self) -> resources.Resources:
        reqs = super()._build_node_resources()
        if self.uses_block_syntax:
            for ext in ("admonition", "pymdownx.details", "pymdownx.superfences"):
                reqs.markdown_extensions.pop(ext, None)
            ext_name = (
                "pymdownx.blocks.details" if self.collapsible else "pymdownx.blocks.admonition"
            )
            reqs.markdown_extensions[ext_name] = {}
        return reqs

    def attach_annotations(self, text: str) -> str:
        # we deal with attaching annotations ourselves.
        return text

    @property
    def title_line(self) -> str:
        block_start = "???" if self.collapsible else "!!!"
        if self.collapsible and self.expanded:
            block_start += "+"
        if self.inline:
            inline_label = " inline" if self.inline == "left" else " inline end"
        else:
            inline_label = ""
        ann_marker = " annotate" if self.annotations else ""
        title = f' "{self.title}"' if self.title is not None else ""
        optional = ann_marker + inline_label
        return f"{block_start} {self.typ}{optional}{title}"

    def get_content(self) -> resources.NodeContent:
        """Single-pass: get markdown with custom admonition formatting and resources."""
        items = self.get_items()
        if not items and not self.title:
            return resources.NodeContent(
                markdown="",
                resources=self._build_node_resources(),
            )

        # Collect content from children
        renderer = rendering.current()
        child_contents = [renderer.render_child(item) for item in items]
        child_markdowns = [content.markdown for content in child_contents]

        text = self.block_separator.join(child_markdowns)
        if self.uses_block_syntax:
            block_name = "details" if self.collapsible else "admonition"
            attrs: dict[str, Any] = {"type": self.typ}
            if self.collapsible and self.expanded:
                attrs["open"] = True
            classes: list[str] = []
            if self.annotations:
                classes.append("annotate")
            if self.inline == "left":
                classes.append("inline")
            elif self.inline == "right":
                classes.append("inline end")
            if classes:
                attrs["attrs"] = f"{{class: {' '.join(classes)}}}"
            md = mkblock.format_block(
                block_name,
                text,
                argument=self.title,
                attributes=attrs,
            )
            if self.annotations:
                md += f"\n{self.annotations}\n"
        else:
            indented = textwrap.indent(text, "    ")
            annotations = f"\n{self.annotations}\n" if self.annotations else ""
            md = f"{self.title_line}\n{indented}\n{annotations}"

        # Aggregate resources
        aggregated = self._build_node_resources()
        for child_content in child_contents:
            aggregated.merge(child_content.resources)

        return resources.NodeContent(markdown=md, resources=aggregated)

    def to_md_unprocessed(self) -> str:
        content = self.get_content()
        return content.markdown


if __name__ == "__main__":
    admonition = MkAdmonition("fdsf", collapsible=True)
    print(repr(admonition))
