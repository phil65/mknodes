"""GitHub Wiki exporter for BuildOutput.

Exports MkNodes documentation into a directory structure ready to push to a
GitHub Wiki repository (`<repo>.wiki.git`):

- Flattens nested `.md` paths into globally unique wiki page filenames
  (since GitHub Wiki flattens all page URLs by filename).
- Maps the root index page (`index.md`) to `Home.md`.
- Generates `_Sidebar.md` from `BuildOutput.nav_structure` (and skips MkDocs
  `SUMMARY.md` literate-nav files).
- Optionally writes `_Header.md` and `_Footer.md`.
- Converts MkDocs/PyMdown syntax to GitHub Flavored Markdown via `to_gfm()`.
- Rewrites relative links and asset paths for the flat wiki layout.
"""

from __future__ import annotations

from pathlib import PurePosixPath
import posixpath
import re
from typing import TYPE_CHECKING, Any

import upath

from mknodes.build import gfm
from mknodes.utils import log


if TYPE_CHECKING:
    from pathlib import Path

    from mknodes.build.output import BuildOutput


logger = log.get_logger(__name__)

_EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "ftp://", "tel:", "data:")
_FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
# Matches Markdown links and images: [text](target) or ![alt](target)
_MD_LINK_RE = re.compile(r'(!?\[[^\]]*\]\()([^)\s]+)((?:\s+"[^"]*")?\))')
# Matches reference-style link definitions: [id]: target
_REF_LINK_RE = re.compile(r"^([ \t]*\[[^\]]+\]:[ \t]+)(\S+)(.*)$")
_UNSAFE_SLUG_RE = re.compile(r"[^\w.\-]+")


def _is_summary_file(file_path: str) -> bool:
    """Return True if path is a MkDocs literate-nav SUMMARY.md file."""
    return PurePosixPath(file_path).name == "SUMMARY.md"


def _is_markdown_file(file_path: str, content: str | bytes) -> bool:
    """Return True if the entry is a Markdown page."""
    return isinstance(content, str) and PurePosixPath(file_path).suffix.lower() == ".md"


def _sanitize_slug(raw: str, separator: str) -> str:
    """Sanitize a string into a GitHub Wiki-safe page slug (without `.md`)."""
    cleaned = _UNSAFE_SLUG_RE.sub(separator, raw.strip())
    if separator:
        escaped = re.escape(separator)
        cleaned = re.sub(f"{escaped}+", separator, cleaned).strip(separator)
    return cleaned or "Page"


def _resolve_relative_path(source_path: str, target: str) -> str:
    """Resolve a relative link target from `source_path` to a normalized POSIX path."""
    base_dir = posixpath.dirname(source_path)
    joined = posixpath.join(base_dir, target) if base_dir else target
    normalized = posixpath.normpath(joined)
    return "" if normalized == "." else normalized.lstrip("/")


class GitHubWikiExporter:
    """Exports BuildOutput to a GitHub Wiki repository layout."""

    def __init__(
        self,
        *,
        home_page: str = "index.md",
        convert_gfm: bool = True,
        strip_frontmatter: bool = True,
        show_code_titles: bool = True,
        generate_sidebar: bool = True,
        rewrite_links: bool = True,
        separator: str = "-",
        header: str | None = None,
        footer: str | None = None,
    ) -> None:
        """Constructor.

        Args:
            home_page: Source markdown path to map to `Home.md`.
            convert_gfm: Convert MkDocs/PyMdown syntax (admonitions, tabs, code fences,
                attribute lists) to GitHub Flavored Markdown.
            strip_frontmatter: Strip leading YAML frontmatter from pages (always done
                when `convert_gfm=True`, also applies if `convert_gfm=False`).
            show_code_titles: Show code block titles as bold labels above fences when
                converting to GFM.
            generate_sidebar: Generate `_Sidebar.md` from `BuildOutput.nav_structure`.
            rewrite_links: Rewrite relative page and asset links for the flat wiki layout.
            separator: Separator used when flattening nested directories into page names.
            header: Optional markdown content for `_Header.md`.
            footer: Optional markdown content for `_Footer.md`.
        """
        self.home_page = home_page
        self.convert_gfm = convert_gfm
        self.strip_frontmatter = strip_frontmatter
        self.show_code_titles = show_code_titles
        self.generate_sidebar = generate_sidebar
        self.rewrite_links = rewrite_links
        self.separator = separator
        self.header = header
        self.footer = footer

    def build_page_map(self, output: BuildOutput) -> dict[str, str]:
        """Build a mapping from source `.md` paths to unique GitHub Wiki page slugs.

        Args:
            output: Build output containing generated files.

        Returns:
            Mapping of `{source_path: wiki_slug}` (without `.md` extension).
        """
        page_map: dict[str, str] = {}
        used_lower: set[str] = set()

        md_paths = [
            path
            for path, content in output.files.items()
            if _is_markdown_file(path, content) and not _is_summary_file(path)
        ]

        # Reserve Home first if present
        normalized_home = self.home_page.lstrip("/")
        if normalized_home in md_paths:
            page_map[normalized_home] = "Home"
            used_lower.add("home")

        for path in md_paths:
            if path in page_map:
                continue
            posix = PurePosixPath(path)
            parts = list(posix.parts)
            stem = posix.stem
            if stem.lower() == "index" and len(parts) > 1:
                raw_slug = self.separator.join(parts[:-1])
            else:
                raw_slug = self.separator.join([*parts[:-1], stem])

            base_slug = _sanitize_slug(raw_slug, self.separator)
            slug = base_slug
            if slug.lower() in used_lower and stem.lower() == "index":
                slug = f"{base_slug}{self.separator}index"
            counter = 2
            while slug.lower() in used_lower:
                slug = f"{base_slug}{self.separator}{counter}"
                counter += 1

            page_map[path] = slug
            used_lower.add(slug.lower())

        return page_map

    def _resolve_target(
        self,
        source_path: str,
        raw_target: str,
        page_map: dict[str, str],
        asset_paths: set[str],
    ) -> str:
        """Rewrite a single link/image target for the flat GitHub Wiki layout."""
        if not raw_target or raw_target.startswith("#") or raw_target.startswith(_EXTERNAL_SCHEMES):
            return raw_target
        if raw_target.startswith("/"):
            return raw_target

        path_part, sep, fragment = raw_target.partition("#")
        suffix = f"{sep}{fragment}" if sep else ""
        if not path_part:
            return raw_target

        is_dir_link = path_part.endswith("/")
        resolved = _resolve_relative_path(source_path, path_part)

        # Build candidate paths to match against page_map
        candidates: list[str] = []
        if not resolved:
            candidates.append(self.home_page.lstrip("/"))
        elif is_dir_link:
            candidates.extend([f"{resolved}/index.md", f"{resolved}.md"])
        elif resolved.lower().endswith(".md"):
            candidates.append(resolved)
        else:
            candidates.extend([f"{resolved}.md", f"{resolved}/index.md"])

        for candidate in candidates:
            if candidate in page_map:
                return f"{page_map[candidate]}{suffix}"

        # Normalize relative asset paths (all wiki .md pages live at repo root)
        if resolved in asset_paths:
            return f"{resolved}{suffix}"

        return raw_target

    def rewrite_page_links(
        self,
        markdown: str,
        source_path: str,
        page_map: dict[str, str],
        asset_paths: set[str],
    ) -> str:
        """Rewrite relative links and asset paths in a markdown page."""
        lines = markdown.splitlines(keepends=True)
        out: list[str] = []
        in_fence = False
        fence_char = ""
        fence_len = 0

        def replace_inline(match: re.Match[str]) -> str:
            prefix, target, closing = match.groups()
            new_target = self._resolve_target(source_path, target, page_map, asset_paths)
            return f"{prefix}{new_target}{closing}"

        def replace_ref(match: re.Match[str]) -> str:
            prefix, target, rest = match.groups()
            new_target = self._resolve_target(source_path, target, page_map, asset_paths)
            return f"{prefix}{new_target}{rest}"

        for line in lines:
            if in_fence:
                stripped = line.lstrip()
                if (
                    stripped.startswith(fence_char * fence_len)
                    and not stripped.lstrip(fence_char).strip()
                ):
                    in_fence = False
                out.append(line)
                continue

            if fence_match := _FENCE_OPEN_RE.match(line):
                fence = fence_match.group(1)
                in_fence = True
                fence_char = fence[0]
                fence_len = len(fence)
                out.append(line)
                continue

            # Rewrite reference-style link definitions
            if _REF_LINK_RE.match(line):
                out.append(_REF_LINK_RE.sub(replace_ref, line, count=1))
                continue

            # Rewrite inline links outside inline code spans
            parts = re.split(r"(`+[^`]*`+)", line)
            for i in range(0, len(parts), 2):
                parts[i] = _MD_LINK_RE.sub(replace_inline, parts[i])
            out.append("".join(parts))

        return "".join(out)

    def build_sidebar(
        self,
        nav_structure: dict[str, Any],
        page_map: dict[str, str],
    ) -> str:
        """Render `_Sidebar.md` from `BuildOutput.nav_structure`."""
        lines = self._render_nav_level(nav_structure, page_map, depth=0)
        return "\n".join(lines) + "\n" if lines else ""

    def _render_nav_level(
        self,
        nav: dict[str, Any],
        page_map: dict[str, str],
        *,
        depth: int,
    ) -> list[str]:
        """Recursively render a nav dictionary into nested Markdown list items."""
        indent = "  " * depth
        lines: list[str] = []

        for title, value in nav.items():
            if isinstance(value, str):
                if value.startswith(_EXTERNAL_SCHEMES):
                    lines.append(f"{indent}- [{title}]({value})")
                elif slug := page_map.get(value.lstrip("/")):
                    lines.append(f"{indent}- [{title}]({slug})")
            elif isinstance(value, dict):
                # Check if the section has an index page with the same title
                section_slug: str | None = None
                remaining: dict[str, Any] = {}
                for sub_title, sub_val in value.items():
                    if (
                        section_slug is None
                        and isinstance(sub_val, str)
                        and PurePosixPath(sub_val).stem.lower() == "index"
                        and sub_title.lower() == title.lower()
                        and (resolved_slug := page_map.get(sub_val.lstrip("/")))
                    ):
                        section_slug = resolved_slug
                    else:
                        remaining[sub_title] = sub_val

                child_lines = self._render_nav_level(remaining, page_map, depth=depth + 1)
                if section_slug:
                    lines.append(f"{indent}- [**{title}**]({section_slug})")
                    lines.extend(child_lines)
                elif child_lines:
                    lines.append(f"{indent}- **{title}**")
                    lines.extend(child_lines)

        return lines

    def _warn_unsupported_resources(self, output: BuildOutput) -> None:
        """Log a warning if the build requires resources unsupported by GitHub Wiki."""
        merged = output.merged_resources
        unsupported: list[str] = []
        if merged.css:
            unsupported.append(f"{len(merged.css)} CSS")
        if merged.js:
            unsupported.append(f"{len(merged.js)} JS")
        if merged.plugins:
            unsupported.append(f"{len(merged.plugins)} plugins")
        if unsupported:
            logger.warning(
                "GitHub Wiki does not support custom %s; pages will render as plain GFM.",
                ", ".join(unsupported),
            )

    async def export(self, output: BuildOutput, target: Path) -> None:
        """Export build output to a GitHub Wiki directory.

        Args:
            output: Build output to export.
            target: Target directory (e.g. a cloned `<repo>.wiki.git` directory).
        """
        target_path = upath.UPath(target)
        target_path.mkdir(parents=True, exist_ok=True)

        self._warn_unsupported_resources(output)

        page_map = self.build_page_map(output)
        asset_paths = {
            path for path, content in output.files.items() if not _is_markdown_file(path, content)
        }

        for file_path, content in output.files.items():
            if _is_summary_file(file_path):
                continue

            if _is_markdown_file(file_path, content):
                assert isinstance(content, str)
                slug = page_map[file_path]
                text = content
                if self.convert_gfm:
                    text = gfm.to_gfm(
                        text,
                        remove_frontmatter=self.strip_frontmatter,
                        show_code_titles=self.show_code_titles,
                    )
                elif self.strip_frontmatter:
                    text = gfm.strip_frontmatter(text)

                if self.rewrite_links:
                    text = self.rewrite_page_links(text, file_path, page_map, asset_paths)

                dest = target_path / f"{slug}.md"
                dest.write_text(text, encoding="utf-8")
                logger.debug("Exported wiki page: %s -> %s.md", file_path, slug)
            else:
                dest = target_path / file_path
                dest.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    dest.write_bytes(content)
                else:
                    dest.write_text(content, encoding="utf-8")
                logger.debug("Exported wiki asset: %s", file_path)

        if self.generate_sidebar and output.nav_structure:
            sidebar = self.build_sidebar(output.nav_structure, page_map)
            if sidebar:
                (target_path / "_Sidebar.md").write_text(sidebar, encoding="utf-8")

        if self.header is not None:
            (target_path / "_Header.md").write_text(self.header, encoding="utf-8")

        if self.footer is not None:
            (target_path / "_Footer.md").write_text(self.footer, encoding="utf-8")
