"""Link replacer."""

import collections
import posixpath
import re
from typing import TYPE_CHECKING
import urllib.parse

from jinjarope import htmlfilters

from mknodes.utils import log


if TYPE_CHECKING:
    from collections.abc import Callable


logger = log.get_logger(__name__)


# For Regex, match groups are:
#       0: Whole markdown link e.g. [Alt-text](url)
#       1: Alt text
#       2: Full URL e.g. url + hash anchor
#       3: Filename e.g. filename.md
#       4: File extension e.g. .md, .png, etc.
#       5. hash anchor e.g. #my-sub-heading-link
AUTOLINK_RE = r"\[([^\]]+)\]\((([^)/]+\.(md|png|jpg))(#[^)\s]*)?)\)"
# URLs of images and links: `![x](url "title")`, `[x](<url>)`, `[label]: url`, `<img src="url">`
URL_RE = re.compile(
    r"""
    !\[[^\]]*\]\(\s*(?:<(?P<image_b>[^>\n]*)>|(?P<image>[^\s)<]+))
    |\]\(\s*(?:<(?P<link_b>[^>\n]*)>|(?P<link>[^\s)<]+))
    |^[ ]{0,3}\[[^\]\n]+\]:[ \t]*(?:<(?P<label_b>[^>\n]*)>|(?P<label>[^\s<]+))
    |<(?:img|source|video|audio)\b[^>]*?\ssrc=["'](?P<image_html>[^"']*)
    |<a\b[^>]*?\shref=["'](?P<link_html>[^"']*)
    """,
    re.VERBOSE | re.MULTILINE,
)


def quote_path(path: str) -> str:
    """Encode the characters of a file path which have a meaning in (Markdown) links."""
    return re.sub(r"[\s%?#()<>\"\\]", lambda m: urllib.parse.quote(m[0]), path)


def quote_target(target: str) -> str:
    """Encode the target of a menu entry: the path of a page, optionally with an anchor."""
    path, extension, anchor = target.partition(".md#")
    return f"{quote_path(path)}{extension}{anchor}"


def _mask_code(markdown: str) -> str:
    """Return a text of the same length without code blocks / inline code."""
    from mknodes.build import refcheck

    lines = markdown.split("\n")
    masked: list[str] = ["]" * len(line) for line in lines]  # (can't be part of a link title)
    for lineno, line in refcheck.iter_markdown_lines(markdown):
        masked[lineno - 1] = line.ljust(len(lines[lineno - 1]))
    return "\n".join(masked)


def replace_urls(markdown: str, convert: Callable[..., str]) -> str:
    """Replace the URLs of links and images (Markdown and HTML), but not in code.

    Args:
        markdown: Markdown text
        convert: Function returning the new URL: `convert(url, is_image=...)`
    """
    parts: list[str] = []
    end = 0
    for match in URL_RE.finditer(_mask_code(markdown)):
        group = next(name for name, value in match.groupdict().items() if value is not None)
        start, stop = match.span(group)
        url = convert(markdown[start:stop], is_image=group.startswith("image"))
        parts += [markdown[end:start], url]
        end = stop
    return "".join([*parts, markdown[end:]])


class LinkReplacer:
    def __init__(self) -> None:
        self.mapping: collections.defaultdict[str, list[str]] = collections.defaultdict(list[str])
        self.page_url = ""

    def _get_replacement(self, link: str, match: re.Match[str]) -> str:
        """Return the new link.

        Args:
            link: The link as written on the page
            match: Match for the link (code in its title is blanked out)
        """
        start = match.start()
        title = link[match.start(1) - start : match.end(1) - start]
        filename = urllib.parse.unquote(match.group(3).strip())
        if filename not in self.mapping:
            if match.string[start - 1 : start] == "!":
                return link  # an image of a file we don't know: keep it
            return f"`{title}`"
        filenames = self.mapping[filename]
        # A file next to the page wins (the link is relative to the page).
        sibling = posixpath.join(posixpath.dirname(self.page_url), filename)
        if sibling in filenames:
            target = sibling
        else:
            target = filenames[0]
            if len(filenames) > 1:
                text = "%s: %s has %s targets"
                logger.debug(text, self.page_url, match.group(3), len(filenames))
        url = htmlfilters.relative_url(quote_path(self.page_url), quote_path(target))
        return f"[{title}]({url}{match.group(5) or ''})"

    def replace(self, markdown: str, uri: str) -> str:
        if uri.endswith("SUMMARY.md"):
            return markdown
        self.page_url = uri
        parts: list[str] = []
        end = 0
        for match in re.finditer(AUTOLINK_RE, _mask_code(markdown)):
            link = markdown[match.start() : match.end()]
            parts += [markdown[end : match.start()], self._get_replacement(link, match)]
            end = match.end()
        return "".join([*parts, markdown[end:]])
