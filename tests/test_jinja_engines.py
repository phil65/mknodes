"""Selecting the template engine; node environments."""

from typing import TYPE_CHECKING

import jinjarope
import pytest

import mknodes as mk
from mknodes.info import contexts
from mknodes.jinja import nodeenvironment
from mknodes.site.settings import GeneratorSettings


if TYPE_CHECKING:
    import pathlib


def _node(engine: str | None) -> mk.MkPage:
    ctx = contexts.ProjectContext(env_config=jinjarope.EnvConfig(engine=engine))
    return mk.MkPage(context=ctx)


def test_default_engine_is_minijinja(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv(nodeenvironment.ENGINE_ENV_VAR, raising=False)
    env = mk.MkText("x").env
    assert type(env) is nodeenvironment.NodeEnvironment
    assert env.engine_name == "minijinja"


def test_env_var_selects_engine(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(nodeenvironment.ENGINE_ENV_VAR, "minijinja")
    assert mk.MkText("x").env.engine_name == "minijinja"


def test_unknown_engine():
    with pytest.raises(ValueError, match="Unknown template engine"):
        _ = _node("mako").env


def test_settings_set_engine(tmp_path: pathlib.Path):
    (tmp_path / "pyproject.toml").write_text('[tool.mknodes]\njinja-engine = "minijinja"\n')
    settings = GeneratorSettings.load(tmp_path)
    assert settings.jinja_engine == "minijinja"
    assert settings.get_jinja_config().engine == "minijinja"


def test_settings_reject_unknown_engine(tmp_path: pathlib.Path):
    settings = GeneratorSettings.load(tmp_path, jinja_engine="mako")
    with pytest.raises(ValueError, match="Unknown template engine"):
        settings.get_jinja_config()


def test_render_nodes_collects_nodes():
    page = _node("minijinja")
    template = (
        '{{ "a" | MkHeader }}{{ mk.MkCode("b") }}{{ _mk.MkText("c") }}'
        '{% set n = "d" | MkText %}{{ n.get_text() | upper }}'
    )
    result = page.env.render_nodes(string=template)
    assert page.env.engine_name == "minijinja"
    # `_mk` holds the plain classes: their nodes are not collected
    assert [type(n).__name__ for n in result.children] == ["MkHeader", "MkCode", "MkText"]
    assert result.markdown == "## a``` {.python }\nb\n```cD"


def test_filters_with_context_and_environment():
    page = _node("minijinja")
    link = page.env.render_string("{{ 'https://example.com' | url }}", base_url="")
    assert link == "https://example.com"
    assert page.env.render_string('{{ cls | getattr("__name__") }}', cls=mk.MkText) == "MkText"
