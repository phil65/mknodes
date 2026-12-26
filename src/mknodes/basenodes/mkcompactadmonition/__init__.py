from typing import Any, TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkcontainer, mktext
from mknodes.utils import log, resources

if TYPE_CHECKING:
    from mknodes.basenodes import mknode
    from mknodes.data import datatypes


logger = log.get_logger(__name__)


class MkCompactAdmonition(mkcontainer.MkContainer):
    """Compact admonition info box."""

    ICON = "octicons/info-16"
    CSS = [resources.CSSFile("compactadmonition.css")]

    def __init__(
        self,
        text: str | mknode.MkNode,
        *,
        typ: datatypes.AdmonitionTypeStr | str = "info",
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            text: Admonition text
            typ: Admonition type
            kwargs: Keyword arguments passed to parent
        """
        self._text = text
        self.typ = typ
        super().__init__(content=text, **kwargs)

    def to_md_unprocessed(self) -> str:
        kls = f"mdx-grid-wrapper mdx-admo--{self.typ}" if self.typ else "mdx-grid-wrapper"
        # The content is Markdown: Python-Markdown only parses it if both tags have
        # `markdown="1"`, and the inner one isn't indented.
        renderer = rendering.current()
        parts = []
        for item in self.get_items():
            markdown = renderer.render_child(item).markdown
            is_text = mktext.is_plain_text(item)
            parts.append(mktext.escape_tags(markdown) if is_text else markdown)
        text = self.block_separator.join(parts)
        return (
            f'<div class="{kls}" markdown="1">\n'
            '<div class="mdx-grid-child mdx-grid-child--icon"></div>\n'
            f'<div class="mdx-grid-child" markdown="1">\n{text}\n</div>\n</div>'
        )

    def get_text(self) -> str | mknode.MkNode:
        return self._text


if __name__ == "__main__":
    admonition = MkCompactAdmonition("FDSFDFSFS", typ="bug")
    print(admonition)
