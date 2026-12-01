"""Theme palettes and lightweight artwork helper for the matrix visualizer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .models import ColorPalette, ColorTheme, RGBColor


THEME_PALETTES: dict[ColorTheme, ColorPalette] = {
    ColorTheme.RAINBOW: ColorPalette(
        primary=RGBColor(r=255, g=45, b=95),
        secondary=RGBColor(r=0, g=235, b=255),
        accent=RGBColor(r=255, g=230, b=80),
    ),
    ColorTheme.NEON: ColorPalette(
        primary=RGBColor(r=255, g=20, b=145),
        secondary=RGBColor(r=0, g=235, b=255),
        accent=RGBColor(r=255, g=245, b=110),
    ),
    ColorTheme.CYBERPUNK: ColorPalette(
        primary=RGBColor(r=255, g=0, b=115),
        secondary=RGBColor(r=145, g=35, b=255),
        accent=RGBColor(r=0, g=255, b=195),
    ),
    ColorTheme.FIRE: ColorPalette(
        primary=RGBColor(r=255, g=24, b=12),
        secondary=RGBColor(r=255, g=138, b=0),
        accent=RGBColor(r=255, g=248, b=110),
    ),
    ColorTheme.OCEAN: ColorPalette(
        primary=RGBColor(r=25, g=105, b=255),
        secondary=RGBColor(r=0, g=245, b=230),
        accent=RGBColor(r=210, g=252, b=255),
    ),
    ColorTheme.YTM_RED: ColorPalette(
        primary=RGBColor(r=255, g=18, b=48),
        secondary=RGBColor(r=255, g=118, b=30),
        accent=RGBColor(r=255, g=255, b=255),
    ),
}


def _clamp8(val: float) -> int:
    return max(0, min(255, int(val)))


def hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
    """Convert HSV (0..1) to an 8-bit RGB tuple."""
    if s <= 0.0:
        c = _clamp8(v * 255.0)
        return (c, c, c)
    h = (h % 1.0) * 6.0
    i = int(h)
    f = h - i
    p = v * (1.0 - s)
    q = v * (1.0 - s * f)
    t = v * (1.0 - s * (1.0 - f))
    i = i % 6
    if i == 0:
        r, g, b = v, t, p
    elif i == 1:
        r, g, b = q, v, p
    elif i == 2:
        r, g, b = p, v, t
    elif i == 3:
        r, g, b = p, q, v
    elif i == 4:
        r, g, b = t, p, v
    else:
        r, g, b = v, p, q
    return (_clamp8(r * 255.0), _clamp8(g * 255.0), _clamp8(b * 255.0))


def get_theme_palette(
    theme: ColorTheme, artwork_palette: ColorPalette | None = None
) -> ColorPalette:
    """Return a ColorPalette for the requested theme."""
    del artwork_palette
    if isinstance(theme, str):
        try:
            theme = ColorTheme(theme.strip().upper())
        except ValueError:
            theme = ColorTheme.RAINBOW
    return THEME_PALETTES.get(theme, THEME_PALETTES[ColorTheme.RAINBOW]).model_copy(deep=True)


@dataclass
class ArtworkResult:
    """Lightweight placeholder container kept for API compatibility."""

    rgb32: bytes = b""
    palette: ColorPalette = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.palette is None:
            self.palette = ColorPalette()


class ArtworkManager:
    """No-op artwork manager since album artwork rendering is disabled."""

    def __init__(self, mock_resolver: Callable[[str | None], Any] | None = None) -> None:
        self.mock_resolver = mock_resolver

    def get_cached(self, url: str | None) -> ArtworkResult | None:
        del url
        return None

    def ensure_fetched(self, url: str | None) -> None:
        del url


def generate_mock_artwork(seed: Any = None, **kwargs: Any) -> ArtworkResult:
    """Return a lightweight placeholder ArtworkResult for mock tracks."""
    del seed, kwargs
    return ArtworkResult(rgb32=b"\x00" * (32 * 32 * 3), palette=ColorPalette())
