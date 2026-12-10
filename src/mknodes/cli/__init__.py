"""MkNodes CLI: `build` / `serve` / `generate` (site generator), `render` / `render-folder`."""

import os

from mknodes.cli import render, site
from mknodes.cli.app import cli
from mknodes.utils import log


logger = log.get_logger(__name__)


def _configure_logfire() -> bool:
    """Configure logfire tracing if the optional `logfire` extra is installed.

    Traces are only sent with a `LOGFIRE_TOKEN`. Returns whether logfire got configured.
    """
    try:
        import logfire
    except ImportError:
        if os.environ.get("LOGFIRE_TOKEN"):
            logger.warning(
                "LOGFIRE_TOKEN is set, but logfire is not installed: "
                "install `mknodes[logfire]` to send traces."
            )
        return False
    logfire.configure(console=False, send_to_logfire="if-token-present", service_name="mknodes")
    return True


def main() -> None:
    """Entry point for the `mknodes` CLI."""
    _configure_logfire()
    cli()


__all__ = ["cli", "main", "render", "site"]
