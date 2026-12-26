import dataclasses
from typing import Any, Literal, TYPE_CHECKING

from mknodes.templatenodes import mktemplate
from mknodes.utils import inspecthelpers, log

if TYPE_CHECKING:
    from collections.abc import Iterator
    from mknodes.data import datatypes


logger = log.get_logger(__name__)


@dataclasses.dataclass
class Section:
    typ: str
    code: str
    start_line: int | None = None


class MkCommentedCode(mktemplate.MkTemplate):
    """Node which displays a list of code / comment blocks for given code.

    Lines beginning with # are shown in dedicated blocks and can be used to
    inline-explain the code. Lines can be hidden by ending a line with "##".
    """

    ICON = "material/code-json"
    STATUS = "new"
    VIRTUAL_CHILDREN = True

    def __init__(
        self,
        code: str | datatypes.HasCodeType,
        language: str = "py",
        *,
        linenums: int | None = None,
        style: Literal["text", "admonition", "bubble"] = "bubble",
        render_comments: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            code: Code to show
            language: language for syntax highlighting
            linenums: If set, use as start linenumber
            style: Comment style
            render_comments: Render the comments with Jinja (they can contain
                             `{{ ... }}` expressions, the code stays as it is)
            kwargs: Keyword arguments passed to parent
        """
        self._code = code
        self.language = language
        self.title = ""
        self.linenums = linenums
        self.style = style
        self.render_comments = render_comments
        super().__init__(template="output/markdown/template", **kwargs)

    def iter_code_sections(self) -> Iterator[Section]:
        lines: list[str] = []
        mode = ""
        line_num = self.linenums or 0
        for i, line in enumerate(self.code.split("\n"), start=line_num):
            if line.rstrip().endswith("##"):
                continue
            if not line.strip():
                if mode == "code":  # keeps the line numbers right
                    lines.append("")
                continue
            if line.strip().startswith("#"):
                if mode == "code":
                    code = "\n".join(lines).rstrip("\n")
                    yield Section(mode, code, start_line=line_num if self.linenums else None)
                    lines = []
                    line_num = i
                lines.append(line.strip().removeprefix("#").removeprefix(" "))
                mode = "comment"
            elif not line.strip().startswith("#"):
                if mode == "comment":
                    text = "\n".join(lines)
                    yield Section("comment", text)
                    lines = []
                    line_num = i
                lines.append(line)
                mode = "code"
        if mode == "code":
            code = "\n".join(lines).rstrip("\n")
            yield Section("code", code, start_line=line_num if self.linenums else None)
        elif mode == "comment":
            text = "\n".join(lines)
            yield Section("comment", text)

    @property
    def code(self) -> str:
        match self._code:
            case str():
                return self._code
            case _:
                return inspecthelpers.get_source(self._code)

    @classmethod
    def create_example_page(cls, page) -> None:
        # Comment sections automatically get converted to non-codeblock sections.
        # That way you can explain your code in-line.

        # ## you can use headers.

        page += MkCommentedCode(MkCommentedCode.create_example_page)
        # !!! note
        #     Admonitions and everything else work, too.
        #
        page += MkCommentedCode(MkCommentedCode.create_example_page, style="admonition")


if __name__ == "__main__":
    from mknodes.manual import get_started_section

    node = MkCommentedCode(get_started_section.a_quick_tour)
    print(node)
