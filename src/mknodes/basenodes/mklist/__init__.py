import re
import textwrap

from typing import Any, TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkcontainer
from mknodes.info import linkprovider
from mknodes.utils import log, resources

if TYPE_CHECKING:
    from mknodes.basenodes import mknode
    from collections.abc import Sequence


logger = log.get_logger(__name__)

# A blank line or the start of a block (list, code, admonition, tab, quote, table, HTML, ...)
BLOCK_RE = re.compile(
    r"^\s*$|^\s*(?:[*+-]\s|\d+[.)]\s|```|~~~|!!!|\?\?\?|===|///|:::|[>|<#])", re.MULTILINE
)


class MkList(mkcontainer.MkContainer):
    """Node for showing a formatted list."""

    ICON = "octicons/list-unordered-24"
    REQUIRED_EXTENSIONS = [resources.Extension("def_list")]

    def __init__(
        self,
        items: Sequence[str | mknode.MkNode] | None = None,
        *,
        ordered: bool = False,
        shorten_after: int | None = None,
        as_links: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            items: Items to show as a list
            ordered: whether the list should be numbered
            shorten_after: will clip the list after n items and append a "..."
            as_links: will convert the label to links which will get replaced by plugin
            kwargs: Keyword arguments passed to parent
        """
        # if as_links:
        #     items = [link.Link(i) for i in items]
        items = items or []
        self.ordered = ordered
        self.shorten_after = shorten_after
        self.as_links = as_links
        super().__init__(content=list(items), **kwargs)

    def _prep(self, item: mknode.MkNode) -> str:
        return linkprovider.linked(str(item)) if self.as_links else str(item)

    def _get_lines(self) -> list[str]:
        """Return the Markdown of the items (without the separating line breaks)."""
        items = self.get_items()
        texts = [self._prep(item).rstrip("\n") for item in items[: self.shorten_after]]
        if self.shorten_after and len(items) > self.shorten_after:
            texts.append("...")
        # Python-Markdown needs its own layout for items with blocks (CommonMark doesn't
        # accept it): content below the marker, 4 spaces, blank lines around the item.
        python_markdown = isinstance(rendering.current(), rendering.MaterialRenderer)
        lines: list[str] = []
        after_block = False
        for i, text in enumerate(texts, 1):
            marker = f"  {f'{i}.' if self.ordered else '*'} "
            is_block = python_markdown and "\n" in text and bool(BLOCK_RE.search(text))
            if is_block:
                line = f"{marker}\n\n{textwrap.indent(text, '    ')}"
            else:
                # Continuation lines belong to the item.
                line = marker + text.replace("\n", "\n" + " " * len(marker))
            line = re.sub(r"^ +$", "", line, flags=re.MULTILINE)
            separate = lines and (is_block or after_block)
            lines.append(f"\n{line}" if separate else line)
            after_block = is_block
        return lines

    def to_md_unprocessed(self) -> str:
        lines = self._get_lines()
        return "\n".join(lines) + "\n" if lines else ""

    def to_html(self, flavor: str | rendering.Renderer | None = None) -> str:
        """Formats list in html as one single line (same in every flavour).

        Can be useful for including in Tables.
        """
        items = self.get_items()
        if not items:
            return ""
        tag_name = "ol" if self.ordered else "ul"
        li_items = [f"<li>{self._prep(i)}</li>" for i in items[: self.shorten_after]]
        item_str = "".join(li_items)
        if self.shorten_after and len(items) > self.shorten_after:
            item_str += "<li>...</li>"
        return f"<{tag_name}>{item_str}</{tag_name}>"


if __name__ == "__main__":
    section = MkList(["a", "b"])
