ALPHA_DEFAULT = 1.0


def _parse_hex(value: str) -> tuple[int, int, int] | None:
    raw = value.strip()
    if not raw.startswith("#"):
        return None
    digits = raw[1:]
    if len(digits) == 3:  # noqa: PLR2004
        digits = "".join(c * 2 for c in digits)
    if len(digits) != 6:  # noqa: PLR2004
        return None
    try:
        return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))
    except ValueError:
        return None


class Color:
    """Lightweight CSS color wrapper supporting CSS strings and (r, g, b[, a]) tuples."""

    def __init__(
        self,
        color: str | tuple[int, int, int] | tuple[int, int, int, float],
        alpha: float = ALPHA_DEFAULT,
    ) -> None:
        """Constructor.

        Args:
            color: Color as a CSS string or (r, g, b) / (r, g, b, a) tuple.
            alpha: Optional alpha channel override (0.0 - 1.0).
        """
        self._rgb: tuple[int, int, int] | None = None
        self._css: str | None = None
        self._alpha: float = alpha

        match color:
            case str():
                self._css = color.strip()
                self._rgb = _parse_hex(self._css)
            case (int() as r, int() as g, int() as b):
                self._rgb = (r, g, b)
            case (int() as r, int() as g, int() as b, float() | int() as a):
                self._rgb = (r, g, b)
                self._alpha = float(a)
            case _:
                raise TypeError(color)

    def alpha(self) -> float:
        """Return the alpha value (0.0 - 1.0)."""
        return self._alpha

    def set_alpha(self, value: float) -> None:
        """Change the color alpha value.

        Args:
            value: The new alpha value (0.0 - 1.0).
        """
        self._alpha = float(value)

    def __str__(self) -> str:
        """Return a CSS color string."""
        if self._rgb is not None:
            r, g, b = self._rgb
            if self._alpha == ALPHA_DEFAULT:
                return f"rgb({r}, {g}, {b})"
            return f"rgba({r}, {g}, {b}, {self._alpha:g})"
        assert self._css is not None
        if self._alpha == ALPHA_DEFAULT:
            return self._css
        return f"color-mix(in srgb, {self._css} {self._alpha * 100:g}%, transparent)"

    def __repr__(self) -> str:
        return f"Color({str(self)!r})"


if __name__ == "__main__":
    color = Color((255, 0, 0), alpha=0.5)
    print(color)
