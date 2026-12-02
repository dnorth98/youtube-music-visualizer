"""8-Bit Sci-Fi & Movies 32x32 animated pixel art pack (9 scenes)."""

from __future__ import annotations

import math
from typing import Any

SCENES: tuple[tuple[str, str, str], ...] = (
    ("LIGHTSABER", "Lightsaber", "SABER"),
    ("DELOREAN", "DeLorean", "DELOREAN"),
    ("GHOSTBUSTERS", "Ghostbusters", "GHOST"),
    ("MATRIX_RAIN", "Matrix Rain", "MATRIX"),
    ("TRON_CYCLES", "TRON Cycles", "TRON"),
    ("ET_MOON", "E.T. Moon", "ET MOON"),
    ("TREX_STORM", "T-Rex Storm", "T-REX"),
    ("JAWS_WAVE", "Jaws Wave", "JAWS"),
    ("HAL_9000", "HAL 9000", "HAL 9000"),
)


def _c8(val: float) -> int:
    return max(0, min(255, int(val)))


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


# 1. Crossed Lightsabers Clashing
def _render_lightsaber(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    for i in range(14):
        sx = (i * 11 + 3) % 30 + 1
        sy = (i * 7 + 5) % 30 + 1
        br = 145 + (100 if int(t_sec * 4 + i) % 3 == 0 else 0)
        canvas.set_pixel(sx, sy, (br, br, min(255, br + 20)))

    # Hilts
    _draw_line(canvas, 4, 27, 8, 23, (185, 200, 225))
    _draw_line(canvas, 27, 27, 23, 23, (170, 182, 205))

    # Blue blade (bottom-left -> top-right) glow + white core
    for ox in (-1, 1):
        _draw_line(canvas, 9 + ox, 22, 26 + ox, 5, (0, 115, 255))
    _draw_line(canvas, 9, 22, 26, 5, (215, 245, 255))

    # Red blade (bottom-right -> top-left) glow + white core
    for ox in (-1, 1):
        _draw_line(canvas, 22 + ox, 22, 5 + ox, 5, (255, 18, 42))
    _draw_line(canvas, 22, 22, 5, 5, (255, 225, 230))

    # Clash spark burst at (16, 15)
    flicker = 1 if int(t_sec * 16.0) % 2 == 0 else 0
    canvas.fill_rect(14, 13, 4, 4, (255, 255, 220))
    for sx, sy in ((-3, -1), (3, 1), (-2, 3), (2, -3), (0, -4 + flicker), (0, 4 - flicker)):
        canvas.set_pixel(16 + sx, 15 + sy, (255, 230, 80))


# 2. Back to the Future DeLorean + Fire Trails
def _render_delorean(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (14, 36, 118))
    # Starfield streaks + high-contrast road
    for i in range(6):
        sx = 31 - int((t_sec * 30.0 + i * 6.0) % 32)
        canvas.fill_rect(sx, 3 + i * 3, 2, 1, (165, 215, 255))
    canvas.fill_rect(0, 23, 32, 9, (74, 86, 120))
    canvas.fill_rect(0, 23, 32, 1, (0, 215, 255))

    # Blazing 88mph fire trails behind tires
    for x in range(0, 11):
        flicker = (x + int(t_sec * 18.0)) % 3
        canvas.fill_rect(x, 22, 1, 2, (255, 110, 15) if flicker else (255, 230, 45))
        canvas.fill_rect(x, 25, 1, 1, (255, 65, 10))

    bob = int(round(math.sin(t_sec * 12.0)))
    dx, dy = 11, 14 + bob
    # Gullwing DeLorean silver silhouette
    canvas.fill_rect(dx + 3, dy, 9, 3, (185, 200, 225))
    canvas.fill_rect(dx + 5, dy + 1, 5, 2, (85, 225, 255))  # windshield/flux glow
    canvas.fill_rect(dx, dy + 3, 17, 4, (205, 220, 240))
    canvas.fill_rect(dx, dy + 4, 2, 2, (255, 32, 42))        # red tail lights
    canvas.fill_rect(dx + 15, dy + 4, 2, 1, (235, 250, 255)) # headlights
    # Wheels with cyan flux glow
    canvas.fill_rect(dx + 2, dy + 7, 4, 3, (0, 0, 0))
    canvas.fill_rect(dx + 11, dy + 7, 4, 3, (0, 0, 0))
    canvas.set_pixel(dx + 4, dy + 8, (0, 245, 255))
    canvas.set_pixel(dx + 13, dy + 8, (0, 245, 255))

    # Electric lightning arc over flux roof
    if int(t_sec * 9.0) % 3 == 0:
        _draw_line(canvas, dx + 2, dy - 3, dx + 8, dy, (110, 245, 255))


# 3. Ghostbusters Proton Stream + Slimer
def _render_ghostbusters(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (24, 20, 96))

    # Bouncing glowing green Slimer on right
    gx = 21 + int(round(math.sin(t_sec * 2.5) * 3.0))
    gy = 10 + int(round(math.cos(t_sec * 3.8) * 4.0))
    canvas.fill_rect(gx - 3, gy - 2, 7, 7, (38, 235, 85))
    canvas.fill_rect(gx - 2, gy - 3, 5, 9, (68, 255, 110))
    canvas.set_pixel(gx - 1, gy - 1, (255, 255, 255))
    canvas.set_pixel(gx + 1, gy - 1, (255, 255, 255))
    canvas.fill_rect(gx - 2, gy + 2, 4, 2, (220, 35, 65))  # mouth

    # Proton wand in bottom-left
    canvas.fill_rect(1, 25, 5, 4, (170, 185, 210))
    canvas.fill_rect(5, 24, 2, 2, (255, 70, 35))

    # Wiggly crackling proton beam (orange + electric blue)
    for step in range(1, 18):
        p = step / 17.0
        bx = int(round(6 + (gx - 6) * p))
        wiggle = int(round(math.sin(t_sec * 18.0 - step * 0.7) * 2.0 * math.sin(p * math.pi)))
        by = int(round(24 + (gy - 24) * p + wiggle))
        if 0 <= bx < 32 and 0 <= by < 32:
            canvas.set_pixel(bx, by, (255, 155, 25))
            if by + 1 < 32 and (step + int(t_sec * 15)) % 2 == 0:
                canvas.set_pixel(bx, by + 1, (70, 210, 255))


# 4. Matrix Digital Rain
def _render_matrix_rain(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    for col in range(0, 32, 2):
        speed = 7.0 + ((col * 5) % 9)
        offset = (col * 11) % 37
        head_y = int(t_sec * speed + offset) % 42
        trail_len = 8 + (col % 6)
        for dy in range(trail_len):
            py = head_y - dy
            if 0 <= py < 32:
                if dy == 0:
                    color = (225, 255, 225)
                else:
                    fade = 1.0 - (dy / trail_len)
                    color = (0, _c8(65 + 185 * fade), _c8(18 + 55 * fade))
                canvas.set_pixel(col, py, color)


# 5. TRON Light Cycles
def _render_tron_cycles(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Crisp glowing blue TRON cyber grid
    for i in range(0, 32, 4):
        canvas.fill_rect(i, 0, 1, 32, (24, 96, 185))
        canvas.fill_rect(0, i, 32, 1, (24, 96, 185))

    # Cyan light cycle ribbon path (horizontal sweep + 90-deg turns)
    prog = (t_sec * 16.0) % 32.0
    cx = int(prog)
    cy = 10 if cx < 18 else 18
    canvas.fill_rect(0, 10, min(18, cx + 1), 1, (0, 210, 255))
    if cx >= 18:
        canvas.fill_rect(18, 10, 1, 9, (0, 210, 255))
        canvas.fill_rect(18, 18, cx - 17, 1, (0, 210, 255))
    canvas.fill_rect(max(0, cx - 1), cy - 1, 3, 2, (215, 250, 255))

    # Orange light cycle coming opposite direction
    ox = 31 - int((t_sec * 14.0 + 8.0) % 32.0)
    oy = 24 if ox > 12 else 14
    canvas.fill_rect(max(12, ox), 24, 32 - max(12, ox), 1, (255, 115, 18))
    if ox <= 12:
        canvas.fill_rect(12, 14, 1, 11, (255, 115, 18))
        canvas.fill_rect(ox, 14, 13 - ox, 1, (255, 115, 18))
    canvas.fill_rect(max(0, ox - 1), oy - 1, 3, 2, (255, 240, 175))


# 6. E.T. Bike Across Full Moon
def _render_et_moon(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (14, 38, 124))
    # Twinkling sky stars
    for i in range(10):
        canvas.set_pixel((i * 7 + 2) % 30 + 1, (i * 5 + 1) % 16 + 1, (190, 215, 255))

    # Pine tree horizon along bottom
    canvas.fill_rect(0, 27, 32, 5, (18, 118, 56))
    for x in range(1, 31, 4):
        canvas.fill_rect(x, 24, 2, 3, (32, 160, 74))
        canvas.set_pixel(x, 23, (52, 195, 88))

    # Huge luminous full moon at (16, 13)
    for py in range(2, 25):
        dy = py - 13.0
        for px in range(5, 28):
            dx = px - 16.0
            r = math.sqrt(dx * dx + dy * dy)
            if r <= 10.5:
                shade = 245 if (px + py) % 7 != 0 else 215
                canvas.set_pixel(px, py, (shade, shade - 8, shade - 35))

    # Crisp black flying bicycle + E.T. silhouette across luminous moon
    bx = int((t_sec * 8.0) % 38) - 5
    by = 11 + int(round(math.sin(t_sec * 2.2) * 1.5))
    sil = (0, 0, 0)
    for wx, wy in ((bx, by + 3), (bx + 6, by + 3)):
        canvas.fill_rect(wx, wy, 3, 3, sil)
    canvas.fill_rect(bx + 1, by + 2, 6, 1, sil)
    canvas.fill_rect(bx + 3, by - 1, 2, 3, sil)  # rider
    canvas.fill_rect(bx + 6, by, 2, 2, sil)      # front basket + E.T.


# 7. T-Rex in Lightning Rainstorm
def _render_trex_storm(canvas: Any, t_sec: float) -> None:
    flash = (t_sec % 3.0) < 0.28
    sky = (145, 200, 255) if flash else (28, 58, 128)
    canvas.fill_rect(0, 0, 32, 32, sky)
    canvas.fill_rect(0, 27, 32, 2, (38, 158, 54))
    canvas.fill_rect(0, 29, 32, 3, (138, 78, 34))

    # Jagged lightning bolt during storm flash
    if flash:
        _draw_line(canvas, 24, 0, 20, 9, (220, 248, 255))
        _draw_line(canvas, 20, 9, 25, 16, (255, 255, 255))
        _draw_line(canvas, 25, 16, 22, 25, (200, 245, 255))
    else:
        for r in range(8):
            rx = (r * 5 + int(t_sec * 4)) % 31
            ry = int(t_sec * 22 + r * 5) % 27
            canvas.set_pixel(rx, ry, (115, 198, 255))

    # Vibrant green T-Rex (or stark pure-black silhouette during lightning flash)
    dino_col = (0, 0, 0) if flash else (72, 215, 70)
    belly_col = (0, 0, 0) if flash else (138, 245, 95)
    shade_col = (0, 0, 0) if flash else (32, 138, 48)
    roar = 1 if int(t_sec * 3.0) % 2 == 0 else 0

    canvas.fill_rect(10, 7, 10, 6, dino_col)           # head
    canvas.fill_rect(10, 7, 9, 1, belly_col)           # brow highlight
    canvas.fill_rect(14, 13 + roar, 6, 2, dino_col)    # lower jaw
    canvas.fill_rect(14, 12, 5, 1, (225, 32, 42))      # roaring mouth interior
    for tx in (15, 17, 19):
        canvas.set_pixel(tx, 12, (255, 255, 255))      # teeth
    canvas.fill_rect(8, 13, 6, 10, dino_col)           # torso
    canvas.fill_rect(12, 15, 2, 6, belly_col)          # lighter belly
    canvas.fill_rect(14, 16, 2, 2, shade_col)          # tiny T-Rex arm
    canvas.fill_rect(2, 18, 6, 4, dino_col)            # tail
    canvas.fill_rect(0, 19, 2, 2, shade_col)
    canvas.fill_rect(9, 23, 2, 5, dino_col)            # legs
    canvas.fill_rect(12, 23, 2, 5, dino_col)
    canvas.set_pixel(15, 9, (255, 215, 30))            # glowing amber eye


# 8. Jaws Shark Fin in Moonlit Waves
def _render_jaws_wave(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (14, 38, 118))
    # Crescent moon
    canvas.fill_rect(24, 3, 5, 5, (255, 245, 195))
    canvas.fill_rect(26, 3, 4, 4, (14, 38, 118))

    # High-contrast shark fin gliding left-to-right across water surface
    fx = int((t_sec * 10.0) % 40) - 5
    fy = 15 + int(round(math.sin(t_sec * 4.0) * 1.0))
    canvas.fill_rect(fx, fy - 4, 2, 5, (158, 178, 205))
    canvas.set_pixel(fx + 1, fy - 4, (225, 242, 255))
    canvas.fill_rect(fx - 1, fy - 1, 4, 2, (128, 150, 180))
    canvas.set_pixel(fx - 2, fy + 1, (225, 245, 255))

    # Rolling ocean & bright foam crests
    for x in range(32):
        wy = 17 + int(round(math.sin(t_sec * 4.2 + x * 0.45) * 1.5))
        canvas.fill_rect(x, wy, 1, 32 - wy, (18, 112, 218))
        canvas.set_pixel(x, wy, (150, 240, 255))
        if (x + int(t_sec * 6)) % 5 == 0:
            canvas.set_pixel(x, wy + 4, (68, 180, 255))


# 9. HAL 9000 Optical Console Eye
def _render_hal_9000(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Brushed bright-silver metallic outer console frame
    canvas.fill_rect(4, 1, 24, 30, (185, 195, 210))
    canvas.fill_rect(5, 2, 22, 28, (115, 125, 145))
    canvas.fill_rect(6, 3, 20, 26, (0, 0, 0))
    for bx, by in ((5, 2), (26, 2), (5, 29), (26, 29)):
        canvas.set_pixel(bx, by, (235, 240, 250))

    # Iconic top HAL 9000 blue + silver nameplate bar
    canvas.fill_rect(7, 4, 9, 3, (25, 115, 235))
    canvas.fill_rect(16, 4, 9, 3, (210, 220, 235))
    for lx in (8, 10, 12, 14):
        canvas.set_pixel(lx, 5, (235, 245, 255))
    for rx in (17, 19, 21, 23):
        canvas.set_pixel(rx, 5, (25, 45, 85))

    # Center optical eye with chrome lens bezel + pulsing crimson iris
    cx, cy = 15.5, 15.5
    pulse = 0.72 + 0.28 * math.sin(t_sec * 2.6)
    for py in range(8, 24):
        dy = py - cy
        for px in range(8, 24):
            dx = px - cx
            r = math.sqrt(dx * dx + dy * dy)
            if 5.8 <= r <= 7.6:
                col = (240, 248, 255) if (dx + dy) < -3.0 else ((130, 140, 160) if (dx + dy) > 3.5 else (195, 205, 220))
                canvas.set_pixel(px, py, col)
            elif r <= 4.7:
                if r <= 1.35:
                    canvas.set_pixel(px, py, (255, _c8(215 * pulse), _c8(95 * pulse)))
                elif r <= 3.0:
                    canvas.set_pixel(px, py, (_c8(255 * pulse), _c8(42 * pulse), 10))
                else:
                    canvas.set_pixel(px, py, (_c8(185 * pulse), 8, 8))

    # Crisp glass reflection glint on top-left of lens
    canvas.set_pixel(12, 12, (255, 255, 255))
    canvas.set_pixel(13, 12, (195, 225, 255))
    canvas.set_pixel(12, 13, (195, 225, 255))

    # Bottom silver speaker grille dot-matrix
    for sy in (25, 27):
        for sx in range(8, 24, 2):
            canvas.set_pixel(sx + (sy & 1), sy, (165, 175, 195))


def render_scene(canvas: Any, scene_id: str, t_sec: float) -> bool:
    """Render one of the 9 Sci-Fi / Movie scenes. Returns True if handled."""
    sid = (scene_id or "").upper()
    if sid == "LIGHTSABER":
        _render_lightsaber(canvas, t_sec)
    elif sid == "DELOREAN":
        _render_delorean(canvas, t_sec)
    elif sid == "GHOSTBUSTERS":
        _render_ghostbusters(canvas, t_sec)
    elif sid == "MATRIX_RAIN":
        _render_matrix_rain(canvas, t_sec)
    elif sid == "TRON_CYCLES":
        _render_tron_cycles(canvas, t_sec)
    elif sid == "ET_MOON":
        _render_et_moon(canvas, t_sec)
    elif sid == "TREX_STORM":
        _render_trex_storm(canvas, t_sec)
    elif sid == "JAWS_WAVE":
        _render_jaws_wave(canvas, t_sec)
    elif sid == "HAL_9000":
        _render_hal_9000(canvas, t_sec)
    else:
        return False
    return True
