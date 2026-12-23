import re
import textwrap

from typing import TYPE_CHECKING, Any

from mknodes.basenodes import mkcontainer
from mknodes.utils import log, resources


if TYPE_CHECKING:
    from collections.abc import Mapping

    import mknodes as mk

logger = log.get_logger(__name__)

BLOCK_FENCE_RE = re.compile(r"^[ \t]*(/{3,})", re.MULTILINE)


def block_fence(text: str) -> str:
    """Return a `///` fence longer than any `///` fence in given text."""
    inner = max((len(m) for m in BLOCK_FENCE_RE.findall(text)), default=0)
    return "/" * max(3, inner + 1)


def format_block(
    name: str,
    content: str,
    *,
    argument: str | None = None,
    attributes: Mapping[str, Any] | None = None,
    fence: str | None = None,
) -> str:
    """Format a PyMdown Blocks (`///`) block.

    An empty `argument` is written as such (`/// note |`): PyMdown then shows no title,
    while a missing one (None) gives the default title.
    """
    boundary = fence or block_fence(content)
    head = f"{boundary} {name}"
    if argument is not None:
        head = f"{head} | {argument}".rstrip()
    attrs = ""
    if attributes:
        lines = [f"    {k}: {v}" for k, v in attributes.items() if v is not None]
        if lines:
            attrs = "\n".join(lines) + "\n"
    body = content.rstrip("\n") + "\n" if content else "\n"
    return f"{head}\n{attrs}\n{body}{boundary}\n"


class MkBlock(mkcontainer.MkContainer):
    """PyMdown-based block."""

    ICON = "material/cube"

    def __init__(
        self,
        name: str,
        content: list[mk.MkNode] | str | mk.MkNode = "",
        *,
        argument: str = "",
        attributes: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            name: Block name
            content: Block content
            argument: Block argument
            attributes: Block attributes
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(content=content, **kwargs)
        self.name = name
        self.attributes = attributes or {}
        self.argument = argument

    @property
    def fence_boundary(self) -> str:
        """Return the fence boundary ("///") based on nesting depth."""
        block_level = sum(isinstance(i, MkBlock) for i in self.ancestors)
        return "/" * (block_level + 3)

    @property
    def attributes_block(self) -> str:
        """The text block for attributes.

        For subclasses, implement a property for self.attributes.
        """
        if not self.attributes:
            return ""
        lines = [f"    {k}: {v}" for k, v in self.attributes.items() if v is not None]
        return "\n".join(lines) + "\n"

    def get_content_block(self) -> str:
        """Returns the block content. Can be reimplemented by subclasses."""
        content = super().get_content()
        return textwrap.indent(content.markdown, self.indent).rstrip("\n") + "\n"

    def get_content(self) -> resources.NodeContent:
        """Single-pass: get content with block formatting and resources."""
        # Get content from children
        parent_content = super().get_content()

        # Build the block-formatted markdown
        boundary = self.fence_boundary
        base = f"{boundary} {self.name}"
        if self.argument:
            base += f" | {self.argument}"
        content_text = self.get_content_block()
        md = f"{base}\n{self.attributes_block}\n{content_text}{boundary}\n"

        return resources.NodeContent(markdown=md, resources=parent_content.resources)

    def to_md_unprocessed(self) -> str:
        content = self.get_content()
        return content.markdown


if __name__ == "__main__":
    inner_1 = MkBlock("inner_1", content="inner_1 content")
    inner_2 = MkBlock("inner_2", content="inner_2 content")
    outer = MkBlock("outer", content=[inner_1, inner_2])
    print(outer)
