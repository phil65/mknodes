from collections.abc import Mapping
from typing import Any

from mknodes.info import configfile


class MkDocsConfigFile(configfile.YamlFile):
    SCHEMA = "https://json.schemastore.org/mkdocs-1.6.json"

    @property
    def theme(self):
        """Return theme section."""
        return self.get_section("theme")

    @property
    def markdown_extensions(self) -> list[Any]:
        """Return a list of markdown extensions."""
        return self.get_section("markdown_extensions") or []

    @property
    def plugins(self) -> list[Any]:
        """Return a list of plugins from the config."""
        return self.get_section("plugins") or []

    @property
    def mknodes_config(self) -> Mapping[str, Any]:
        """Return our very own config section."""
        section = self.get_section("plugins", "mknodes")
        return section if isinstance(section, Mapping) else {}

    @property
    def mkdocstrings_config(self) -> Mapping[str, Any]:
        """Return the MkDocStrings config section."""
        section = self.get_section("plugins", "mkdocstrings", "handlers", "python")
        # A plugin without options is listed by its name only (`- mkdocstrings`).
        return section if isinstance(section, Mapping) else {}

    def remove_plugin(self, name: str) -> None:
        for plg in self.plugins:
            if plg == name or (isinstance(plg, dict) and next(iter(plg.keys())) == name):
                self.plugins.remove(plg)

    def update_mknodes_section(
        self,
        repo_url: str | None = None,
        build_fn: str | None = None,
        clone_depth: int | None = None,
    ) -> None:
        """Quick access to overriding our plugin settings.

        Args:
            repo_url: Repo url to set
            build_fn: Build function to set
            clone_depth: Amount of commits to fetch when cloning a repository.
        """
        plugins = self._data["plugins"]
        for i, plugin in enumerate(plugins):
            if plugin == "mknodes":  # bare `- mknodes` entry without options
                plugin = plugins[i] = {"mknodes": {}}
            if isinstance(plugin, dict) and "mknodes" in plugin:
                plugin["mknodes"] = plugin["mknodes"] or {}
                if repo_url is not None:
                    plugin["mknodes"]["repo_path"] = repo_url
                if build_fn is not None:
                    plugin["mknodes"]["build_fn"] = build_fn
                if clone_depth is not None:
                    plugin["mknodes"]["clone_depth"] = clone_depth

    def get_inventory_infos(self) -> list[dict[str, Any]]:
        """Returns list of dicts containing inventory info.

        Links are taken from mkdocstrings section.

        Shape: [{"url": inventory_url, "domains": ["std", "py"]}, ...]
        """
        return self.mkdocstrings_config.get("import") or []

    @property
    def theme_name(self) -> str:
        """Name of currently used theme."""
        try:
            return self._data["theme"]["name"]
        except KeyError, TypeError:
            return self._data["theme"]


if __name__ == "__main__":
    info = MkDocsConfigFile("mkdocs.yml")
