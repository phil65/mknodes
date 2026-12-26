"""Tab sets in HTML which gets inserted into a page."""

import re


# The radio buttons of `pymdownx.tabbed`: `__tabbed_<set>` / `__tabbed_<set>_<tab>`
TAB_ID_RE = re.compile(r'(?<=\s)(id|name|for)="__tabbed_')


def make_ids_unique(html: str, block_id: str) -> str:
    """Return HTML whose tab sets don't share their ids with the ones of the page.

    Blocks are converted on their own, so their tab sets are numbered from 1 again. With
    the same name, all radio buttons are one group: only one tab of the page is shown.

    Args:
        html: HTML of a block
        block_id: Id of the block (unique on the page, the same in every build)
    """
    return TAB_ID_RE.sub(rf'\1="__tabbed_{block_id}_', html)
