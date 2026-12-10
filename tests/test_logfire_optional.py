"""logfire is an optional extra (`mknodes[logfire]`): nothing may need it."""

import logging
import os
import subprocess
import sys
import types
from typing import TYPE_CHECKING

import mknodes as mk
from mknodes import cli
from mknodes.build import DocBuilder


if TYPE_CHECKING:
    import pytest


def _tree() -> mk.MkNav:
    root = mk.MkNav()
    page = root.add_page("Intro", is_index=True)
    page += mk.MkText("intro")
    return root


def test_import_and_build_do_not_import_logfire() -> None:
    # pydantic's plugin hook imports an installed logfire on its own: disable it.
    code = (
        "import sys, mknodes as mk\n"
        "from mknodes.build import DocBuilder\n"
        "root = mk.MkNav()\n"
        "page = root.add_page('Intro', is_index=True)\n"
        "page += mk.MkText('intro')\n"
        "DocBuilder().build(root)\n"
        "print('logfire' in sys.modules)\n"
    )
    env = {**os.environ, "PYDANTIC_DISABLE_PLUGINS": "__all__"}
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env
    )
    assert out.stdout.strip() == "False"


def test_build_without_logfire(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "logfire", None)
    output = DocBuilder().build(_tree())
    assert "intro" in output.pages["index.md"]


def test_build_traces_pages_with_logfire(monkeypatch: pytest.MonkeyPatch) -> None:
    spans: list[tuple[str, dict[str, object]]] = []

    class _Span:
        def __enter__(self) -> None:
            pass

        def __exit__(self, *args: object) -> None:
            pass

    def span(msg_template: str, **attributes: object) -> _Span:
        spans.append((msg_template, attributes))
        return _Span()

    monkeypatch.setitem(sys.modules, "logfire", types.SimpleNamespace(span=span))
    DocBuilder().build(_tree())
    assert [msg for msg, _ in spans] == ["Rendering page {page.title}"]
    assert isinstance(spans[0][1]["page"], mk.MkPage)


def test_cli_without_logfire_warns_about_token(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setitem(sys.modules, "logfire", None)  # import raises ImportError
    monkeypatch.setenv("LOGFIRE_TOKEN", "token")
    with caplog.at_level(logging.WARNING, logger="mknodes"):
        assert cli._configure_logfire() is False
    assert "mknodes[logfire]" in caplog.text


def test_cli_without_logfire_and_token_is_silent(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setitem(sys.modules, "logfire", None)
    monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)
    with caplog.at_level(logging.WARNING, logger="mknodes"):
        assert cli._configure_logfire() is False
    assert not caplog.records


def test_cli_configures_installed_logfire(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []
    fake = types.SimpleNamespace(configure=lambda **kwargs: calls.append(kwargs))
    monkeypatch.setitem(sys.modules, "logfire", fake)
    assert cli._configure_logfire() is True
    assert calls == [
        {"console": False, "send_to_logfire": "if-token-present", "service_name": "mknodes"}
    ]
