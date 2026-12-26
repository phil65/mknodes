import functools
import glob
import importlib.util
import os
import pathlib
from typing import TYPE_CHECKING, Any
import xml.etree.ElementTree as ET

from jinjarope import icons

from mknodes.utils import diagnostics, iconcache, log


if TYPE_CHECKING:
    from collections.abc import Sequence

    import markdown


logger = log.get_logger(__name__)

SOCIAL_ICONS = {
    "matrix.to": "fa-brands:gitter",
    "x.com": "fa-brands:twitter",
    "fosstodon.org": "fa-brands:mastodon",
}


def icon_for_url(url: str, default: str | None = None) -> str | None:
    """Return a pyconify icon key for given url.

    Known social hosts get their icon, other hosts the Font Awesome brand icon named
    like their domain (`gitlab.com` -> `fa-brands:gitlab`) if there is one.

    Args:
        url: The URL to get an icon for (anything unparsable gets the default)
        default: Icon to return if there is no icon for the host
    """
    from urllib import parse

    try:
        host = (parse.urlsplit(url.strip()).hostname or "").lower()
    except ValueError:
        return default
    if icon := SOCIAL_ICONS.get(host.removeprefix("www.")):
        return icon
    labels = [label for label in host.split(".") if label]
    if len(labels) < 2:  # noqa: PLR2004
        return default
    icon_index = icons.load_icon_index()
    if (icon_name := f":fa-brands-{labels[-2]}:") in icon_index:
        return iconcache.get_pyconify_key(icon_index[icon_name]["name"])
    return default


@functools.cache
def _patch_index_with_sets(_icon_sets: Sequence[str]) -> dict[str, Any]:
    from pymdownx import twemoji_db

    # A copy: the site engines put their own icons into the same dictionary.
    index = {"name": "twemoji", "emoji": dict(twemoji_db.emoji), "aliases": twemoji_db.aliases}
    # icon_index = _get_pyconify_icon_index(*icon_sets)
    icon_index = icons.load_icon_index()
    index["emoji"].update(icon_index)
    return index


def twemoji(options: dict[str, Any], md: markdown.Markdown | None) -> dict[str, Any]:
    """Provide a copied Twemoji index with additional codes for Pyconify icons.

    Used for pymdownx.emoji.
    """
    default = list(icons.PYCONIFY_TO_PREFIXES.keys())
    icon_sets = options.get("icon_sets", default)[:]
    return _patch_index_with_sets(tuple(icon_sets))


def to_svg(
    index: str,
    shortname: str,
    _alias: str,
    uc: str | None,
    alt: str,
    title: str,
    _category: str,
    options: dict[str, str],
    md: markdown.Markdown,
) -> ET.Element[str]:
    """Return svg element (wrapped in a span element).

    Used for pymdownx.emoji.
    """
    from pymdownx.emoji import TWEMOJI_SVG_CDN, add_attributes

    is_unicode = uc is not None
    if is_unicode:
        image_path = options.get("image_path", TWEMOJI_SVG_CDN)
        classes = options.get("classes", index)
        attributes = {"class": classes, "alt": alt, "src": f"{image_path}{uc}.svg"}
        if title:
            attributes["title"] = title

        add_attributes(options, attributes)

        return ET.Element("img", attributes)
    el = ET.Element("span", {"class": options.get("classes", index)})
    svg_path = md.inlinePatterns["emoji"].emoji_index["emoji"][shortname]["path"]  # ty: ignore[missing-attribute]
    assert isinstance(svg_path, str)
    svg = iconcache.get_icon_svg(svg_path)
    el.text = md.htmlStash.store(svg)
    return el


def bundled_icons_dir(package: str) -> pathlib.Path | None:
    """Return the `.icons` folder of given theme package (None if not installed)."""
    try:
        spec = importlib.util.find_spec(package)
    except ImportError, ValueError:
        return None
    if spec is None or not spec.origin:
        return None
    path = pathlib.Path(spec.origin).parent / "templates" / ".icons"
    return path if path.is_dir() else None


@functools.cache
def _get_site_index(custom_icons: tuple[str, ...]) -> dict[str, Any]:
    base = twemoji({}, None)
    index = {**base, "emoji": dict(base["emoji"])}
    themes = [bundled_icons_dir(package) for package in ("zensical_ui", "material")]
    folders = [*custom_icons, *(str(path) for path in themes if path)]
    for folder in reversed(folders):  # the first folder wins
        # Thousands of files: relative paths as strings are much faster than `rglob`.
        for file in glob.iglob("**/*.svg", root_dir=folder, recursive=True):  # noqa: PTH207
            name = f":{file.removesuffix('.svg').replace(os.sep, '-')}:"
            if "unicode" not in index["emoji"].get(name, {}):
                index["emoji"][name] = {"name": name, "path": f"{folder}{os.sep}{file}"}
    return index


def site_twemoji(options: dict[str, Any], md: markdown.Markdown | None) -> dict[str, Any]:
    """Like `twemoji`, plus the icons of the theme and the `custom_icons` folders.

    Used for pymdownx.emoji by the site engines. Icons of the theme are read from its
    files, so they look the same as without MkNodes and don't need the network.
    """
    return _get_site_index(tuple(options.get("custom_icons", [])))


def site_to_svg(
    index: str,
    shortname: str,
    alias: str,
    uc: str | None,
    alt: str,
    title: str,
    category: str,
    options: dict[str, str],
    md: markdown.Markdown,
) -> ET.Element[str] | str:
    """Return the element for an icon of `site_twemoji`.

    Used for pymdownx.emoji by the site engines. An icon which can't be fetched
    stays text and gets reported instead of stopping the build.
    """
    from pymdownx import emoji

    from mknodes import inputs

    if uc is not None:
        el = emoji.to_svg(index, shortname, alias, uc, alt, title, category, options, md)
        el.set("aria-hidden", "true")
        return el
    path = md.inlinePatterns["emoji"].emoji_index["emoji"][shortname]["path"]  # ty: ignore[missing-attribute]
    try:
        if path.endswith(".svg"):
            svg = pathlib.Path(path).read_text(encoding="utf-8")
        else:
            svg = iconcache.get_icon_svg(path)
    except inputs.InputPendingError, inputs.MissingInputError:
        raise
    except Exception as e:  # noqa: BLE001
        msg = f"Could not get icon {shortname}: {diagnostics.describe_exception(e)}"
        diagnostics.report("icon", msg, page=diagnostics.page_of(md))
        return shortname
    el = ET.Element("span", {"class": options.get("classes", index), "aria-hidden": "true"})
    el.text = md.htmlStash.store(svg)
    return el


def get_emoji_slug(icon: str) -> str:
    """Return a icon string which can be used in markdown texts.

    The icon string will get picked up by pymdownx.emoji extension.

    Args:
        icon: The string to convert to an emoji slug.
    """
    return f":{iconcache.get_pyconify_key(icon).replace(':', '-')}:"


def get_icon_xml(icon: str) -> ET.Element:
    """Return a xmlElement for given MaterialIcon.

    Args:
        icon: Icon to fetch. If iconname is not explicit (aka does not contain "/"),
              then it will try to get the icon from material/ folder.
    """
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    svg_text = iconcache.get_icon_svg(icon)
    return ET.fromstring(svg_text)
