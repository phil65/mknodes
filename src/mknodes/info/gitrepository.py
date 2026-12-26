import contextlib
import functools
import pathlib
import re
from typing import TYPE_CHECKING, Any, Self, cast

import git
import githarbor_rs
from jinjarope import iterfilters

from mknodes.info import contexts
from mknodes.utils import log, reprhelpers


if TYPE_CHECKING:
    import os
    import tempfile


logger = log.get_logger(__name__)

# scp-like SSH remotes: `git@github.com:owner/repo.git`
_SCP_REMOTE_RE = re.compile(r"^(?:[\w.\-]+@)?(?P<host>[\w.\-]+\.[\w\-]+):(?!//)(?P<path>.+)$")


def web_url(remote_url: str) -> str:
    """Return the web URL of a git remote (no trailing slash / `.git`).

    SSH remotes (`git@host:owner/repo.git`, `ssh://git@host/owner/repo`) become
    `https://host/owner/repo`; other URLs (https, local paths) only lose the suffixes.
    """
    url = remote_url.strip().removesuffix("/").removesuffix(".git").removesuffix("/")
    if match := _SCP_REMOTE_RE.match(url):
        return f"https://{match['host']}/{match['path'].lstrip('/')}"
    for scheme in ("ssh://", "git+ssh://", "ssh+git://"):
        if url.startswith(scheme):
            host_path = url.removeprefix(scheme).split("@", 1)[-1]
            host, _, path = host_path.partition("/")
            return f"https://{host.split(':')[0]}/{path}"
    return url


_FORGE_DISPLAY_NAMES = {
    "github": "GitHub",
    "gitlab": "GitLab",
    "gitea": "Gitea",
}

_EDIT_URI_PREFIXES = {
    "github": "edit",
    "gitlab": "-/edit",
    "gitea": "_edit",
}


class CommitList(list[git.Commit]):
    def __repr__(self) -> str:
        return reprhelpers.limit_repr.repr(list(self))


class GitRepository(git.Repo):
    """Aggregates information about a git repo."""

    def __init__(self, path: str | os.PathLike[str] | None = None, **kwargs: Any) -> None:
        super().__init__(path or ".", **kwargs)
        self.subfolder = ""
        """Folder of the project (relative, empty: the repository is the project)."""
        # to keep a reference to a TempDirectory instance
        self.temp_directory: tempfile.TemporaryDirectory[str] | None = None
        self.remote_repo: githarbor_rs.Repository | None = None
        if url := self.remote_url:
            with contextlib.suppress(Exception):
                self.remote_repo = githarbor_rs.open(url)

    def __len__(self) -> int:
        return len(list(self.iter_commits("HEAD")))

    @classmethod
    def for_project(cls, path: str | os.PathLike[str]) -> Self:
        """Return the repository of a project folder, which may be a subfolder of it.

        Raises:
            git.InvalidGitRepositoryError: No repository, or one without commits for the
                folder (e.g. the home directory is a repository)
        """
        try:
            return cls(path)
        except git.InvalidGitRepositoryError:
            repo = cls(path, search_parent_directories=True)
            folder = pathlib.Path(path).resolve()
            root = pathlib.Path(repo.working_dir).resolve()
            if not folder.is_dir() or folder == root or not folder.is_relative_to(root):
                raise
            repo.subfolder = folder.relative_to(root).as_posix()
            if not repo.project_commits:
                raise
            return repo

    @property
    def project_dir(self) -> pathlib.Path:
        """The folder of the project."""
        return pathlib.Path(self.working_dir) / self.subfolder

    @functools.cached_property
    def main_branch(self) -> str:
        """The default branch of the repository.

        `master` / `main` if there is such a branch, else the checked-out branch, else the
        default branch of the remote (detached checkouts in CI), else `main`.
        """
        heads = {branch.name for branch in self.heads}
        for name in ("master", "main"):
            if name in heads:
                return name
        with contextlib.suppress(TypeError):  # detached HEAD
            return self.active_branch.name
        for remote in self.remotes:
            with contextlib.suppress(Exception):
                return remote.refs.HEAD.ref.remote_head
        return "main"

    @classmethod
    def clone_from(  # ty: ignore[incompatible-method-override]
        cls,
        url: os.PathLike[str] | str,
        to_path: os.PathLike[str] | str,
        depth: int | None = None,
        **kwargs: Any,
    ) -> Self:
        """Clone a repository. Overridden for typing.

        Args:
            url: The repository URL
            to_path: the path to clone to
            depth: Clone depth (Amount of commits to fetch)
            kwargs: Further arguments passed to `git clone`
        """
        if depth is not None:
            kwargs["depth"] = depth
        return cast("Self", super().clone_from(url, to_path, **kwargs))

    @functools.cached_property
    def remote_url(self) -> str | None:
        """URL of the `origin` remote (else of the first remote, None without remotes)."""
        remotes = list(self.remotes)
        remote = next((r for r in remotes if r.name == "origin"), None)
        for candidate in [remote, *remotes]:
            if candidate is None:
                continue
            try:
                return candidate.url
            except Exception:  # noqa: BLE001
                continue
        return None

    @functools.cached_property
    def repo_name(self) -> str:
        """Name (aka the last part of the url) of the Git repository.

        Falls back to the name of the working directory if there is no remote.
        """
        if url := self.remote_url:
            return web_url(url).split("/")[-1]
        return pathlib.Path(self.working_dir).name

    @functools.cached_property
    def repo_url(self) -> str:
        """Url of the remote repository (without .git). Empty if there is no remote."""
        if url := self.remote_url:
            return web_url(url) + "/"
        return ""

    @functools.cached_property
    def commit_to_tag(self) -> dict[git.Commit, str]:
        """Dictionary mapping git.Commits to tag strings."""
        return {
            self.commit(i.commit): i.name
            for i in sorted(self.tags, key=lambda x: x.commit.committed_date)
        }

    def get_commit(self, commit: str) -> git.Commit | None:
        import gitdb.exc

        try:
            return self.commit(commit)
        except gitdb.exc.BadName:
            return None

    def get_version_for_commit(self, commit: git.Commit | str) -> str | None:
        """Iterate commit parents to find the associated version of the commit.

        Args:
            commit: Commit to get a version for.
        """
        commit_obj = self.get_commit(commit) if isinstance(commit, str) else commit
        if commit_obj is None:
            return None
        mapping = self.commit_to_tag
        if commit_obj in mapping:
            return mapping[commit_obj]
        try:
            idx = self.all_commits.index(commit_obj)
            all_commits = list(reversed(self.all_commits[:idx]))
            return next((mapping[c] for c in all_commits if c in mapping), None)
        except ValueError:
            # Commit not on the main branch (e.g. detached / unmerged HEAD): no version.
            logger.debug("Commit %s not found on main branch, no version", commit_obj)
            return None

    @functools.cached_property
    def version_changes(self) -> dict[str, dict[str, list[git.Commit]]]:
        """Returns a nested dictionary of commits, grouped by version and commit type.

        Shape of retuned dict:
        {"v0.x.x": {"feat": [git.Commit, ...], ...}, ...}
        """
        commits = [i for i in self.all_commits if i not in self.commit_to_tag]
        groups = iterfilters.groupby(commits, self.get_version_for_commit, natural_sort=True)

        def get_commit_group(commit: git.Commit) -> str:
            assert isinstance(commit.message, str)
            return commit.message.split(":")[0]

        return {k: iterfilters.groupby(v, get_commit_group) for k, v in groups.items()}

    @functools.cached_property
    def all_commits(self) -> list[git.Commit]:
        return self.get_commits()

    def get_commits(self, num: int | None = None, branch: str | None = None) -> list[git.Commit]:
        """Return last x commits.

        Args:
            num: Amount of commits to fetch.
            branch: Branch to get commits from. Defaults to main / master.
        """
        rev = branch or self._get_rev()
        try:
            kwargs: dict[str, Any] = {} if not num else {"max_count": num}
            return CommitList(self.iter_commits(rev, **kwargs))
        except git.GitCommandError:
            logger.warning("Could not fetch commits for %r", rev)
            return CommitList()

    @functools.cached_property
    def project_commits(self) -> list[git.Commit]:
        """The commits of `all_commits` which change files of the project."""
        if not self.subfolder:
            return self.all_commits
        if not self.head.is_valid():
            return CommitList()
        try:
            found = {c.hexsha for c in self.iter_commits(self._get_rev(), paths=self.subfolder)}
        except git.GitCommandError:
            logger.warning("Could not fetch the commits of %s", self.subfolder)
            return CommitList()
        return CommitList(c for c in self.all_commits if c.hexsha in found)

    def _get_rev(self) -> str:
        if self.main_branch not in {head.name for head in self.heads}:
            return "HEAD"  # e.g. a detached CI checkout without a local default branch
        return self.main_branch

    @functools.cached_property
    def code_repository(self) -> str:
        """Get the remote code repository name (like "GitHub")."""
        if self.remote_repo is None:
            return ""
        return _FORGE_DISPLAY_NAMES.get(self.remote_repo.forge, self.remote_repo.forge)

    @property
    def edit_uri(self) -> str | None:
        """The URL part needed to get to the edit page of the code hoster."""
        if self.remote_repo is None:
            return None
        prefix = _EDIT_URI_PREFIXES.get(self.remote_repo.forge)
        return f"{prefix}/{self.main_branch}/" if prefix else None

    @functools.cached_property
    def context(self) -> contexts.GitContext:
        """Return Git context."""
        if not self.head.is_valid():  # no commit yet
            return contexts.GitContext(
                main_branch=self.main_branch,
                repo_hoster=self.code_repository,
                commits=self.project_commits,
                repo_name=self.repo_name,
                edit_uri=self.edit_uri,
                subfolder=self.subfolder,
            )
        return contexts.GitContext(
            main_branch=self.main_branch,
            repo_hoster=self.code_repository,
            commits=self.project_commits,
            repo_name=self.repo_name,
            edit_uri=self.edit_uri,
            current_sha=self.head.object.hexsha,
            current_committer=self.head.object.committer.name
            if isinstance(self.head.object.committer.name, str)
            else "",
            # current_committer_mail=self.head.object.committer.email,
            current_date_committed=self.head.object.committed_datetime,
            current_author=self.head.object.author.name
            if isinstance(self.head.object.author.name, str)
            else "",
            # current_author_email=self.head.object.author.email,
            current_date_authored=self.head.object.authored_datetime,
            subfolder=self.subfolder,
            last_version=self.get_version_for_commit("HEAD"),
        )


if __name__ == "__main__":
    repo = GitRepository(".")
    # for commit in repo.get_commits(100):
    v = repo.get_version_for_commit("949f6df9cdf49d175bfe2c57d8f51d3882c7fc01")
    print(v)
