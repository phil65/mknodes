import pathlib
from typing import TYPE_CHECKING, Any

from mknodes.jinja.rendercache import TemplateRenderMixin
from mknodes.pages import mkpage
from mknodes.utils import log, resources


if TYPE_CHECKING:
    import os


logger = log.get_logger(__name__)


class MkTemplatePage(TemplateRenderMixin, mkpage.MkPage):
    """MkPage subclass used for rendering templates."""

    def __init__(
        self,
        *args: Any,
        template_path: str,
        template_parent: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            args: Arguments passed to parent
            template_path: Template to use. Can either be a template path or a PathLike
                           object which will be used as a template.
            template_parent: Optional parent template to use
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(*args, **kwargs)
        self.template_path = template_path
        self.template_parent = template_parent

    def render_kwargs(self) -> dict[str, Any]:
        return dict(
            template_name=self.template_path,
            parent_template=self.template_parent,
            variables=self.extra_variables,
        )

    def __bool__(self) -> bool:
        """A page isn't empty if its template gives text, nodes are not needed for that."""
        result = self.get_render_result()
        return bool(result.children or result.markdown.strip())

    def get_items(self):
        return self.get_render_result().children

    @property
    def extra_variables(self) -> dict[str, Any]:
        """Extra variables for the environment. Can be overridden by subclasses."""
        return {}

    def _source_url(self, path: str | os.PathLike[str] | None) -> str | None:
        """Return the URL of given source file in the repository (None if unknown).

        Needs a repository URL and a file inside the repository folder.
        """
        url = self.ctx.metadata.repository_url
        repo_path = self.ctx.metadata.repository_path
        if not path or not url or not pathlib.Path(path).is_relative_to(repo_path):
            return None
        rel_path = pathlib.Path(path).relative_to(repo_path).as_posix()
        rel_path = self.ctx.git.get_path(rel_path)
        branch = self.ctx.git.main_branch or "main"
        return f"{url.rstrip('/')}/blob/{branch}/{rel_path}"

    def get_content(self) -> resources.NodeContent:
        """Render the template once: Markdown + resources of the created nodes."""
        result = self.current_render_result()
        aggregated = self._build_node_resources()
        for child in result.children:
            aggregated.merge(result.get_resources(child))
        return resources.NodeContent(markdown=result.markdown, resources=aggregated)

    def to_md_unprocessed(self) -> str:
        content = self.get_content()
        return content.markdown
