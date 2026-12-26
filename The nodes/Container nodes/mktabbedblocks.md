# MkTabbedBlocks

[<img src="https://api.iconify.design/fa-brands/github.svg?height=16" alt="github"> Show source on GitHub](https://github.com/phil65/mknodes/blob/main/src/mknodes/basenodes/mktabbedblocks/__init__.py)

### Tab container rendered with `pymdownx.blocks.tab` syntax.

> [!NOTE]
> **Description**
>
>
> Equivalent to `MkTabbed(..., block=True)`.

<details open>
<summary>Examples</summary>

### Example: **Regular**
> [!NOTE]
> **Jinja**
>
> ```jinja
> {{ {"Tab 1": "Some markdown", "Tab 2": "Other Markdown"} | MkTabbedBlocks}}
>
> ```

> [!NOTE]
> **Python**
>
> ```python
> MkTabbedBlocks(tabs=[...])
> ```

<details open>
<summary>Rendered</summary>

<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

</details>

<details>
<summary>Markdown</summary>

```markdown
<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

```

</details>

<details>
<summary>Html</summary>

```html
<details open>
<summary>Tab 1</summary>
<p>Some markdown</p>
</details>
<details>
<summary>Tab 2</summary>
<p>Other Markdown</p>
</details>

```

</details>

<details>
<summary>GitHub</summary>

```markdown
<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

```

</details>

<details>
<summary>Repr tree</summary>

```
MkTabbedBlocks
├── MkTabBlock(title='Tab 1', content='Some markdown')
│   ╰── MkText('Some markdown')
╰── MkTabBlock(title='Tab 2', content='Other Markdown')
    ╰── MkText('Other Markdown')
```

</details>

### Example: **Nested**
> [!NOTE]
> **Jinja**
>
> ```jinja
> {% set node = {"Tab 1": "Some markdown", "Tab 2": "Other Markdown"} | MkTabbedBlocks %}
> {{ {"Tabs": node, "Admonition": mk.MkAdmonition("Nested admonition")} | MkTabbedBlocks }}
>
> ```

> [!NOTE]
> **Python**
>
> ```python
> MkContainer()
> ```

<details open>
<summary>Rendered</summary>

<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

> [!NOTE]
> Nested admonition

<details open>
<summary>Tabs</summary>

<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

</details>

<details>
<summary>Admonition</summary>

> [!NOTE]
> Nested admonition

</details>

</details>

<details>
<summary>Markdown</summary>

```markdown
<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

> [!NOTE]
> Nested admonition

<details open>
<summary>Tabs</summary>

<details open>
<summary>Tab 1</summary>

Some markdown

</details>

<details>
<summary>Tab 2</summary>

Other Markdown

</details>

</details>

<details>
<summary>Admonition</summary>

> [!NOTE]
> Nested admonition

</details>

```

</details>

<details>
<summary>Html</summary>

```html
<details open>
<summary>Tab 1</summary>
<p>Some markdown</p>
</details>
<details>
<summary>Tab 2</summary>
<p>Other Markdown</p>
</details>
<div class="markdown-alert markdown-alert-note">
<p class="markdown-alert-title">Note</p>
<p>Nested admonition</p>
</div>
<details open>
<summary>Tabs</summary>
<details open>
<summary>Tab 1</summary>
<p>Some markdown</p>
</details>
<details>
<summary>Tab 2</summary>
<p>Other Markdown</p>
</details>
</details>
<details>
<summary>Admonition</summary>
<div class="markdown-alert markdown-alert-note">
<p class="markdown-alert-title">Note</p>
<p>Nested admonition</p>
</div>
</details>

```

</details>

<details>
<summary>Repr tree</summary>

```
MkContainer
├── MkTabbedBlocks(tabs=[...])
│   ├── MkTabBlock(title='Tab 1', content='Some markdown')
│   │   ╰── MkText('Some markdown')
│   ╰── MkTabBlock(title='Tab 2', content='Other Markdown')
│       ╰── MkText('Other Markdown')
├── MkAdmonition(None)
│   ╰── MkText('Nested admonition')
╰── MkTabbedBlocks(tabs=[...])
    ├── MkTabBlock(title='Tabs', content=MkTabbedBlocks(tabs=[...]))
├── MkTabbedBlocks(tabs=[...])
│   ├── MkTabBlock(title='Tab 1', content='Some markdown')
│   │   ╰── MkText('Some markdown')
│   ╰── MkTabBlock(title='Tab 2', content='Other Markdown')
│       ╰── MkText('Other Markdown')
│   ╰── MkTabBlock(title='Admonition', content=MkAdmonition(None))
├── MkAdmonition(None)
│   ╰── MkText('Nested admonition')
```

</details>

</details>

<details open>
<summary>DocStrings</summary>

<a id="mknodes.MkTabbedBlocks"></a>

```python
class MkTabbedBlocks(mktabbed.MkTabbed)
```

</details>

<details open>
<summary>Base classes</summary>

| Name | Children | Inherits |
|--- | --- | --- |
| **<font size='4'>[MkTabbed](https://phil65.github.io/mknodes/)</font>**<br>*<font size='1'>mknodes.basenodes.mktabbed</font>*<br>PyMdown\-based Tab container\. | <ul><li>[MkTabbedBlocks](https://phil65.github.io/mknodes/)</li></ul> | <ul><li>[MkTabContainer](https://phil65.github.io/mknodes/)</li></ul> |

</details>

<details>
<summary>⋔ Inheritance diagram</summary>

```mermaid
graph TD
  4054600563["mktabbedblocks.MkTabbedBlocks"]
  3704821286["mktabbed.MkTabbed"]
  3468216723["mktabcontainer.MkTabContainer"]
  835538629["mkcontainer.MkContainer"]
  1956333208["mkcontainer.MkContainerBase"]
  1359323199["mknode.MkNode"]
  2751680898["builtins.object"]
  3704821286 --> 4054600563
  3468216723 --> 3704821286
  835538629 --> 3468216723
  1956333208 --> 835538629
  1359323199 --> 1956333208
  2751680898 --> 1359323199
```

</details>

<details>
<summary>NodeFile</summary>

**/home/runner/work/mknodes/mknodes/src/mknodes/basenodes/mktabbedblocks/metadata.toml**

```toml
[metadata]
name = "MkTabbedBlocks"
icon = "mdi:tab"

[requirements.extension."pymdownx.blocks.tab"]

[examples.regular]
title = "Regular"
jinja = """
{{ {"Tab 1": "Some markdown", "Tab 2": "Other Markdown"} | MkTabbedBlocks}}
"""

[examples.nested]
title = "Nested"
jinja = """
{% set node = {"Tab 1": "Some markdown", "Tab 2": "Other Markdown"} | MkTabbedBlocks %}
{{ {"Tabs": node, "Admonition": mk.MkAdmonition("Nested admonition")} | MkTabbedBlocks }}
"""

[fragments.tab]
template = """
{{ node.fence_boundary }} tab | {{ node.title }}
{{ node.attributes_block }}

{{ node.get_content_block }}{{ node.fence_boundary }}

"""

[output.markdown]
template = """
{{ node.get_items() | join(node.block_separator) }}
"""

```

</details>

<details>
<summary>Code</summary>

**mknodes.basenodes.mktabbedblocks.MkTabbedBlocks**

```python
class MkTabbedBlocks(mktabbed.MkTabbed):
    """Tab container rendered with `pymdownx.blocks.tab` syntax.

    Equivalent to `MkTabbed(..., block=True)`.
    """

    REQUIRED_EXTENSIONS = [resources.Extension("pymdownx.blocks.tab")]
    Tab = mktabs.MkTabBlock

    def __init__(
        self,
        tabs: Mapping[str, str | mknode.MkNode | list[Any]] | list[mktabs.MkTab] | None = None,
        *,
        select_tab: int | str | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            tabs: Tab data
            select_tab: Tab which should be selected initially
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(tabs=tabs, select_tab=select_tab, block=True, **kwargs)

```

</details>

<details>
<summary>Page info</summary>

<details>
<summary>Code for this page</summary>

**mknodes.manual.nodes_section.create_section_for_nodes**

```python
def create_section_for_nodes(
    nav: mk.MkNav,
    klasses: Sequence[type[mk.MkNode]],
) -> mk.MkTable:
    table = mk.MkTable(columns=["Node", "Docstrings", "Markdown extensions"])
    for kls in klasses:
        tpl = "classpage_custom.jinja"
        page = mk.MkClassPage(kls, icon=kls.ICON, template_path=tpl, parent=nav, hide="toc")
        nav += page
        if kls.STATUS:
            page.metadata.status = kls.STATUS
        elif kls.JS_FILES:
            page.metadata.status = "js"
        elif kls.CSS:
            page.metadata.status = "css"
        page.created_by = create_section_for_nodes
        link = mk.MkLink(page, kls.__name__, icon=kls.ICON)
        extensions = ", ".join(f"`{i}`" for i in kls.REQUIRED_EXTENSIONS)
        table.add_row((link, kls.__doc__, extensions))
    return table

```

</details>

<details>
<summary>Resources</summary>

```python
Resources(css=[],
          markdown_extensions={'admonition': {},
                               'pymdownx.details': {},
                               'pymdownx.highlight': {'anchor_linenums': True,
                                                      'line_spans': '__span',
                                                      'pygments_lang_class': True},
                               'pymdownx.superfences': {'custom_fences': [{'class': 'mermaid',
                                                                           'format': <function fence_code_format at 0x7eff2f7a7ed0>,
                                                                           'name': 'mermaid'}]},
                               'pymdownx.tabbed': {},
                               'tables': {}},
          plugins=[Plugin('mkdocstrings')],
          js=[],
          assets=[],
          packages=[])
```

</details>

<details>
<summary>Metadata</summary>

```yaml
created:
  source_filename: /home/runner/work/mknodes/mknodes/src/mknodes/manual/nodes_section.py
  source_function: create_section_for_nodes
  source_line_no: 93
hide:
- toc
icon: material/tab
template: SUMMARY.html
title: MkTabbedBlocks

```

</details>

</details>
