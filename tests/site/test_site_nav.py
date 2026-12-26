"""The `nav` of the site config and hand-written pages with mdBook, Sphinx and Docsify."""

import importlib.util
import re
import shutil
import subprocess
from typing import TYPE_CHECKING

import pytest

import mknodes as mk
from mknodes.build import DocBuilder
from mknodes.site import GeneratorSettings
from mknodes.site.writers import Writer, get_writer


if TYPE_CHECKING:
    import pathlib


MKDOCS_YML = """
site_name: Site
nav:
  - guide/install.md
  - More:
    - Some tips: guide/tips.md
    - Web: https://example.com
    - Mail: mailto:me@example.com
    - File: files/data.pdf
  - Empty:
    - Gone: gone.md
"""
FILES = {
    "guide/install.md": "---\ntags: [a]\n---\n\n# How to *install*\n",
    "guide/tips.md": "---\ntags: [a]\n---\nJust text\n",
    "files/data.pdf": "pdf",
    "lost.md": "# Lost\n",
}


@pytest.fixture
def project(tmp_path: pathlib.Path) -> pathlib.Path:
    (tmp_path / "mkdocs.yml").write_text(MKDOCS_YML, "utf-8")
    for name, text in FILES.items():
        _write_doc(tmp_path, name, text)
    return tmp_path


def _write_doc(project: pathlib.Path, name: str, text: str) -> None:
    path = project / "docs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8", newline="\n")


def _write(project: pathlib.Path, engine: str) -> Writer:
    nav = mk.MkNav()
    nav.add_page("Home", is_index=True).append("generated home")
    nav.add_nav("Section").add_page("Page").append("page")
    writer = get_writer(engine)(GeneratorSettings.load(project))
    writer.write(DocBuilder(flavor=writer.resolved_flavor).build(nav))
    return writer


def test_mdbook(project: pathlib.Path, caplog: pytest.LogCaptureFixture):
    writer = _write(project, "mdbook")
    assert (project / "book" / "src" / "SUMMARY.md").read_text("utf-8") == (
        "# Site\n\n[Home](index.md)\n\n"
        "- [How to *install*](guide/install.md)\n"
        "- [More]()\n"
        "    - [Some tips](guide/tips.md)\n"
        "- [Section]()\n"
        "    - [Page](Section/page.md)\n"
    )
    assert "Nav entry gone.md: the file doesn't exist" in caplog.text
    assert "1 pages are not in the nav" in caplog.text  # lost.md
    if shutil.which("mdbook"):
        subprocess.run(writer.build_command(), check=True, cwd=project)
        assert "Just text" in (project / "site" / "guide" / "tips.html").read_text("utf-8")
        assert "generated home" in (project / "site" / "index.html").read_text("utf-8")


def test_docsify(project: pathlib.Path):
    _write(project, "docsify")
    assert (project / "site" / "_sidebar.md").read_text("utf-8") == (
        "- [How to *install*](/guide/install.md)\n"
        "- More\n"
        "  - [Some tips](/guide/tips.md)\n"
        "  - [Web](https://example.com)\n"
        "  - [Mail](mailto:me@example.com)\n"
        "  - [File](/files/data.pdf)\n"
        "- [Home](/index.md)\n"
        "- Section\n"
        "  - [Page](/Section/page.md)\n"
    )


def _build_sphinx(writer: Writer) -> None:
    if importlib.util.find_spec("sphinx") and importlib.util.find_spec("furo"):
        command = writer.build_command(extra_args=["--strict"])
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stderr


def test_sphinx(project: pathlib.Path):
    writer = _write(project, "sphinx")
    index = (project / "sphinx" / "index.md").read_text("utf-8")
    assert "\nHow to *install* </guide/install>\n" in index
    assert ":caption: More\n" in index
    assert "\nSome tips </guide/tips>\nWeb <https://example.com>\n" in index
    # Sphinx needs a title (after the front matter)
    tips = (project / "sphinx" / "guide" / "tips.md").read_text("utf-8")
    assert tips == "---\ntags: [a]\n---\n# Some tips\n\nJust text\n"
    install = (project / "sphinx" / "guide" / "install.md").read_text("utf-8")
    assert install == FILES["guide/install.md"]
    _build_sphinx(writer)


def test_sphinx_hand_written_index_pages(project: pathlib.Path):
    """Hand-written index pages get the toctrees (in the copy of the page)."""
    _write_doc(project, "index.md", "# Hand-written home\n")
    _write_doc(project, "Section/index.md", "# Hand-written section\n")
    (project / "mkdocs.yml").write_text(
        "nav:\n  - index.md\n  - Other:\n    - Section/index.md\n    - lost.md\n", "utf-8"
    )
    writer = _write(project, "sphinx")
    index = (project / "sphinx" / "index.md").read_text("utf-8")
    assert index.startswith("# Hand-written home\n\n```{toctree}\n")
    assert "Page </Section/page>" in index
    assert "Lost </lost>" in index
    assert (project / "docs" / "index.md").read_text("utf-8") == "# Hand-written home\n"
    _build_sphinx(writer)
    assert _write(project, "sphinx").folder.changed == []


@pytest.mark.parametrize(
    ("engine", "name"),
    [("mdbook", "SUMMARY.md"), ("sphinx", "conf.py"), ("docsify", "_sidebar.md")],
)
def test_warning_for_unused_files(
    project: pathlib.Path, engine: str, name: str, caplog: pytest.LogCaptureFixture
):
    """Files in the docs folder which the writer has to generate itself."""
    _write_doc(project, name, "mine")
    _write(project, engine)
    assert "Not using the hand-written" in caplog.text
    assert (project / "docs" / name).read_text("utf-8") == "mine"
    assert _write(project, engine).folder.changed == []


def test_sphinx_copies_files_used_in_html(project: pathlib.Path):
    """Images are `<picture>` elements: Sphinx doesn't look for files in HTML code."""
    _write_doc(project, "img/light.png", "light")
    _write_doc(project, "img/dark.png", "dark")
    _write_doc(project, "lost.html", "not the page")
    (project / "pyproject.toml").write_text(
        '[tool.mknodes.sphinx]\nhtml_extra_path = ["../more"]\n', "utf-8"
    )
    (project / "more").mkdir()
    (project / "more" / "more.txt").write_text("more", "utf-8")
    nav = mk.MkNav()
    page = nav.add_nav("img").add_page("Page")
    page += mk.MkImage("light.png", path_dark_mode="dark.png", caption="caption")
    page += mk.MkBinaryImage(b"binary", "binary.png")
    writer = get_writer("sphinx")(GeneratorSettings.load(project))
    writer.write(DocBuilder(flavor=writer.resolved_flavor).build(nav))
    assert "html_extra_path = ['_extra', '../more']" in (project / "sphinx" / "conf.py").read_text()
    _build_sphinx(writer)
    site = project / "site"
    if site.exists():
        html = (site / "img" / "page.html").read_text("utf-8")
        used = re.findall(r'(?:src|srcset)="([^"/]+\.png)"', html)
        assert {"light.png", "dark.png", "binary.png"} <= set(used)
        for name, content in [("light", b"light"), ("dark", b"dark"), ("binary", b"binary")]:
            assert (site / "img" / f"{name}.png").read_bytes() == content
        assert (site / "files" / "data.pdf").read_text() == "pdf"
        assert (site / "more.txt").read_text() == "more"
        assert "not the page" not in (site / "lost.html").read_text("utf-8")
