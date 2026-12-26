import hashlib
import os
import pathlib

import upath

from typing import Any, Literal, Self, TYPE_CHECKING

from jinjarope import textfilters

from mknodes.basenodes import mkimage
from mknodes.utils import iconcache, log, pathhelpers

if TYPE_CHECKING:
    from mknodes.info import linkprovider


logger = log.get_logger(__name__)


class MkBinaryImage(mkimage.MkImage):
    """Image carrying the data by itself.

    This node basically is a regular image link, but carries the image data by itself.
    The data will get written to the "virtual" folder at the end of the process.
    It can hold either str or bytes as data.
    """

    ICON = "material/file-image"

    def __init__(
        self,
        data: bytes | str,
        path: str,
        *,
        target: linkprovider.LinkableType | None = None,
        caption: str = "",
        title: str = "",
        align: Literal["left", "right"] | None = None,
        width: int | None = None,
        **kwargs: Any,
    ) -> None:
        """Constructor.

        Args:
            data: Image data
            path: path for the image (including extension)
            target: Optional URL or node the image should link to
            caption: Image caption
            title: Image title
            align: Image alignment
            width: Image width in pixels
            kwargs: Keyword arguments passed to parent
        """
        super().__init__(
            path=path,
            target=target,
            caption=caption,
            title=title,
            align=align,
            width=width,
            **kwargs,
        )
        self.data = data

    @property
    def path(self) -> str:
        """The file name. A different image with the same name gets another one.

        The first image of the section with a name keeps it, the names of others contain a
        hash of their data (`logo_1a2b3c4d.png`).
        """
        name = pathlib.PurePath(self._path).name
        data = self.data.encode() if isinstance(self.data, str) else self.data
        digest = hashlib.sha256(data).hexdigest()[:8]
        key = "/".join([*self.resolved_parts, name])
        if self.root._image_names.setdefault(key, digest) == digest:
            return name
        path = pathlib.PurePath(name)
        return f"{path.stem}_{digest}{path.suffix}"

    @property
    def files(self) -> dict[str, str | bytes]:
        path = "/".join(self.resolved_parts) + "/" + self.path
        return {path.lstrip("/"): self.data} | self._files

    @classmethod
    def for_icon(cls, icon: str, **kwargs: Any) -> Self:
        """Return a MkBinaryImage with data for given icon.

        Args:
            icon: Icon to get a MkBinaryImage for (example: material/file-image)
            kwargs: Keyword arguments passed to constructor
        """
        content = iconcache.get_icon_svg(icon)
        path = f"{textfilters.slugify(icon)}.svg"
        return cls(data=content, path=path, **kwargs)

    @classmethod
    def for_file(
        cls,
        path: str | os.PathLike[str],
        storage_options: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> Self:
        """Return a MkBinaryImage with data for given icon.

        Args:
            path: Path to an image (also takes fsspec protocol URLs)
            storage_options: Options for fsspec backend
            kwargs: Keyword arguments passed to constructor
        """
        data = pathhelpers.load_bytes(path, **(storage_options or {}))
        return cls(data=data, path=upath.UPath(os.fspath(path)).name, **kwargs)


if __name__ == "__main__":
    node = MkBinaryImage.for_file("assets/cli.gif")
    print(node.data)
