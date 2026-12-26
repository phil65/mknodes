import dataclasses
import functools

from typing import Any, Literal, TYPE_CHECKING


from mknodes.theme import colortheme, theme
from mknodes.theme.materialtheme import palette
from mknodes.utils import color as col, iconcache, log, reprhelpers

if TYPE_CHECKING:
    from mknodes.data import datatypes
    from collections.abc import MutableMapping


logger = log.get_logger(__name__)


COLORS = {
    "red": {"color": "#ef5552", "text": "#ffffff"},
    "pink": {"color": "#e92063", "text": "#ffffff"},
    "purple": {"color": "#ab47bd", "text": "#ffffff"},
    "deep purple": {"color": "#7e56c2", "text": "#ffffff"},
    "indigo": {"color": "#4051b5", "text": "#ffffff"},
    "blue": {"color": "#2094f3", "text": "#ffffff"},
    "light blue": {"color": "#02a6f2", "text": "#ffffff"},
    "cyan": {"color": "#00bdd6", "text": "#ffffff"},
    "teal": {"color": "#009485", "text": "#ffffff"},
    "green": {"color": "#4cae4f", "text": "#ffffff"},
    "light green": {"color": "#8bc34b", "text": "#ffffff"},
    "lime": {"color": "#cbdc38", "text": "#000000"},
    "yellow": {"color": "#ffec3d", "text": "#000000"},
    "amber": {"color": "#ffc105", "text": "#000000"},
    "orange": {"color": "#ffa724", "text": "#000000"},
    "deep orange": {"color": "#ff6e42", "text": "#ffffff"},
    "brown": {"color": "#795649", "text": "#ffffff"},
    "grey": {"color": "#757575", "text": "#ffffff"},
    "blue grey": {"color": "#546d78", "text": "#ffffff"},
    "black": {"color": "#000000", "text": "#ffffff"},
    "white": {"color": "#ffffff", "text": "#000000"},
    "custom": {"color": "#4051b5", "text": "#ffffff"},
}


IconTypeStr = Literal[
    "footnotes",
    "details",
    "previous_tab",
    "next_tab",
    "tasklist",
    "tasklist_checked",
]

ICON_TYPE: dict[IconTypeStr, str] = {
    "footnotes": "md-footnotes-icon",
    "details": "md-details-icon",
    "previous_tab": "md-tabbed-icon--prev",
    "next_tab": "md-tabbed-icon--next",
    "tasklist": "md-tasklist-icon",
    "tasklist_checked": "md-tasklist-icon--checked",
}


@dataclasses.dataclass(frozen=True)
class StatusIcon:
    """Page Status."""

    name: str
    """Slug for referencing the status."""
    svg: str
    """SVG xml for the icon."""
    description: str | None = None
    """Description used for tooltip."""


@dataclasses.dataclass(frozen=True)
class Tag:
    """Page tag."""

    identifier: str
    """Slug for referencing the tag."""
    tag: str
    """Name of the Tag."""
    icon: str | None = None
    """Icon to show for the tag."""


def _color_name(name: str) -> str:
    """Normalize a Material color name like Material does ("Deep-Purple" -> "deep purple")."""
    return str(name).strip().lower().replace("-", " ")


def _color_entry(name: str) -> dict[str, str]:
    """Return the colors of a Material color name (unknown names: indigo, Material's default)."""
    return COLORS.get(_color_name(name), COLORS["indigo"])


class MaterialTheme(theme.Theme):
    """Material Theme."""

    name = "material"
    css_template = "css/theme_material.css"

    def __init__(self, **kwargs: Any) -> None:
        self._foreground_color: Any = None
        self.classic_admonition_style = False
        """Admonitions with a border on the left side only."""
        self.tooltip_width: int | None = None
        self.content_area_width: int | None = None
        self.default_icons: dict[IconTypeStr, str] = {}
        self.status_icons: dict[str, StatusIcon] = {}
        self.accent_fg_color: str | None = None
        self.primary_bg_color: str | None = None
        self.color_theme: colortheme.ColorTheme | None = None
        self.tags: dict[str, Tag] = {}
        self.alternate_selector: list[dict[str, str]] = []
        """Layout:
           - name: English
             link: /en/
             lang: en
        """
        super().__init__(self.name, **kwargs)

    def get_css_context(self) -> dict[str, Any]:
        """Return template context (used to render the CSS template."""
        return dict(
            admonitions=self.admonitions,
            classic_admonition_style=self.classic_admonition_style,
            alternating_table_colors=self.alternating_table_colors,
            tooltip_width=self.tooltip_width,
            content_area_width=self.content_area_width,
            default_icons={ICON_TYPE[k]: svg for k, svg in self.default_icons.items()},
            status_icons=list(self.status_icons.values()),
            accent_fg_color=self.accent_fg_color,
            primary_bg_color=self.primary_bg_color,
            color_theme=self.color_theme,
            css_primary_fg="var(--md-primary-fg-color)",
            css_primary_bg="var(--md-primary-bg-color)",
            css_primary_bg_light="var(--md-primary-bg-color--light)",
            css_accent_fg="var(--md-accent-fg-color)",
            css_accent_fg_transparent="var(--md-accent-fg-color--transparent)",
            css_accent_bg="var(--md-accent-bg-color)",
            css_default_fg="var(--md-code-fg-color)",
            css_default_bg="var(--md-code-bg-color)",
        )

    def __repr__(self) -> str:
        return reprhelpers.get_repr(self)

    @functools.cached_property
    def palettes(self) -> list[palette.Palette]:
        """Return a list of palettes used by the theme."""
        data = self.data.get("palette")
        if not data:
            return [palette.Palette()]
        if isinstance(data, dict):
            data = [data]
        return [
            palette.Palette(
                primary=_color_name(pal.get("primary", "indigo")),
                accent=_color_name(pal.get("accent", "indigo")),
                scheme=pal.get("scheme", "default"),
                media=pal.get("media"),
                toggle_name=pal.get("toggle", {}).get("name"),
                toggle_icon=pal.get("toggle", {}).get("icon"),
            )
            for pal in data
        ]

    def get_accent_color(self) -> str:
        """Get the accent foreground color."""
        # sourcery skip: use-or-for-fallback
        color = self._get_color("accent", fallback="")
        if not color:
            color = self._get_color("primary", fallback="indigo")
        return _color_entry(color)["color"]

    def _get_color(self, color_type: Literal["primary", "accent"], fallback: str) -> str:
        """Return either primary or accent color.

        Args:
            color_type: The color type to get
            fallback: value to return in case color_type is not defined.
        """
        pal = self.palettes[0]
        match color_type:
            case "primary":
                return pal.primary or fallback
            case "accent":
                return pal.accent or fallback

    def _set_color(self, color_type: Literal["primary", "accent"], value: str) -> None:
        """Set the color for the first palette.

        Args:
            color_type: The color type to set
            value: The color to set
        """
        pal = self.palettes[0]
        match color_type:
            case "primary":
                pal.primary = value
            case "accent":
                pal.accent = value

    def set_accent_foreground_color(self, color: datatypes.RGBColorType):
        """Set the accent foreground color.

        Args:
            color: Color to set
        """
        color_str = str(col.Color(color))
        self.accent_fg_color = color_str
        self._set_color("accent", "custom")
        return color_str

    def set_primary_background_color(
        self,
        color: datatypes.RGBColorType,
    ) -> str:
        """Set the primary background color.

        Args:
            color: Color to set
        """
        self._set_color("primary", "custom")
        color_str = str(col.Color(color))
        self.primary_bg_color = color_str
        return color_str

    @property
    def primary_color(self) -> str:
        """Get the primary foreground color."""
        if self._foreground_color:
            return self._foreground_color
        color = self._get_color("primary", fallback="indigo")
        return _color_entry(color)["color"]

    @property
    def _text_color(self) -> str:
        """Get the primary text color."""
        color = self._get_color("primary", fallback="indigo")
        return _color_entry(color)["text"]

    def set_primary_foreground_color(
        self,
        color: datatypes.ColorType,
        light_shade: datatypes.ColorType | None = None,
        dark_shade: datatypes.ColorType | None = None,
    ):
        """Set a custom color theme.

        Requires primary color set to "custom".

        Args:
            color: Main color
            light_shade: Optional light shade. If None, same as color.
            dark_shade: Optional dark shade. If None, same as color.
        """
        self._foreground_color = color
        self._set_color("primary", "custom")
        if light_shade is None:
            light_shade = color
        if dark_shade is None:
            dark_shade = color
        color_str = str(col.Color(color))
        self.color_theme = colortheme.ColorTheme(
            color_str,
            str(col.Color(light_shade)),
            str(col.Color(dark_shade)),
        )
        return color_str

    def set_default_icon(self, icon_type: IconTypeStr, data: str) -> None:
        """Allows setting some custom default icons used throughout the theme.

        Args:
            icon_type: Icon type to set a new default for
            data: svg for the new icon
        """
        self.default_icons[icon_type] = data

    def add_status_icon(
        self,
        name: str,
        icon: str,
        description: str | None = None,
    ) -> None:
        """Add a custom status icon.

        Args:
            name: slug for the status icon
            icon: Iconify icon name
            description: Optional status description (used for tooltip)
        """
        data = iconcache.get_icon_svg(icon)
        self.status_icons[name] = StatusIcon(name, data, description)

    def add_tag(
        self,
        identifier: str,
        tag: str,
        icon: str | None = None,
    ) -> None:
        """Add a page tag.

        The tag identifier must be set in page metadata.
        This requires the "tags" plugin to be included.

        Args:
            identifier: Slug for the tag
            tag: Tag name
            icon: Optional Iconify icon identifier
        """
        self.tags[identifier] = Tag(identifier, tag, icon)

    def adapt_extensions(self, extensions: MutableMapping[str, dict]) -> None:
        """MkDocs-Material needs some custom configuration for extensions.

        This method will get called during the build process in order to make sure
        that theme-specifics are considered.

        Args:
            extensions: Extensions to adapt.
        """
        for k in dict(extensions).copy():
            ext = extensions[k]
            if k in {"pymdownx.blocks.tab", "pymdownx.tabbed"}:
                ext["alternate_style"] = True
            elif k == "pymdownx.tasklist":
                ext["custom_checkbox"] = True

    def adapt_extras(self, extras: dict[str, Any]) -> None:
        if self.alternate_selector:
            extras.setdefault("alternate", []).extend(self.alternate_selector)
        for status in self.status_icons.values():
            if status.description:
                extras.setdefault("status", {})[status.name] = status.description
        for tag in self.tags.values():
            extras.setdefault("tags", {})[tag.tag] = tag.identifier


if __name__ == "__main__":
    material_theme = MaterialTheme()
