# Lazy on Python 3.15+ (PEP 810; a no-op before): the Griffe registry (and Griffe,
# ~30 ms) is only used inside functions.
__lazy_modules__ = ["mknodes.info"]

import pathlib
from typing import Any, TYPE_CHECKING

from mknodes.info import grifferegistry
from mknodes.pages import mktemplatepage
from mknodes.utils import classhelpers, inspecthelpers, log, reprhelpers

if TYPE_CHECKING:
    import types


logger = log.get_logger(__name__)


class MkModulePage(mktemplatepage.MkTemplatePage):
    """Page showing information about a module."""

    DEFAULT_TPL = "modulepage.md"

    def __init__(
        self,
        module: tuple[str, ...] | str | types.ModuleType,
        *,
        klasses: list[type] | set[type] | None = None,
        reexported: list[type] | None = None,
        title: str | None = None,
        template_path: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            module: ModuleType or path to model to show info for.
            klasses: klasses to use
            reexported: Classes the module re-exports, documented on other pages
            title: Optional title override. Defaults to module name
            template_path: Name of the template to load
            kwargs: further keyword arguments passed to parent
        """
        self.module = classhelpers.to_module(module)
        self.parts = tuple(self.module.__name__.split("."))
        self.klasses = (
            klasses
            if klasses is not None
            else classhelpers.list_classes(module, module_filter=self.parts[0])
        )
        self.reexported = reexported or []
        tpl_name = template_path or self.DEFAULT_TPL
        super().__init__(template_path=tpl_name, title=title or self.parts[-1], **kwargs)

    def __repr__(self) -> str:
        return reprhelpers.get_repr(self, module=self.module, path=self.path)

    @property
    def extra_variables(self) -> dict[str, Any]:
        griffe_obj = grifferegistry.get_module(self.module)
        variables: dict[str, Any] = dict(
            module=self.module,
            klasses=self.klasses,
            reexported=self.reexported,
            griffe_obj=griffe_obj,
        )
        path = inspecthelpers.get_file(self.module)
        url = self.ctx.metadata.repository_url
        repo_path = self.ctx.metadata.repository_path
        if path and path.is_relative_to(repo_path):
            rel_path = pathlib.Path(path).relative_to(repo_path).as_posix()
            variables["github_url"] = f"{url}blob/main/{rel_path}"
        else:
            variables["github_url"] = None
        return variables


if __name__ == "__main__":
    doc = MkModulePage(mktemplatepage)
    print(doc)
