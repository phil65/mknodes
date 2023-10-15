from __future__ import annotations

from typing import Any

from mknodes.templatenodes import mkjinjatemplate
from mknodes.utils import log


logger = log.get_logger(__name__)


class MkPullRequestGuidelines(mkjinjatemplate.MkJinjaTemplate):
    """Node showing pull request guidelines."""

    ICON = "octicons/git-pull-request-24"

    def __init__(self, **kwargs: Any):
        """Constructor.

        Arguments:
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(template="pullrequest_guidelines.jinja", **kwargs)
        import pathlib

        p = pathlib.Path(__file__).parent
        self.env.add_template_path(str(p))

    @classmethod
    def create_example_page(cls, page):
        node = MkPullRequestGuidelines()
        page += node


if __name__ == "__main__":
    guideline = MkPullRequestGuidelines()
    print(guideline)
