"""Files of the user in folders mknodes writes into."""

import pathlib

import pytest
from typer.testing import CliRunner

import mknodes as mk
from mknodes.build import BuildOutput, DocBuilder
from mknodes.cli import cli
from mknodes.site import GeneratorSettings
from mknodes.site.writers import GeneratedFolder, HandWrittenFilesError, get_writer


OWNED = [
    ("mdbook", "book", "book.toml"),
    ("mdbook", "book", "src/SUMMARY.md"),
    ("mdbook", "book", "src/page.md"),
    ("sphinx", "sphinx", "conf.py"),
    ("sphinx", "sphinx", "index.md"),
    ("docsify", "site", "index.html"),
    ("docsify", "site", "handwritten.md"),
    ("zensical", "generated", "page.md"),
]


def _output(text: str = "text") -> BuildOutput:
    nav = mk.MkNav()
    nav.add_page("Home", is_index=True).append("start")
    nav.add_page("Page").append(text)
    return DocBuilder().build(nav)


def _write(project: pathlib.Path, engine: str, folder: str, text: str = "text") -> None:
    settings = GeneratorSettings.load(project, generated_dir=folder)
    get_writer(engine)(settings).write(_output(text))


def _files(folder: pathlib.Path) -> dict[str, bytes]:
    files = [p for p in folder.rglob("*") if p.is_file()]
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in files}


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "handwritten.md").write_text("# Hand-written\n")
    return tmp_path


@pytest.mark.parametrize(("engine", "folder", "name"), OWNED)
def test_files_of_the_user_are_not_replaced(
    project: pathlib.Path, engine: str, folder: str, name: str
):
    """The project's own book / Sphinx docs in the default folder of the engine."""
    path = project / folder / name
    path.parent.mkdir(parents=True)
    path.write_text("mine")
    before = _files(project)
    with pytest.raises(HandWrittenFilesError, match="generated-dir") as error:
        _write(project, engine, folder)
    assert name in str(error.value)
    assert _files(project) == before  # nothing got mixed into the folder


@pytest.mark.parametrize(("engine", "folder"), dict.fromkeys(i[:2] for i in OWNED))
def test_other_files_in_generated_folders(project: pathlib.Path, engine: str, folder: str):
    """Files which aren't in the way (a theme folder, ...) stay, the own ones get updated."""
    path = project / folder / "theme" / "custom.txt"
    path.parent.mkdir(parents=True)
    path.write_text("mine")
    _write(project, engine, folder, "first")
    _write(project, engine, folder, "second")
    assert path.read_text() == "mine"
    page = "src/page.md" if engine == "mdbook" else "page.md"
    assert "second" in (project / folder / page).read_text()


def test_cli_reports_files_of_the_user(project: pathlib.Path, monkeypatch: pytest.MonkeyPatch):
    config = '[tool.mknodes.pages]\nHome = "home.md"\n'
    (project / "pyproject.toml").write_text(f'[project]\nname = "demoz"\n{config}')
    (project / "home.md").write_text("# Home\n")
    (project / "book").mkdir()
    (project / "book" / "book.toml").write_text("mine")
    monkeypatch.chdir(project)
    result = CliRunner().invoke(cli, ["generate", "--engine", "mdbook"])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)  # a message, no traceback
    assert _files(project / "book") == {"book.toml": b"mine"}


def test_a_path_can_be_written_twice(tmp_path: pathlib.Path):
    folder = GeneratedFolder(tmp_path)
    assert folder.write("page.md", "1")
    assert folder.write("page.md", "2")
    assert (tmp_path / "page.md").read_text() == "2"


@pytest.mark.parametrize(
    ("engine", "folder", "pages"),
    [("zensical", "docs", "docs"), ("mdbook", "book", "book/src"), ("sphinx", "sphinx", "sphinx")],
)
def test_pages_of_an_interrupted_run(
    project: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    engine: str,
    folder: str,
    pages: str,
    caplog: pytest.LogCaptureFixture,
):
    """Pages written before the run ended are not taken for files of the user."""
    write = pathlib.Path.write_bytes

    def write_until_page(path: pathlib.Path, data: bytes) -> int:
        result = write(path, data)
        if path.name == "page.md":
            raise KeyboardInterrupt
        return result

    with monkeypatch.context() as m:
        m.setattr(pathlib.Path, "write_bytes", write_until_page)
        with pytest.raises(KeyboardInterrupt):
            _write(project, engine, folder, "first")
    assert "first" in (project / pages / "page.md").read_text()
    _write(project, engine, folder, "second")
    assert "second" in (project / pages / "page.md").read_text()
    assert "Not overwriting" not in caplog.text
    # The manifest is the one of a complete run.
    manifest = (project / folder / ".gitignore").read_text().splitlines()
    assert sorted(set(manifest[2:])) == manifest[2:]
    assert (project / "docs" / "handwritten.md").read_text() == "# Hand-written\n"


def test_incomplete_line_in_the_manifest(tmp_path: pathlib.Path):
    folder = GeneratedFolder(tmp_path)
    folder.write("a.md", "1")
    manifest = tmp_path / ".gitignore"
    manifest.write_text(manifest.read_text() + "/incompl")
    folder = GeneratedFolder(tmp_path)
    folder.write("b.md", "1")
    assert {"a.md", "b.md"} <= GeneratedFolder(tmp_path).previous
    folder.finish()
    assert GeneratedFolder(tmp_path).previous == {"b.md"}
    assert not (tmp_path / "a.md").exists()  # not generated anymore


@pytest.mark.parametrize("name", [".gitignore", ".mknodes-generated"])
@pytest.mark.parametrize(("engine", "folder"), dict.fromkeys(i[:2] for i in OWNED))
def test_docs_with_a_file_named_like_the_manifest(
    project: pathlib.Path, engine: str, folder: str, name: str
):
    """The generated folder keeps its own manifest, so the next run knows its files."""
    (project / "docs" / name).write_text("*.tmp\n")
    _write(project, engine, folder, "first")
    files = _files(project / folder)
    _write(project, engine, folder, "second")
    assert _files(project / folder).keys() == files.keys()
    assert b"*.tmp" not in b"".join(files.values())
