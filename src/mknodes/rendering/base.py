"""Renderer base class: turns nodes into the Markdown of one flavour.

A renderer is a registry of rules (node type -> render function) for one Markdown
flavour. Nodes without a rule render themselves (`get_content()` /
`to_md_unprocessed()`), which produces Material for MkDocs flavoured Markdown.

The active renderer is stored in a context variable, so nested nodes, Jinja templates
(`{{ node }}`) and `str(node)` all render in the same flavour.
"""

from collections.abc import Callable
import contextlib
import contextvars
import re
from typing import TYPE_CHECKING, Any, ClassVar

from mknodes.inputs.store import InputPendingError, current_pass
from mknodes.utils import log, resources


if TYPE_CHECKING:
    from collections.abc import Generator

    import mknodes as mk
    from mknodes.basenodes import mknode
    from mknodes.basenodes.processors import TextProcessor
    from mknodes.build.output import BuildOutput


logger = log.get_logger(__name__)

# Render function: `def rule(node, renderer) -> str` (unprocessed Markdown).
type Rule = Callable[[Any, Renderer], str]


ICON_RE = re.compile(r":[+\w-]+:")


def remove_icons(text: str) -> str:
    """Remove the icons (`:mdi-file:`) and emojis from a text."""
    from pymdownx import twemoji_db

    def replace(match: re.Match[str]) -> str:
        name = match[0]
        is_icon = "-" in name.strip(":-") or name in twemoji_db.emoji or name in twemoji_db.aliases
        return "" if is_icon else name

    return ICON_RE.sub(replace, text)


class Renderer:
    """Renders nodes as Markdown of one flavour.

    Subclass it for a new flavour and register rules with the `rule` decorator.
    Rule lookup walks the node class hierarchy: a rule for `MkAdmonition` also renders
    `MkDetailsBlock`, unless a class in between renders itself (defines
    `get_content` / `to_md_unprocessed`) and has no rule of its own.
    Rules of parent renderer classes are inherited.
    """

    name: ClassVar[str] = "markdown"
    """Flavour name."""
    template_key: ClassVar[str | None] = None
    """`[output.<key>]` section of node files whose template serves as a rule."""
    resolves_html_links: bool = False
    """Whether the site engine also resolves `.md` links written as HTML (set by writers)."""
    shows_title: ClassVar[bool] = False
    """Whether pages start with their title as a heading (instead of front matter)."""
    has_mkdocstrings: bool = True
    """Whether the site has mkdocstrings, else `MkDocStrings` renders the API docs itself (set by writers)."""
    _rules: ClassVar[dict[type, Rule]] = {}
    _lookup_cache: ClassVar[dict[tuple[type[Renderer], type], Rule | None]] = {}

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        cls._rules = {}

    def __repr__(self) -> str:
        return f"{type(self).__name__}()"

    def heading_anchor(self, text: str) -> str:
        """Return the id of a heading which is the only one on its page."""
        return self.heading_anchors([text])[0]

    def heading_anchors(self, headings: list[str]) -> list[str]:
        """Return the ids the flavour's Markdown processor gives the headings of a page.

        Default: the ones of Python-Markdown's `toc` extension (MkDocs / Zensical).

        Args:
            headings: Markdown text of the headings, in the order of the page
        """
        import markdown

        md = markdown.Markdown(extensions=["toc", "attr_list"])
        lines = [f"# {' '.join(remove_icons(text).split())}" for text in headings]
        md.convert("\n\n".join(lines))
        return [token["id"] for token in md.toc_tokens]

    @classmethod
    def rule[R: Rule](cls, *node_types: type) -> Callable[[R], R]:
        """Decorator registering a render function for given node types."""

        def decorator(fn: R) -> R:
            for node_type in node_types:
                cls._rules[node_type] = fn
            Renderer._lookup_cache.clear()
            return fn

        return decorator

    @classmethod
    def find_rule(cls, node_type: type) -> Rule | None:
        """Return the rule for given node type (None: the node renders itself)."""
        key = (cls, node_type)
        if key not in Renderer._lookup_cache:
            Renderer._lookup_cache[key] = cls._find_rule(node_type)
        return Renderer._lookup_cache[key]

    @classmethod
    def _find_rule(cls, node_type: type) -> Rule | None:
        from mknodes.basenodes import mknode

        renderers = [r for r in cls.__mro__ if issubclass(r, Renderer)]
        for klass in node_type.__mro__:
            if not issubclass(klass, mknode.MkNode):
                break
            for renderer in renderers:
                if klass in renderer._rules:
                    return renderer._rules[klass]
            if template_rule := _get_template_rule(klass, renderers):
                return template_rule
            if "get_content" in klass.__dict__ or "to_md_unprocessed" in klass.__dict__:
                return None
        return None

    @classmethod
    def supports(cls, node_type: type) -> bool:
        """Return whether this renderer has an own rule for given node type."""
        return cls.find_rule(node_type) is not None

    def processors(self, node: mknode.MkNode) -> list[TextProcessor]:
        """Return the text processors to run on the Markdown of given node."""
        return node.get_processors()

    def finalize(self, output: BuildOutput, root: mk.MkNav) -> None:
        """Post-process a whole build (all pages rendered), in place. Default: nothing.

        Args:
            output: The build output
            root: The root nav of the build
        """

    def render(self, node: mknode.MkNode) -> resources.NodeContent:
        """Render given node (unprocessed Markdown) and collect its resources.

        Inside a render pass, a node reading a missing input renders empty: the pass
        gets discarded anyway, rendering on finds the other missing inputs as well.
        """
        try:
            if rule := self.find_rule(type(node)):
                # Rules only produce Markdown. Resources of nodes rendered by a rule
                # are flavour-specific and not collected yet.
                markdown = rule(node, self)
                return resources.NodeContent(markdown=markdown, resources=resources.Resources())
            return node.get_content()
        except InputPendingError:
            if current_pass() is None:
                raise
            return resources.NodeContent(markdown="", resources=resources.Resources())

    def render_markdown(self, node: mknode.MkNode) -> str:
        """Render the unprocessed Markdown of given node (see `render`)."""
        try:
            if rule := self.find_rule(type(node)):
                return rule(node, self)
            return node.to_md_unprocessed()
        except InputPendingError:
            if current_pass() is None:
                raise
            return ""

    def to_html(self, markdown: str, reqs: resources.Resources | None = None) -> str:
        """Convert Markdown of this flavour to HTML (with a parser knowing the flavour).

        The default uses Python-Markdown with the Markdown extensions of given resources
        (Material flavour). See `mknodes.rendering.html`.
        """
        from mknodes.rendering import html as html_render

        return html_render.python_markdown(markdown, reqs)

    def process(self, node: mknode.MkNode, text: str) -> str:
        """Run the text processors of given node on given text."""
        for proc in self.processors(node):
            text = proc.run(text)
        return text

    def render_child(self, node: mknode.MkNode) -> resources.NodeContent:
        """Render a child node: content with the node's processors applied."""
        content = self.render(node)
        content.markdown = self.process(node, content.markdown)
        content.resources.merge(self.attached_resources(node))
        return content

    def attached_resources(self, node: mknode.MkNode) -> resources.Resources:
        """Return the resources of the annotations and footnotes of given node.

        The processors only add their Markdown, so `render` doesn't include them.
        """
        req = resources.Resources()
        for notes in (node.annotations, getattr(node, "footnotes", None)):
            if notes:
                req.merge(self.render(notes).resources)
        return req

    def render_children(
        self,
        nodes: list[mknode.MkNode],
        separator: str = "\n\n",
    ) -> str:
        """Render given nodes as children and join their Markdown."""
        return separator.join([(self.render_child(node)).markdown for node in nodes])


def _get_template_rule(klass: type, renderers: list[type[Renderer]]) -> Rule | None:
    """Return a rule rendering the `[output.<key>]` template of the class's node file."""
    from mknodes.info import nodefile

    keys = [r.template_key for r in renderers if r.template_key]
    if not keys:
        return None
    try:
        file = nodefile.get_nodefile(klass)
    except AssertionError, TypeError, OSError:  # classes without a source file
        return None
    if not file:
        return None
    template = next((file.output[k].template for k in keys if k in file.output), None)
    if template is None:
        return None

    def render_template(node: mknode.MkNode, renderer: Renderer) -> str:
        return node.env.render_string(template)

    return render_template


class MaterialRenderer(Renderer):
    """Material for MkDocs flavour (the default): nodes render themselves."""

    name = "material"

    def __init__(self, *, blocks: bool = False) -> None:
        """Constructor.

        Args:
            blocks: Render admonitions, collapsible details and tabs using
                    `pymdownx.blocks` (`///`) syntax instead of indented syntax.
        """
        self.blocks = blocks

    def __repr__(self) -> str:
        if self.blocks:
            return f"{type(self).__name__}(blocks={self.blocks})"
        return f"{type(self).__name__}()"

    def finalize(self, output: BuildOutput, root: mk.MkNav) -> None:
        """Without mkdocstrings, link the `[title][dotted.path]` references here."""
        if not self.has_mkdocstrings:
            from mknodes.build import refcheck

            refcheck.link_references(output, inventory=root.ctx.links.inv_manager)


_current: contextvars.ContextVar[Renderer] = contextvars.ContextVar(
    "mknodes_renderer",
    default=MaterialRenderer(),  # noqa: B039
)


def current() -> Renderer:
    """Return the active renderer."""
    return _current.get()


@contextlib.contextmanager
def use(renderer: Renderer) -> Generator[Renderer]:
    """Make given renderer the active one inside the context."""
    token = _current.set(renderer)
    try:
        yield renderer
    finally:
        _current.reset(token)


# Whether mknodes itself turns the Markdown currently rendered into HTML.
_html_output: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "mknodes_html_output",
    default=False,
)


@contextlib.contextmanager
def html_output() -> Generator[None]:
    """Mark that mknodes itself turns the Markdown rendered inside the context into HTML."""
    token = _html_output.set(True)
    try:
        yield
    finally:
        _html_output.reset(token)


def needs_page_urls() -> bool:
    """Return whether links rendered now need the URL of a page instead of its `.md` path.

    Site engines resolve the paths in Markdown, but most of them don't in HTML.
    """
    return _html_output.get() and not current().resolves_html_links


# Jinja environment of the page currently rendered for a later Jinja pass (or None).
_jinja_pass: contextvars.ContextVar[Any] = contextvars.ContextVar(
    "mknodes_jinja_pass",
    default=None,
)


@contextlib.contextmanager
def jinja_pass(env: Any) -> Generator[None]:
    """Mark that the Markdown rendered inside the context goes through a Jinja pass.

    Text marked with `literal()` inside the context gets protected from that pass.

    Args:
        env: The Jinja environment of the pass (None: no pass)
    """
    token = _jinja_pass.set(env)
    try:
        yield
    finally:
        _jinja_pass.reset(token)


def in_jinja_pass() -> bool:
    """Return whether the Markdown rendered now goes through a Jinja pass."""
    return _jinja_pass.get() is not None


def literal(text: str) -> str:
    """Mark text as data (docstrings, signatures, ...): the page's Jinja pass keeps it as is.

    Outside a `jinja_pass()` context (no pass follows) or for text without Jinja
    syntax, the text is returned unchanged. Otherwise it gets wrapped into a raw block
    of the pass's environment.
    """
    env = _jinja_pass.get()
    if env is None:
        return text
    markers = (env.variable_start_string, env.block_start_string, env.comment_start_string)
    has_line_syntax = env.line_statement_prefix or env.line_comment_prefix
    if not has_line_syntax and not any(m in text for m in markers):
        return text
    start, end = env.block_start_string, env.block_end_string
    # `+` keeps the whitespace around the tags (lstrip_blocks / trim_blocks).
    raw, endraw = f"{start}+ raw {end}", f"{start}+ endraw +{end}"
    # An `endraw` tag inside the text would end the block: emit it (and any following
    # newlines, which minijinja's trim_blocks would drop after the reopened `raw`) as a
    # string expression.
    pattern = re.compile(rf"{re.escape(start)}[-+]?\s*endraw\s*[-+]?{re.escape(end)}\n*")
    var_start, var_end = env.variable_start_string, env.variable_end_string
    text = pattern.sub(lambda m: f"{endraw}{var_start} {m.group()!r} {var_end}{raw}", text)
    # Leading newlines stay outside: minijinja's trim_blocks drops one after the raw tag.
    body = text.lstrip("\n")
    return f"{text[: len(text) - len(body)]}{raw}{body}{endraw}"
