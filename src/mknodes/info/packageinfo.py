# Lazy on Python 3.15+ (PEP 810; a no-op before): requests (~40 ms) only for
# CaseInsensitiveDict inside a property.
__lazy_modules__ = ["requests"]

import collections
import contextlib
import email.utils
import functools
from importlib import metadata
import re
import sys
from typing import TYPE_CHECKING, Any

import clinspector
import epregistry
from requests import structures

from mknodes.utils import log, packagehelpers, reprhelpers


if TYPE_CHECKING:
    from collections.abc import Iterable
    import os
    import pathlib


logger = log.get_logger(__name__)


def _split_project_url(value: str) -> tuple[str, str]:
    """Split a `Project-URL` metadata value (`Label, URL`); labels may contain commas."""
    label, sep, url = value.rpartition(", ")
    if not sep:
        label, _, url = value.partition(",")
    return label.strip(), url.strip()


def _format_person(person: dict[str, str]) -> str:
    name, email = person.get("name", ""), person.get("email", "")
    return f"{name} <{email}>" if name and email else email or name


def _extra_requirement(dep: str, extra: str) -> str:
    """Return the Requires-Dist value of a dependency of an extra (keeping its marker)."""
    req, sep, marker = dep.partition(";")
    if sep and marker.strip():
        return f'Requires-Dist: {req.strip()}; ({marker.strip()}) and extra == "{extra}"'
    return f'Requires-Dist: {req.strip()}; extra == "{extra}"'


def _persons(value: str) -> list[tuple[str, str]]:
    """Parse an Author-email value into (name, email) tuples."""
    return [(name, mail) for name, mail in email.utils.getaddresses([value]) if name or mail]


class PyProjectDistribution(metadata.Distribution):
    """A distribution built from `pyproject.toml` (for projects which are not installed).

    Provides the core metadata (`METADATA`) and the entry points of the `[project]` table,
    so `PackageInfo` works the same as for an installed distribution.
    """

    def __init__(self, data: dict[str, Any], root: pathlib.Path) -> None:
        self._project: dict[str, Any] = data.get("project") or {}
        self._root = root

    def locate_file(self, path: str | os.PathLike[str]) -> pathlib.Path:
        return self._root / path

    def read_text(self, filename: str) -> str | None:
        if filename == "METADATA":
            return self._metadata_text()
        if filename == "entry_points.txt":
            return self._entry_points_text()
        return None

    def _metadata_text(self) -> str:
        p = self._project
        lines = ["Metadata-Version: 2.4", f"Name: {p.get('name', '')}"]
        lines.append(f"Version: {p.get('version') or '0.0.0'}")
        if summary := p.get("description"):
            lines.append(f"Summary: {summary}")
        if keywords := p.get("keywords"):
            lines.append(f"Keywords: {','.join(keywords)}")
        persons = p.get("authors") or []
        # Core metadata: people with an email go to Author-email, name-only ones to Author.
        if emails := [_format_person(a) for a in persons if a.get("email")]:
            lines.append(f"Author-email: {', '.join(emails)}")
        if names := [a["name"] for a in persons if a.get("name") and not a.get("email")]:
            lines.append(f"Author: {', '.join(names)}")
        if isinstance(lic := p.get("license"), str):
            lines.append(f"License-Expression: {lic}")
        lines += [f"Classifier: {c}" for c in p.get("classifiers") or []]
        if requires_python := p.get("requires-python"):
            lines.append(f"Requires-Python: {requires_python}")
        lines += [f"Project-URL: {k}, {v}" for k, v in (p.get("urls") or {}).items()]
        lines += [f"Requires-Dist: {dep}" for dep in p.get("dependencies") or []]
        for extra, deps in (p.get("optional-dependencies") or {}).items():
            lines.append(f"Provides-Extra: {extra}")
            lines += [_extra_requirement(dep, extra) for dep in deps]
        text = "\n".join(lines) + "\n"
        if description := self._readme_text():
            text += f"\n{description}"
        return text

    def _readme_text(self) -> str:
        readme = self._project.get("readme")
        if isinstance(readme, dict):
            if text := readme.get("text"):
                return str(text)
            readme = readme.get("file")
        if isinstance(readme, str) and (path := self._root / readme).is_file():
            return path.read_text(encoding="utf-8")
        return ""

    def _entry_points_text(self) -> str:
        groups = {
            "console_scripts": self._project.get("scripts") or {},
            "gui_scripts": self._project.get("gui-scripts") or {},
            **(self._project.get("entry-points") or {}),
        }
        sections = [
            f"[{group}]\n" + "".join(f"{k} = {v}\n" for k, v in eps.items())
            for group, eps in groups.items()
            if eps
        ]
        return "\n".join(sections)


class ProjectFinder(metadata.DistributionFinder):
    """Provides the metadata of projects which are not installed.

    Their code can read it with `importlib.metadata`, like most packages do for
    `__version__`. Only answers requests for these names, and comes after the regular
    finders: installed distributions win, listings of all distributions don't change.
    """

    def __init__(self) -> None:
        self._distributions: dict[str, PyProjectDistribution] = {}

    @staticmethod
    def _normalize(name: str) -> str:
        return re.sub(r"[-_.]+", "-", name).lower()

    def add(self, distribution: PyProjectDistribution) -> None:
        """Add a project (replaces another one with the same name)."""
        if self not in sys.meta_path:
            sys.meta_path.append(self)
        self._distributions[self._normalize(distribution.metadata["Name"])] = distribution

    def find_spec(self, *_args: Any, **_kwargs: Any) -> None:
        """No modules, only metadata."""

    def find_distributions(
        self, context: metadata.DistributionFinder.Context | None = None
    ) -> Iterable[metadata.Distribution]:
        name = context.name if context is not None else None
        found = self._distributions.get(self._normalize(name)) if name else None
        return [found] if found else []


project_finder = ProjectFinder()


class DistributionEntryPoints(epregistry.ModuleEntryPointRegistry[Any]):
    """The entry points of a distribution (also of one which is not installed)."""

    def __init__(self, distribution: metadata.Distribution, module: str | None = None) -> None:
        super().__init__(module)
        self._entry_points: dict[str, list[metadata.EntryPoint]] = {}
        for ep in distribution.entry_points:
            self._entry_points.setdefault(ep.group, []).append(ep)

    @property
    def cache(self) -> dict[str, list[metadata.EntryPoint]]:
        """The entry points by group."""
        return self._entry_points


def load_command(entry_points: epregistry.ModuleEntryPointRegistry[Any]) -> Any:
    """Return the object of the first console script (None: no script, or not importable)."""
    if not (scripts := entry_points.get_group("console_scripts")):
        return None
    try:
        return scripts[0].load()
    except (Exception, SystemExit) as e:  # noqa: BLE001
        # The dependencies of a project which is not installed can be missing.
        logger.warning("Could not load the command %s: %r", scripts[0].value, e)
        return None


class PackageInfo:
    """Class containing metadata.distribution-related information."""

    def __init__(
        self,
        pkg_name: str,
        distribution: metadata.Distribution | None = None,
    ) -> None:
        """Constructor.

        Args:
            pkg_name: Name of the distribution
            distribution: The distribution (default: the installed one named `pkg_name`)
        """
        self.package_name = pkg_name
        self.distribution = distribution or metadata.distribution(pkg_name)
        logger.debug("Loaded package info: '%s'", pkg_name)
        self.metadata: dict[str, Any] = self.distribution.metadata.json
        self.classifiers: list[str] = self.metadata.get("classifier") or []
        self.version: str = self.metadata.get("version") or ""
        self.name: str = self.metadata.get("name") or ""
        self.description: str = self.metadata.get("description") or ""
        self.summary: str = self.metadata.get("summary") or ""

    def __repr__(self) -> str:
        return reprhelpers.get_repr(self, pkg_name=self.package_name)

    def __hash__(self):
        return hash(self.package_name)

    @functools.cached_property
    def urls(self) -> structures.CaseInsensitiveDict[str]:
        """A dictionary containing the type of URL and and URL itself.

        Example: {"Documentation": "http://github.io/...", ...}
        """
        urls = dict(_split_project_url(v) for v in self.metadata.get("project_url", []))
        if hp := self.metadata.get("home_page"):
            urls["home_page"] = hp.strip()
        return structures.CaseInsensitiveDict(urls)

    @functools.cached_property
    def inventory_url(self) -> str | None:
        """Return best guess for a link to an inventory file."""
        for v in self.urls.values():
            if "github.io" in v or "readthedocs" in v:
                return f"{v.rstrip('/')}/objects.inv"
        if url := self.urls.get("Documentation"):
            return f"{url.rstrip('/')}/objects.inv"
        return None

    @functools.cached_property
    def _required_deps(self) -> list[packagehelpers.Dependency]:
        requires = self.distribution.requires
        return [packagehelpers.get_dependency(i) for i in requires] if requires else []

    @functools.cached_property
    def license_name(self) -> str | None:
        """Get name of the license."""
        if license_name := self.metadata.get("license_expression"):
            return license_name if isinstance(license_name, str) else license_name[0]
        if license_names := self.classifier_map.get("License"):
            return license_names[0].split(" :: ")[-1]
        return None

    @functools.cached_property
    def repository_url(self) -> str | None:
        """Return repository URL from metadata."""
        tags = ["Source", "Repository", "Source Code"]
        return next((self.urls[tag] for tag in tags if tag in self.urls), None)

    @functools.cached_property
    def homepage(self) -> str | None:
        """The URL of the homepage associated to this package."""
        keys = ["Home-page", "Homepage", "home_page", "Documentation"]
        return next((self.urls[k] for k in keys if k in self.urls), self.repository_url)

    @functools.cached_property
    def keywords(self) -> list[str]:
        """Return a list of keywords from metadata."""
        # (`metadata.json` splits the field at spaces)
        text = self.distribution.metadata.get("Keywords") or ""
        return [kw.strip() for kw in text.split("," if "," in text else None) if kw.strip()]

    @functools.cached_property
    def classifier_map(self) -> collections.defaultdict[str, list[str]]:
        """Return a dict containing the classifier categories and values from metadata.

        {category_1: [classifier_1, ...],
         category_2, [classifier_x, ...],
         ...
         }
        """
        classies: collections.defaultdict[str, list[str]] = collections.defaultdict(list)
        for v in self.metadata.get("classifier", []):
            category, value = v.split(" :: ", 1)
            classies[category].append(value.strip())
        return classies

    @functools.cached_property
    def required_package_names(self) -> list[str]:
        """Get a list of names from required packages."""
        return [i.name for i in self._required_deps]

    @functools.cached_property
    def author_email(self) -> str:
        """The first found package author email address."""
        persons = _persons(self.metadata.get("author_email") or "")
        return persons[0][1] if persons else ""

    @functools.cached_property
    def author_name(self) -> str:
        """The first found package author name."""
        if persons := _persons(self.metadata.get("author_email") or ""):
            name, mail = persons[0]
            return name or mail
        return (self.metadata.get("author") or "").split(",")[0].strip()

    @functools.cached_property
    def authors(self) -> dict[str, str]:
        """Return a dict containing the authors.

        {author 1: email of author 1,
         author_2, email of author 2,
         ...
         }
        """
        authors = {
            name or mail: mail for name, mail in _persons(self.metadata.get("author_email") or "")
        }
        for name in (self.metadata.get("author") or "").split(","):
            if name.strip():
                authors.setdefault(name.strip(), "")
        return authors

    @functools.cached_property
    def extras(self) -> collections.defaultdict[str, list[str]]:
        """Return a dict containing extras and the packages {extra: [package_1, ...]}."""
        extras: collections.defaultdict[str, list[str]] = collections.defaultdict(list)
        for dep in self._required_deps:
            for extra in dep.extras:
                extras[extra].append(dep.name)
        return extras

    @functools.cached_property
    def required_python_version(self) -> str | None:
        """The minimum required python version for this package."""
        return self.metadata.get("requires_python")

    @functools.cached_property
    def required_packages(self) -> dict[PackageInfo, packagehelpers.Dependency]:
        from mknodes.info import packageregistry

        requires = self.distribution.requires or []
        # Declared order (not a set: the table order must not depend on hash seeds).
        modules = list(dict.fromkeys(packagehelpers.get_dependency(i).name for i in requires))
        packages = {}
        for mod in modules:
            with contextlib.suppress(Exception):
                info = packageregistry.get_info(mod)
                packages[info] = self._get_dep_info(mod)
        return packages

    def _get_dep_info(self, name: str) -> packagehelpers.Dependency:
        for i in self._required_deps:
            if i.name == name:
                return i
        raise ValueError(name)

    @functools.cached_property
    def cli(self) -> str | None:
        """Get the name of the CLI package being used.

        Detection is done by comparing a list of known CLI apps with required packages.
        """
        for lib in ["typer", "click", "cappa"]:
            if lib in self.required_package_names:
                return lib
        return None

    @functools.cached_property
    def cli_info(self) -> clinspector.CommandInfo | None:
        """Return a CLI info object containing infos about all CLI commands / options."""
        command = load_command(self.entry_points)
        qual_name = type(command).__module__.lower()
        if qual_name.startswith(("typer", "click")):
            return clinspector.get_cmd_info(command)
        return None

    @functools.cached_property
    def entry_points(self) -> epregistry.ModuleEntryPointRegistry[Any]:
        """Get entry points for this package."""
        name = epregistry.distribution_to_package(self.package_name, fallback=True)
        return DistributionEntryPoints(self.distribution, name)


if __name__ == "__main__":
    info = PackageInfo("jinja2")
    print(list(info.metadata.keys()))
