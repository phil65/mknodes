import pytest

from mknodes.utils.color import Color


def test_color_init_with_str():
    color = Color("red")
    assert color.alpha() == 1.0
    assert str(color) == "red"


def test_color_init_with_hex():
    assert str(Color("#ff0000")) == "rgb(255, 0, 0)"
    assert str(Color("#f00", alpha=0.5)) == "rgba(255, 0, 0, 0.5)"


def test_color_init_with_rgb_tuple():
    color = Color((255, 0, 0))
    assert color.alpha() == 1.0
    assert str(color) == "rgb(255, 0, 0)"


def test_color_init_with_rgba_tuple():
    color = Color((255, 0, 0, 0.5))
    assert color.alpha() == 0.5  # noqa: PLR2004
    assert str(color) == "rgba(255, 0, 0, 0.5)"


def test_color_init_with_invalid_type():
    with pytest.raises(TypeError):
        Color(123)  # type: ignore[arg-type]


def test_color_set_alpha():
    color = Color("red")
    color.set_alpha(0.5)
    assert color.alpha() == 0.5  # noqa: PLR2004
    assert str(color) == "color-mix(in srgb, red 50%, transparent)"


if __name__ == "__main__":
    pytest.main([__file__])
