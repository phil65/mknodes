import pathlib
import re

import pytest

import mknodes as mk
from mknodes.build import DocBuilder


EXPECTED = """<figure markdown>
  ![Image title](something.png)
  <figcaption>Caption</figcaption>
</figure>
"""


def test_image():
    image = mk.MkImage(path="something.png", caption="Caption", title="Image title")
    assert str(image) == EXPECTED


def test_binary_images_with_the_same_name(tmp_path: pathlib.Path):
    """Two images of a section with the same file name are two files."""
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "logo.png").write_bytes(name.encode())
    first, second = tmp_path / "a" / "logo.png", tmp_path / "b" / "logo.png"
    nav = mk.MkNav()
    page = nav.add_page("Page")
    page += mk.MkBinaryImage.for_file(first)
    page += mk.MkBinaryImage.for_file(second)
    other = nav.add_page("Other")
    template = "{{ mk.MkBinaryImage.for_file(path) }}"
    other += mk.MkText(template, render_jinja=True, variables={"path": str(second)})
    other += mk.MkBinaryImage.for_file(first)
    nav.add_nav("Section").add_page("Page").append(mk.MkBinaryImage.for_file(second))
    output = DocBuilder().build(nav)
    assert not output.diagnostics

    def images(path: str) -> list[bytes | str]:
        folder = pathlib.PurePosixPath(path).parent
        names = re.findall(r"!\[\]\((.+?)\)", output.pages[path])
        return [output.assets[(folder / name).as_posix()] for name in names]

    assert images("page.md") == [b"a", b"b"]
    assert images("other.md") == [b"b", b"a"]
    assert images("Section/page.md") == [b"b"]
    assert {"logo.png", "Section/logo.png"} <= output.assets.keys()
    assert len(output.assets) == 3  # noqa: PLR2004
    assert DocBuilder().build(nav).pages == output.pages


def test_files_with_the_same_path_get_reported():
    nav = mk.MkNav()
    for content in ("same", "same", "other"):
        nav.add_page(f"Page {content}").add_file("data.txt", content)
    output = DocBuilder().build(nav)
    assert [(d.kind, d.page) for d in output.diagnostics] == [("file", "data.txt")]


if __name__ == "__main__":
    pytest.main([__file__])
