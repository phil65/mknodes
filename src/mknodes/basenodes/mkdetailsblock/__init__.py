from typing import TYPE_CHECKING, Any

from mknodes.basenodes import mkadmonition
from mknodes.utils import log, reprhelpers, resources


if TYPE_CHECKING:
    from mknodes.data import datatypes
    import mknodes as mk


logger = log.get_logger(__name__)


class MkDetailsBlock(mkadmonition.MkAdmonition):
    """Collapsible admonition rendered with `pymdownx.blocks.details` syntax.

    Equivalent to `MkAdmonition(..., collapsible=True, block=True)`.
    """

    ICON = "octicons/info-16"
    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.blocks.details")]
    STATUS = "new"

    def __init__(
        self,
        content: str | list[Any] | mk.MkNode | None = None,
        *,
        typ: datatypes.AdmonitionTypeStr | str = "info",
        expanded: bool | None = None,
        title: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            content: Admonition content
            typ: Admonition type
            expanded: Whether the details block should be expanded initially
            title: Optional Admonition title
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(
            content=content or [],
            typ=typ,
            title=title,
            collapsible=True,
            expanded=bool(expanded),
            block=True,
            **kwargs,
        )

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
            typ=self.typ,
            title=self.title,
            expanded=self.expanded,
            _filter_empty=True,
        )


if __name__ == "__main__":
    tab = MkDetailsBlock(content="test", title="test")
    print(tab)
