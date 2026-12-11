import pathlib

import pytest

import mknodes as mk
from mknodes.basenodes import mkcode
from mknodes.info import contexts


def test_modulepage():
    mk.MkModulePage(mk)


ROOT = pathlib.Path(mk.__file__).parents[2]


def _context(repository_url: str, branch: str = "master") -> contexts.ProjectContext:
    metadata = contexts.PackageContext(repository_url=repository_url, repository_path=ROOT)
    return contexts.ProjectContext(metadata=metadata, git=contexts.GitContext(main_branch=branch))


@pytest.mark.parametrize("url", ["https://github.com/a/b", "https://github.com/a/b/"])
def test_source_links_of_class_and_module_pages(url: str):
    ctx = _context(url)
    expected = "https://github.com/a/b/blob/master/src/mknodes/basenodes/mkcode/__init__.py"
    class_page = mk.MkClassPage(mk.MkCode, context=ctx)
    assert class_page.extra_variables["github_url"] == expected
    module_page = mk.MkModulePage(mkcode, context=ctx)
    assert module_page.extra_variables["github_url"] == expected


def test_no_source_links_without_repository_url():
    ctx = _context("")
    assert mk.MkClassPage(mk.MkCode, context=ctx).extra_variables["github_url"] is None
    assert mk.MkModulePage(mkcode, context=ctx).extra_variables["github_url"] is None


if __name__ == "__main__":
    pytest.main([__file__])
