"""YAML of others is plain data: it gets no Python objects, files and environment variables."""

import os
from typing import TYPE_CHECKING

import git
import jinjarope
import pytest
import upath
import yaml

import mknodes as mk
from mknodes.info import folderinfo, mkdocsconfigfile, reporegistry
from mknodes.jinja import filters


if TYPE_CHECKING:
    from collections.abc import Iterator
    import pathlib


CONFIG = """\
site_name: !ENV [YAML_MODES_SECRET, default name]
site_url: !ENV YAML_MODES_SECRET
repo_url: https://example.org/repo
call: !!python/object/apply:os.mkdir ['{folder}/marker']
function: !!python/name:os.getcwd
included: !include {{urlpath: '{folder}/file.yml', mode: w}}
relative: !relative $docs_dir
"""


@pytest.fixture
def folder(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[pathlib.Path]:
    """Folder with a file; nothing may change it."""
    monkeypatch.setenv("YAML_MODES_SECRET", "secret")
    file = tmp_path / "file.yml"
    file.write_text("a: 1\n", encoding="utf-8")
    yield tmp_path
    assert not (tmp_path / "marker").exists()
    assert file.read_text(encoding="utf-8") == "a: 1\n"


def _tags(folder: pathlib.Path) -> list[str]:
    path = folder.as_posix()
    return [
        f"!!python/object/apply:os.mkdir ['{path}/marker']",
        "!!python/name:os.getcwd",
        "!ENV YAML_MODES_SECRET",
        f"!include '{path}/file.yml'",
        f"!include {{urlpath: '{path}/file.yml', mode: w}}",
    ]


def test_config_of_another_project(folder: pathlib.Path):
    remote = upath.UPath("memory://yaml-modes/mkdocs.yml")
    remote.parent.mkdir(parents=True, exist_ok=True)
    remote.write_text(CONFIG.format(folder=folder.as_posix()), encoding="utf-8")
    config = mkdocsconfigfile.MkDocsConfigFile(remote)
    assert config["site_name"] == "default name"
    assert config["repo_url"] == "https://example.org/repo"
    for name in ("site_url", "call", "function", "included", "relative"):
        assert config[name] is None


def test_clone(folder: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    # git hooks (e.g. pre-push) export GIT_DIR / GIT_INDEX_FILE: don't touch that repo
    for var in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(var)
    project = folder / "project"
    project.mkdir()
    (project / "mkdocs.yml").write_text(CONFIG.format(folder=folder.as_posix()), encoding="utf-8")
    (project / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    repo = git.Repo.init(project)
    repo.index.add(["mkdocs.yml", "pyproject.toml"])
    actor = git.Actor("Name", "name@example.org")
    repo.index.commit("Add config", author=actor, committer=actor)
    url = project.as_uri()
    monkeypatch.setattr(reporegistry.helpers, "is_url", lambda text: text == url)
    clone = reporegistry.RepoRegistry().get_repo(url)
    assert reporegistry.is_clone(clone.working_dir)
    config = folderinfo.FolderInfo(clone.working_dir).mkdocs_config
    assert (config["site_name"], config["call"]) == ("default name", None)
    clone.close()
    repo.close()


def test_own_config(folder: pathlib.Path):
    base = "site_url: !ENV YAML_MODES_SECRET\n"
    (folder / "base.yml").write_text(base, encoding="utf-8")
    project = folder / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    path = project / "mkdocs.yml"
    text = "INHERIT: ../base.yml\nsite_name: !ENV [YAML_MODES_SECRET, x]\n"
    include = f"included: !include '{folder.as_posix()}/file.yml'\n"
    path.write_text(f"{text}{include}function: !!python/name:os.getcwd\n", encoding="utf-8")
    config = folderinfo.FolderInfo(project).mkdocs_config
    assert config["site_name"] == config["site_url"] == "secret"
    assert config["included"] == {"a": 1}
    assert config["function"] is None
    path.write_text("function: !!python/name:os.getcwd\n", encoding="utf-8")
    config = mkdocsconfigfile.MkDocsConfigFile(path, yaml_mode="unsafe")
    assert callable(config["function"])


def test_config_of_others_inherits_from_its_folder_only(tmp_path: pathlib.Path):
    (tmp_path / "outside.yml").write_text("outside: 1\n", encoding="utf-8")
    project = tmp_path / "project"
    (project / "configs").mkdir(parents=True)
    path = project / "mkdocs.yml"
    base = "INHERIT: ../mkdocs.yml\nsite_name: base\nsite_url: base\ntheme: {name: x, a: 1}\n"
    (project / "configs" / "base.yml").write_text(base, encoding="utf-8")
    outside = (tmp_path / "outside.yml").as_posix()
    names = ["configs/base.yml", "missing.yml", "../outside.yml", outside, f"file://{outside}"]
    path.write_text(f"INHERIT: {names}\nsite_name: x\ntheme: {{a: 2}}\n", encoding="utf-8")
    config = mkdocsconfigfile.MkDocsConfigFile(path, yaml_mode="safe")
    expected = {"site_name": "x", "site_url": "base", "theme": {"name": "x", "a": 2}}
    assert dict(config) == expected


def test_load_yaml_filter(folder: pathlib.Path):
    assert filters.load_yaml("a: [1, 2024-01-01]")["a"][0] == 1
    for tag in _tags(folder):
        with pytest.raises(yaml.YAMLError, match="could not determine a constructor"):
            filters.load_yaml(f"a: {tag}")
        with pytest.raises(jinjarope.TemplateRenderError):
            str(mk.MkText("{{ text | load_yaml }}", render_jinja=True, variables={"text": tag}))
    assert filters.load_yaml("!ENV YAML_MODES_SECRET", mode="full") == "secret"
    assert callable(filters.load_yaml("!!python/name:os.getcwd", "unsafe"))


def test_page_metadata(folder: pathlib.Path):
    for tag in _tags(folder):
        with pytest.raises(yaml.YAMLError, match="could not determine a constructor"):
            mk.Metadata.parse(f"---\ntitle: a\ndescription: {tag}\n---\ntext\n")


if __name__ == "__main__":
    pytest.main([__file__])
