"""80s Neon & Synthwave 32x32 animated pixel art pack (9 scenes)."""

from __future__ import annotations

import math
from typing import Any

SCENES: tuple[tuple[str, str, str], ...] = (
    ("OUTRUN_SUN", "Outrun Sun", "OUTRUN"),
    ("CASSETTE", "Cassette", "TAPE"),
    ("BOOMBOX", "Boombox", "BOOMBOX"),
    ("NEON_PALMS", "Neon Palms", "PALMS"),
    ("VINYL_SPIN", "Vinyl Spin", "VINYL"),
    ("ARCADE_CAB", "Arcade Cab", "ARCADE"),
    ("LASER_PYRAMID", "Laser Pyramid", "PYRAMID"),
    ("CYBER_ROAD", "Cyber Road", "HIGHWAY"),
    ("VAPOR_SUN", "Vapor Sun", "VAPOR"),
)


def _c8(val: float) -> int:
    return max(0, min(255, int(val)))


def _lerp(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        _c8(c1[0] + (c2[0] - c1[0]) * t),
        _c8(c1[1] + (c2[1] - c1[1]) * t),
        _c8(c1[2] + (c2[2] - c1[2]) * t),
    )


def _draw_line(
    canvas: Any, x0: int, y0: int, x1: int, y1: int, col: tuple[int, int, int]
) -> None:
    steps = max(abs(x1 - x0), abs(y1 - y0), 1)
    for i in range(steps + 1):
        t = i / steps
        px = int(round(x0 + (x1 - x0) * t))
        py = int(round(y0 + (y1 - y0) * t))
        if 0 <= px < 32 and 0 <= py < 32:
            canvas.set_pixel(px, py, col)


# 1. Outrun Sun + Scrolling Neon Grid
def _render_outrun_sun(canvas: Any, t_sec: float) -> None:
    for y in range(18):
        canvas.fill_rect(0, y, 32, 1, _lerp((10, 4, 28), (58, 10, 72), y / 17.0))

    for i in range(8):
        canvas.set_pixel((i * 7 + 3) % 30 + 1, (i * 5 + 2) % 10 + 1, (220, 210, 255))

    # Striped synthwave sun centered at (16, 12)
    for py in range(4, 18):
        dy = py - 12.0
        for px in range(7, 25):
            dx = px - 15.5
            if dx * dx + dy * dy <= 64.0:
                if py in (13, 15, 17):
                    continue
                canvas.set_pixel(px, py, _lerp((255, 235, 60), (255, 25, 145), (py - 4) / 13.0))

    # Scrolling perspective grid floor (y=18..31)
    canvas.fill_rect(0, 18, 32, 14, (8, 4, 22))
    canvas.fill_rect(0, 18, 32, 1, (255, 40, 195))
    scroll = t_sec * 1.6 % 1.0
    for i in range(5):
        f = ((i + scroll) / 5.0) ** 1.6
        ry = 18 + int(round(f * 13))
        if 18 <= ry < 32:
            canvas.fill_rect(0, ry, 32, 1, (195, 35, 165))
    for rx in (-18, -9, 0, 9, 18):
        _draw_line(canvas, 16 + int(rx * 0.25), 18, 16 + rx, 31, (0, 215, 255))


# 2. Retro Neon Cassette Tape
def _render_cassette(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 4, 18))
    # Outer neon-edged shell
    canvas.fill_rect(3, 7, 26, 18, (255, 42, 165))
    canvas.fill_rect(4, 8, 24, 16, (28, 32, 48))
    # Bright retro label
    canvas.fill_rect(6, 10, 20, 8, (255, 155, 42))
    canvas.fill_rect(6, 10, 20, 2, (0, 235, 255))
    canvas.fill_rect(9, 13, 14, 4, (20, 22, 34))

    # Rotating spoked tape reels
    spoke_step = int(t_sec * 8.0) % 4
    offsets = ((0, -1), (1, 0), (0, 1), (-1, 0))
    for rx in (11, 20):
        canvas.fill_rect(rx - 1, 14, 3, 3, (235, 245, 255))
        sx, sy = offsets[spoke_step]
        canvas.set_pixel(rx + sx, 15 + sy, (255, 40, 140))

    # Bottom tape trapezoid
    canvas.fill_rect(8, 20, 16, 4, (16, 18, 28))
    canvas.set_pixel(11, 22, (200, 210, 230))
    canvas.set_pixel(20, 22, (200, 210, 230))


# 3. 80s Boombox with Pulsing Woofers + VU Meter
def _render_boombox(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (6, 4, 14))
    # Top carrying handle
    canvas.fill_rect(8, 7, 16, 2, (165, 180, 205))
    canvas.fill_rect(8, 9, 2, 2, (140, 155, 180))
    canvas.fill_rect(22, 9, 2, 2, (140, 155, 180))

    # Chassis
    canvas.fill_rect(2, 11, 28, 15, (42, 48, 68))
    canvas.fill_rect(3, 12, 26, 13, (22, 26, 38))

    beat = 0.5 + 0.5 * math.sin(t_sec * 8.0)
    ring_col = (0, 235, 255) if beat > 0.5 else (255, 40, 165)
    # Dual speakers pulsing
    for sx in (7, 24):
        canvas.fill_rect(sx - 3, 15, 7, 7, (12, 14, 20))
        r = 3 if beat > 0.45 else 2
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if abs(dx) == r or abs(dy) == r:
                    canvas.set_pixel(sx + dx, 18 + dy, ring_col)
        canvas.fill_rect(sx - 1, 17, 3, 3, (255, 215, 65))

    # Center tape deck + bouncing VU meter bars
    canvas.fill_rect(12, 13, 8, 5, (14, 16, 24))
    for i in range(4):
        h = 1 + int((0.5 + 0.5 * math.sin(t_sec * 10.0 + i * 1.1)) * 4)
        bx = 12 + i * 2
        canvas.fill_rect(bx, 24 - h, 1, h, (45, 245, 140) if h < 4 else (255, 45, 145))


# 4. Neon Palm Trees Sunset
def _render_neon_palms(canvas: Any, t_sec: float) -> None:
    for y in range(22):
        canvas.fill_rect(0, y, 32, 1, _lerp((38, 8, 72), (255, 92, 52), y / 21.0))
    canvas.fill_rect(11, 12, 10, 10, (255, 225, 65))

    # Shimmering cyan neon water below
    canvas.fill_rect(0, 22, 32, 10, (12, 18, 48))
    for y in range(22, 32, 2):
        shift = int(math.sin(t_sec * 4.0 + y) * 2.0)
        canvas.fill_rect(10 + shift, y, 12, 1, (0, 235, 255) if y % 4 == 0 else (255, 65, 175))

    # Silhouetted swaying twin palm trees
    sway = int(round(math.sin(t_sec * 2.0)))
    for tx, top_y in ((7, 9), (24, 11)):
        _draw_line(canvas, tx, 24, tx + sway, top_y, (14, 10, 24))
        cx, cy = tx + sway, top_y
        for fx, fy in ((-5, 1), (-3, -2), (3, -2), (5, 1), (-4, 3), (4, 3)):
            _draw_line(canvas, cx, cy, cx + fx, cy + fy, (14, 10, 24))


# 5. Close-Up Spinning Vinyl Record
def _render_vinyl_spin(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 6, 18))
    cx, cy = 15, 16
    for py in range(3, 30):
        dy = py - cy
        for px in range(2, 29):
            dx = px - cx
            r = math.sqrt(dx * dx + dy * dy)
            if r <= 12.8:
                if r <= 4.2:
                    canvas.set_pixel(px, py, (255, 36, 155))
                elif abs(r - 8.5) < 0.6:
                    canvas.set_pixel(px, py, (36, 40, 58))
                else:
                    canvas.set_pixel(px, py, (18, 20, 28))

    # Rotating specular groove sheen
    ang = t_sec * 3.5
    for d in (6.5, 10.5):
        for off in (0.0, math.pi):
            sx = int(round(cx + math.cos(ang + off) * d))
            sy = int(round(cy + math.sin(ang + off) * d))
            canvas.set_pixel(sx, sy, (0, 235, 255))
    canvas.set_pixel(cx, cy, (255, 255, 255))

    # Neon-lit tonearm
    canvas.fill_rect(26, 4, 3, 3, (180, 195, 215))
    _draw_line(canvas, 27, 7, 22, 18, (215, 225, 240))
    canvas.fill_rect(21, 18, 2, 2, (0, 245, 255))


# 6. Glowing 80s Arcade Cabinet
def _render_arcade_cab(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 4, 16))
    # Neon side trim cabinet body
    canvas.fill_rect(7, 3, 18, 28, (255, 38, 160))
    canvas.fill_rect(8, 4, 16, 27, (22, 24, 42))
    # Glowing marquee
    marq_col = (0, 235, 255) if int(t_sec * 4.0) % 2 == 0 else (255, 220, 45)
    canvas.fill_rect(9, 4, 14, 3, marq_col)
    canvas.fill_rect(10, 5, 12, 1, (255, 255, 255))

    # CRT screen with mini animated invader dot
    canvas.fill_rect(10, 9, 12, 9, (4, 8, 16))
    inv_x = 12 + int((t_sec * 5.0) % 7)
    canvas.fill_rect(inv_x, 11, 2, 2, (60, 255, 120))
    canvas.fill_rect(15, 16, 2, 1, (0, 235, 255))
    if int(t_sec * 6.0) % 2 == 0:
        canvas.set_pixel(15, 14, (255, 235, 80))

    # Control deck & joystick
    canvas.fill_rect(8, 19, 16, 3, (0, 215, 255))
    canvas.set_pixel(12, 18, (255, 40, 75))
    canvas.set_pixel(18, 20, (255, 220, 40))
    canvas.set_pixel(20, 20, (60, 255, 140))


# 7. Neon Laser Pyramid
def _render_laser_pyramid(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 4, 20))
    # Radiating magenta laser beams
    beam_shift = int(t_sec * 3.0) % 2
    for bx in (2, 9, 22, 29):
        if (bx + beam_shift) % 2 == 0:
            _draw_line(canvas, 16, 11, bx, 0, (255, 36, 165))
    canvas.fill_rect(0, 23, 32, 9, (18, 8, 36))
    canvas.fill_rect(0, 23, 32, 1, (255, 42, 185))

    # Floating wireframe pyramid
    bob = int(round(math.sin(t_sec * 3.0) * 1.5))
    apex = (16, 6 + bob)
    bl = (7, 20 + bob)
    br = (24, 20 + bob)
    mid = (16, 22 + bob)
    cyan = (0, 240, 255)
    _draw_line(canvas, apex[0], apex[1], bl[0], bl[1], cyan)
    _draw_line(canvas, apex[0], apex[1], br[0], br[1], cyan)
    _draw_line(canvas, apex[0], apex[1], mid[0], mid[1], (140, 250, 255))
    _draw_line(canvas, bl[0], bl[1], mid[0], mid[1], cyan)
    _draw_line(canvas, mid[0], mid[1], br[0], br[1], cyan)


# 8. Synthwave Night Highway
def _render_cyber_road(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 16, (10, 4, 28))
    # Neon city skyline silhouettes
    heights = (6, 9, 5, 11, 7, 10, 6, 8)
    for idx, h in enumerate(heights):
        x0 = idx * 4
        canvas.fill_rect(x0, 16 - h, 4, h, (22, 16, 46))
        if idx % 2 == 0:
            canvas.set_pixel(x0 + 1, 16 - h + 2, (0, 235, 255))
            canvas.set_pixel(x0 + 2, 16 - h + 4, (255, 42, 175))

    # Perspective road rushing forward
    canvas.fill_rect(0, 16, 32, 16, (14, 12, 26))
    _draw_line(canvas, 13, 16, 1, 31, (255, 42, 175))
    _draw_line(canvas, 18, 16, 30, 31, (255, 42, 175))
    dash = (t_sec * 4.0) % 1.0
    for i in range(4):
        f = (i + dash) / 4.0
        ry = 16 + int(round((f ** 1.5) * 15))
        if 16 <= ry < 31:
            canvas.fill_rect(15, ry, 2, 2, (255, 225, 45))


# 9. Vaporwave Checkerboard + Dolphin + Cyan Sun
def _render_vapor_sun(canvas: Any, t_sec: float) -> None:
    for y in range(20):
        canvas.fill_rect(0, y, 32, 1, _lerp((36, 12, 74), (24, 145, 185), y / 19.0))

    # Glowing pastel sun
    for py in range(4, 16):
        dy = py - 9.5
        for px in range(10, 22):
            dx = px - 15.5
            if dx * dx + dy * dy <= 34.0:
                canvas.set_pixel(px, py, (255, 115, 210) if dy > 0 else (0, 245, 245))

    # Scrolling teal/pink checkerboard floor
    shift = int(t_sec * 6.0) % 4
    for py in range(20, 32):
        row = (py - 20 + shift) // 2
        for px in range(0, 32, 4):
            alt = ((px // 4) + row) % 2 == 0
            col = (255, 125, 210) if alt else (45, 230, 225)
            canvas.fill_rect(px, py, 4, 1, col)

    # Leaping chrome-cyan dolphin arc
    arc_t = (t_sec * 0.85) % 1.0
    dx = int(4 + arc_t * 24)
    dy = int(18 - math.sin(arc_t * math.pi) * 11.0)
    canvas.fill_rect(dx - 2, dy, 5, 2, (220, 250, 255))
    canvas.set_pixel(dx, dy - 1, (0, 245, 255))


def render_scene(canvas: Any, scene_id: str, t_sec: float) -> bool:
    """Render one of the 9 80s Neon / Synthwave scenes. Returns True if handled."""
    sid = (scene_id or "").upper()
    if sid == "OUTRUN_SUN":
        _render_outrun_sun(canvas, t_sec)
    elif sid == "CASSETTE":
        _render_cassette(canvas, t_sec)
    elif sid == "BOOMBOX":
        _render_boombox(canvas, t_sec)
    elif sid == "NEON_PALMS":
        _render_neon_palms(canvas, t_sec)
    elif sid == "VINYL_SPIN":
        _render_vinyl_spin(canvas, t_sec)
    elif sid == "ARCADE_CAB":
        _render_arcade_cab(canvas, t_sec)
    elif sid == "LASER_PYRAMID":
        _render_laser_pyramid(canvas, t_sec)
    elif sid == "CYBER_ROAD":
        _render_cyber_road(canvas, t_sec)
    elif sid == "VAPOR_SUN":
        _render_vapor_sun(canvas, t_sec)
    else:
        return False
    return True
