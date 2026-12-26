"""Projects in a subfolder of a git repository (monorepos)."""

import os
import pathlib

import git
import pytest

import mknodes as mk
from mknodes.info import contexts, gitrepository
from mknodes.site import defaultsite


@pytest.fixture
def repo(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> git.Repo:
    # git hooks (e.g. pre-commit) export GIT_DIR / GIT_INDEX_FILE: don't touch that repo
    for var in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(var)
    repo = git.Repo.init(tmp_path / "mono", initial_branch="main")
    with repo.config_writer() as cw:
        cw.set_value("user", "name", "Test")
        cw.set_value("user", "email", "test@example.com")
    return repo


def _commit(repo: git.Repo, package: str, message: str) -> None:
    path = f"packages/{package}/history.txt"
    full_path = pathlib.Path(repo.working_dir, path)
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_text(message, "utf-8")
    repo.index.add([path])
    repo.index.commit(message)


def _add_project(repo: git.Repo, package: str) -> pathlib.Path:
    path = pathlib.Path(repo.working_dir, "packages", package)
    path.mkdir(parents=True, exist_ok=True)
    url = "https://github.com/me/mono"
    text = f'[project]\nname = "{package}"\nversion = "1"\nurls = {{ Source = "{url}" }}\n'
    (path / "pyproject.toml").write_text(text, "utf-8")
    (path / "README.md").write_text("[license](LICENSE)", "utf-8")
    (path / "LICENSE").write_text("text", "utf-8")
    return path


def test_project_in_subfolder(repo: git.Repo):
    _commit(repo, "foo", "feat: foo one")
    _commit(repo, "bar", "feat: bar one")
    repo.create_tag("v1.0.0")
    _commit(repo, "bar", "fix: bar two")
    repo.create_tag("v1.1.0")
    _commit(repo, "foo", "fix: foo two")
    _commit(repo, "bar", "fix: bar three")
    repo.create_tag("v1.2.0")
    project = _add_project(repo, "foo")
    ctx = contexts.ProjectContext.for_project(project)
    assert ctx.metadata.repository_path == project
    assert ctx.metadata.distribution_name == "foo"
    assert ctx.git.main_branch == "main"
    assert ctx.git.last_version == "v1.2.0"
    assert [c.message for c in ctx.git.commits] == ["fix: foo two", "feat: foo one"]

    nav = mk.MkNav(context=ctx)
    page = defaultsite.add_index_page(nav)
    link = "https://github.com/me/mono/blob/main/packages/foo/LICENSE"
    assert f"[license]({link})" in page.to_markdown()
    changelog = mk.MkChangelog(parent=nav).to_markdown()
    first, second = changelog.split("## [v1.0.0]")
    assert "## [v1.2.0]" in first
    assert "foo two" in first.lower()
    assert "foo one" in second.lower()
    assert "bar" not in changelog.lower()
    assert "## [v1.1.0]" not in changelog  # nothing changed in the project


def test_changelog_of_the_whole_repository(repo: git.Repo):
    _commit(repo, "foo", "feat: foo one")
    _commit(repo, "bar", "feat: bar one")
    ctx = contexts.ProjectContext.for_project(repo.working_dir)
    assert ctx.git.subfolder == ""
    assert len(ctx.git.commits) == 2  # noqa: PLR2004
    changelog = mk.MkChangelog(context=ctx).to_markdown().lower()
    assert "foo one" in changelog
    assert "bar one" in changelog


def test_untracked_folder_in_a_repository(repo: git.Repo):
    """For example a project below a home directory which is a repository."""
    _commit(repo, "foo", "feat: foo one")
    project = _add_project(repo, "untracked")
    with pytest.raises(git.InvalidGitRepositoryError):
        gitrepository.GitRepository.for_project(project)
    ctx = contexts.ProjectContext.for_project(project)
    assert ctx.metadata.repository_path == project
    assert ctx.git.commits == []


def test_repository_without_commits(repo: git.Repo):
    project = _add_project(repo, "foo")
    with pytest.raises(git.InvalidGitRepositoryError):
        gitrepository.GitRepository.for_project(project)
