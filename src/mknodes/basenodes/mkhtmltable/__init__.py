import html
from typing import TYPE_CHECKING

from mknodes import rendering
from mknodes.basenodes import mkbasetable, mktext
from mknodes.utils import log


if TYPE_CHECKING:
    from mknodes.basenodes import mknode


logger = log.get_logger(__name__)


class MkHtmlTable(mkbasetable.MkBaseTable):
    """Class representing a html table.

    Compared to MkTable, this will end up with a more verbose output,
    but it can contain more complex Markdown in cells.
    """

    STATUS = "new"

    def to_md_unprocessed(self) -> str:
        table_data = self.data  # property
        if not any(table_data[k] for k in table_data):
            return ""
        rows = [[html.escape(str(k), quote=False) for k in table_data]]
        rows += [[_render_cell(item) for item in row] for row in self.iter_rows()]
        lines = ['<table markdown="1">']
        for row in rows:
            lines += ["<tr>", *(f"<td>\n{item}\n</td>" for item in row), "</tr>"]
        lines.append("</table>")
        return "\n".join(lines)


def _render_cell(node: mknode.MkNode) -> str:
    """Render a cell. Plain text gets escaped, Markdown parsers only read its code blocks."""
    from mknodes.build import refcheck

    markdown = rendering.current().render_child(node).markdown
    if not mktext.is_plain_text(node):
        return markdown
    lines = markdown.split("\n")
    for lineno, _ in refcheck.iter_markdown_lines(markdown):
        lines[lineno - 1] = html.escape(lines[lineno - 1], quote=False)
    return "\n".join(lines)


if __name__ == "__main__":
    table = MkHtmlTable(data={"Column A": ["A", "B", "C"], "Column B": ["C", "D", "E"]})
    print(table.to_md_unprocessed())
