import json
from typing import Any, Literal, TYPE_CHECKING

from mknodes.basenodes import mkblock
from mknodes.utils import log, reprhelpers, resources

if TYPE_CHECKING:
    from mknodes.basenodes import mknode


logger = log.get_logger(__name__)


MarkdownModeStr = Literal["block", "inline", "raw", "auto", "html"]

RawBlockTags = Literal["pre", "canvas", "math", "option"]
RawHtmlTags = Literal["script", "style"]
BlockTypeStr = Literal["div", "span", "code"] | RawHtmlTags | RawBlockTags


class MkHtmlBlock(mkblock.MkBlock):
    """PyMdown-based Html block. Can be used to show raw content."""

    ICON = "octicons/code-16"
    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.blocks.html")]

    def __init__(
        self,
        content: str | mknode.MkNode = "",
        block_type: BlockTypeStr = "div",
        *,
        markdown_mode: MarkdownModeStr | None = None,
        attributes: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            content: What should be contained in the block
            block_type: Block type
            markdown_mode: Markdown mode
            attributes: Attributes of the HTML element (`{"class": "x"}`)
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(
            name="html",
            argument=block_type,
            content=content,
            attributes=attributes,
            **kwargs,
        )
        self.markdown_mode = markdown_mode

    def __repr__(self) -> str:
        items = self.get_items()
        content = (
            reprhelpers.to_str_if_textnode(items[0])
            if len(items) == 1
            else [reprhelpers.to_str_if_textnode(i) for i in items]
        )
        return reprhelpers.get_repr(
            self,
            content=content,
            block_type=self.argument,
            markdown_mode=self.markdown_mode,
            attributes=self.attributes,
            _filter_empty=True,
        )

    @property
    def markdown_mode(self) -> MarkdownModeStr | None:
        """The markdown mode attribute."""
        return self.attributes.get("markdown")

    @markdown_mode.setter
    def markdown_mode(self, value: MarkdownModeStr | None) -> None:
        self.attributes["markdown"] = value

    @property
    def html_attributes(self) -> dict[str, str]:
        """The attributes of the HTML element (also the ones given as `attrs` option)."""
        attrs = {k: v for k, v in self.attributes.items() if k not in {"markdown", "attrs"}}
        attrs |= self.attributes.get("attrs") or {}
        return {k: str(v) for k, v in attrs.items() if v is not None}

    @property
    def attributes_block(self) -> str:
        """The options of the block: PyMdown only knows `markdown` and `attrs`."""
        lines = []
        if self.markdown_mode is not None:
            lines.append(f"    markdown: {self.markdown_mode}\n")
        if attrs := self.html_attributes:
            lines.append(f"    attrs: {json.dumps(attrs, ensure_ascii=False)}\n")
        return "".join(lines)


if __name__ == "__main__":
    test = MkHtmlBlock("test")
    print(test)
