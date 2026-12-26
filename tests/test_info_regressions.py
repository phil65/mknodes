"""Regression tests for project info (git, pyproject, metadata), links, writers and the CLI."""

import os
from typing import TYPE_CHECKING

import pytest

import mknodes as mk
from mknodes.build import BuildOutput
from mknodes.cli import richstate
from mknodes.info import (
    contexts,
    folderinfo,
    gitrepository,
    license as license_,
    linkprovider,
    packageinfo,
    parse_deps,
)
from mknodes.info.pyproject import PyProject
from mknodes.site import GeneratorSettings
from mknodes.site.writers import MkDocsWriter
from mknodes.site.writers.base import GeneratedFolder, Writer
from mknodes.utils import linkreplacer


if TYPE_CHECKING:
    import pathlib


@pytest.fixture
def no_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    # git hooks (e.g. pre-commit) export GIT_DIR / GIT_INDEX_FILE: don't touch that repo
    for var in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(var)


def _init_repo(path: pathlib.Path, branch: str):
    import git

    repo = git.Repo.init(path, initial_branch=branch)
    with repo.config_writer() as cw:
        cw.set_value("user", "name", "Test")
        cw.set_value("user", "email", "test@example.com")
    repo.index.commit("first")
    repo.index.commit("second")
    return repo


def test_rich_logging_goes_to_stderr():
    state = richstate.RichState(log_names=("mknodes.test_richstate",))
    assert state.stream.console.stderr


def test_unpublished_extra_with_marker(tmp_path: pathlib.Path):
    data = {
        "project": {
            "name": "demo",
            "dependencies": ["requests"],
            "optional-dependencies": {"a": ['foo; python_version < "3.20"', "bar"]},
        }
    }
    dist = packageinfo.PyProjectDistribution(data, tmp_path)
    info = packageinfo.PackageInfo("demo", distribution=dist)
    assert set(info.extras["a"]) == {"foo", "bar"}
    assert "requests" in info.required_package_names


def test_unpublished_name_only_authors(tmp_path: pathlib.Path):
    data = {
        "project": {
            "name": "demo",
            "authors": [{"name": "John Doe"}, {"name": "Jane Roe", "email": "jane@example.org"}],
        }
    }
    info = packageinfo.PackageInfo("demo", packageinfo.PyProjectDistribution(data, tmp_path))
    assert info.author_name == "Jane Roe"
    assert info.author_email == "jane@example.org"
    assert info.authors == {"Jane Roe": "jane@example.org", "John Doe": ""}


def test_pyproject_without_build_system(tmp_path: pathlib.Path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\n', encoding="utf-8")
    build_system = PyProject(tmp_path / "pyproject.toml").build_system
    # pip / build use setuptools' legacy backend: that is setuptools.
    assert build_system.identifier == "setuptools"


def test_dev_env_setup_with_unknown_build_backend(tmp_path: pathlib.Path):
    """A backend mknodes doesn't know has no URL: no "More information" link, no crash."""
    text = '[project]\nname = "demo"\n[build-system]\nbuild-backend = "scikit_build_core.build"\n'
    (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
    build_system = PyProject(tmp_path / "pyproject.toml").build_system
    assert build_system.url == ""
    ctx = contexts.ProjectContext(metadata=contexts.PackageContext(build_system=build_system))
    node = mk.MkDevEnvSetup(repo_url="https://github.com/a/demo", context=ctx)
    markdown = node.to_markdown()
    assert "pip install scikit_build_core.build" in markdown
    assert "More information" not in markdown


def test_license_from_path(tmp_path: pathlib.Path):
    path = tmp_path / "LICENSE"
    path.write_text("MIT License\n", encoding="utf-8")
    lic = license_.License.from_path(path)
    assert lic.content == "MIT License\n"


@pytest.mark.parametrize(
    ("remote", "expected"),
    [
        ("https://github.com/owner/repo.git", "https://github.com/owner/repo"),
        (
            "https://github.com/owner/owner.github.io.git",
            "https://github.com/owner/owner.github.io",
        ),
        ("git@github.com:owner/repo.git", "https://github.com/owner/repo"),
        ("ssh://git@github.com/owner/repo.git", "https://github.com/owner/repo"),
        ("https://code.gitea.io/owner/repo/", "https://code.gitea.io/owner/repo"),
        ("/local/path/repo", "/local/path/repo"),
    ],
)
def test_remote_web_url(remote: str, expected: str):
    assert gitrepository.web_url(remote) == expected


@pytest.mark.parametrize(
    ("url", "user", "name"),
    [
        ("https://github.com/owner/owner.github.io/", "owner", "owner.github.io"),
        ("https://github.com/owner/repo.git", "owner", "repo"),
        ("https://github.com/owner/repo/tree/main", "owner", "repo"),
        ("https://github.com/owner/repo", "owner", "repo"),
    ],
)
def test_github_regex_repo_names(url: str, user: str, name: str):
    match = folderinfo.GITHUB_REGEX.match(url)
    assert match
    assert match.groups() == (user, name)


def test_repo_name_and_url_of_ssh_remote(tmp_path: pathlib.Path, no_git_env: None):
    repo = _init_repo(tmp_path, "main")
    repo.create_remote("origin", "git@github.com:owner/my.site.git")
    gitrepo = gitrepository.GitRepository(tmp_path)
    assert gitrepo.repo_name == "my.site"
    assert gitrepo.repo_url == "https://github.com/owner/my.site/"


def test_default_branch_other_than_main(tmp_path: pathlib.Path, no_git_env: None):
    _init_repo(tmp_path, "develop")
    gitrepo = gitrepository.GitRepository(tmp_path)
    assert gitrepo.main_branch == "develop"
    assert len(gitrepo.all_commits) == 2  # noqa: PLR2004


def test_detached_checkout_without_default_branch(tmp_path: pathlib.Path, no_git_env: None):
    repo = _init_repo(tmp_path, "feature")
    repo.git.checkout("--detach")
    repo.git.branch("-D", "feature")
    gitrepo = gitrepository.GitRepository(tmp_path)
    assert len(gitrepo.all_commits) == 2  # noqa: PLR2004


def test_links_to_index_pages():
    nav = mk.MkNav()
    home = nav.add_page("Home", is_index=True)
    section = nav.add_nav("Section")
    index = section.add_page("Section", is_index=True)
    page = section.add_page("Page")
    links = linkprovider.LinkProvider(base_url="https://example.org/docs/")
    assert links.url_for_page(index) == "https://example.org/docs/Section/"
    assert links.url_for_page(page) == f"https://example.org/docs/{page.resolved_file_path[:-3]}/"
    assert links.url_for_page(home) == "https://example.org/docs/"
    links.use_directory_urls = False
    assert links.url_for_page(index) == "https://example.org/docs/Section/index.html"


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("page", "page.md"),
        ("page.md", "page.md"),
        ("sub/page.md#section", "sub/page.md#section"),
        ("page#section", "page.md#section"),
        ("#section", "#section"),
        ("folder/", "folder/"),
        ("mailto:me@example.org", "mailto:me@example.org"),
    ],
)
def test_url_for_string_targets(target: str, expected: str):
    assert linkprovider.LinkProvider().get_url(target) == expected
    assert mk.MkLink(target, "t").to_markdown() == f"[t]({expected})"


@pytest.mark.parametrize(
    ("flavor", "text", "anchor"),
    [
        ("material", "Hello World!", "hello-world"),
        ("material", "foo_bar baz", "foo_bar-baz"),
        ("material", "Über Größe", "uber-groe"),
        ("github", "Hello World!", "hello-world"),
        ("github", "Über Größe", "über-größe"),
        ("github", "a.b  c", "ab--c"),
    ],
)
def test_links_to_headers_use_the_heading_ids(flavor: str, text: str, anchor: str):
    """Anchors match the ids Python-Markdown's toc (material) / GitHub give headings."""
    from mknodes import rendering

    nav = mk.MkNav()
    page = nav.add_page("Page")
    header = mk.MkHeader(text, parent=page)
    with rendering.use(rendering.get_renderer(flavor)):
        url = nav.ctx.links.url_for_header(header)
    assert url.endswith(f"#{anchor}")


def test_get_link_keeps_resolved_urls():
    """`get_link` (the `get_link` filter) must not add `.md` to resolved URLs."""
    nav = mk.MkNav()
    page = nav.add_page("Page")
    header = mk.MkHeader("Hello", parent=page)
    links = nav.ctx.links
    assert links.get_link(header, "T") == "[T](page/#hello)"
    assert links.get_link("page#sec", "T") == "[T](page.md#sec)"
    assert links.get_link("other.md#x", "T") == "[T](other.md#x)"
    assert links.get_link("page", "T") == "[T](page.md)"
    links.use_directory_urls = False
    assert links.get_link(page, "T") == "[T](page.html)"


def test_link_replacer_keeps_unknown_images():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["known.md"].append("known.md")
    text = "![Logo](logo.png) [Known](known.md) [Gone](gone.md)"
    result = replacer.replace(text, "index.md")
    assert result.startswith("![Logo](logo.png) [Known](known.md)")
    assert result.endswith("`Gone`")


def test_mirroring_skips_generated_folder_inside_docs(tmp_path: pathlib.Path):
    docs = tmp_path / "docs"
    (docs / "_gen").mkdir(parents=True)
    (docs / "guide.md").write_text("guide", encoding="utf-8")
    for _ in range(2):
        folder = GeneratedFolder(docs / "_gen", owned=True)
        Writer._mirror_docs(None, docs, folder, BuildOutput())
        folder.finish()
    files = sorted(p.relative_to(docs).as_posix() for p in docs.rglob("*.md"))
    assert files == ["_gen/guide.md", "guide.md"]


def test_mkdocs_writer_keeps_string_theme_name(tmp_path: pathlib.Path):
    (tmp_path / "mkdocs.yml").write_text("site_name: X\ntheme: material\n", encoding="utf-8")
    writer = MkDocsWriter(GeneratorSettings.load(tmp_path))
    cfg = writer.build_config(BuildOutput(), templates_dir="overrides")
    assert cfg["theme"] == {"name": "material", "custom_dir": "overrides"}


def test_project_without_import_package(tmp_path: pathlib.Path, no_git_env: None):
    """A project without Python package (docs only) gets a context, no API docs."""
    from mknodes.site import defaultsite

    text = '[project]\nname = "docs-only-project"\nversion = "1.0"\n'
    (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
    _init_repo(tmp_path, "main")
    info = folderinfo.FolderInfo(tmp_path)
    assert info.module is None
    context = info.context
    assert context.module is None
    assert context.griffe_module is None
    nav = mk.MkNav(context=contexts.ProjectContext(metadata=context))
    assert defaultsite.add_api_docs(nav) is None
    assert not list(nav.descendants)


def test_missing_dependency_of_package_is_not_hidden(tmp_path: pathlib.Path, no_git_env: None):
    """Only a missing package means "no package": its broken imports still raise."""
    text = '[project]\nname = "brokenpkg"\nversion = "1.0"\n'
    (tmp_path / "pyproject.toml").write_text(text, encoding="utf-8")
    package = tmp_path / "brokenpkg"
    package.mkdir()
    (package / "__init__.py").write_text("import not_installed_dep_xyz\n", encoding="utf-8")
    _init_repo(tmp_path, "main")
    with pytest.raises(ModuleNotFoundError):
        folderinfo.FolderInfo(tmp_path).module  # noqa: B018


@pytest.mark.parametrize(
    ("keywords", "expected"),
    [
        (["docs", "static site", "markdown"], ["docs", "static site", "markdown"]),
        (["docs markdown"], ["docs", "markdown"]),
        ([], []),
    ],
)
def test_keywords(tmp_path: pathlib.Path, keywords: list[str], expected: list[str]):
    data = {"project": {"name": "demo", "keywords": keywords}}
    dist = packageinfo.PyProjectDistribution(data, tmp_path)
    assert packageinfo.PackageInfo("demo", distribution=dist).keywords == expected


def test_comments_of_extra_and_group_with_the_same_name():
    text = """\
[project.optional-dependencies]
dev = ["a"]  # The extra
other = [
    "x",
]  # Other

[ dependency-groups ]  # Groups
dev = ["b"]  # The group
other = ["y"]
"""
    extras = {i.name: i.description for i in parse_deps.parse_dependencies(text, "extras")}
    assert extras == {"dev": "The extra", "other": "Other"}
    groups = {i.name: i.description for i in parse_deps.parse_dependencies(text, "groups")}
    assert groups == {"dev": "The group", "other": None}


def test_dependency_group_including_another_one():
    text = """\
[dependency-groups]
Lint_Tools = ["ruff"]
test = ["pytest>=8", {include-group = "lint-tools"}, {include-group = "unknown"}]
all = [{include-group = "test"}, {include-group = "all"}, "ruff"]
"""
    file = PyProject.empty()
    file._raw_text = text
    metadata = contexts.PackageContext(pyproject_file=file)
    ctx = contexts.ProjectContext(metadata=metadata)
    markdown = mk.MkDependencyGroups(source="groups", context=ctx).to_markdown()
    rows = [[cell.strip() for cell in line.split("|")[1:3]] for line in markdown.splitlines()]
    assert rows[2:] == [
        ["Lint_Tools", "ruff"],
        ["test", "pytest>=8, ruff"],
        ["all", "pytest>=8, ruff"],
    ]


@pytest.mark.parametrize("name", ["", "setup.py", "pyproject.toml"])
def test_folder_named_like_an_installed_package(
    tmp_path: pathlib.Path, no_git_env: None, name: str
):
    """The name of a folder which isn't a Python project says nothing about a package."""
    folder = tmp_path / "markdown"
    folder.mkdir()
    if name:
        (folder / name).write_text("", encoding="utf-8")
    info = folderinfo.FolderInfo(folder)
    assert info.info.name == ("Markdown" if name else "")
    assert info.package_names == (["markdown"] if name else [])
    assert (info.module is not None) is bool(name)
    assert bool(info.repository_url) is bool(name)
    assert bool(info.social_info) is bool(name)
