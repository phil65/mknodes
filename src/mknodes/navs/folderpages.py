"""Pages created from the files of a folder (`nav.parse.folder()`)."""

import os
import pathlib
import posixpath
import re
from typing import TYPE_CHECKING, Any
import urllib.parse

from mknodes.basenodes import mktext
from mknodes.utils import linkreplacer


if TYPE_CHECKING:
    import mknodes as mk


PAGE_SUFFIXES = {".md", ".html"}


def _normalize(path: pathlib.Path) -> pathlib.Path:
    return pathlib.Path(os.path.normpath(path.absolute()))


class SourceFolder:
    """The folder with the files, and the pages created from them."""

    def __init__(self, path: pathlib.Path) -> None:
        self.path = _normalize(path)
        self._pages: dict[pathlib.Path, mk.MkPage] = {}

    def add_page(self, path: pathlib.Path, page: mk.MkPage) -> None:
        self._pages[_normalize(path)] = page

    def find(self, path: pathlib.Path) -> mk.MkPage | pathlib.Path | None:
        """Return the page created from a file, or the path of another file in the folder.

        None for files outside of the folder, hidden ones and pages which weren't loaded.
        """
        path = _normalize(path)
        for name in (path, path / "index.md"):
            if name in self._pages:
                return self._pages[name]
        if not path.is_file() or path.suffix in PAGE_SUFFIXES:
            return None
        # (both: `../alias/img.png` can lead back into the folder through a symlink)
        if not path.is_relative_to(self.path):
            return None
        if not path.resolve().is_relative_to(self.path.resolve()):
            return None
        is_hidden = any(part.startswith(".") for part in path.relative_to(self.path).parts)
        return None if is_hidden else path


class MkFileText(mktext.MkText):
    """Text of a file whose links to other files of the folder work on the website.

    The path of a page isn't the one of its file (`getting-started.md` ->
    `getting_started.md`). Linked files which aren't pages (images, ...) are added to the
    website.
    """

    def __init__(self, text: str, path: pathlib.Path, folder: SourceFolder, **kwargs: Any) -> None:
        """Constructor.

        Args:
            text: The text
            path: Path of the file
            folder: The folder the page belongs to
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(text, **kwargs)
        self.path = path
        self.folder = folder

    def _find(self, url: str) -> tuple[mk.MkPage | pathlib.Path | None, str]:
        """Return the page / file for a URL, and the rest of the URL (`#anchor`)."""
        link = re.split(r"[?#]", url, maxsplit=1)[0]
        if not link or link.startswith("/") or re.match(r"[a-zA-Z][\w+.-]*:", link):
            return None, ""
        return self.folder.find(self.path.parent / urllib.parse.unquote(link)), url[len(link) :]

    def get_text(self) -> str:
        import mknodes as mk

        def convert(url: str, *, is_image: bool) -> str:
            target, rest = self._find(url)
            if not isinstance(target, mk.MkPage):
                return url
            return self.ctx.links.url_for_page(target, self.parent_page) + rest

        return linkreplacer.replace_urls(super().get_text(), convert)

    @property
    def files(self) -> dict[str, str | bytes]:
        """The linked files, at the same place relative to the page."""
        found: dict[str, str | bytes] = {}

        def collect(url: str, *, is_image: bool) -> str:
            target, _ = self._find(url)
            if isinstance(target, pathlib.Path):
                link = pathlib.Path(os.path.relpath(target, _normalize(self.path.parent)))
                path = posixpath.normpath("/".join([*self.resolved_parts, link.as_posix()]))
                found[path] = target.read_bytes()
            return url

        linkreplacer.replace_urls(super().get_text(), collect)
        return found | self._files


# Not a node for users: `<locals>` keeps it out of the lists of nodes (see `iter_subclasses`)
MkFileText.__qualname__ = "<locals>.MkFileText"
