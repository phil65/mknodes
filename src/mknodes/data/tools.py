import dataclasses
import tomllib
from typing import TYPE_CHECKING, Any, Self

from upathtools import to_upath

from mknodes import paths


if TYPE_CHECKING:
    import pathlib

    import upath

    from mknodes.info import folderinfo
    from mknodes.info.folderinfo import FolderInfo


def _find_in_folder(filename: str, folder: folderinfo.FolderInfo) -> upath.UPath | None:
    """Return `folder.path / filename` if it exists (never walks parent folders)."""
    path = to_upath(folder.path) / filename
    return path if path.exists() else None


@dataclasses.dataclass
class Tool:
    identifier: str
    title: str
    url: str
    description: str
    logo: str | None = None
    setup_cmd: str | None = None
    config_syntax: str | None = None
    pre_commit_repo: str | None = None
    configs: list[dict[str, Any]] = dataclasses.field(default_factory=list)
    cfg: dict[str, Any] = dataclasses.field(default_factory=dict)

    def is_used(self, folder: folderinfo.FolderInfo) -> bool:
        """Return whether tool is used for given directory.

        Args:
            folder: Folder to check. Defaults to current working directory.
        """
        for cfg in self.configs:
            if cfg["type"] == "pyproject" and folder.pyproject.tool.get(cfg["section"]):
                self.cfg = cfg
                self.cfg["syntax"] = "toml"
                self.cfg["content"] = self.get_config(folder)
                return True
            if cfg["type"] in {"inifile", "yamlfile", "tomlfile", "jsonfile"}:
                path = _find_in_folder(cfg["filename"], folder)
                if path is not None:
                    self.cfg = cfg
                    self.cfg["syntax"] = cfg["type"].replace("file", "")
                    self.cfg["content"] = self.get_config(folder)
                    return True
        return False

    def get_config(self, folder: folderinfo.FolderInfo) -> str | None:
        """Return config for given tool.

        Args:
            folder: Folder to get config from. Defaults to current working directory.
        """
        for cfg in self.configs:
            if cfg["type"] == "pyproject" and folder.pyproject.tool.get(cfg["section"]):
                dct = folder.pyproject.tool.get_section(cfg["section"])
                return dct.serialize("toml")
            if cfg["type"] in {"inifile", "yamlfile", "tomlfile", "jsonfile"}:  # noqa: SIM102
                if p := _find_in_folder(cfg["filename"], folder):
                    return p.read_text(encoding="utf-8")
        return None

    @classmethod
    def from_file(cls, path: upath.UPath | pathlib.Path) -> Self:
        txt = path.read_text(encoding="utf-8")
        dct = tomllib.loads(txt)
        return cls(**dct)


def get_tools_for_folder(folder: FolderInfo) -> list[Tool]:
    tools = []
    for file in (paths.RESOURCES / "toolfiles").iterdir():
        tool = Tool.from_file(file)
        if tool.is_used(folder):
            tools.append(tool)
    return tools


if __name__ == "__main__":
    from mknodes.info import folderinfo

    fi = folderinfo.FolderInfo()
    tools = get_tools_for_folder(fi)
    print(tools)
