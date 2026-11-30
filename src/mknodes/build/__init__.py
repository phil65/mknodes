"""Build module for generating documentation output."""

from __future__ import annotations

from mknodes.build.builder import DocBuilder
from mknodes.build.exporter import Exporter, MarkdownExporter
from mknodes.build.gfm import strip_frontmatter, to_gfm
from mknodes.build.githubwiki import GitHubWikiExporter
from mknodes.build.output import BuildOutput


__all__ = [
    "BuildOutput",
    "DocBuilder",
    "Exporter",
    "GitHubWikiExporter",
    "MarkdownExporter",
    "strip_frontmatter",
    "to_gfm",
]
