import html

from mknodes.basenodes import mkbasetable
from mknodes.utils import log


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
        # The cells are Markdown (parsed due to `markdown="1"`), so they don't get escaped.
        rows = [[html.escape(str(k), quote=False) for k in table_data]]
        rows += [[str(item) for item in row] for row in self.iter_rows()]
        lines = ['<table markdown="1">']
        for row in rows:
            lines += ["<tr>", *(f"<td>\n{item}\n</td>" for item in row), "</tr>"]
        lines.append("</table>")
        return "\n".join(lines)


if __name__ == "__main__":
    table = MkHtmlTable(data={"Column A": ["A", "B", "C"], "Column B": ["C", "D", "E"]})
    print(table.to_md_unprocessed())
