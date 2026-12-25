import re
from typing import Any, Self

from jinjarope import mdfilters

from mknodes.basenodes import mknode
from mknodes.jinja.rendercache import TemplateRenderMixin
from mknodes.utils import log, pathhelpers


logger = log.get_logger(__name__)

# `<T>`, but no autolinks (`<https://...>`, `<a@b.c>`) and link targets (`[a](<b c>)`).
TAG_RE = re.compile(r"(?<!\]\()<(?=[a-zA-Z/!?])(?!(?:https?|ftp)://[^\s<>]*>|[^\s<>@]+@[^\s<>]+>)")
# Blocks whose content is indented (lists, admonitions, tabs, footnotes).
INDENTED_CONTENT_RE = re.compile(r"[-*+] |\d+\. |!!!|\?\?\?|===|\[\^|: ")


class MkText(TemplateRenderMixin, mknode.MkNode):
    """Class for any Markup text.

    All classes inheriting from MkNode can get converted to this Type.
    """

    ICON = "material/text"

    def __init__(
        self,
        text: str | mknode.MkNode | None = "",
        *,
        render_jinja: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            text: Markup text
            render_jinja: Whether text should get rendered by this node
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(**kwargs)
        self._text = str(text or "")
        self.render_jinja = render_jinja

    def get_section(self, section_name: str) -> Self | None:
        markdown = self.get_text()
        section_text = mdfilters.extract_header_section(markdown, section_name)
        return None if section_text is None else type(self)(section_text)

    def render_kwargs(self) -> dict[str, Any]:
        return dict(string=self._text, variables=self.variables)

    def get_text(self) -> str:
        if not self.render_jinja:
            return self._text
        return (self.current_render_result()).markdown

    def set_text(self, value: str) -> None:
        self._text = value

    def to_md_unprocessed(self) -> str:
        return self.get_text()

    def get_children(self) -> list[mknode.MkNode]:
        """Return children nodes.

        For MkText with render_jinja=True, this triggers Jinja rendering
        and returns any nodes created during rendering.
        """
        if not self.render_jinja:
            return []
        return self.get_render_result().children

    @classmethod
    def from_url(cls, url: str) -> Self | None:
        """Build a MkText node on a remote markup file.

        If the URL contains a "#" (http://.../markdown.md#section),
        it will try to extract the given section.

        All fsspec protocols are supported as URL.

        Args:
            url: URL to get markdown from.
        """
        url, *section = url.split("#")
        text = pathhelpers.load_file_cached(url)
        if not section:
            return cls(text)

        extracted = mdfilters.extract_header_section(text, section[0])
        return cls(extracted) if extracted is not None else None


def is_plain_text(node: mknode.MkNode) -> bool:
    """Return whether a node is a text as written (nothing rendered, loaded or annotated)."""
    if not isinstance(node, MkText) or type(node).get_text is not MkText.get_text:
        return False
    return not node.render_jinja and not node.annotations


def escape_tags(markdown: str) -> str:
    """Escape what Markdown would take for HTML tags outside code: the text shows `<T>`."""
    from mknodes.build import refcheck

    lines = markdown.split("\n")
    in_code = False  # indented code
    start = ""  # start of the block which indented lines may belong to
    # (Inline code is blanked out in the lines of the loop.)
    for lineno, line in refcheck.iter_markdown_lines(markdown):
        idx = lineno - 1
        if lines[idx].startswith(("    ", "\t")):
            follows_blank = idx == 0 or not lines[idx - 1].strip()
            in_code = in_code or (follows_blank and not INDENTED_CONTENT_RE.match(start))
        elif lines[idx].strip():
            in_code = False
            start = lines[idx]
        if not in_code:
            for match in reversed(list(TAG_RE.finditer(line))):
                pos = match.start()
                lines[idx] = f"{lines[idx][:pos]}&lt;{lines[idx][pos + 1 :]}"
    return "\n".join(lines)


if __name__ == "__main__":
    node = MkText("Test")
    print(repr(node))
