from mknodes.utils import linkreplacer


def test_bare_links_keep_anchors():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["b.md"].append("sub/b.md")
    replacer.mapping["c.md"].append("sub/c.md")
    md = "[B](b.md#x), [C](c.md) and [D](missing.md)"
    result = replacer.replace(md, "a.md")
    assert result == "[B](sub/b.md#x), [C](sub/c.md) and `D`"


def test_ambiguous_filename_prefers_sibling():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["mknode.md"] += ["nodes/mknode.md", "api/mknode.md"]
    assert replacer.replace("[x](mknode.md)", "api/index.md") == "[x](mknode.md)"
    assert replacer.replace("[x](mknode.md)", "other.md") == "[x](nodes/mknode.md)"


def test_title_is_kept():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["a.md"].append("dev/a.md")
    assert replacer.replace("See [a.md](a.md).", "index.md") == "See [a.md](dev/a.md)."
    md = "[`a[0]`](a.md) and [two\nlines](a.md)"
    assert replacer.replace(md, "index.md") == "[`a[0]`](dev/a.md) and [two\nlines](dev/a.md)"


def test_code_is_not_changed():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["a.md"].append("dev/a.md")
    code = "``` {.markdown }\nSee [a](a.md) and [b](missing.md)\r\n```\n\nInline: `[a](a.md)`, "
    result = replacer.replace(f"[a](a.md)\n\n{code}[a](a.md)\n", "index.md")
    assert result == f"[a](dev/a.md)\n\n{code}[a](dev/a.md)\n"


def test_closing_fence_can_be_longer():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["a.md"].append("dev/a.md")
    code = "```\n[a](a.md)\n````\n"
    result = f"{code}[a](dev/a.md)\n"
    assert replacer.replace(f"{code}[a](a.md)\n", "index.md") == result
    other = "\n```py\n[a](a.md)\n```\n"
    assert replacer.replace(f"{code}[a](a.md)\n{other}", "index.md") == result + other
    # The block goes on if the same fence follows (`pymdownx.superfences`).
    code = "```\n````\n[a](a.md)\n````\n```\n"
    assert replacer.replace(f"{code}[a](a.md)", "index.md") == f"{code}[a](dev/a.md)"


def test_special_characters_get_encoded():
    replacer = linkreplacer.LinkReplacer()
    replacer.mapping["a.md"].append("My Section/C# (x)/a.md")
    assert replacer.replace("[a](a.md#b)", "index.md") == "[a](My%20Section/C%23%20%28x%29/a.md#b)"
    assert replacer.replace("[a](a.md)", "My Section/b.md") == "[a](C%23%20%28x%29/a.md)"
