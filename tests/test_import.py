"""Smoke test: the package imports and reports its version."""

import os
import subprocess
import sys

import pytest

import mknodes


def test_package_imports() -> None:
    """The package can be imported and exposes a version string."""
    assert isinstance(mknodes.__version__, str)


@pytest.mark.skipif(sys.version_info < (3, 15), reason="__lazy_modules__ (PEP 810) needs 3.15")
def test_heavy_optional_imports_are_lazy() -> None:
    """`__lazy_modules__` keeps Griffe, requests and git-changelog out of `import mknodes`."""
    code = (
        "import sys, mknodes as mk\n"
        "mk.MkText('x').to_markdown()\n"
        "heavy = ('griffe', 'requests', 'git_changelog', 'mknodes.info.grifferegistry')\n"
        "print([m for m in heavy if m in sys.modules])\n"
    )
    env = {**os.environ, "PYDANTIC_DISABLE_PLUGINS": "__all__"}
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env
    )
    assert out.stdout.strip() == "[]"
