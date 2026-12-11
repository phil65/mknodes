# MkPipDepTree

[<img src="https://api.iconify.design/fa-brands/github.svg?height=16" alt="github"> Show source on GitHub](https://github.com/phil65/mknodes/blob/main/src/mknodes/templatenodes/mkpipdeptree/__init__.py)

### Node to display a mermaid diagram for the dependencies.

<details open>
<summary>Examples</summary>

### Example: **Regular**
> [!NOTE]
> **Jinja**
>
> ```jinja
> {{ "jinjarope" | MkPipDepTree }}
>
> ```

> [!NOTE]
> **Python**
>
> ```python
> MkPipDepTree('jinjarope')
> ```

<details open>
<summary>Rendered</summary>

```mermaid
graph TD
    classDef missing stroke-dasharray: 5
    aiofile["aiofile<br/>3.12.3"]
    aioitertools["aioitertools<br/>0.13.0"]
    annotated-types["annotated-types<br/>0.8.0"]
    anyenv["anyenv<br/>4.2.0"]
    anyio["anyio<br/>4.16.0"]
    appdirs["appdirs<br/>1.4.4"]
    caio["caio<br/>0.12.10"]
    epregistry["epregistry<br/>2.1.1"]
    fsspec["fsspec<br/>2026.9.0"]
    idna["idna<br/>3.22"]
    jinjarope["jinjarope<br/>2.0.0"]
    minijinja["minijinja<br/>3.1.0"]
    pathlib-abc["pathlib_abc<br/>0.5.2"]
    pydantic-core["pydantic_core<br/>2.50.5"]
    pydantic["pydantic<br/>2.14.4"]
    ripgrep-rs["ripgrep-rs<br/>0.5.0"]
    tomli-w["tomli_w<br/>1.2.0"]
    typing-extensions["typing_extensions<br/>4.16.0"]
    typing-inspection["typing-inspection<br/>0.4.5"]
    universal-pathlib["universal_pathlib<br/>0.3.11"]
    upathtools["upathtools<br/>1.29.0"]
    aiofile -- "~=0.12.0" --> caio
    anyenv -- ">=0.13.0" --> aioitertools
    anyenv -- ">=0.3.11" --> universal-pathlib
    anyenv -- ">=1.2.0" --> tomli-w
    anyenv -- ">=1.4.4" --> appdirs
    anyenv -- ">=4.16.0" --> anyio
    anyio -- ">=2.8" --> idna
    anyio -- ">=4.16.0" --> typing-extensions
    jinjarope -- ">=0.4.17" --> anyenv
    jinjarope -- ">=3.1.0" --> minijinja
    jinjarope -- "any" --> epregistry
    jinjarope -- "any" --> fsspec
    jinjarope -- "any" --> universal-pathlib
    jinjarope -- "any" --> upathtools
    pydantic -- "==2.50.5" --> pydantic-core
    pydantic -- ">=0.4.4" --> typing-inspection
    pydantic -- ">=0.6.0" --> annotated-types
    pydantic -- ">=4.16.0" --> typing-extensions
    pydantic-core -- ">=4.16.0" --> typing-extensions
    typing-inspection -- ">=4.15.0" --> typing-extensions
    universal-pathlib -- ">=0.5.1,<0.6.0" --> pathlib-abc
    universal-pathlib -- ">=2024.5.0" --> fsspec
    upathtools -- ">=0.3.11" --> universal-pathlib
    upathtools -- ">=0.5.0" --> ripgrep-rs
    upathtools -- ">=2.14.4" --> pydantic
    upathtools -- ">=2026.9.0" --> fsspec
    upathtools -- ">=3.12.3" --> aiofile

```

</details>

<details>
<summary>Markdown</summary>

`````markdown
````mermaid
graph TD
    classDef missing stroke-dasharray: 5
    aiofile["aiofile<br/>3.12.3"]
    aioitertools["aioitertools<br/>0.13.0"]
    annotated-types["annotated-types<br/>0.8.0"]
    anyenv["anyenv<br/>4.2.0"]
    anyio["anyio<br/>4.16.0"]
    appdirs["appdirs<br/>1.4.4"]
    caio["caio<br/>0.12.10"]
    epregistry["epregistry<br/>2.1.1"]
    fsspec["fsspec<br/>2026.9.0"]
    idna["idna<br/>3.22"]
    jinjarope["jinjarope<br/>2.0.0"]
    minijinja["minijinja<br/>3.1.0"]
    pathlib-abc["pathlib_abc<br/>0.5.2"]
    pydantic-core["pydantic_core<br/>2.50.5"]
    pydantic["pydantic<br/>2.14.4"]
    ripgrep-rs["ripgrep-rs<br/>0.5.0"]
    tomli-w["tomli_w<br/>1.2.0"]
    typing-extensions["typing_extensions<br/>4.16.0"]
    typing-inspection["typing-inspection<br/>0.4.5"]
    universal-pathlib["universal_pathlib<br/>0.3.11"]
    upathtools["upathtools<br/>1.29.0"]
    aiofile -- "~=0.12.0" --> caio
    anyenv -- ">=0.13.0" --> aioitertools
    anyenv -- ">=0.3.11" --> universal-pathlib
    anyenv -- ">=1.2.0" --> tomli-w
    anyenv -- ">=1.4.4" --> appdirs
    anyenv -- ">=4.16.0" --> anyio
    anyio -- ">=2.8" --> idna
    anyio -- ">=4.16.0" --> typing-extensions
    jinjarope -- ">=0.4.17" --> anyenv
    jinjarope -- ">=3.1.0" --> minijinja
    jinjarope -- "any" --> epregistry
    jinjarope -- "any" --> fsspec
    jinjarope -- "any" --> universal-pathlib
    jinjarope -- "any" --> upathtools
    pydantic -- "==2.50.5" --> pydantic-core
    pydantic -- ">=0.4.4" --> typing-inspection
    pydantic -- ">=0.6.0" --> annotated-types
    pydantic -- ">=4.16.0" --> typing-extensions
    pydantic-core -- ">=4.16.0" --> typing-extensions
    typing-inspection -- ">=4.15.0" --> typing-extensions
    universal-pathlib -- ">=0.5.1,<0.6.0" --> pathlib-abc
    universal-pathlib -- ">=2024.5.0" --> fsspec
    upathtools -- ">=0.3.11" --> universal-pathlib
    upathtools -- ">=0.5.0" --> ripgrep-rs
    upathtools -- ">=2.14.4" --> pydantic
    upathtools -- ">=2026.9.0" --> fsspec
    upathtools -- ">=3.12.3" --> aiofile

````
`````

</details>

<details>
<summary>Html</summary>

```html
<pre><code class="language-mermaid">graph TD
    classDef missing stroke-dasharray: 5
    aiofile[&quot;aiofile&lt;br/&gt;3.12.3&quot;]
    aioitertools[&quot;aioitertools&lt;br/&gt;0.13.0&quot;]
    annotated-types[&quot;annotated-types&lt;br/&gt;0.8.0&quot;]
    anyenv[&quot;anyenv&lt;br/&gt;4.2.0&quot;]
    anyio[&quot;anyio&lt;br/&gt;4.16.0&quot;]
    appdirs[&quot;appdirs&lt;br/&gt;1.4.4&quot;]
    caio[&quot;caio&lt;br/&gt;0.12.10&quot;]
    epregistry[&quot;epregistry&lt;br/&gt;2.1.1&quot;]
    fsspec[&quot;fsspec&lt;br/&gt;2026.9.0&quot;]
    idna[&quot;idna&lt;br/&gt;3.22&quot;]
    jinjarope[&quot;jinjarope&lt;br/&gt;2.0.0&quot;]
    minijinja[&quot;minijinja&lt;br/&gt;3.1.0&quot;]
    pathlib-abc[&quot;pathlib_abc&lt;br/&gt;0.5.2&quot;]
    pydantic-core[&quot;pydantic_core&lt;br/&gt;2.50.5&quot;]
    pydantic[&quot;pydantic&lt;br/&gt;2.14.4&quot;]
    ripgrep-rs[&quot;ripgrep-rs&lt;br/&gt;0.5.0&quot;]
    tomli-w[&quot;tomli_w&lt;br/&gt;1.2.0&quot;]
    typing-extensions[&quot;typing_extensions&lt;br/&gt;4.16.0&quot;]
    typing-inspection[&quot;typing-inspection&lt;br/&gt;0.4.5&quot;]
    universal-pathlib[&quot;universal_pathlib&lt;br/&gt;0.3.11&quot;]
    upathtools[&quot;upathtools&lt;br/&gt;1.29.0&quot;]
    aiofile -- &quot;~=0.12.0&quot; --&gt; caio
    anyenv -- &quot;&gt;=0.13.0&quot; --&gt; aioitertools
    anyenv -- &quot;&gt;=0.3.11&quot; --&gt; universal-pathlib
    anyenv -- &quot;&gt;=1.2.0&quot; --&gt; tomli-w
    anyenv -- &quot;&gt;=1.4.4&quot; --&gt; appdirs
    anyenv -- &quot;&gt;=4.16.0&quot; --&gt; anyio
    anyio -- &quot;&gt;=2.8&quot; --&gt; idna
    anyio -- &quot;&gt;=4.16.0&quot; --&gt; typing-extensions
    jinjarope -- &quot;&gt;=0.4.17&quot; --&gt; anyenv
    jinjarope -- &quot;&gt;=3.1.0&quot; --&gt; minijinja
    jinjarope -- &quot;any&quot; --&gt; epregistry
    jinjarope -- &quot;any&quot; --&gt; fsspec
    jinjarope -- &quot;any&quot; --&gt; universal-pathlib
    jinjarope -- &quot;any&quot; --&gt; upathtools
    pydantic -- &quot;==2.50.5&quot; --&gt; pydantic-core
    pydantic -- &quot;&gt;=0.4.4&quot; --&gt; typing-inspection
    pydantic -- &quot;&gt;=0.6.0&quot; --&gt; annotated-types
    pydantic -- &quot;&gt;=4.16.0&quot; --&gt; typing-extensions
    pydantic-core -- &quot;&gt;=4.16.0&quot; --&gt; typing-extensions
    typing-inspection -- &quot;&gt;=4.15.0&quot; --&gt; typing-extensions
    universal-pathlib -- &quot;&gt;=0.5.1,&lt;0.6.0&quot; --&gt; pathlib-abc
    universal-pathlib -- &quot;&gt;=2024.5.0&quot; --&gt; fsspec
    upathtools -- &quot;&gt;=0.3.11&quot; --&gt; universal-pathlib
    upathtools -- &quot;&gt;=0.5.0&quot; --&gt; ripgrep-rs
    upathtools -- &quot;&gt;=2.14.4&quot; --&gt; pydantic
    upathtools -- &quot;&gt;=2026.9.0&quot; --&gt; fsspec
    upathtools -- &quot;&gt;=3.12.3&quot; --&gt; aiofile

</code></pre>

```

</details>

<details>
<summary>GitHub</summary>

`````markdown
````mermaid
graph TD
    classDef missing stroke-dasharray: 5
    aiofile["aiofile<br/>3.12.3"]
    aioitertools["aioitertools<br/>0.13.0"]
    annotated-types["annotated-types<br/>0.8.0"]
    anyenv["anyenv<br/>4.2.0"]
    anyio["anyio<br/>4.16.0"]
    appdirs["appdirs<br/>1.4.4"]
    caio["caio<br/>0.12.10"]
    epregistry["epregistry<br/>2.1.1"]
    fsspec["fsspec<br/>2026.9.0"]
    idna["idna<br/>3.22"]
    jinjarope["jinjarope<br/>2.0.0"]
    minijinja["minijinja<br/>3.1.0"]
    pathlib-abc["pathlib_abc<br/>0.5.2"]
    pydantic-core["pydantic_core<br/>2.50.5"]
    pydantic["pydantic<br/>2.14.4"]
    ripgrep-rs["ripgrep-rs<br/>0.5.0"]
    tomli-w["tomli_w<br/>1.2.0"]
    typing-extensions["typing_extensions<br/>4.16.0"]
    typing-inspection["typing-inspection<br/>0.4.5"]
    universal-pathlib["universal_pathlib<br/>0.3.11"]
    upathtools["upathtools<br/>1.29.0"]
    aiofile -- "~=0.12.0" --> caio
    anyenv -- ">=0.13.0" --> aioitertools
    anyenv -- ">=0.3.11" --> universal-pathlib
    anyenv -- ">=1.2.0" --> tomli-w
    anyenv -- ">=1.4.4" --> appdirs
    anyenv -- ">=4.16.0" --> anyio
    anyio -- ">=2.8" --> idna
    anyio -- ">=4.16.0" --> typing-extensions
    jinjarope -- ">=0.4.17" --> anyenv
    jinjarope -- ">=3.1.0" --> minijinja
    jinjarope -- "any" --> epregistry
    jinjarope -- "any" --> fsspec
    jinjarope -- "any" --> universal-pathlib
    jinjarope -- "any" --> upathtools
    pydantic -- "==2.50.5" --> pydantic-core
    pydantic -- ">=0.4.4" --> typing-inspection
    pydantic -- ">=0.6.0" --> annotated-types
    pydantic -- ">=4.16.0" --> typing-extensions
    pydantic-core -- ">=4.16.0" --> typing-extensions
    typing-inspection -- ">=4.15.0" --> typing-extensions
    universal-pathlib -- ">=0.5.1,<0.6.0" --> pathlib-abc
    universal-pathlib -- ">=2024.5.0" --> fsspec
    upathtools -- ">=0.3.11" --> universal-pathlib
    upathtools -- ">=0.5.0" --> ripgrep-rs
    upathtools -- ">=2.14.4" --> pydantic
    upathtools -- ">=2026.9.0" --> fsspec
    upathtools -- ">=3.12.3" --> aiofile

````
`````

</details>

</details>

<details open>
<summary>DocStrings</summary>

<a id="mknodes.MkPipDepTree"></a>

```python
class MkPipDepTree(mkdiagram.MkDiagram)
```

</details>

<details open>
<summary>Base classes</summary>

| Name | Children | Inherits |
|--- | --- | --- |
| **<font size='4'>[MkDiagram](https://phil65.github.io/mknodes/)</font>**<br>*<font size='1'>mknodes.basenodes.mkdiagram</font>*<br>Class representing a mermaid diagram\. | <ul><li>[MkClassDiagram](https://phil65.github.io/mknodes/)</li><li>[MkPipDepTree](https://phil65.github.io/mknodes/)</li></ul> | <ul><li>[MkCode](https://phil65.github.io/mknodes/)</li></ul> |

</details>

<details>
<summary>⋔ Inheritance diagram</summary>

```mermaid
graph TD
  570879978["mkpipdeptree.MkPipDepTree"]
  1128373226["mkdiagram.MkDiagram"]
  1761293797["mkcode.MkCode"]
  835538629["mkcontainer.MkContainer"]
  1956333208["mkcontainer.MkContainerBase"]
  1359323199["mknode.MkNode"]
  2751680898["builtins.object"]
  1128373226 --> 570879978
  1761293797 --> 1128373226
  835538629 --> 1761293797
  1956333208 --> 835538629
  1359323199 --> 1956333208
  2751680898 --> 1359323199
```

</details>

<details>
<summary>NodeFile</summary>

**/home/runner/work/mknodes/mknodes/src/mknodes/templatenodes/mkpipdeptree/metadata.toml**

```toml
[metadata]
name = "MkPipDepTree"
icon = "mdi:dependency"
status = "new"
group = "documentation"

[requirements.package.pipdeptree]

[examples.regular]
title = "Regular"
jinja = """
{{ "jinjarope" | MkPipDepTree }}
"""

# [examples.direction]
# title = "Directed"
# jinja = """
# {{ mk.MkPipDepTree(direction="LR") }}
# """

[output.markdown]
template = """
{{ node.fence_boundary }} mermaid
{{ node.get_text() }}
{{ node.fence_boundary }}
"""

```

</details>

<details>
<summary>Code</summary>

**mknodes.templatenodes.mkpipdeptree.MkPipDepTree**

```python
class MkPipDepTree(mkdiagram.MkDiagram):
    """Node to display a mermaid diagram for the dependencies."""

    REQUIRED_PACKAGES = [resources.Package("pipdeptree")]
    ICON = "material/dependency"

    def __init__(
        self,
        package: types.ModuleType | str | None = None,
        *,
        direction: Literal["TD", "DT", "LR", "RL"] = "TD",
        local_only: bool = False,
        user_only: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            package: Package to show a dependency diagram for
            direction: diagram direction
            local_only: Show ony local packages
            user_only: Show only user packages
            kwargs: Keyword arguments passed to parent
        """
        self._package = package
        self.local_only = local_only
        self.user_only = user_only
        super().__init__(direction=direction, **kwargs)

    @property
    def package(self) -> str:
        match self._package:
            case None:
                return self.ctx.metadata.distribution_name
            case types.ModuleType():
                return self._package.__name__
            case _:
                return self._package

    def _tree_params(self) -> dict[str, Any]:
        return dict(package=self.package, local_only=self.local_only, user_only=self.user_only)

    def get_input_requests(self) -> list[inputs.InputRequest]:
        return [inputs.InputRequest.create("pipdeptree", **self._tree_params())]

    def get_mermaid_code(self) -> str:
        return self.ctx.inputs.get("pipdeptree", **self._tree_params())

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
                                                                           'format': <function fence_code_format at 0x73d75f0a8510>,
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
icon: material/dependency
template: SUMMARY.html
title: MkPipDepTree

```

</details>

</details>
