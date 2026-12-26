import os
import pathlib
import re
from typing import TYPE_CHECKING, Any
import urllib.parse

import mknodes as mk
from mknodes.utils import classhelpers, linkreplacer, log


if TYPE_CHECKING:
    from mknodes.info import contexts


logger = log.get_logger(__name__)


README_NAMES = ("README.md", ".github/README.md", "readme.md")


def add_index_page(nav: mk.MkNav) -> mk.MkPage:
    """Add an index page showing the repository README (or the package description)."""
    page = nav.add_page(is_index=True, hide="toc")
    repo_path = nav.ctx.metadata.repository_path
    readme = next((p for name in README_NAMES if (p := repo_path / name).is_file()), None)
    if readme is not None:
        # A README is plain Markdown, not a template: code examples with `{{ ... }}`
        # must not be rendered by Jinja.
        page.metadata.render_macros = False
        page += mk.MkText(_get_readme_text(readme, nav.ctx))
    else:
        page += mk.MkText(nav.ctx.metadata.description)
    return page


def _get_readme_text(path: pathlib.Path, ctx: contexts.ProjectContext) -> str:
    """Return the text of the README with links which work on the start page.

    Relative links point to files of the repository. Files of the docs folder are part of
    the site, for all others link to the repository.
    """
    _, text = mk.Metadata.parse(path.read_text(encoding="utf-8"))
    root = ctx.metadata.repository_path.resolve()
    docs_dir = (ctx.docs_dir or root / "docs").resolve()
    repo_url = (ctx.metadata.repository_url or "").rstrip("/")
    branch = ctx.git.main_branch or "main"

    def convert(url: str, *, is_image: bool) -> str:
        link, suffix = re.fullmatch(r"([^?#]*)(.*)", url, re.DOTALL).groups()  # ty: ignore
        if not link or link.startswith("//") or re.match(r"[a-zA-Z][\w+.-]*:", link):
            return url
        folder = root if link.startswith("/") else path.resolve().parent
        target = folder / urllib.parse.unquote(link).lstrip("/")
        target = pathlib.Path(os.path.normpath(target))
        if not target.exists() or not target.is_relative_to(root):
            return url
        if target.is_relative_to(docs_dir) and target.is_file() and target.suffix != ".jinja":
            return linkreplacer.quote_path(target.relative_to(docs_dir).as_posix()) + suffix
        if not repo_url:
            return url
        kind = "raw" if is_image else "tree" if target.is_dir() else "blob"
        file = linkreplacer.quote_path(ctx.git.get_path(target.relative_to(root).as_posix()))
        return f"{repo_url}/{kind}/{branch}/{file}{suffix}"

    return linkreplacer.replace_urls(text, convert)


def add_api_docs(nav: mk.MkNav, section_name: str = "API") -> mk.MkNav | mk.MkDoc | None:
    """Add API docs for the import packages of the project.

    One package: an API section for it. Several packages (like `agentpool`,
    `agentpool_config`, ...): an API section with one sub-section per package.
    Packages which fail to import get skipped (with a warning). Projects without
    import package (docs only) get no API section (returns None).
    """
    names = nav.ctx.metadata.package_names
    if not names and nav.ctx.metadata.module is None:
        return None
    if len(names) <= 1:
        return nav.add_doc(section_name=section_name, recursive=True)
    api = nav.add_nav(section_name)
    for name in names:
        try:
            module = classhelpers.load_module(name)
        except Exception as e:  # noqa: BLE001
            logger.warning("Skipping API docs for %s: import failed (%s)", name, e)
            continue
        api.add_doc(module=module, section_name=name, recursive=True)
    return api


def populate_default_website(
    nav: mk.MkNav,
    static_pages: dict[str, str | dict | list] | None = None,
) -> mk.MkNav:
    """Fill given nav with a default website: README, API docs, CLI and dev infos."""
    add_index_page(nav)
    if static_pages:
        nav.parse.json(static_pages)
    add_api_docs(nav)
    nav.page_template.announcement_bar = mk.MkMetadataBadges("websites")
    if nav.ctx.metadata.cli or nav.ctx.metadata.cli_info:
        page = nav.add_page("CLI", hide="nav")
        page += mk.MkCliDoc(show_subcommands=True)

    dev_nav = nav.add_nav("Development")

    if nav.ctx.git.commits:  # (no changelog without git / before the first commit)
        page = dev_nav.add_page("Changelog")
        page += mk.MkChangelog()

    page = dev_nav.add_page("Contributing")
    page += mk.MkCommitConventions()

    page = dev_nav.add_page("Setting up the environment")
    page += mk.MkDevEnvSetup()
    page += mk.MkDevTools(header="Tools")

    page = dev_nav.add_page("Dependencies")
    page += mk.MkDependencyTable()
    page += mk.MkPipDepTree(direction="LR")

    page = dev_nav.add_page("License", hide="toc")
    page += mk.MkLicense()
    return nav


class MkDefaultWebsite(mk.MkNav):
    """Nav for showing a default website including API docs and environment infos."""

    def __init__(
        self,
        static_pages: dict[str, str | dict | list] | None = None,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        populate_default_website(self, static_pages)


def parse(root: mk.MkNav, theme: mk.Theme, pages: list[Any] | None = None) -> mk.MkNav:
    """Default build function.

    Builds the nav from the `pages` setting if given, otherwise creates a default
    website (README index page, API docs, CLI docs and development infos).
    """
    if not pages:
        populate_default_website(root)
        return root

    from mknodes.navs.navparser import parse_new_style_nav

    parse_new_style_nav(root, pages)
    return root
