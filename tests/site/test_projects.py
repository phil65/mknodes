"""Small projects of different kinds: generated config and website."""

import os
import subprocess
import sys
from typing import TYPE_CHECKING, Any

import pytest

import mknodes as mk
from mknodes.info import contexts
from mknodes.info.folderinfo import FolderInfo
from mknodes.site import GeneratorSettings, defaultsite, generate_output, yamlconfig
from mknodes.site.writers import get_writer
from mknodes.site.writers.zensical import merge_markdown_extensions
from mknodes.utils import icons


if TYPE_CHECKING:
    import pathlib


SVG = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M1 2"/></svg>'
PYPROJECT = '[project]\nname = "demo"\nversion = "0.1"\n'


@pytest.fixture
def project(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> pathlib.Path:
    """A git repository with an empty docs folder."""
    for name in [name for name in os.environ if name.startswith("GIT_")]:  # set by git hooks
        monkeypatch.delenv(name)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "docs").mkdir()
    return tmp_path


def _write(project: pathlib.Path, **files: str) -> None:
    """Write files, `docs__index_md="x"` -> docs/index.md."""
    for name, text in files.items():
        path = project / name.replace("__", "/").replace("_", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def _generate(project: pathlib.Path, engine: str = "zensical", **kwargs: Any) -> dict[str, Any]:
    """Generate the site input, return the generated config."""
    settings = GeneratorSettings.load(project, **kwargs)
    writer = get_writer(engine)(settings)
    path = writer.write(generate_output(settings, flavor=writer.get_renderer()))
    return yamlconfig.loads(path.read_text(encoding="utf-8"))


def _build(project: pathlib.Path, engine: str = "zensical", **env: str) -> str:
    """Build the website from the generated config, return the output of the engine."""
    pytest.importorskip(engine)
    cmd = [sys.executable, "-m", engine, "build", "-f", str(project / "mkdocs.generated.yml")]
    result = subprocess.run(
        cmd, cwd=project, capture_output=True, text=True, check=False, env=os.environ | env
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout + result.stderr


def _extension(config: dict[str, Any], name: str) -> Any:
    for entry in config["markdown_extensions"]:
        if entry == name or (isinstance(entry, dict) and name in entry):
            return entry if isinstance(entry, str) else entry[name]
    return None


ICON_BUILD = """\
import mknodes as mk


def build(root, theme):
    page = root.add_page("Page")
    page += "A file: :mdi-file: :material-account: :smile: :no-such-icon:"
    page += mk.MkLink("https://a.b", "Go", as_button=True)
"""


@pytest.mark.parametrize("engine", ["zensical", "mkdocs"])
@pytest.mark.parametrize("extensions", ["", "markdown_extensions:\n  - admonition\n"])
def test_icons_and_attributes_on_built_site(project: pathlib.Path, engine: str, extensions: str):
    _write(project, pyproject_toml=PYPROJECT, b_py=ICON_BUILD)
    (project / "mkdocs.yml").write_text(f"site_name: Demo\ntheme: material\n{extensions}")
    _generate(project, engine, build_fn="b.py:build")
    # An icon which is not in the theme, from the icon cache (no network)
    cache = project / "cache"
    _write(cache, icons__mdi__file_svg=SVG)
    _build(project, engine, MKNODES_CACHE_DIR=str(cache))
    html = (project / "site" / "page" / "index.html").read_text(encoding="utf-8")
    line = next(line for line in html.splitlines() if "A file" in line)
    assert SVG in line
    assert ":material-account:" not in line
    assert line.count("<svg") == 2  # noqa: PLR2004
    assert "1f604.svg" in line
    assert ":no-such-icon:" in line
    assert '<a class="md-button" href="https://a.b">Go</a>' in html


def test_icon_which_cannot_be_fetched_stays_text(monkeypatch: pytest.MonkeyPatch):
    import markdown

    from mknodes.utils import diagnostics, iconcache

    def fail(_icon: str) -> str:
        msg = "no network"
        raise OSError(msg)

    monkeypatch.setattr(iconcache, "get_icon_svg", fail)
    config = {"emoji_index": icons.site_twemoji, "emoji_generator": icons.site_to_svg}
    md = markdown.Markdown(
        extensions=["pymdownx.emoji"], extension_configs={"pymdownx.emoji": config}
    )
    with diagnostics.collect() as found:
        assert md.convert("a :mdi-file:") == "<p>a :mdi-file:</p>"
    assert [i.kind for i in found] == ["icon"]


def test_icon_index_of_user_wins():
    required = {"pymdownx.emoji": {"emoji_index": 1, "emoji_generator": 2}, "attr_list": {}}
    own = {"pymdownx.emoji": {"emoji_index": 3}}
    assert merge_markdown_extensions([own], required) == [own, "attr_list"]
    options = {"pymdownx.emoji": {"options": {"custom_icons": ["x"]}}}
    merged = merge_markdown_extensions([options], required)[0]["pymdownx.emoji"]
    assert merged == {**options["pymdownx.emoji"], **required["pymdownx.emoji"]}
    default = {next(iter(e)): e for e in merge_markdown_extensions(None, required) if e != str(e)}
    assert default["pymdownx.emoji"] == {"pymdownx.emoji": required["pymdownx.emoji"]}


def test_custom_icons(tmp_path: pathlib.Path):
    _write(tmp_path, mdi__file_svg=SVG)
    emoji = icons.site_twemoji({"custom_icons": [str(tmp_path)]}, None)["emoji"]
    assert emoji[":mdi-file:"]["path"] == str(tmp_path / "mdi" / "file.svg")


API_BUILD = """\
import mknodes as mk


def build(root, theme):
    page = root.add_page("Page")
    page += "See [Rules][{package}.core.Rules]."
    page += mk.MkDocStrings("{package}.core")
"""
CORE = '"""Core of the package."""\n\n\nclass Rules:\n    """Rules with {{ braces }}."""\n'


@pytest.mark.parametrize("engine", ["zensical", "mkdocs"])
def test_api_docs_without_mkdocstrings(
    project: pathlib.Path, engine: str, monkeypatch: pytest.MonkeyPatch
):
    package = f"apidemo_{engine}"
    _write(project, pyproject_toml=PYPROJECT, b_py=API_BUILD.format(package=package))
    (project / package).mkdir()
    (project / package / "__init__.py").touch()
    (project / package / "core.py").write_text(CORE)
    (project / "mkdocs.yml").write_text("site_name: Demo\ntheme: material\n")
    monkeypatch.syspath_prepend(str(project))
    _generate(project, engine, build_fn="b.py:build")
    _build(project, engine)
    html = (project / "site" / "page" / "index.html").read_text(encoding="utf-8")
    assert ":::" not in html
    assert f'<a href="#{package}.core.Rules">Rules</a>' in html
    assert f'<a id="{package}.core.Rules"></a><code>Rules</code>' in html
    assert "Rules with {{ braces }}." in html


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ("", False),
        ("plugins: [search]", False),
        ("plugins: [mkdocstrings]", True),
        ("plugins: [{mkdocstrings: {handlers: {}}}]", True),
        ("plugins: [{mkdocstrings: {enabled: false}}]", False),
        ("plugins: {mkdocstrings: {}}", True),
        ("plugins: [{api-autonav: {modules: [src/demo]}}]", True),
        ("markdown_extensions: [zensical.extensions.mkdocstrings]", True),
    ],
)
def test_mkdocstrings_directives_only_with_plugin(
    project: pathlib.Path, config: str, expected: bool
):
    (project / "mkdocs.yml").write_text(f"site_name: Demo\n{config}\n")
    renderer = get_writer("zensical")(GeneratorSettings.load(project)).get_renderer()
    assert ("::: textwrap" in mk.MkDocStrings("textwrap").to_markdown(renderer)) is expected


def test_mkdocstrings_plugin_without_options(project: pathlib.Path):
    _write(project, pyproject_toml=PYPROJECT)
    (project / "mkdocs.yml").write_text("site_name: Demo\nplugins:\n  - mkdocstrings\n")
    assert _generate(project)["INHERIT"] == "mkdocs.yml"


@pytest.mark.parametrize(
    "lines",
    [
        'license = "MIT OR Apache-2.0"',
        'license = "LicenseRef-Proprietary"',
        'classifiers = ["License :: OSI Approved :: BSD License"]',
    ],
)
def test_license_without_text(project: pathlib.Path, lines: str, monkeypatch: pytest.MonkeyPatch):
    from mknodes.info import license as license_

    async def get_db() -> list[dict[str, Any]]:
        return []

    monkeypatch.setattr(license_, "get_db", get_db)
    _write(project, pyproject_toml=PYPROJECT + lines)
    assert FolderInfo(project).context.license_text is None


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        (["LICENSE", "LICENSE-MIT"], ["LICENSE"]),
        (["LICENSE.rst"], ["LICENSE.rst"]),
        (["LICENCE", "licenses.py"], ["LICENCE"]),
        (["LICENSE-MIT", "LICENSE-APACHE"], ["LICENSE-APACHE", "LICENSE-MIT"]),
        (["COPYING"], ["COPYING"]),
        (["legal/one.txt", "COPYING"], ["legal/one.txt"]),
        (["README.md"], []),
    ],
)
def test_license_files(project: pathlib.Path, names: list[str], expected: list[str]):
    text = f'{PYPROJECT}license-files = ["legal/*", "../*", "/x"]'
    _write(project, pyproject_toml=text)
    (project / "legal").mkdir()
    for name in names:
        (project / name).write_text(f"Text of {name}")
    info = FolderInfo(project)
    assert [p.relative_to(project).as_posix() for p in info.license_file_paths] == expected
    assert info.license_text == ("\n\n".join(f"Text of {n}" for n in expected) or None)


def test_project_without_pyproject(project: pathlib.Path):
    _write(project, mkdocs_yml="site_name: Docs only\n", docs__guide_md="# Guide\n")
    config = _generate(project)
    assert config["nav"]
    assert "pypi.org" not in str(config)
    _build(project)
    assert "<h1" in (project / "site" / "guide" / "index.html").read_text(encoding="utf-8")


def test_docs_dir_setting(project: pathlib.Path):
    settings = '[tool.mknodes]\ndocs-dir = "documentation"\n'
    _write(project, pyproject_toml=PYPROJECT + settings, docs__index_md="# Old\n")
    _write(project, mkdocs_yml="site_name: Demo\n", documentation__index_md="# Home\n")
    assert _generate(project)["docs_dir"] == "documentation"
    _build(project)
    assert ">Home<" in (project / "site" / "index.html").read_text(encoding="utf-8")
    assert (project / "site" / "Development" / "license" / "index.html").is_file()


def test_docs_dir_of_site_config(project: pathlib.Path):
    _write(project, pyproject_toml=PYPROJECT, documentation__index_md="# Home\n")
    (project / "mkdocs.yml").write_text("site_name: Demo\ndocs_dir: documentation\n")
    assert "docs_dir" not in _generate(project)
    assert _generate(project, generated_dir="gen")["docs_dir"] == "gen"


@pytest.mark.parametrize(
    ("theme", "expected"),
    [
        ("", {"name": "material", "custom_dir": "overrides"}),
        ("theme: material", {"name": "material", "custom_dir": "overrides"}),
        ("theme:\n  name: material", {"custom_dir": "overrides"}),
    ],
)
def test_default_website_with_mkdocs(project: pathlib.Path, theme: str, expected: dict[str, str]):
    _write(project, pyproject_toml=PYPROJECT, README_md="# Demo\n")
    (project / "mkdocs.yml").write_text(f"site_name: Demo\n{theme}\n")
    assert _generate(project, "mkdocs")["theme"] == expected
    _build(project, "mkdocs")
    assert (project / "site" / "Development" / "license" / "index.html").is_file()


README = """\
# Demo

[![logo](docs/img/logo%201.png)](docs/guide.md "The guide") [contributing](CONTRIBUTING.md#how)
[the docs](docs/), [root](/docs/guide.md?a=b), [missing](nothing.md), [anchor](#demo)
![image](img.png) [site](https://a.b/docs/guide.md) [ref][label] `[code](docs/guide.md)`
<a class="x" href="docs/guide.md"><img width="20" src='img.png'></a> [mail](mailto:a@b.c)

[label]: <docs/guide.md> "Title"

```
[code](docs/guide.md)
```
"""
START_PAGE = """\
# Demo

[![logo](img/logo%201.png)](guide.md "The guide") [contributing]({repo}/blob/main/CONTRIBUTING.md#how)
[the docs]({repo}/tree/main/docs), [root](guide.md?a=b), [missing](nothing.md), [anchor](#demo)
![image]({repo}/raw/main/img.png) [site](https://a.b/docs/guide.md) [ref][label] `[code](docs/guide.md)`
<a class="x" href="guide.md"><img width="20" src='{repo}/raw/main/img.png'></a> [mail](mailto:a@b.c)

[label]: <guide.md> "Title"

```
[code](docs/guide.md)
```
"""


def test_links_of_readme_on_start_page(project: pathlib.Path):
    _write(project, CONTRIBUTING_md="", img_png="", docs__guide_md="# Guide\n")
    _write(project, README_md=README)
    (project / "docs" / "img").mkdir()
    (project / "docs" / "img" / "logo 1.png").touch()
    repo = "https://github.com/a/demo"
    metadata = contexts.PackageContext(repository_path=project, repository_url=f"{repo}/")
    ctx = contexts.ProjectContext(metadata=metadata, docs_dir=project / "docs")
    page = defaultsite.add_index_page(mk.MkNav(context=ctx))
    assert page.get_children()[0].to_markdown() == START_PAGE.format(repo=repo)


def test_strict_build_of_readme_with_links(project: pathlib.Path):
    _write(project, pyproject_toml=PYPROJECT, mkdocs_yml="site_name: Demo\n")
    _write(project, README_md="# Demo\n\nSee the [guide](docs/guide.md).\n")
    _write(project, docs__guide_md="# Guide\n")
    _generate(project)
    assert "No issues found" in _build(project)
    html = (project / "site" / "index.html").read_text(encoding="utf-8")
    assert '<a href="guide/">guide</a>' in html
