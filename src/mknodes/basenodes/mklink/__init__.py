from typing import TYPE_CHECKING, Any

from mknodes.basenodes import mknode
from mknodes.utils import helpers, icons, log


if TYPE_CHECKING:
    from mknodes.info import linkprovider

logger = log.get_logger(__name__)


class MkLink(mknode.MkNode):
    """A simple Link (with optional icon and option to show up as a button).

    If no title is given, the URL is used as a title.
    """

    ICON = "octicons/link-24"
    ATTR_LIST_SEPARATOR = ""

    def __init__(
        self,
        target: linkprovider.LinkableType,
        title: str | None = None,
        *,
        tooltip: str | None = None,
        icon: str | None = None,
        as_button: bool = False,
        primary_color: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            target: Link target
            title: Title used for link
            tooltip: Tooltip for the link
            icon: Optional icon to be displayed in front of title
            as_button: Whether link should be rendered as button
            primary_color: If rendered as button, use primary color as background.
            kwargs: keyword arguments passed to parent
        """
        super().__init__(**kwargs)
        self.target = target
        self._title = title
        self.tooltip = tooltip
        self.as_button = as_button
        self.primary_color = primary_color
        self._icon = icon
        if as_button:
            self.add_css_class("md-button")
        if primary_color:
            self.add_css_class("md-button--primary")

    @property
    def icon(self) -> str:
        return icons.get_emoji_slug(self._icon) if self._icon else ""

    def get_url(self) -> str:
        """Return the URL for a Markdown link on the page of this node."""
        if isinstance(self.target, str) and helpers.is_url(self.target):
            return self.target  # no project context needed
        return self.ctx.links.get_url(self.target, from_page=self.parent_page)

    def get_title(self) -> str:
        if self._title:
            return self._title
        if isinstance(self.target, str) and helpers.is_url(self.target):
            return self.target
        return self.ctx.links.get_url(self.target)

    def to_md_unprocessed(self) -> str:
        prefix = f"{self.icon} " if self.icon else ""
        if not (url := self.get_url()):  # e.g. a nav without pages
            return f"{prefix}{self.get_title()}"
        tooltip = f" {self.tooltip!r}" if self.tooltip else ""
        return f"[{prefix}{self.get_title()}]({url}{tooltip})"
