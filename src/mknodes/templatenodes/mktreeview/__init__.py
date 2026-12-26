import fnmatch
import os
import re
import upath

from typing import Any, TYPE_CHECKING
from upathtools import filetree
from mknodes.basenodes import mkcode, mknode
from mknodes.data import treestyles
from mknodes.utils import log

if TYPE_CHECKING:
    from upath.types import JoinablePathLike
    from collections.abc import Callable
    from upathtools.filetree import SortCriteria


logger = log.get_logger(__name__)


def _compile_globs(patterns: list[str] | None) -> re.Pattern[str] | None:
    """Return a regex matching names which match one of the glob patterns."""
    if not patterns:
        return None
    return re.compile("|".join(fnmatch.translate(pattern) for pattern in patterns))


class _DirectoryTree(filetree.DirectoryTree):
    """Directory tree with a style, whose include pattern only applies to files."""

    def __init__(
        self,
        path: JoinablePathLike,
        options: filetree.TreeOptions,
        include_pattern: re.Pattern[str] | None,
        style: treestyles.TreeStyleStr | tuple[str, ...],
    ) -> None:
        super().__init__(path, options)
        self.include_pattern = include_pattern
        if isinstance(style, str):
            tree_style = treestyles.STYLES[style]
            middle = tree_style.filename_middle.ljust(4)
            last = tree_style.filename_last.ljust(4)
            parent = tree_style.parent_last
        elif len(style) == 3:  # noqa: PLR2004
            parent, middle, last = style  # (the order for trees of nodes)
        else:
            middle, last, _, parent = style
        self.TEE, self.ELBOW, self.PIPE = middle, last, parent

    def _should_include(self, path: upath.UPath) -> bool:
        if self.include_pattern and not path.is_dir() and not self.include_pattern.match(path.name):
            return False
        return super()._should_include(path)


class MkTreeView(mkcode.MkCode):
    """Node to display tree structures.

    Currently supports directories and Node subclasses (including `MkNodes`).
    """

    ICON = "material/file-tree-outline"
    STATUS = "new"

    def __init__(
        self,
        tree: JoinablePathLike | mknode.MkNode,
        *,
        style: treestyles.TreeStyleStr | tuple[str, ...] = "rounded",
        maximum_depth: int | None = None,
        predicate: Callable[..., bool] | None = None,
        exclude_patterns: list[str] | str | None = None,
        include_patterns: list[str] | str | None = None,
        allowed_extensions: set[str] | list[str] | None = None,
        show_hidden: bool = False,
        show_size: bool = True,
        show_date: bool = False,
        show_permissions: bool = False,
        show_icons: bool = True,
        hide_empty: bool = False,
        sort_by: SortCriteria = "name",
        reverse_sort: bool = False,
        date_format: str = "%Y-%m-%d %H:%M:%S",
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            tree: Tree to display. Can be a path to a folder or a Node.
            style: Print style. If tuple, parts are used for stems
                   (vertical line, entry, last entry)
            maximum_depth: Maximum nesting depth to print
            predicate: Predicate to filter results
            exclude_patterns: Glob patterns for names of files / folders to exclude
                              (e.g., "*.pyc", "__pycache__")
            include_patterns: Glob patterns for names of files to include (only matching
                              files and the folders they are in are shown)
            allowed_extensions: Set/list of allowed file extensions (e.g., {".py", ".md"})
            show_hidden: Whether to show hidden files/directories (starting with .)
            show_size: Whether to show file sizes
            show_date: Whether to show modification dates
            show_permissions: Whether to show file permissions
            show_icons: Whether to show icons for files/directories
            hide_empty: Whether to hide empty directories after filtering
            sort_by: Sort criteria - "name", "size", "date", or "type"
            reverse_sort: Whether to reverse the sort order
            date_format: Format string for dates (when show_date=True)
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(language="", **kwargs)
        self.tree = tree
        self.style: treestyles.TreeStyleStr | tuple[str, ...] = style
        self.predicate = predicate
        self.maximum_depth = maximum_depth
        self.exclude_patterns = (
            [exclude_patterns] if isinstance(exclude_patterns, str) else exclude_patterns
        )
        self.include_patterns = (
            [include_patterns] if isinstance(include_patterns, str) else include_patterns
        )
        self.allowed_extensions = (
            set(allowed_extensions) if isinstance(allowed_extensions, list) else allowed_extensions
        )
        self.show_hidden = show_hidden
        self.show_size = show_size
        self.show_date = show_date
        self.show_permissions = show_permissions
        self.show_icons = show_icons
        self.hide_empty = hide_empty
        self.sort_by: SortCriteria = sort_by
        self.reverse_sort = reverse_sort
        self.date_format = date_format

    def get_text(self) -> str:
        match self.tree:
            case str() | os.PathLike() | upath.UPath():
                options = filetree.TreeOptions(
                    max_depth=self.maximum_depth,
                    show_hidden=self.show_hidden,
                    show_size=self.show_size,
                    show_date=self.show_date,
                    show_permissions=self.show_permissions,
                    show_icons=self.show_icons,
                    exclude_pattern=_compile_globs(self.exclude_patterns),
                    allowed_extensions=self.allowed_extensions,
                    # Folders without a matching file aren't interesting
                    hide_empty=self.hide_empty or bool(self.include_patterns),
                    sort_criteria=self.sort_by,
                    reverse_sort=self.reverse_sort,
                    date_format=self.date_format,
                )
                include_pattern = _compile_globs(self.include_patterns)
                directory_tree = _DirectoryTree(self.tree, options, include_pattern, self.style)
                # The names are in backticks, but the tree is shown in a code block.
                name = r" \1" if self.show_icons else r"\1"
                lines = directory_tree.iter_tree_lines()
                return "\n".join(re.sub(r" `(.*)`$", name, line) for line in lines)
            case mknode.MkNode() as tree:
                return tree.get_tree_repr(style=self.style, max_depth=self.maximum_depth)
            case _:
                raise TypeError(self.tree)


if __name__ == "__main__":

    def main() -> None:
        """Example."""
        p = upath.UPath("github://phil65:jinjarope@main/tests/testresources")
        node = MkTreeView(p, style="ascii", maximum_depth=2)
        print(node)

    main()
