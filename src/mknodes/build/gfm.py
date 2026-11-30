"""GitHub Flavored Markdown (GFM) conversion utilities.

Converts MkDocs / PyMdown Extensions markdown constructs (admonitions, collapsible
details, content tabs, superfences attribute headers, `///` blocks, attribute lists,
YAML frontmatter) into clean GitHub Flavored Markdown suitable for GitHub Wiki and
GitHub repository rendering.
"""

from __future__ import annotations

import re
import textwrap


# Map MkDocs/Material admonition types to GitHub Alert types.
# GitHub supports: NOTE, TIP, IMPORTANT, WARNING, CAUTION.
ADMONITION_TO_GFM_ALERT: dict[str, str] = {
    "note": "NOTE",
    "info": "NOTE",
    "abstract": "NOTE",
    "summary": "NOTE",
    "tldr": "NOTE",
    "todo": "NOTE",
    "example": "NOTE",
    "quote": "NOTE",
    "cite": "NOTE",
    "tip": "TIP",
    "hint": "TIP",
    "success": "TIP",
    "check": "TIP",
    "done": "TIP",
    "important": "IMPORTANT",
    "question": "IMPORTANT",
    "help": "IMPORTANT",
    "faq": "IMPORTANT",
    "warning": "WARNING",
    "caution": "WARNING",
    "attention": "WARNING",
    "danger": "CAUTION",
    "error": "CAUTION",
    "failure": "CAUTION",
    "fail": "CAUTION",
    "missing": "CAUTION",
    "bug": "CAUTION",
}

_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\r?\n.*?\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
_ATTR_BRACE_LANG_RE = re.compile(r"\.([a-zA-Z0-9_+#-]+)")
_TITLE_ATTR_RE = re.compile(r"""title=(?:'([^']*)'|"([^"]*)")""")
_ADMONITION_RE = re.compile(
    r"^(!{3}|\?{3}\+?)\s+([a-zA-Z0-9_-]+)"
    r"(?:\s+(?:annotate|inline(?:\s+end)?))*"
    r'(?:\s+"([^"]*)")?\s*$'
)
_TAB_RE = re.compile(r'^===[+!]?\s+"([^"]*)"\s*$')
_SLASH_BLOCK_OPEN_RE = re.compile(r"^///\s+([a-zA-Z0-9_-]+)(?:\s*\|\s*(.*))?\s*$")
_SLASH_BLOCK_CLOSE_RE = re.compile(r"^///\s*$")
_SLASH_ATTR_RE = re.compile(r"^    ([a-zA-Z0-9_-]+)\s*:\s*(.*?)\s*$")
_STANDALONE_ATTR_LIST_RE = re.compile(r"^\s*\{:?\s*[.#][^}]+\}\s*$")
_INLINE_ATTR_LIST_RE = re.compile(r"(\]\([^)]*\)|^\#{1,6}\s+[^\n]+?)\s*\{:?\s*[.#][^}]+\}")


def strip_frontmatter(markdown: str) -> str:
    """Remove leading YAML frontmatter from a markdown document."""
    return _FRONTMATTER_RE.sub("", markdown, count=1)


def _normalize_fence_header(info: str) -> tuple[str, str | None]:
    """Normalize a superfences info string to a GFM language and optional title.

    Examples:
        ` {.python title='app.py' linenums='1'}` -> `("python", "app.py")`
        ` python title="app.py"` -> `("python", "app.py")`
        ` python` -> `("python", None)`
    """
    stripped = info.strip()
    if not stripped:
        return "", None

    title: str | None = None
    if title_match := _TITLE_ATTR_RE.search(stripped):
        title = title_match.group(1) if title_match.group(1) is not None else title_match.group(2)

    if stripped.startswith("{") and stripped.endswith("}"):
        inner = stripped[1:-1]
        # Remove key=value pairs before searching for .lang classes
        inner_no_attrs = re.sub(r"""[a-zA-Z0-9_-]+=(?:'[^']*'|"[^"]*"|\S+)""", "", inner)
        if lang_match := _ATTR_BRACE_LANG_RE.search(inner_no_attrs):
            return lang_match.group(1), title
        return "", title

    # Standard fence with optional extra attributes like `python title="foo.py" linenums="1"`
    first_token = stripped.split()[0]
    if "=" in first_token:
        return "", title
    return first_token.lstrip("."), title


def _collect_indented_block(lines: list[str], start: int) -> tuple[str, int]:
    """Collect a 4-space indented block starting at `start`, returning (dedented_body, next_idx)."""
    collected: list[str] = []
    idx = start
    while idx < len(lines):
        line = lines[idx]
        if line.startswith(("    ", "\t")) or not line.strip():
            collected.append(line)
            idx += 1
        else:
            break

    # Trim trailing blank lines that belong outside the block
    while collected and not collected[-1].strip():
        collected.pop()
        idx -= 1

    body = textwrap.dedent("\n".join(collected))
    return body, idx


def _render_gfm_admonition(
    kind: str,
    title: str | None,
    body: str,
    *,
    collapsible: bool = False,
    expanded: bool = False,
) -> list[str]:
    """Render an admonition or collapsible details block in GFM."""
    if collapsible:
        summary = title if title else kind.replace("-", " ").title()
        open_attr = " open" if expanded else ""
        result = [f"<details{open_attr}>", f"<summary>{summary}</summary>", ""]
        if body:
            result.extend(body.splitlines())
            result.append("")
        result.append("</details>")
        return result

    alert_type = ADMONITION_TO_GFM_ALERT.get(kind.lower(), "NOTE")
    result = [f"> [!{alert_type}]"]
    if title and title.lower() != kind.lower():
        result.append(f"> **{title}**")
        if body:
            result.append(">")
    if body:
        for line in body.splitlines():
            result.append(f"> {line}" if line else ">")
    return result


def _strip_inline_attr_lists(line: str) -> str:
    """Strip MkDocs/Python-Markdown inline attribute lists outside inline code spans."""
    if "{" not in line:
        return line
    if _STANDALONE_ATTR_LIST_RE.match(line):
        return ""
    # Split on backtick code spans to avoid altering inline code
    parts = re.split(r"(`+[^`]*`+)", line)
    for i in range(0, len(parts), 2):
        parts[i] = _INLINE_ATTR_LIST_RE.sub(r"\1", parts[i])
    return "".join(parts)


def _collect_slash_block(lines: list[str], start: int) -> tuple[dict[str, str], str, int]:
    """Collect a PyMdown `///` block starting after its opening line."""
    attrs: dict[str, str] = {}
    body_lines: list[str] = []
    idx = start
    depth = 1
    in_attrs = True

    while idx < len(lines):
        line = lines[idx]
        if _SLASH_BLOCK_OPEN_RE.match(line):
            depth += 1
            in_attrs = False
            body_lines.append(line)
            idx += 1
            continue
        if _SLASH_BLOCK_CLOSE_RE.match(line):
            depth -= 1
            if depth == 0:
                idx += 1
                break
            body_lines.append(line)
            idx += 1
            continue

        if in_attrs:
            if not line.strip():
                in_attrs = False
                idx += 1
                continue
            if attr_match := _SLASH_ATTR_RE.match(line):
                attrs[attr_match.group(1)] = attr_match.group(2)
                idx += 1
                continue
            in_attrs = False

        body_lines.append(line)
        idx += 1

    return attrs, "\n".join(body_lines).strip("\n"), idx


def to_gfm(
    markdown: str,
    *,
    remove_frontmatter: bool = True,
    show_code_titles: bool = True,
) -> str:
    """Convert MkNodes/PyMdown markdown to GitHub Flavored Markdown.

    Handles:
    - Stripping YAML frontmatter
    - Normalizing superfences headers (`` ``` {.python title='...'} `` -> `` ```python ``)
    - Converting `!!!` admonitions to GitHub Alerts (`> [!NOTE]`, etc.)
    - Converting `???` / `???+` collapsible admonitions to `<details><summary>`
    - Converting `=== "Tab"` content tabs to bold-headed sections
    - Converting PyMdown `///` blocks (`tab`, `details`, `admonition`)
    - Stripping Python-Markdown attribute lists (`{ .class }`)

    Args:
        markdown: Source markdown string.
        remove_frontmatter: Whether to strip leading YAML frontmatter.
        show_code_titles: Whether to emit code block titles as bold labels above fences.

    Returns:
        GFM-compatible markdown string.
    """
    text = strip_frontmatter(markdown) if remove_frontmatter else markdown
    lines = text.splitlines()
    out: list[str] = []
    idx = 0
    in_fence = False
    fence_char = ""
    fence_len = 0

    while idx < len(lines):
        line = lines[idx]

        # Track fenced code blocks so we don't transform syntax inside them
        if in_fence:
            stripped = line.lstrip()
            if (
                stripped.startswith(fence_char * fence_len)
                and not stripped.lstrip(fence_char).strip()
            ):
                in_fence = False
            out.append(line)
            idx += 1
            continue

        if fence_match := _FENCE_OPEN_RE.match(line):
            indent, fence, info = fence_match.groups()
            in_fence = True
            fence_char = fence[0]
            fence_len = len(fence)
            lang, title = _normalize_fence_header(info)
            if show_code_titles and title:
                out.append(f"{indent}**{title}**")
                out.append("")
            out.append(f"{indent}{fence}{lang}")
            idx += 1
            continue

        # Admonitions & collapsible details (!!!, ???, ???+)
        if adm_match := _ADMONITION_RE.match(line):
            marker, kind, title = adm_match.groups()
            body, idx = _collect_indented_block(lines, idx + 1)
            converted_body = to_gfm(
                body,
                remove_frontmatter=False,
                show_code_titles=show_code_titles,
            )
            out.extend(
                _render_gfm_admonition(
                    kind,
                    title,
                    converted_body,
                    collapsible=marker.startswith("?"),
                    expanded=marker == "???+",
                )
            )
            continue

        # Content tabs (=== "Title")
        if tab_match := _TAB_RE.match(line):
            title = tab_match.group(1)
            body, idx = _collect_indented_block(lines, idx + 1)
            converted_body = to_gfm(
                body,
                remove_frontmatter=False,
                show_code_titles=show_code_titles,
            )
            out.append(f"**{title}**")
            out.append("")
            if converted_body:
                out.extend(converted_body.splitlines())
            continue

        # PyMdown `///` blocks
        if slash_match := _SLASH_BLOCK_OPEN_RE.match(line):
            block_type = slash_match.group(1).lower()
            block_arg = (slash_match.group(2) or "").strip()
            attrs, body, idx = _collect_slash_block(lines, idx + 1)
            converted_body = to_gfm(
                body,
                remove_frontmatter=False,
                show_code_titles=show_code_titles,
            )
            if block_type == "tab":
                if block_arg:
                    out.append(f"**{block_arg}**")
                    out.append("")
                if converted_body:
                    out.extend(converted_body.splitlines())
            elif block_type == "details":
                expanded = attrs.get("open", "").lower() == "true"
                out.extend(
                    _render_gfm_admonition(
                        attrs.get("type", "note"),
                        block_arg or None,
                        converted_body,
                        collapsible=True,
                        expanded=expanded,
                    )
                )
            elif block_type == "admonition":
                out.extend(
                    _render_gfm_admonition(
                        attrs.get("type", "note"),
                        block_arg or None,
                        converted_body,
                    )
                )
            elif converted_body:
                out.extend(converted_body.splitlines())
            continue

        # Regular line: strip standalone or inline attribute lists
        cleaned = _strip_inline_attr_lists(line)
        if cleaned or not line.strip():
            out.append(cleaned)
        idx += 1

    result = "\n".join(out)
    if text.endswith("\n") and not result.endswith("\n"):
        result += "\n"
    return result
