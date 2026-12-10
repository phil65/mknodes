import functools
import threading
import os
import types

from typing import Any, TYPE_CHECKING

from mknodes import inputs
from mknodes.basenodes import mknode
from mknodes.utils import inspecthelpers, log, resources

if TYPE_CHECKING:
    from collections.abc import Mapping


logger = log.get_logger(__name__)


_LOCK = threading.Lock()


@functools.cache
def get_dependency_svg(
    folder_name: str | os.PathLike[str],
    max_bacon: int | None = 2,
    max_module_depth: int | None = None,
    only_cycles: bool = False,
    clusters: bool = False,
) -> str:
    """Get svg for given folder (like "src/module" or just "module")."""
    from pydeps import cli, colors, dot, py2depgraph  # type: ignore[import-untyped]
    from pydeps.pydeps import depgraph_to_dotsrc  # type: ignore[import-untyped]
    from pydeps.target import Target  # type: ignore[import-untyped]

    def noop(*_args: Any, **_kwargs: Any) -> None:
        pass

    cli.verbose = noop
    cmd = [str(folder_name), "--noshow"]
    if max_bacon:
        cmd.extend(["--max-bacon", str(max_bacon)])
    if max_module_depth:
        cmd.extend(["--max-module-depth", str(max_module_depth)])
    if only_cycles:
        cmd.append("--only-cycles")
    if clusters:
        cmd.append("--clusters")
    options = cli.parse_args(cmd)  # pyright: ignore[reportUnknownMemberType]
    colors.START_COLOR = options["start_color"]
    target = Target(options["fname"])
    logger.debug("run py2dep for folder %r", str(folder_name))
    # pydeps changes the working directory (process-wide): one graph at a time.
    with _LOCK, target.chdir_work():
        dep_graph = py2depgraph.py2dep(target, **options)  # pyright: ignore[reportUnknownMemberType]
    logger.debug("run depgraph_to_dotsrc")
    dot_src = depgraph_to_dotsrc(target, dep_graph, **options)
    logger.debug("run call_graphviz_dot")
    svg = dot.call_graphviz_dot(dot_src, "svg").decode()  # pyright: ignore[reportUnknownMemberType]
    svg = "".join(svg.splitlines()[6:])
    return svg.replace('fill="white"', 'fill="transparent"')


def insert_links(svg: str, link_map: Mapping[str, str]) -> str:
    for k, v in link_map.items():
        if (title_tag := f"<title>{k.replace('.', '_')}</title>") in svg:
            svg = svg.replace(title_tag, f'<a href="{v}"><title>{k}</title>')
    return svg.replace("</text></g>", "</text></a></g>")


class MkPyDeps(mknode.MkNode):
    """Node for showing a Dependency graph."""

    ICON = "material/code-json"
    REQUIRED_PACKAGES = [resources.Package("pydeps")]

    def __init__(
        self,
        module: str | os.PathLike[str] | types.ModuleType | None = None,
        *,
        max_bacon: int | None = None,
        max_module_depth: int | None = None,
        only_cycles: bool = False,
        clusters: bool = False,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            module: Path to the module
            max_bacon: Max bacon
            max_module_depth: Maximum module depth to display
            only_cycles: Only show import cycles
            clusters: draw external dependencies as separate clusters
            kwargs: Keyword arguments passed to parent
        """
        self._module = module
        self.max_bacon = max_bacon
        self.max_module_depth = max_module_depth
        self.only_cycles = only_cycles
        self.clusters = clusters
        super().__init__(**kwargs)

    @property
    def module(self):
        match self._module:
            case str() | os.PathLike():
                return self._module
            case types.ModuleType():
                return inspecthelpers.get_file(self._module)
            case _:
                return self.ctx.metadata.distribution_name

    def _pydeps_params(self) -> dict[str, Any]:
        return dict(
            folder_name=os.fspath(self.module),
            max_bacon=self.max_bacon,
            max_module_depth=self.max_module_depth,
            only_cycles=self.only_cycles,
            clusters=self.clusters,
        )

    def get_input_requests(self) -> list[inputs.InputRequest]:
        return [inputs.InputRequest.create("pydeps", **self._pydeps_params())]

    def get_svg(self) -> str:
        # pydeps + Graphviz run in the resolve phase (inputs store kind `pydeps`).
        content = self.ctx.inputs.get("pydeps", **self._pydeps_params())
        return insert_links(content, self.ctx.links.inv_manager)  # type: ignore  # pyright: ignore[reportArgumentType]

    def to_md_unprocessed(self) -> str:
        return f"<body>\n\n{self.get_svg()}\n\n</body>\n"


if __name__ == "__main__":
    node = MkPyDeps.with_context("src/mknodes/data/tools.py", max_bacon=1)
    print(node)
