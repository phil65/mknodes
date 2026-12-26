import ast
import contextlib
import os
import pathlib
from posixpath import join as urljoin
import re
from typing import TYPE_CHECKING, Any
from urllib import parse

import yaml

from mknodes.basenodes import mkcode, mklink
from mknodes.navs import folderpages, mknav
from mknodes.pages import metadata, mkpage
from mknodes.utils import classhelpers, helpers, log


if TYPE_CHECKING:
    import mknodes as mk


logger = log.get_logger(__name__)

# for SUMMARY.md parsing (list items with `*`, `-` or `+`)
SECTION_AND_FILE_RE = r"^[*+-] \[(.*)\]\((.*)\)"
SECTION_AND_FOLDER_RE = r"^[*+-] \[(.*)\]\((.*)\/\)"
SECTION_RE = r"^[*+-] (.*)"

# for ->MkNode parsing
ARGS_KWARGS_RE = r".*\((.*)\)"  # get brace content


def _parse_call_args(text: str) -> tuple[list[Any], dict[str, Any]]:
    """Return the literal arguments of a call like `MkText("a, b", x=1)` (none: `MkText`)."""
    call = ast.parse(text, mode="eval").body
    if not isinstance(call, ast.Call):
        return [], {}
    args = [ast.literal_eval(arg) for arg in call.args]
    kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords if kw.arg}
    return args, kwargs


def str2node(
    path: str | os.PathLike[str],
    name: str | None = None,
    parent: mk.MkNode | None = None,
    **kwargs: Any,
) -> mk.MkPage | mk.MkNav:
    """Parse given path, check for our -> syntax, and return a MkPage / MkNav.

    If -> is detected, return a MkPage containing given MkNode. Otherwise
    open / download the markdown file from given path and put that into an MkPage.

    Args:
        path: Path to build a MkPage for (Either path / URL or "-> MkNode")
        name: Name for given MkPage
        parent: Parent for the MkPage
        kwargs: Additional metadata for MkPage
    """
    import mknodes as mk

    path = os.fspath(path)
    logger.debug("Adding file %r", path)
    node_cls_name = path.removeprefix("->").strip().split("(")[0].strip()
    if path.startswith("->") and node_cls_name in mk.__all__:
        node_cls = getattr(mk, node_cls_name)
        args, node_kwargs = _parse_call_args(path.removeprefix("->").strip())
        msg = "Parsed: Node: %s, args: %s, kwargs: %s"
        logger.debug(msg, node_cls.__name__, args, node_kwargs)
        if issubclass(node_cls, mk.MkNav | mk.MkPage):
            return node_cls(*args, parent=parent, **node_kwargs)
        page = mk.MkPage(name, parent=parent, **kwargs)
        page += node_cls(*args, **node_kwargs)
        return page
    if path.startswith(r"{{"):
        page = mk.MkPage(name, parent=parent, **kwargs)
        page += mk.MkText(path, render_jinja=True)
        return page
    return mk.MkPage.from_file(path, title=name, parent=parent, **kwargs)


def _is_link(target: str) -> bool:
    """Return whether the target of a SUMMARY.md entry is a URL of another website."""
    return bool(re.match(r"(https?://|mailto:)", target, re.IGNORECASE))


def _add_file_content(
    page: mk.MkPage, path: pathlib.Path, folder: folderpages.SourceFolder | None = None
) -> None:
    """Add the text of a file to a page, its front matter fills the unset page metadata.

    Args:
        page: The page
        path: Path of the file
        folder: The folder the page belongs to (for links to its other files)
    """
    text = path.read_text(encoding="utf-8")
    try:
        data, text = metadata.Metadata.parse(text)
    except yaml.YAMLError as e:  # e.g. unknown tags
        logger.warning("Showing the front matter of %s as text: %s", path, e)
        data = metadata.Metadata()
    page.metadata.update({k: v for k, v in data.items() if page.metadata.get(k) is None})
    if folder is None:
        page += text
    else:
        page += folderpages.MkFileText(text, path, folder)
        folder.add_page(path, page)


def from_list(
    ls: list[dict[str, dict[str, Any] | str | list[Any]] | str], nav: mk.MkNav, base_path: str = ""
) -> None:
    """Parse given list recursively and add found content to given MkNav.

    Args:
        ls: List to parse
        nav: MkNav to attach found stuff to
        base_path: All found paths will be relative to this one if given.
    """
    for item in ls:
        match item:
            case dict():
                for name, val in item.items():
                    if isinstance(val, list) and helpers.is_url(name):
                        name = pathlib.Path(parse.urlsplit(name).path).name
                    from_dict({name: val}, nav, base_path=base_path)
            case str():
                path = urljoin(base_path, item)
                page = mkpage.MkPage.from_file(path)
                logger.debug("Adding page %s", path)
                nav += page


def from_dict(
    dct: dict[str, str | list[Any] | dict[str, Any]], nav: mk.MkNav, base_path: str = ""
) -> None:
    """Parse given dict recursively and add found content to given MkNav.

    Args:
        dct: Dictionary to parse
        nav: MkNav to attach found stuff to
        base_path: All found paths will be relative to this one if given.
    """
    base_path = base_path.replace("\\", "/")
    for k, v in dct.items():
        match v:
            case str():
                path = urljoin(base_path, v)
                nav += str2node(path=path, name=k, parent=nav)
            case dict():
                logger.debug("Adding nav %r", k)
                from_dict(v, nav.add_nav(k), base_path=base_path)
            case list():
                logger.debug("Adding nav %r", k)
                from_list(v, nav.add_nav(k), base_path=base_path)


class NavParser:
    """Class used for constructing MkNavs."""

    def __init__(self, nav: mk.MkNav) -> None:
        """Constructor.

        Args:
            nav: MkNav to use for routing
        """
        self._nav = nav

    def json(self, obj: list[Any] | dict[str, str | list[Any] | dict[str, Any]]) -> None:
        """Parse given list or dict and attach it to given MkNav.

        If no Nav is given, create a new one
        Args:
            obj: Dictionary / List to parse
        """
        match obj:
            case dict():
                from_dict(obj, self._nav)
            case list():
                from_list(obj, self._nav)

    def file(self, path: str | os.PathLike[str], **kwargs: Any) -> mk.MkNav:
        """Load an existing SUMMARY.md style file.

        For each indentation level in SUMMARY.md, a new sub-nav is created.

        Should support all SUMMARY.md options except wildcards.

        Args:
            path: Path to the file
            kwargs: Keyword arguments passed to the pages to create.
                    Can be used to hide the TOC for all pages for example.
        """
        path = pathlib.Path(path)
        if path.is_absolute():
            # relpath fails across drives on Windows: such a path stays absolute
            with contextlib.suppress(ValueError):
                path = pathlib.Path(os.path.relpath(path, pathlib.Path().absolute()))
        return self.text(
            path.read_text("utf-8"),
            path=path,
            **kwargs,
        )

    def text(self, text: str, path: pathlib.Path, **kwargs: Any) -> mk.MkNav:
        """Create a nav based on a SUMMARY.md-style list, given as text.

        This method parses a text input formatted similar to a SUMMARY.md file and
        creates a navigation structure based on it. For each indentation level in
        the input text, a new sub-nav is created. The method supports all SUMMARY.md
        options except wildcards.

        The method processes these patterns in the input text:
        1. Section and folder: Creates a subnav from a SUMMARY.md or index.py file.
        2. Section and file: Creates a page or a subnav with an index page.
        3. Section only: Creates a subnav from the indented lines following it.
        4. Title and URL: Creates a link in the menu.

        Args:
            text: The input text to parse, formatted like a SUMMARY.md file.
            path: The path of the file containing the input text.
            **kwargs: Additional keyword arguments passed to the pages to create.
                      Can be used to set common properties for all pages.

        Returns:
            The updated navigation structure after processing the input text.

        Examples:
            ```python
            parser = NavParser(nav)
            text = '''
            * [Section 1](folder1/)
            * [Page 1](page1.md)
            * Section 2/
                * [Subpage 1](subpage1.md)
                * [Subpage 2](subpage2.md)
            '''
            updated_nav = parser.text(text, pathlib.Path("path/to/file"))
            ```
        """
        lines = text.splitlines()
        for i, line in enumerate(lines):
            # * [Example](https://example.com)

            if (m := re.match(SECTION_AND_FILE_RE, line)) and _is_link(m[2]):
                if unindented := helpers.get_indented_lines(lines[i + 1 :]):
                    # A section can't be a link: the link is its first entry.
                    subnav = mknav.MkNav(m[1], parent=self._nav)
                    subnav.nav.add(m[1], mklink.MkLink(m[2], m[1], parent=subnav))
                    subnav.parse.text("\n".join(unindented), path=path, **kwargs)
                    self._nav.nav.add(m[1], subnav)
                else:
                    self._nav.nav.add(m[1], mklink.MkLink(m[2], m[1], parent=self._nav))
                logger.debug("Created link %s to %s", m[1], m[2])

            # * [Example](example_folder/)

            elif m := re.match(SECTION_AND_FOLDER_RE, line):
                folder_path = path.parent / m[2]
                if (file_path := (folder_path / "SUMMARY.md")).exists():
                    subnav = mknav.MkNav(m[1], parent=self._nav)
                    subnav.parse.file(file_path, **kwargs)
                elif (file_path := (folder_path / "index.py")).exists():
                    mod = classhelpers.import_file(file_path)
                    subnav = mod.nav
                    subnav.parent = self._nav
                else:
                    msg = "No SUMMARY.md / index.py found."
                    raise RuntimeError(msg)
                self._nav.nav.add(m[1], subnav)
                logger.debug("Created subsection %s from %s", m[1], file_path)

            # * [Example](example_folder/sub_1.md)

            elif m := re.match(SECTION_AND_FILE_RE, line):
                # if following section indented, it is a nav with an index page:
                if unindented := helpers.get_indented_lines(lines[i + 1 :]):
                    subnav = mknav.MkNav(m[1], parent=self._nav)
                    text = "\n".join(unindented)
                    subnav.parse.text(text, path=path, **kwargs)
                    page = subnav.add_page(is_index=True, **kwargs)
                    _add_file_content(page, path.parent / m[2])
                    msg = "Created subsection %s and loaded index page %s"
                    logger.debug(msg, m[1], m[2])
                    self._nav += subnav

                # if not, add as regular page:
                else:
                    p = m[2] if m[2].startswith(("->", r"{{")) else path.parent / m[2]
                    node = str2node(path=p, name=m[1], parent=self._nav, **kwargs)
                    self._nav.nav.add(m[1], node)
                    logger.debug("Created page %s from %s", m[1], m[2])

            # * Section/

            elif m := re.match(SECTION_RE, line):
                unindented = helpers.get_indented_lines(lines[i + 1 :]) or []
                logger.debug("Created subsection %s from text", m[1])
                subnav = mknav.MkNav(m[1], parent=self._nav)
                text = "\n".join(unindented)
                subnav.parse.text(text, path=path, **kwargs)
                self._nav.nav.add(m[1], subnav)
        return self._nav

    def folder(
        self,
        folder: str | os.PathLike[str],
        *,
        recursive: bool = True,
        **kwargs: Any,
    ) -> mk.MkNav:
        """Load a MkNav tree from a folder.

        This method creates a navigation structure based on the contents of a specified folder.
        It processes Markdown (.md) and HTML (.html) files, creating a hierarchical navigation
        tree that reflects the folder structure.

        Specific behaviors:
        - SUMMARY.md files are ignored.
        - index.md files become index pages for their respective folders.
        - Hidden folders (starting with '.' or '_') are ignored.
        - Page titles can be overridden using page metadata.
        - Links between the files are adapted to the paths of the pages. Images and other
          files are added to the website if a page links to them.
        - Folders without pages are left out.

        Args:
            folder: The folder to load .md and .html files from.
            recursive: Whether to include all files recursively from subfolders.
            **kwargs: Additional keyword arguments passed to the created pages.
                      Can be used to set global page properties, e.g., hiding TOC.

        Returns:
            A MkNav object representing the folder's navigation structure.

        Examples:
            ```python
            parser = NavParser(my_nav)
            folder_nav = parser.folder("docs/", recursive=True, toc=False)
            ```
        """
        folder = pathlib.Path(folder)
        self._add_folder(folder, folderpages.SourceFolder(folder), recursive, kwargs)
        return self._nav

    def _add_folder(
        self,
        folder: pathlib.Path,
        source: folderpages.SourceFolder,
        recursive: bool,
        kwargs: dict[str, Any],
    ) -> None:
        import mknodes as mk

        nav = self._nav
        paths = sorted(folder.iterdir())
        names = {path.stem for path in paths}
        for path in paths:
            is_hidden = path.name.startswith(("_", "."))
            if recursive and path.is_dir() and not is_hidden and any(path.iterdir()):
                path = folder / path.parts[-1]
                subnav = mk.MkNav(path.name)
                subnav.parse._add_folder(path, source, recursive, kwargs)
                if subnav.nav:
                    nav += subnav
                    logger.debug("Loaded subnav from from %s", path)
            elif path.name == "index.md":
                logger.debug("Loaded index page from %s", path)
                page = mk.MkPage(path=path.name, **kwargs)
                _add_file_content(page, path, source)
                if page.metadata.title is None:
                    page.title = nav.title or "Home"
                nav.index_page = page
            elif path.suffix in {".md", ".html"} and path.name != "SUMMARY.md":
                page = mk.MkPage(path=path.name, parent=nav, **kwargs)
                key = page.title  # from the file name
                _add_file_content(page, path, source)
                # A title used twice must not replace the other nav entry.
                if page.title not in names and page.title not in nav.nav:
                    key = page.title
                nav.nav.add(key, page)
                logger.debug("Loaded page from from %s", path)

    def module(
        self,
        module: str | os.PathLike[str],
        *,
        recursive: bool = True,
        **kwargs: Any,
    ) -> mk.MkNav:
        """Load a MkNav tree from a Module.

        This method creates a navigation structure from a given module. It iterates through
        the module's directory, creating pages for Python files and sub-navigations for
        subdirectories. Each Python file is displayed as a page with its content in a code box.

        Args:
            module: The module to load code files from. Can be a string path or a PathLike object.
            recursive: Whether to include all files recursively.
            **kwargs: Additional keyword arguments passed to the pages being created.
                These can be used to customize page properties, e.g., hiding the TOC.

        Returns:
            An MkNav object representing the navigation structure of the module.

        Example:
            ```python
            parser = NavParser()
            nav = parser.module("mknodes", recursive=True, hide_toc=True)
            ```
        """
        # if isinstance(module, types.ModuleType):
        #     module = inspecthelpers.get_file(module)
        for path in sorted(pathlib.Path(module).iterdir()):
            is_hidden = path.name.startswith(("_", "."))
            if recursive and path.is_dir() and not is_hidden and any(path.iterdir()):
                subnav = mknav.MkNav(path.name)
                subnav.parse.module(path, **kwargs)
                if subnav.nav:
                    self._nav += subnav
                    logger.debug("Loaded subnav from from %s", path)
            elif path.suffix in {".py"}:
                page = mkpage.MkPage(path=path.name, title=path.name, **kwargs)
                content = path.read_text(encoding="utf-8")
                page += mkcode.MkCode(content, linenums=1)
                self._nav += page
                logger.debug("Loaded page from from %s", path)
        return self._nav


def parse_new_style_nav(root_nav: mk.MkNav, items: list[dict[str, Any]] | dict[str, Any]) -> None:
    """Parse and add navigation items to the root navigation in a new style format.

    This function processes a list or dictionary of navigation items and adds them to the
    given root navigation. It supports various types of navigation items including pages,
    sub-navigations, and custom MkNode instances.

    The function recursively processes nested navigation structures and applies conditions
    for rendering items based on the environment.

    Args:
        root_nav: The root navigation object to which items will be added.
        items: A list or dictionary of navigation items to be parsed and added.

    Examples:
        ```python
        import mknodes as mk

        root_nav = mk.MkNav("Root")
        items = [
            {
                "type": "MkPage",
                "title": "Home",
                "is_homepage": True,
                "items": [
                    {"type": "MkHeader", "text": "Welcome"},
                    {"type": "MkText", "text": "This is the homepage."},
                ],
            },
            {
                "Home": [
                    {"About": "https://raw.githubusercontent.com/phil65/mknodes/main/README.md"}
                ]
            },
        ]
        parse_new_style_nav(root_nav, items)
        ```
    """
    import mknodes as mk

    if isinstance(items, dict):
        items = [items]
    for item in items:
        if "type" in item and "title" in item:
            if (condition := item.pop("condition", False)) and not root_nav.env.render_condition(
                condition
            ):
                continue
            kls = getattr(mk, item.pop("type"))
            title = item.pop("title")
            is_index = item.pop("is_index", False)
            is_homepage = item.pop("is_homepage", False)
            # `items` of other node types (`MkList`, ...) is an argument of the node.
            nodes = item.pop("items", []) if issubclass(kls, mk.MkPage | mk.MkNav) else []
            instance = kls(**item)
            match instance:
                case mk.MkPage():
                    instance._is_index = is_index
                    instance._is_homepage = is_homepage
                    instance.title = title
                    root_nav += instance
                    for node_dct in nodes:
                        if (
                            condition := node_dct.pop("condition", False)
                        ) and not instance.env.render_condition(condition):
                            continue
                        kls = getattr(mk, node_dct.pop("type"))
                        if header := node_dct.pop("title", None):
                            instance += mk.MkHeader(header)
                        instance += kls(**node_dct)
                case mk.MkNav():
                    instance.title = title
                    root_nav += instance
                    parse_new_style_nav(instance, nodes)
                case _:
                    page = root_nav.add_page(title, is_index=is_index, is_homepage=is_homepage)
                    page += instance
        else:
            for name, value in item.items():
                if isinstance(value, str):
                    root_nav += mk.MkPage.from_file(value, title=name)
                else:
                    parse_new_style_nav(root_nav.add_nav(name), value)


if __name__ == "__main__":
    log.basic()
    nav = mknav.MkNav()
    nav.parse.module("mknodes/src/manual/")
    print(nav)
