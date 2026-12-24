"""Projects without git, or with a git repository which has no commits yet."""

import os
from typing import TYPE_CHECKING

import git
import pytest

import mknodes as mk
from mknodes.info import contexts
from mknodes.site import defaultsite


if TYPE_CHECKING:
    import pathlib


@pytest.fixture(params=["no git", "no commits"])
def project(
    request: pytest.FixtureRequest, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    # git hooks (e.g. pre-commit) export GIT_DIR / GIT_INDEX_FILE: don't touch that repo
    for var in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(var)
    folder = tmp_path / "my-project"
    folder.mkdir()
    folder.joinpath("pyproject.toml").write_text('[project]\nname = "demo"\n', "utf-8")
    if request.param == "no commits":
        git.Repo.init(folder, initial_branch="main")
    return folder


def test_context(project: pathlib.Path):
    ctx = contexts.ProjectContext.for_project(project)
    assert ctx.metadata.repository_path == project
    assert ctx.metadata.distribution_name == "demo"
    assert ctx.metadata.repository_name == "my-project"
    assert ctx.metadata.repository_url == ""
    assert ctx.git.commits == []
    assert ctx.git.current_sha == ""
    assert ctx.git.last_version is None


def test_default_website_has_no_changelog(project: pathlib.Path):
    root = mk.MkNav(context=contexts.ProjectContext.for_project(project))
    defaultsite.populate_default_website(root)
    pages = {page.title for _, page in root.iter_nodes() if isinstance(page, mk.MkPage)}
    assert {"Contributing", "Dependencies"} < pages
    assert "Changelog" not in pages


def test_missing_folder(tmp_path: pathlib.Path):
    with pytest.raises(git.NoSuchPathError):
        contexts.ProjectContext.for_project(tmp_path / "missing")
