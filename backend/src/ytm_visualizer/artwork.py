"""Album artwork fetching, 32x32/12x12 downsampling, procedural art, and palette extraction."""

from __future__ import annotations

import colorsys
import hashlib
import io
import math
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Callable

import httpx
from PIL import Image, ImageEnhance

from .models import ColorPalette, ColorTheme, RGBColor

_DEFAULT_PALETTE = ColorPalette()
_FAILURE_COOLDOWN_SEC = 60.0
_MAX_CACHE_ITEMS = 64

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


def get_theme_palette(
    theme: ColorTheme,
    artwork_palette: ColorPalette | None = None,
) -> ColorPalette:
    """Return a bright preset palette, or the artwork palette when ColorTheme.ARTWORK is selected."""
    if theme == ColorTheme.ARTWORK:
        return artwork_palette if artwork_palette is not None else THEME_PALETTES[ColorTheme.YTM_RED]
    return THEME_PALETTES.get(theme, THEME_PALETTES[ColorTheme.RAINBOW])


@dataclass(frozen=True, slots=True)
class ArtworkResult:
    """Processed album art in 32x32 and 12x12 RGB888 formats plus extracted palette."""

    rgb32: bytes
    rgb12: bytes
    palette: ColorPalette
    source_key: str


def _center_crop_square(img: Image.Image) -> Image.Image:
    rgb = img.convert("RGB")
    w, h = rgb.size
    if w == h:
        return rgb
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    return rgb.crop((left, top, left + side, top + side))


def _color_distance(c1: tuple[int, int, int], c2: tuple[int, int, int]) -> float:
    return math.sqrt(
        (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2
    )


def _boost_for_led(rgb: tuple[int, int, int], min_v: float = 0.78) -> RGBColor:
    """Ensure a palette color reads brightly on an RGB LED matrix."""
    h, s, v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
    v = max(v, min_v)
    if 0.08 < s < 0.65:
        s = min(1.0, s * 1.45)
    elif s >= 0.65:
        s = min(1.0, s * 1.15)
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return RGBColor(
        r=max(0, min(255, int(round(r * 255)))),
        g=max(0, min(255, int(round(g * 255)))),
        b=max(0, min(255, int(round(b * 255)))),
    )


def extract_palette(img: Image.Image) -> ColorPalette:
    """Extract three distinct, vibrant LED-friendly colors from an image."""
    sample = _center_crop_square(img).resize((32, 32), Image.Resampling.BILINEAR)
    quantized = sample.quantize(colors=12, method=Image.Quantize.MEDIANCUT)
    palette_raw = quantized.getpalette() or []
    counts = quantized.getcolors(maxcolors=32) or []

    scored: list[tuple[float, tuple[int, int, int]]] = []
    for count, idx in counts:
        base = idx * 3
        if base + 2 >= len(palette_raw):
            continue
        rgb = (palette_raw[base], palette_raw[base + 1], palette_raw[base + 2])
        _, sat, val = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)

        # Reject near-black, dark muddy, or nearly desaturated white/gray pixels
        if val < 0.18 or (sat < 0.14 and val > 0.85) or (sat < 0.10 and val < 0.45):
            continue

        # Favor vibrant mid-to-bright colors weighted modestly by area
        area_weight = math.sqrt(max(1, count) / 1024.0)
        brightness_bonus = 1.0 - abs(val - 0.72) * 0.6
        score = (sat * 1.8 + 0.25) * brightness_bonus * (0.4 + area_weight)
        scored.append((score, rgb))

    if not scored:
        return _DEFAULT_PALETTE

    scored.sort(key=lambda item: item[0], reverse=True)
    chosen: list[tuple[int, int, int]] = []
    for _, rgb in scored:
        if all(_color_distance(rgb, prev) >= 75.0 for prev in chosen):
            chosen.append(rgb)
            if len(chosen) == 3:
                break

    # Relax distance threshold if fewer than 3 distinct colors were found
    if len(chosen) < 3:
        for _, rgb in scored:
            if all(_color_distance(rgb, prev) >= 35.0 for prev in chosen):
                chosen.append(rgb)
                if len(chosen) == 3:
                    break

    defaults = [
        _DEFAULT_PALETTE.primary.as_tuple(),
        _DEFAULT_PALETTE.secondary.as_tuple(),
        _DEFAULT_PALETTE.accent.as_tuple(),
    ]
    while len(chosen) < 3:
        chosen.append(defaults[len(chosen)])

    return ColorPalette(
        primary=_boost_for_led(chosen[0], min_v=0.80),
        secondary=_boost_for_led(chosen[1], min_v=0.76),
        accent=_boost_for_led(chosen[2], min_v=0.86),
    )


def process_image(img: Image.Image, source_key: str) -> ArtworkResult:
    """Crop, saturate, and downsample an image into 32x32 and 12x12 RGB888 buffers."""
    square = _center_crop_square(img)
    palette = extract_palette(square)

    enhanced = ImageEnhance.Color(square).enhance(1.18)
    img32 = enhanced.resize((32, 32), Image.Resampling.LANCZOS)
    img12 = enhanced.resize((12, 12), Image.Resampling.LANCZOS)

    return ArtworkResult(
        rgb32=img32.tobytes(),
        rgb12=img12.tobytes(),
        palette=palette,
        source_key=source_key,
    )


def generate_mock_artwork(
    seed: str,
    primary: tuple[int, int, int],
    secondary: tuple[int, int, int],
    accent: tuple[int, int, int],
) -> ArtworkResult:
    """Generate crisp procedural 32x32 cover art without network calls."""
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    motif = digest[0] % 3
    angle = (digest[1] / 255.0) * math.pi

    img = Image.new("RGB", (32, 32))
    pixels = img.load()
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    for y in range(32):
        for x in range(32):
            nx = (x - 15.5) / 15.5
            ny = (y - 15.5) / 15.5
            grad = 0.5 + 0.5 * (nx * cos_a + ny * sin_a)
            grad = max(0.0, min(1.0, grad))

            r = primary[0] * (1.0 - grad) + secondary[0] * grad
            g = primary[1] * (1.0 - grad) + secondary[1] * grad
            b = primary[2] * (1.0 - grad) + secondary[2] * grad

            dist = math.sqrt(nx * nx + ny * ny)
            if motif == 0:
                # Vinyl disc + center label
                if 0.28 < dist < 0.78:
                    ring = 0.25 if int(dist * 14) % 2 == 0 else 0.14
                    r, g, b = r * ring, g * ring, b * ring
                elif dist <= 0.28:
                    r, g, b = accent
                if dist <= 0.09:
                    r, g, b = 12, 12, 16
            elif motif == 1:
                # Concentric neon diamonds
                diamond = abs(nx) + abs(ny)
                if 0.45 < diamond < 0.58 or 0.85 < diamond < 0.98:
                    r, g, b = accent
                elif diamond <= 0.30:
                    r = r * 0.5 + accent[0] * 0.5
                    g = g * 0.5 + accent[1] * 0.5
                    b = b * 0.5 + accent[2] * 0.5
            else:
                # Horizon synthwave bars
                if ny > 0.15 and int((y - 16) / 3) % 2 == 0:
                    r, g, b = r * 0.35, g * 0.35, b * 0.35
                elif dist < 0.52 and ny <= 0.15:
                    r, g, b = accent

            pixels[x, y] = (
                max(0, min(255, int(r))),
                max(0, min(255, int(g))),
                max(0, min(255, int(b))),
            )

    img12 = img.resize((12, 12), Image.Resampling.LANCZOS)
    return ArtworkResult(
        rgb32=img.tobytes(),
        rgb12=img12.tobytes(),
        palette=ColorPalette(
            primary=RGBColor(r=primary[0], g=primary[1], b=primary[2]),
            secondary=RGBColor(r=secondary[0], g=secondary[1], b=secondary[2]),
            accent=RGBColor(r=accent[0], g=accent[1], b=accent[2]),
        ),
        source_key=seed,
    )


class ArtworkManager:
    """Thread-safe non-blocking album art fetcher and in-memory LRU cache."""

    def __init__(
        self,
        mock_resolver: Callable[[str], ArtworkResult | None] | None = None,
        timeout_sec: float = 5.0,
    ) -> None:
        self._mock_resolver = mock_resolver
        self._timeout_sec = timeout_sec
        self._lock = threading.RLock()
        self._cache: OrderedDict[str, ArtworkResult] = OrderedDict()
        self._inflight: set[str] = set()
        self._failed_until: dict[str, float] = {}

    def get_cached(self, url: str | None) -> ArtworkResult | None:
        """Return cached artwork immediately without blocking, or None."""
        if not url:
            return None
        if url.startswith("mock://") and self._mock_resolver is not None:
            with self._lock:
                cached = self._cache.get(url)
                if cached is not None:
                    self._cache.move_to_end(url)
                    return cached
            resolved = self._mock_resolver(url)
            if resolved is not None:
                self._put(url, resolved)
            return resolved

        with self._lock:
            cached = self._cache.get(url)
            if cached is not None:
                self._cache.move_to_end(url)
            return cached

    def ensure_fetched(self, url: str | None) -> None:
        """Trigger a background HTTP fetch if the URL is not cached or recently failed."""
        if not url or url.startswith("mock://"):
            return
        now = time.monotonic()
        with self._lock:
            if url in self._cache or url in self._inflight:
                return
            failed_until = self._failed_until.get(url)
            if failed_until is not None and now < failed_until:
                return
            self._inflight.add(url)

        thread = threading.Thread(
            target=self._fetch_worker,
            args=(url,),
            name="ytm-artwork-fetch",
            daemon=True,
        )
        thread.start()

    def _put(self, key: str, result: ArtworkResult) -> None:
        with self._lock:
            self._cache[key] = result
            self._cache.move_to_end(key)
            while len(self._cache) > _MAX_CACHE_ITEMS:
                self._cache.popitem(last=False)

    def _fetch_worker(self, url: str) -> None:
        try:
            with httpx.Client(timeout=self._timeout_sec, follow_redirects=True) as client:
                resp = client.get(url)
                resp.raise_for_status()
            with Image.open(io.BytesIO(resp.content)) as img:
                result = process_image(img, source_key=url)
            self._put(url, result)
            with self._lock:
                self._failed_until.pop(url, None)
        except Exception:
            with self._lock:
                self._failed_until[url] = time.monotonic() + _FAILURE_COOLDOWN_SEC
        finally:
            with self._lock:
                self._inflight.discard(url)
