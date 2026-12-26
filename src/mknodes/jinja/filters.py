import html as html_lib
from typing import TYPE_CHECKING, Any

import jinjarope
from jinjarope import htmlfilters
import minijinja
import yamling

from mknodes.utils import yamlhelpers


if TYPE_CHECKING:
    from jinjarope.environment import StateContext

    import mknodes as mk
    from mknodes.info.linkprovider import LinkableType
    from mknodes.jinja.nodeenvironment import NodeEnvironmentBase
    from mknodes.utils.resources import JSFile, JSText


@jinjarope.pass_environment
def get_link(env: NodeEnvironmentBase, target: LinkableType, title: str | None = None) -> str:
    """Return a markdown link for given target.

    Target can be a class, a module, a MkPage, MkNav or a string.

    Args:
        env: jinja environment
        target: The thing to link to
        title: The title to use for the link
    """
    import mknodes as mk

    node = env.node
    page = node if isinstance(node, mk.MkPage) else node.parent_page
    return env.node.ctx.links.get_link(target, title, from_page=page)


@jinjarope.pass_environment
def get_url(env: NodeEnvironmentBase, target: LinkableType) -> str:
    """Return a URL for given target.

    Target can be a class, a module, a MkPage, MkNav or a string. The URL works in Markdown
    and in HTML: a `.md` path only if the site engine resolves it in both.

    Args:
        env: jinja environment
        target: The thing to link to
    """
    import mknodes as mk
    from mknodes import rendering

    node = env.node
    page = node if isinstance(node, mk.MkPage) else node.parent_page
    with rendering.html_output():
        return node.ctx.links.get_url(target, from_page=page)


def load_yaml(text: str, mode: yamlhelpers.YamlModeStr = "safe", **kwargs: Any) -> Any:
    """Load YAML text.

    Args:
        text: The text to load
        mode: "safe" only gives plain data, other tags are errors. "full" also loads files
              (`!include`) and environment variables (`!ENV`), "unsafe" builds Python objects,
              too, which can run any code. Only use these two for own text.
        kwargs: Keyword arguments passed to `yamling.load_yaml`
    """
    return yamling.load_yaml(
        text, mode=yamlhelpers.PlainLoader if mode == "safe" else mode, **kwargs
    )


def to_html(node: mk.MkNode) -> str:
    """Return HTML for given node.

    Args:
        node: The node to add a mod to
    """
    return node.to_html()


def apply_mod(node: mk.MkNode, mod_name: str, **kwargs: Any) -> mk.MkNode:
    """Apply a mod to given node.

    Args:
        node: The node to add a mod to
        mod_name: The name of the modification to add
        kwargs: Keyword arguments for the mod ctor
    """
    node.mods.add_mod(mod_name, **kwargs)
    return node


def add_annotation(node: mk.MkNode, num: int, annotation: str) -> mk.MkNode:
    """Add an annotation to given node.

    Args:
        node: The node to add an annotation to
        num: The annotation number
        annotation: The annotation itself
    """
    node.annotations[num] = annotation
    return node


@jinjarope.pass_context
def url(context: StateContext, value: str) -> str:
    """A Template filter to normalize URLs.

    Args:
        context: The environment context
        value: The value to normalize
    """
    url = page.url if (page := context.get("page")) else None
    return htmlfilters.normalize_url(str(value), url=url, base=context["base_url"])


@jinjarope.pass_context
def script_tag(context: StateContext, extra_script: str | JSFile | JSText | Any) -> Any:
    """Converts an extra script config value / JSResource to an HTML <script> tag line.

    Args:
        context: The environment context
        extra_script: The object to convert to a <script> tag
    """
    src = html_lib.escape(url(context, str(extra_script)), quote=True)
    html = f'<script src="{src}"'
    if not isinstance(extra_script, str):
        if script_type := (
            getattr(extra_script, "typ", None) or getattr(extra_script, "type", None)
        ):
            typ = html_lib.escape(str(script_type), quote=True)
            html += f' type="{typ}"'
        if extra_script.defer:
            html += " defer"
        if extra_script.async_:
            html += " async"
    html += "></script>"
    return minijinja.safe(html)
