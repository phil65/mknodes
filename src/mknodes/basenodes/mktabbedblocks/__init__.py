from typing import TYPE_CHECKING, Any

from mknodes.basenodes import mktabbed, mktabs
from mknodes.utils import log, resources


if TYPE_CHECKING:
    from collections.abc import Mapping

    from mknodes.basenodes import mknode


logger = log.get_logger(__name__)


class MkTabbedBlocks(mktabbed.MkTabbed):
    """Tab container rendered with `pymdownx.blocks.tab` syntax.

    Equivalent to `MkTabbed(..., block=True)`.
    """

    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.blocks.tab")]
    Tab = mktabs.MkTabBlock

    def __init__(
        self,
        tabs: Mapping[str, str | mknode.MkNode | list[Any]] | list[mktabs.MkTab] | None = None,
        *,
        select_tab: int | str | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            tabs: Tab data
            select_tab: Tab which should be selected initially
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(tabs=tabs, select_tab=select_tab, block=True, **kwargs)


if __name__ == "__main__":
    tabs = dict(Tab1="Some text", Tab2="Another text")
    tabblock = MkTabbedBlocks(tabs)
    print(tabblock)
