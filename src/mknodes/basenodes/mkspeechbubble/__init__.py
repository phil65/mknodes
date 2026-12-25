from typing import Any, Literal, TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkcontainer, mktext
from mknodes.utils import log, resources

if TYPE_CHECKING:
    from mknodes.basenodes import mknode


logger = log.get_logger(__name__)


class MkSpeechBubble(mkcontainer.MkContainer):
    """Node for showing a css-based speech bubble."""

    ICON = "material/chat"
    CSS = [resources.CSSFile("speechbubble.css")]

    def __init__(
        self,
        content: str | mknode.MkNode | list | None = None,
        *,
        arrow: Literal["top", "bottom", "left", "right"] | None = "bottom",
        **kwargs: Any,
    ) -> None:
        self.arrow = arrow
        super().__init__(content=content or [], **kwargs)

    def to_md_unprocessed(self) -> str:
        klass = f"speech {self.arrow}" if self.arrow else "speech"
        # The content is Markdown (parsed due to `markdown="1"`): only tags in texts get escaped.
        renderer = rendering.current()
        parts = []
        for item in self.get_items():
            markdown = renderer.render_child(item).markdown
            is_text = mktext.is_plain_text(item)
            parts.append(mktext.escape_tags(markdown) if is_text else markdown)
        text = self.block_separator.join(parts)
        return f'<div class="{klass}" markdown="1">\n{text}\n</div>'


if __name__ == "__main__":
    grid = MkSpeechBubble("test")
    print(grid)
