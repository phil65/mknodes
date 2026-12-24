from typing import Any, Literal, TYPE_CHECKING

from mknodes.basenodes import mkcontainer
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
        # The content is Markdown (parsed due to `markdown="1"`), so it doesn't get escaped.
        text = super().to_md_unprocessed()
        return f'<div class="{klass}" markdown="1">\n{text}\n</div>'


if __name__ == "__main__":
    grid = MkSpeechBubble("test")
    print(grid)
