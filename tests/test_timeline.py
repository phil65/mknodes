"""Tests for MkTimeline and MkTimelineItem HTML rendering."""

import mknodes as mk


def test_timeline_item_handles_html_void_elements_and_entities():
    timeline = mk.MkTimeline()
    timeline.add_item("Breaks", "Line 1<br>Line 2 &mdash; end")
    timeline.add_item("Image", mk.MkImage("https://example.org/pic.png", title="Pic"))
    timeline.add_item("Rule", "Above\n\n---\n\nBelow")

    rendered = timeline.to_markdown()
    assert "<br>" in rendered
    assert "Line 1" in rendered
    assert "Line 2" in rendered
    assert "—" in rendered
    assert '<img alt="Pic" src="https://example.org/pic.png">' in rendered
    assert "<hr>" in rendered
