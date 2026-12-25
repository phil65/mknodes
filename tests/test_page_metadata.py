import pytest

import mknodes as mk


EXPECTED = """---
description: Some description
hide:
- toc
- path
icon: material/emoticon-happy
search:
  boost: 2.0
  exclude: false
status: new
subtitle: Some subtitle
title: Some title
---
"""

example_metadata = mk.Metadata(
    hide=["toc", "path"],
    search_boost=2.0,
    exclude_from_search=False,
    icon="material/emoticon-happy",
    status="new",
    title="Some title",
    subtitle="Some subtitle",
    description="Some description",
)


def test_metadata():
    assert example_metadata.as_page_header() == EXPECTED


def test_no_string_if_empty():
    data = mk.Metadata()
    assert not data.as_page_header()


def test_parsing_metadata():
    parsed, _rest = mk.Metadata.parse(EXPECTED)
    assert parsed.as_page_header() == EXPECTED


@pytest.mark.parametrize(
    ("value", "title"),
    [
        ("1.10", "1.10"),
        ("2024", "2024"),
        ("2024-01-01", "2024-01-01"),
        ("yes", "yes"),
        ("'a: b'", "a: b"),
        ("null", None),
        ("", None),
        ("[a, b]", None),
    ],
)
def test_parsed_title_is_text(value: str, title: str | None):
    parsed, rest = mk.Metadata.parse(f"---\ntitle: {value}\nstatus: new\n---\ntext")
    assert parsed.title == title
    assert parsed.status == "new"
    assert rest == "text"


@pytest.mark.parametrize(
    "header",
    [
        "\nIntro\n\n",
        "\nNote: read this first\n\n",
        "Intro\n",
        "# Heading\n",
        "- a\n- b\n",
        "* a\n* b\n",
        "title: a: b\n",
        "\n",
    ],
)
def test_only_a_mapping_is_metadata(header: str):
    text = f"---\n{header}---\nmore"
    assert mk.Metadata.parse(text) == ({}, text)


def test_metadata_inheritance():
    nav = mk.MkNav()
    nav.metadata["test"] = "Test"
    page = nav.add_page("Test")
    page.metadata["test_2"] = "Test 2"
    assert page.resolved_metadata["test"] == "Test"
    assert page.resolved_metadata["test_2"] == "Test 2"


def test_overwriting_inherited_metadata():
    nav = mk.MkNav()
    nav.metadata["test"] = "Test"
    page = nav.add_page("Test")
    page.metadata["test"] = "Test 2"
    assert page.resolved_metadata["test"] == "Test 2"


if __name__ == "__main__":
    pytest.main([__file__])


def test_front_matter_python_tags_are_not_executed(tmp_path):
    """Page front matter is data: `!!python/...` tags must not run code."""
    import yaml

    from mknodes.pages import metadata

    marker = tmp_path / "executed"
    text = f"---\ntitle: !!python/object/apply:os.mkdir [{str(marker)!r}]\n---\n\nBody\n"
    with pytest.raises(yaml.YAMLError):
        metadata.Metadata.parse(text)
    assert not marker.exists()
