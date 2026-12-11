"""GitHub flavour: GFM plus GitHub alerts and the HTML GitHub renders.

Nodes without a rule here (and without an `[output.github]` template in their node
file) render their default (Material) Markdown.
"""

# Lazy on Python 3.15+ (PEP 810; a no-op before): griffe is only used inside functions.
__lazy_modules__ = ["griffe"]

import html
import re
from typing import TYPE_CHECKING, Any
import urllib.parse

import griffe

import mknodes as mk
from mknodes.basenodes import processors
from mknodes.rendering import apidocs, base, materialtext
from mknodes.utils import log


if TYPE_CHECKING:
    from mknodes.basenodes import mknode
    from mknodes.build.output import BuildOutput
    from mknodes.utils import resources


logger = log.get_logger(__name__)

# Admonition type -> GitHub alert type (GitHub only knows these five).
ALERT_TYPES = {
    "note": "NOTE",
    "abstract": "NOTE",
    "info": "NOTE",
    "example": "NOTE",
    "quote": "NOTE",
    "tip": "TIP",
    "success": "TIP",
    "question": "TIP",
    "important": "IMPORTANT",
    "warning": "WARNING",
    "failure": "CAUTION",
    "danger": "CAUTION",
    "bug": "CAUTION",
}

PROGRESS_WIDTH = 10


class GithubRenderer(base.Renderer):
    """Renders GitHub flavoured Markdown (READMEs, issues, wikis)."""

    name = "github"
    template_key = "github"

    def heading_anchor(self, text: str) -> str:
        """GitHub's heading ids: lowercase, punctuation removed, each space a `-`."""
        return re.sub(r"[^\w\- ]", "", text.strip().lower()).replace(" ", "-")

    def to_html(self, markdown: str, reqs: resources.Resources | None = None) -> str:
        from mknodes.rendering import html as html_render

        return html_render.comrak(markdown, reqs, flavor=self.name)

    def processors(self, node: mknode.MkNode) -> list[processors.TextProcessor]:
        result: list[processors.TextProcessor] = []
        for proc in node.get_processors():
            match proc:
                case processors.AppendCssClassesProcessor():
                    pass  # GitHub has no attribute lists
                case processors.PrependMetadataProcessor():
                    # GitHub shows front matter as a table: use the title only.
                    if title := proc.meta.title:
                        result.append(PrependTitleProcessor(title))
                case _:
                    result.append(proc)
        if isinstance(node, mk.MkPage):
            result.append(MaterialTextProcessor())
        if isinstance(node, mk.MkContainer):
            result.append(BlankLinesProcessor())
        return result

    def finalize(self, output: BuildOutput, root: mk.MkNav) -> None:
        """Link `[title][dotted.path]` references (GitHub has no autorefs)."""
        from mknodes.build import refcheck

        refcheck.link_references(output, inventory=root.ctx.links.inv_manager)


def _material_admonition(adm: materialtext.Admonition) -> str:
    if adm.collapsible:
        return details(adm.title or adm.typ.capitalize(), adm.text, open_=adm.expanded)
    return alert(adm.typ, adm.text, adm.title)


def _material_tabs(tabs: list[materialtext.Tab]) -> str:
    selected = next((i for i, tab in enumerate(tabs) if tab.selected), 0)
    return "\n".join(
        details(tab.title, tab.text, open_=i == selected) for i, tab in enumerate(tabs)
    )


def _material_fence(fence: str, info: str) -> str:
    """Plain language info string, the title as bold line above the block."""
    if "=" not in info and not info.strip().startswith("{"):
        return f"{fence}{info}"  # no Material options (`rust,ignore`, `admonish note`)
    lang, options = materialtext.parse_fence_info(info)
    line = f"{fence}{lang}"
    return f"**{options['title']}**\n\n{line}" if options.get("title") else line


def material_block(block: materialtext.Block) -> str:
    """PyMdown blocks: details / admonitions / tabs as GitHub blocks, others: the content."""
    if block.name in {"details", "tab"}:
        return details(block.argument or block.name.capitalize(), block.text)
    if block.name == "admonition" or block.name in ALERT_TYPES:
        typ = "note" if block.name == "admonition" else block.name
        return alert(typ, block.text, block.argument)
    return block.text


def _material_autodoc(path: str, options: dict[str, Any]) -> str:
    """`::: path` directives: API docs from Griffe (GitHub has no mkdocstrings)."""
    return api_docs(path, options)


MATERIAL_CONVERTERS = materialtext.Converters(
    admonition=_material_admonition,
    tabs=_material_tabs,
    fence_info=_material_fence,
    block=material_block,
    autodoc=_material_autodoc,
)


class MaterialTextProcessor(processors.TextProcessor):
    """Convert hand-written Material blocks (admonitions, tabs) of a page."""

    ID = "material_text"

    def run(self, text: str) -> str:
        return materialtext.convert(text, MATERIAL_CONVERTERS)


class BlankLinesProcessor(processors.TextProcessor):
    """Collapse runs of blank lines outside code fences into one.

    Blocks ending with a newline (`<details>`, alerts) joined by blank lines would leave
    2-3 blank lines in a row.
    """

    ID = "blank_lines"

    def run(self, text: str) -> str:
        return collapse_blank_lines(text)


def collapse_blank_lines(text: str) -> str:
    """Return text with at most one blank line in a row (code fences stay untouched)."""
    from mknodes.build.fencecheck import FENCE_RE

    out: list[str] = []
    fence: str | None = None
    for line in text.split("\n"):
        if match := FENCE_RE.match(line):
            mark, info = match["fence"], match["info"].strip()
            if fence is None:
                if not (mark[0] == "`" and "`" in info):  # inline code, not a fence
                    fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) and not info:
                fence = None
        elif fence is None and not line.strip() and out and not out[-1].strip():
            continue
        out.append(line)
    return "\n".join(out)


class PrependTitleProcessor(processors.TextProcessor):
    """Prepend a `# title` heading unless the text already starts with one."""

    ID = "prepend_title"

    def __init__(self, title: str) -> None:
        self.title = title

    def run(self, text: str) -> str:
        if text.lstrip().startswith("# "):
            return text
        return f"# {self.title}\n\n{text}"


def quote(text: str) -> str:
    """Prefix every line with `> ` (blank lines with `>`)."""
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def alert(typ: str, text: str, title: str | None = None) -> str:
    """Return a GitHub alert block (`> [!NOTE]`)."""
    kind = ALERT_TYPES.get(typ, "NOTE")
    body = f"**{title}**\n\n{text}" if title else text
    return f"> [!{kind}]\n{quote(body.strip())}\n"


def details(summary: str, text: str, *, open_: bool = False) -> str:
    """Return a collapsible `<details>` block (Markdown content needs blank lines)."""
    tag = "<details open>" if open_ else "<details>"
    return f"{tag}\n<summary>{html.escape(summary)}</summary>\n\n{text.strip()}\n\n</details>\n"


@GithubRenderer.rule(mk.MkAdmonition)
def render_admonition(node: mk.MkAdmonition, r: base.Renderer) -> str:
    if not node.title and not node.get_items():
        return ""
    text = r.render_children(node.get_items())
    if node.annotations:
        text = f"{text}\n\n{r.render_markdown(node.annotations)}"
    if node.collapsible:
        summary = node.title or node.typ.capitalize()
        return details(summary, text, open_=bool(node.expanded))
    if _inside_alert(node):  # GitHub renders alerts only at the top level
        label = node.title or node.typ.capitalize()
        return quote(f"**{label}**\n\n{text.strip()}") + "\n"
    return alert(node.typ, text, node.title)


def _inside_alert(node: mknode.MkNode) -> bool:
    """Whether an ancestor of given node renders as a GitHub alert (a blockquote)."""
    parent = node.parent
    while parent is not None:
        if isinstance(parent, mk.MkCompactAdmonition):
            return True
        if isinstance(parent, mk.MkAdmonition) and not parent.collapsible:
            return True
        parent = parent.parent
    return False


@GithubRenderer.rule(mk.MkCompactAdmonition)
def render_compact_admonition(node: mk.MkCompactAdmonition, r: base.Renderer) -> str:
    text = node.get_text()
    if isinstance(text, mk.MkNode):
        text = (r.render_child(text)).markdown
    return alert(node.typ or "note", text)


@GithubRenderer.rule(mk.MkDetailsBlock)
def render_details_block(node: mk.MkDetailsBlock, r: base.Renderer) -> str:
    text = r.render_children(node.get_items())
    return details(node.title or node.typ.capitalize(), text, open_=bool(node.expanded))


@GithubRenderer.rule(mk.MkBlock)
def render_block(node: mk.MkBlock, r: base.Renderer) -> str:
    """Unknown PyMdown blocks: keep the content, drop the block."""
    return r.render_children(node.get_items())


# Elements whose content is not Markdown (and must not get blank lines inserted).
RAW_HTML_TAGS = {"pre", "code", "canvas", "math", "option", "script", "style", "picture"}


@GithubRenderer.rule(mk.MkHtmlBlock)
def render_html_block(node: mk.MkHtmlBlock, r: base.Renderer) -> str:
    """The element itself (`/// html | picture` -> `<picture>...</picture>`).

    Markdown content gets surrounded by blank lines (GitHub only parses Markdown
    separated from HTML tags), HTML / raw content stays tight.
    """
    text = (r.render_children(node.get_items())).strip()
    tag = node.argument or "div"
    attrs = "".join(
        f' {k}="{html.escape(str(v), quote=True)}"'
        for k, v in node.attributes.items()
        if k != "markdown" and v is not None
    )
    mode = node.markdown_mode
    if mode in {"raw", "html"} or tag in RAW_HTML_TAGS or text.startswith("<"):
        return f"<{tag}{attrs}>\n{text}\n</{tag}>"
    if mode == "inline" or tag == "span":
        return f"<{tag}{attrs}>{text}</{tag}>"
    return f"<{tag}{attrs}>\n\n{text}\n\n</{tag}>"


def _markdown_in_html(tag: str, text: str, attrs: str = "") -> str:
    """Return an HTML element with Markdown content (blank lines make GitHub parse it)."""
    return f"<{tag}{attrs}>\n\n{text.strip()}\n\n</{tag}>"


@GithubRenderer.rule(mk.MkSpeechBubble)
def render_speech_bubble(node: mk.MkSpeechBubble, r: base.Renderer) -> str:
    text = r.render_children(node.get_items())
    klass = f"speech {node.arrow}" if node.arrow else "speech"
    return _markdown_in_html("div", text, f' class="{klass}"')


@GithubRenderer.rule(mk.MkHtmlTable)
def render_html_table(node: mk.MkHtmlTable, r: base.Renderer) -> str:
    """HTML table with unescaped Markdown cells (Material: `<table markdown="1">`)."""
    data = node.data
    if not any(data[k] for k in data):
        return ""
    head = "".join(f"<th>{html.escape(str(k))}</th>" for k in data)
    rows = [f"<tr>{head}</tr>"]
    for row in node.iter_rows():
        cells = [_markdown_in_html("td", (r.render_child(item)).markdown) for item in row]
        rows.append("<tr>\n{}\n</tr>".format("\n".join(cells)))
    return "<table>\n{}\n</table>".format("\n".join(rows))


def shields_badge_url(label: str, value: str | None = None, color: str | None = None) -> str:
    """Return the URL of a static shields.io badge."""

    def escape(text: str) -> str:
        return urllib.parse.quote(text.replace("-", "--").replace("_", "__"), safe="")

    parts = [escape(label), escape(value)] if value else [escape(label)]
    color = urllib.parse.quote((color or "blue").lstrip("#"), safe="")
    return f"https://img.shields.io/badge/{'-'.join(parts)}-{color}"


@GithubRenderer.rule(mk.MkBadge)
def render_badge(node: mk.MkBadge, r: base.Renderer) -> str:
    """A shields.io badge image (GitHub drops inline SVG)."""
    url = shields_badge_url(node.label, node.value, node.badge_color)
    alt = f"{node.label}: {node.value}" if node.value else node.label
    image = f"![{alt}]({url})"
    return f"[{image}]({target})" if (target := node.get_url()) else image


@GithubRenderer.rule(mk.MkTab, mk.MkTabBlock)
def render_tab(node: mk.MkTab | mk.MkTabBlock, r: base.Renderer) -> str:
    text = r.render_children(node.get_items())
    return details(node.title, text, open_=bool(node.select))


@GithubRenderer.rule(mk.MkTabContainer)
def render_tab_container(node: mk.MkTabContainer, r: base.Renderer) -> str:
    """Tabs become `<details>` blocks, the selected (or first) one expanded."""
    tabs = node.get_items()
    if not tabs:
        return ""
    selected = node.select_tab if node.select_tab is not None else 0
    if isinstance(selected, str):
        selected = node._get_tab_pos(selected)
    parts = []
    for i, tab in enumerate(tabs):
        text = r.render_children(tab.get_items())
        parts.append(details(tab.title, text, open_=i == selected))
    return "\n".join(parts)


@GithubRenderer.rule(mk.MkCode)
def render_code(node: mk.MkCode, r: base.Renderer) -> str:
    """Fenced code block with plain language info string (no attributes)."""
    text = node.get_text()
    fence = node.fence_for(text)
    code = f"{fence}{node.language or ''}\n{text}\n{fence}"
    return f"**{node.title}**\n\n{code}" if node.title else code


@GithubRenderer.rule(mk.MkKeys)
def render_keys(node: mk.MkKeys, r: base.Renderer) -> str:
    return "+".join(f"<kbd>{html.escape(key.capitalize())}</kbd>" for key in node.keys)


CRITIC_TAGS = {"addition": "ins", "deletion": "del", "highlight": "mark"}


@GithubRenderer.rule(mk.MkCritic)
def render_critic(node: mk.MkCritic, r: base.Renderer) -> str:
    text = r.render_children(node.get_items())
    if node.typ == "comment":
        return f"<!-- {text} -->"
    tag = CRITIC_TAGS[node.typ]
    return f"<{tag}>\n\n{text}\n\n</{tag}>"


@GithubRenderer.rule(mk.MkProgressBar)
def render_progress_bar(node: mk.MkProgressBar, r: base.Renderer) -> str:
    filled = round(node.percentage / 100 * PROGRESS_WIDTH)
    bar = "█" * filled + "░" * (PROGRESS_WIDTH - filled)
    label = f" {node.label}" if node.label else ""
    return f"`{bar}`{label}"


@GithubRenderer.rule(mk.MkDefinitionList)
def render_definition_list(node: mk.MkDefinitionList, r: base.Renderer) -> str:
    items = []
    for key, value in node.data.items():
        if isinstance(value, mk.MkNode):
            value = (r.render_child(value)).markdown
        text = value
        items.append(f"<dt>{html.escape(key)}</dt>\n<dd>\n\n{text.strip()}\n\n</dd>")
    return "<dl>\n" + "\n".join(items) + "\n</dl>\n"


def api_docs(obj: str | griffe.Object | griffe.Alias, options: dict[str, Any] | None = None) -> str:
    """API docs rendered from Griffe (for flavours without mkdocstrings)."""
    from mknodes.info import grifferegistry

    path = obj if isinstance(obj, str) else obj.path
    if isinstance(obj, str):
        try:
            obj = grifferegistry.registry.get_module(obj)
        except (KeyError, ImportError, griffe.AliasResolutionError) as e:
            logger.warning("Could not load API docs for %s: %s", path, e)
            return f"`{path}`"
    try:
        # Docstrings and signatures are data, not templates.
        return base.literal(apidocs.render(obj, options))
    except (griffe.AliasResolutionError, griffe.CyclicAliasError) as e:
        logger.warning("Could not render API docs for %s: %s", path, e)
        return f"`{path}`"


@GithubRenderer.rule(mk.MkDocStrings)
def render_docstrings(node: mk.MkDocStrings, r: base.Renderer) -> str:
    """API docs rendered from Griffe (GitHub has no mkdocstrings)."""
    obj = node.obj if isinstance(node.obj, griffe.Object) else node.obj_path
    return api_docs(obj, node.options)


ICONIFY_URL = "https://api.iconify.design/{prefix}/{name}.svg"


def icon_img(icon: str, *, height: str | int = 16, color: str | None = None) -> str:
    """Return an `<img>` of an Iconify icon (GitHub strips inline SVG and has no shortcodes)."""
    from mknodes.utils import iconcache

    prefix, _, name = iconcache.get_pyconify_key(icon).partition(":")
    params = {"height": str(height).removesuffix("px")}
    if color:
        params["color"] = color
    url = ICONIFY_URL.format(prefix=prefix, name=name)
    return f'<img src="{url}?{urllib.parse.urlencode(params)}" alt="{html.escape(name)}">'


@GithubRenderer.rule(mk.MkLink)
def render_link(node: mk.MkLink, r: base.Renderer) -> str:
    prefix = f"{icon_img(node._icon)} " if node._icon else ""
    tooltip = f' "{node.tooltip}"' if node.tooltip else ""
    return f"[{prefix}{node.get_title()}]({node.get_url()}{tooltip})"


@GithubRenderer.rule(mk.MkIcon)
def render_icon(node: mk.MkIcon, r: base.Renderer) -> str:
    return icon_img(node.icon_name, height=node.height or 24, color=node.color)


@GithubRenderer.rule(mk.MkMaterialBadge)
def render_material_badge(node: mk.MkMaterialBadge, r: base.Renderer) -> str:
    icon = icon_img(node.icon) if node.icon else ""
    content = f"{icon} <code>{html.escape(node.get_text())}</code>".strip()
    if not node.target:
        return content
    url = mk.MkLink(node.target, parent=node).get_url()
    return f"[{content}]({url})"
