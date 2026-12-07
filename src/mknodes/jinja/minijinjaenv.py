"""Backwards-compatibility alias for `NodeEnvironment` (now always minijinja)."""

from mknodes.jinja.nodeenvironment import NodeEnvironment as MiniJinjaNodeEnvironment


__all__ = ["MiniJinjaNodeEnvironment"]
