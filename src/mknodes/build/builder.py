"""DocBuilder: renders a node tree into an engine-neutral `BuildOutput`."""

from concurrent.futures import ThreadPoolExecutor
import contextlib
import contextvars
import dataclasses
import pathlib
import sys
from typing import TYPE_CHECKING

from mknodes import inputs, rendering
from mknodes.build import fencecheck, pagetemplates
from mknodes.build.output import BuildOutput, NavItem, Script, SiteMetadata
from mknodes.jinja import rendercache
from mknodes.mdlib import mdconverter
from mknodes.utils import coroutines, diagnostics, icons, log, resources


if TYPE_CHECKING:
    from collections.abc import Iterable

    import mknodes as mk
    from mknodes.inputs import InputRequest, InputStore


logger = log.get_logger(__name__)

# Folder (relative to the docs root) for CSS / JS / assets created by nodes.
ASSETS_DIR = "assets"
# Markdown extensions any node may need in the Material flavour (attributes of links /
# images, Markdown in HTML, icons). `MkNode.get_resources()` lists the same for `to_html()`,
# plus `pymdownx.magiclink`, which would change the hand-written text of sites.
BASE_EXTENSIONS: dict[str, dict[str, object]] = {
    "attr_list": {},
    "md_in_html": {},
    "pymdownx.emoji": {
        "emoji_index": icons.site_twemoji,
        "emoji_generator": icons.site_to_svg,
    },
}


def _page_span(page: mk.MkPage) -> contextlib.AbstractContextManager[object]:
    """Return a logfire span for rendering the page, if logfire is in use.

    logfire is optional (`mknodes[logfire]`). Whoever configures it (the `mknodes` CLI,
    an application) has imported it, so a module that is not imported means no traces,
    and rendering doesn't pay for importing it.
    """
    logfire = sys.modules.get("logfire")
    if logfire is None:
        return contextlib.nullcontext()
    return logfire.span("Rendering page {page.title}", page=page)


def _render_page_jinja(page: mk.MkPage, md: str) -> str:
    """Render the page Markdown with Jinja (skipped if it contains no Jinja syntax).

    Compiling a whole page is expensive; text without delimiters renders to itself
    (newlines normalized, one trailing newline dropped).
    """
    env = page.env
    markers = (env.variable_start_string, env.block_start_string, env.comment_start_string)
    if env.line_statement_prefix or env.line_comment_prefix or any(m in md for m in markers):
        return env.render_string(md)
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    if not env.keep_trailing_newline and md.endswith("\n"):
        md = md[:-1]
    return md.replace("\n", env.newline_sequence)


def _is_included(page: mk.MkPage) -> bool:
    return page.resolved_metadata.inclusion_level is not False


def _rename_sections(nodes: Iterable[mk.MkNode]) -> bool:
    """Give sections with the folder of another one a new one if both have an index page.

    Other pages with the same path get renamed (see `_rename_duplicates`), index pages
    need their name.

    Returns:
        Whether sections were renamed.
    """
    import mknodes as mk

    unique = list({id(node): node for node in nodes}.values())
    folders = {"/".join(nav.resolved_parts) for nav in unique if isinstance(nav, mk.MkNav)}
    owners: dict[str, mk.MkPage] = {}
    renamed = False
    for page in unique:
        if not isinstance(page, mk.MkPage) or not _is_included(page):
            continue
        nav = page.parent
        if not page.is_index() or page._is_homepage or not isinstance(nav, mk.MkNav):
            continue
        path = page.resolved_file_path
        other = owners.setdefault(path, page)
        if other is page:
            continue
        if other.parent is nav:  # a second index page of the section: a regular page
            page._is_index = False
            if not page.metadata.title and not page._path:
                page.path = "index"
        elif nav.parent is None:
            continue
        else:
            title = nav.title or "section"
            nav._folder = f"{title}_1"
            i = 1
            while "/".join(nav.resolved_parts) in folders:
                i += 1
                nav._folder = f"{title}_{i}"
            folders.add("/".join(nav.resolved_parts))
            owners[page.resolved_file_path] = page
        msg = "Pages %r and %r have the same path %s, renaming the second one to %s"
        logger.warning(msg, other.title, page.title, path, page.resolved_file_path)
        renamed = True
    return renamed


def _set_file_name(page: mk.MkPage, stem: str) -> None:
    page.path = stem
    page._file_name = f"{stem}.md"  # as it is, whatever file names titles get


def is_index_path(path: str) -> bool:
    """Return whether a page path is the one of an index page (not `my_index.md`)."""
    return pathlib.PurePosixPath(path).name in {"index.md", "README.md"}


def page_url(path: str) -> str:
    """Return the directory-style URL of a page path (`a/b.md`, `a/b/index.md` -> `a/b/`)."""
    p = pathlib.PurePosixPath(path)
    stem = p.with_suffix("")
    if is_index_path(path):
        return f"{stem.parent.as_posix()}/".removeprefix("./")
    return f"{stem.as_posix()}/"


def _rename_url_collisions(nodes: Iterable[mk.MkNode]) -> bool:
    """Give pages with the URL of an index page a new path (`a/b.md` and `a/b/index.md`).

    Returns:
        Whether pages were renamed.
    """
    import mknodes as mk

    unique = {id(node): node for node in nodes if isinstance(node, mk.MkPage)}
    pages = [page for page in unique.values() if _is_included(page)]
    paths = {page.resolved_file_path: page for page in pages}
    index_pages = {page_url(path): path for path in paths if is_index_path(path)}
    urls = {page_url(path) for path in paths}
    renamed = False
    for path, page in paths.items():
        url = page_url(path)
        if index_pages.get(url, path) == path:
            continue
        stem = page.path.removesuffix(".md")
        i = 1
        while page_url(f"{path.removesuffix('.md')}-{i}.md") in urls:
            i += 1
        _set_file_name(page, f"{stem}-{i}")
        new = page.resolved_file_path
        logger.warning("Page %s collides with %s, renaming to %s", path, index_pages[url], new)
        urls.add(page_url(new))
        renamed = True
    return renamed


def _rename_duplicates(nodes: Iterable[mk.MkNode]) -> bool:
    """Give pages with the path of another page a new one (`intro.md` -> `intro_1.md`).

    Index pages keep their path (engines rely on the name).

    Returns:
        Whether pages were renamed.
    """
    import mknodes as mk

    unique = {id(node): node for node in nodes if isinstance(node, mk.MkPage)}
    pages = [page for page in unique.values() if _is_included(page)]
    renamed = False
    for page in pages:
        if page.path == ".md":  # no title, or nothing of it can be used in a file name
            _set_file_name(page, "page")
            renamed = True
    fixed = {id(page) for page in pages if page.is_index() or page._is_homepage}
    taken: dict[str, mk.MkPage] = {}
    for page in sorted(pages, key=lambda page: id(page) not in fixed):
        taken.setdefault(page.resolved_file_path, page)
    for page in pages:
        path = page.resolved_file_path
        if taken[path] is page or id(page) in fixed:
            continue
        stem = page.path.removesuffix(".md")
        old_path = page._path
        for i in range(1, len(pages) + 1):
            _set_file_name(page, f"{stem}_{i}")
            if page.resolved_file_path not in taken:
                break
        else:  # a page class with a fixed path
            page.path = old_path
            continue
        new_path = page.resolved_file_path
        msg = "Pages %r and %r have the same path %s, renaming the second one to %s"
        logger.warning(msg, taken[path].title, page.title, path, new_path)
        taken[new_path] = page
        renamed = True
    return renamed


def _without_targets(items: list[NavItem], targets: set[str]) -> list[NavItem]:
    """Return the nav without the links to given pages, and without empty sections.

    Site engines show a section without pages as a link to `None`.
    """
    result = []
    for item in items:
        if item.target in targets:
            continue
        if item.is_section:
            item.children = _without_targets(item.children, targets)
            if not item.children:
                continue
        result.append(item)
    return result


def resolve_inputs(nodes: Iterable[mk.MkNode]) -> None:
    """Resolve the external inputs requested by given nodes (per inputs store).

    The fetches run concurrently in one event loop (a helper thread if one is running).
    Nodes whose requests can't be computed are skipped (they fail when rendering).
    """
    stores: dict[int, tuple[InputStore, list[InputRequest]]] = {}
    for node in nodes:
        try:
            requests = node.get_input_requests()
        except Exception as e:  # noqa: BLE001
            logger.debug("Could not get input requests of %r: %s", node, e)
            continue
        if requests:
            store = node.ctx.inputs
            stores.setdefault(id(store), (store, []))[1].extend(requests)
    if stores:
        coroutines.run_sync(_resolve(list(stores.values())))


async def _resolve(stores: list[tuple[InputStore, list[InputRequest]]]) -> None:
    for store, requests in stores:
        await store.resolve(requests)


@dataclasses.dataclass
class PageResult:
    """Result of rendering a single page."""

    path: str
    markdown: str
    resources: resources.Resources


@dataclasses.dataclass
class _Attempt:
    """A page rendered in a render pass (`render` non-empty: inputs were missing)."""

    page: mk.MkPage
    result: PageResult | None
    render: inputs.RenderPass
    diagnostics: list[diagnostics.Diagnostic]
    error: Exception | None


class DocBuilder:
    """Renders a node tree (root `MkNav` + optional theme) into a `BuildOutput`.

    For each page: render the Markdown in the chosen flavour, collect its resources,
    wire up its page template and optionally render it with Jinja. Afterwards the
    resources of all pages (+ theme) get turned into assets, stylesheets, scripts and
    Markdown extensions, and the nav into a `NavItem` tree.
    """

    def __init__(
        self,
        *,
        flavor: str | rendering.Renderer | None = None,
        render_jinja: bool = True,
        show_page_info: bool = False,
        global_resources: bool = True,
        max_workers: int | None = None,
        unique_urls: bool = False,
    ) -> None:
        """Constructor.

        Args:
            flavor: Markdown flavour to render (default: the active renderer, Material).
            render_jinja: Render pages with their Jinja environment (pages can opt out
                          with the `render_macros: false` metadata).
            show_page_info: Append a collapsible box with build info to every page
                            (pages can override with the `show_page_info` metadata).
            global_resources: Collect page CSS / JS for the whole site. If False, they get
                              moved into the page templates (only these pages load them).
            max_workers: Render pages in that many threads (default: sequentially).
            unique_urls: Rename pages with the URL of an index page (`guide.md` and
                         `guide/index.md`): engines with directory-style URLs lose one.
        """
        self.renderer = rendering.get_renderer(flavor)
        self.render_jinja = render_jinja
        self.show_page_info = show_page_info
        self.global_resources = global_resources
        self.max_workers = max_workers
        self.unique_urls = unique_urls

    def build(self, root: mk.MkNav, theme: mk.Theme | None = None) -> BuildOutput:
        """Render given tree.

        Rendering is sync and never fetches: the inputs of the nodes get resolved first,
        inputs found while rendering between render passes (see `mknodes.inputs`).

        Problems which don't stop the build (failed nodes, broken code fences, ...) get
        logged and collected in `BuildOutput.diagnostics`.

        Args:
            root: Root nav of the tree.
            theme: Theme whose resources, templates and extras get included.
        """
        with diagnostics.collect() as collected:
            output = self._build(root, theme)
        output.diagnostics = list(collected)
        return output

    def _build(self, root: mk.MkNav, theme: mk.Theme | None = None) -> BuildOutput:
        import mknodes as mk

        logger.info("Building documentation (flavor: %s)...", self.renderer.name)
        output = BuildOutput(
            metadata=SiteMetadata.from_context(root.ctx),
            flavor=self.renderer.name,
        )
        pages: list[mk.MkPage] = []
        excluded: list[mk.MkPage] = []
        navs: list[mk.MkNav] = []
        files: dict[str, str | bytes] = {}
        # Walk the tree in the target flavour: template nodes render once while their
        # children get collected and reuse that render for their content (renders
        # differ by whether a Jinja pass follows, see `rendering.literal()`).
        # Request pass: the walk runs in render passes (inputs read by templates while
        # rendering children get resolved, then the tree gets walked again), then the
        # inputs declared by the nodes get resolved concurrently.
        pass_env = root.env if self.render_jinja else None

        def walk() -> list[tuple[int, mk.MkNode]]:
            with rendering.use(self.renderer), rendering.jinja_pass(pass_env):
                theme_nodes = list(theme.iter_nodes()) if theme else []
                return [*theme_nodes, *root.iter_nodes()]

        all_nodes = inputs.run_passes(walk)
        nodes = [node for _, node in all_nodes]
        renamed = _rename_sections(nodes) | _rename_duplicates(nodes)
        if self.unique_urls:
            renamed |= _rename_url_collisions(nodes)
        if renamed:
            # Templates rendered by the walk can contain links to the renamed pages.
            rendercache.invalidate_all()
            all_nodes = inputs.run_passes(walk)
        for _, node in all_nodes:
            for path, content in node.files.items():
                if files.get(path, content) != content:
                    msg = f"A file of {type(node).__name__} replaces another one with this path"
                    diagnostics.report("file", msg, page=path)
                files[path] = content
            match node:
                case mk.MkPage() as page if _is_included(page):
                    pages.append(page)
                case mk.MkPage() as page:
                    excluded.append(page)
                case mk.MkNav() as nav:
                    navs.append(nav)
        # Resolve phase: fetch the external inputs of all nodes concurrently.
        resolve_inputs(node for _, node in all_nodes)
        # Nav templates first: pages inherit the template reference of their navs.
        for nav in navs:
            pagetemplates.update_nav_template(nav)
        with rendering.use(self.renderer):
            results = self._render_pages(pages)

        def render_navs() -> list[resources.Resources]:
            with rendering.use(self.renderer):
                return [self.renderer.render(nav).resources for nav in navs]

        nav_resources = inputs.run_passes(render_navs)

        req = resources.Resources()
        if self.renderer.name == "material":
            req.markdown_extensions.update({k: dict(v) for k, v in BASE_EXTENSIONS.items()})
        owners: dict[str, mk.MkPage] = {}
        for page, result in zip(pages, results):
            if owners.setdefault(result.path, page) is not page:
                other = owners[result.path]
                msg = f"{page.title!r} replaces {other.title!r}, which has the same path"
                diagnostics.report("page", msg, page=result.path)
            files[result.path] = result.markdown
            output.page_resources[result.path] = result.resources
            req.merge(result.resources)
        for res in nav_resources:
            req.merge(res)
        for page in pages:
            if page._edit_path:
                path = pathlib.PurePath(page.resolved_file_path).as_posix()
                output.edit_paths[path] = page._edit_path
        self._add_files(output, files)
        self.renderer.finalize(output, root)
        for path, md in output.pages.items():
            for problem in fencecheck.check_fences(md):
                location, _, message = problem.partition(": ")
                diagnostics.report("fence", message, page=path, location=location)
        if theme:
            req.merge(inputs.run_passes(theme.get_resources))
            theme.adapt_extensions(req.markdown_extensions)
        self._add_resources(output, req)
        templates = [p.template for p in pages] + [n.page_template for n in navs]
        if theme:
            templates += list(theme.templates)
        inputs.run_passes(lambda: self._add_templates(output, [t for t in templates if t]))
        output.nav = root.nav.to_nav_items()
        hidden = {pathlib.PurePath(page.resolved_file_path).as_posix() for page in excluded}
        output.nav = _without_targets(output.nav, hidden - output.pages.keys())
        if theme:
            theme.adapt_extras(output.extra)
        logger.info("Built %s pages, %s assets", len(output.pages), len(output.assets))
        return output

    def _render_pages(self, pages: list[mk.MkPage]) -> list[PageResult]:
        """Render pages in render passes: pages which read missing inputs render again.

        Rendering never fetches. A page reading an input which is not resolved yet gets
        discarded (with its diagnostics); after the pass the missing inputs of all pages
        get resolved and these pages render again.
        """
        done: dict[int, PageResult] = {}
        todo = pages
        for _ in range(inputs.passes.MAX_PASSES):
            missing = inputs.RenderPass()
            for attempt in self._render_attempts(todo):
                if attempt.render:
                    missing.merge(attempt.render)
                    continue
                diagnostics.emit(attempt.diagnostics)
                if attempt.error is not None:
                    raise attempt.error
                assert attempt.result is not None
                done[id(attempt.page)] = attempt.result
            if not missing:
                return [done[id(page)] for page in pages]
            coroutines.run_sync(inputs.passes.resolve_pending(missing))
            todo = [page for page in todo if id(page) not in done]
        raise inputs.passes.pending_error(missing)

    def _render_attempts(self, pages: list[mk.MkPage]) -> list[_Attempt]:
        if not self.max_workers or self.max_workers <= 1 or len(pages) <= 1:
            return [self._attempt(page) for page in pages]
        # Every page renders in a copy of the current context (active renderer, ...).
        contexts = [contextvars.copy_context() for _ in pages]
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futures = [pool.submit(c.run, self._attempt, p) for c, p in zip(contexts, pages)]
            return [future.result() for future in futures]

    def _attempt(self, page: mk.MkPage) -> _Attempt:
        """Render a page in its own render pass (missing inputs: render discarded)."""
        with diagnostics.deferred() as held, inputs.render_pass() as render:
            try:
                result = self._render_page(page)
            except Exception as e:  # noqa: BLE001
                return _Attempt(page, None, render, held, e)
        return _Attempt(page, result, render, held, None)

    def _render_page(self, page: mk.MkPage) -> PageResult:
        path = pathlib.PurePath(page.resolved_file_path).as_posix()
        with _page_span(page), diagnostics.page_context(path):
            return self._render_page_content(page, path)

    def _render_page_content(self, page: mk.MkPage, path: str) -> PageResult:
        logger.debug("Rendering page %s", path)
        render = page.metadata.get("render_macros")
        render_jinja = self.render_jinja if render is None else render
        # Data rendered into the page (docstrings, ...) gets protected from the Jinja pass.
        with rendering.jinja_pass(page.env if render_jinja else None):
            content = self.renderer.render(page)
            content.resources.merge(self.renderer.attached_resources(page))
            md = content.markdown
            if self.global_resources:
                req = content.resources
            else:
                req = pagetemplates.move_resources_to_template(page, content.resources)
            show_info = page.resolved_metadata.get("show_page_info")
            if self.show_page_info if show_info is None else show_info:
                info = self.renderer.render(pagetemplates.create_page_info(page, req))
                md = f"{md}\n\n{info.markdown}"
                req.merge(info.resources)
            # The template must be known before the metadata header gets rendered.
            pagetemplates.update_page_template(page)
            md = self.renderer.process(page, md)
        if render_jinja:
            md = _render_page_jinja(page, md)
        return PageResult(path=path, markdown=md, resources=req)

    @staticmethod
    def _add_files(output: BuildOutput, files: dict[str, str | bytes]) -> None:
        """Sort rendered pages and node files into pages (Markdown) and assets."""
        for path, content in files.items():
            posix = pathlib.PurePosixPath(pathlib.PurePath(path).as_posix())
            if posix.suffix == ".md" and isinstance(content, str):
                output.pages[str(posix)] = content
            else:
                output.assets[str(posix)] = content

    @staticmethod
    def _add_resources(output: BuildOutput, req: resources.Resources) -> None:
        """Turn resources into extensions, assets, stylesheets and scripts."""
        for name, cfg in req.markdown_extensions.items():
            output.markdown_extensions[name] = dict(cfg or {})
        for css in req.css:
            if isinstance(css, resources.CSSText):
                css_path = f"{ASSETS_DIR}/{css.resolved_filename}"
                output.assets[css_path] = css.content
            else:
                css_path = str(css)
            if css_path not in output.extra_css:
                output.extra_css.append(css_path)
        # Linked scripts first, then the ones written as assets.
        for js in sorted(req.js, key=lambda j: isinstance(j, resources.JSText)):
            if isinstance(js, resources.JSText):
                js_path = f"{ASSETS_DIR}/{js.resolved_filename}"
                output.assets[js_path] = js.content
            else:
                js_path = str(js)
            if all(s.path != js_path for s in output.extra_javascript):
                script = Script(js_path, js.defer, js.async_, js.typ or None)
                output.extra_javascript.append(script)
        for asset in req.assets:
            in_root = asset.target_dir == "docs_dir"
            asset_path = asset.filename if in_root else f"{ASSETS_DIR}/{asset.filename}"
            output.assets[asset_path] = asset.content

    @staticmethod
    def _add_templates(output: BuildOutput, templates: list[mk.PageTemplate]) -> None:
        """Render page templates (theme overrides) to HTML."""
        exts = output.markdown_extensions
        md = mdconverter.MdConverter(extensions=list(exts), extension_configs=exts)
        for template in templates:
            if template.filename and (html := template.build_html(md)):
                output.templates[template.filename] = html
