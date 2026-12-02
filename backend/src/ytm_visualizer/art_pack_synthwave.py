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
    ("NEON_FLAMINGO", "Neon Flamingo", "FLAMINGO"),
    ("RETRO_TV", "Retro TV", "RETRO TV"),
    ("KITT_SCANNER", "K.I.T.T.", "K.I.T.T."),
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
        canvas.fill_rect(0, y, 32, 1, _lerp((44, 16, 118), (152, 26, 168), y / 17.0))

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
    canvas.fill_rect(0, 18, 32, 14, (0, 0, 0))
    canvas.fill_rect(0, 18, 32, 1, (255, 40, 195))
    scroll = t_sec * 1.6 % 1.0
    for i in range(5):
        f = ((i + scroll) / 5.0) ** 1.6
        ry = 18 + int(round(f * 13))
        if 18 <= ry < 32:
            canvas.fill_rect(0, ry, 32, 1, (195, 35, 165))
    for rx in (-18, -9, 0, 9, 18):
        _draw_line(canvas, 16 + int(rx * 0.25), 18, 16 + rx, 31, (0, 215, 255))


# 2. Retro Neon Cassette Tape (high-contrast bright silver/cream shell on pure black)
def _render_cassette(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Bright metallic silver/cream cassette body with notched corners
    canvas.fill_rect(2, 5, 28, 22, (205, 215, 235))
    canvas.fill_rect(3, 6, 26, 20, (148, 162, 190))
    for cx, cy in ((2, 5), (29, 5), (2, 26), (29, 26)):
        canvas.set_pixel(cx, cy, (0, 0, 0))
    for sx, sy in ((4, 7), (27, 7), (4, 24), (27, 24)):
        canvas.set_pixel(sx, sy, (0, 0, 0))

    # Vibrant 80s striped retro label
    canvas.fill_rect(5, 7, 22, 2, (0, 235, 255))
    canvas.fill_rect(5, 9, 22, 2, (255, 238, 200))
    canvas.fill_rect(5, 11, 22, 1, (255, 42, 165))
    canvas.fill_rect(5, 12, 22, 7, (255, 145, 32))

    # Wide pure-black center tape window + twin spinning spoked reels
    canvas.fill_rect(7, 12, 18, 7, (0, 0, 0))
    canvas.fill_rect(6, 12, 1, 7, (235, 245, 255))
    canvas.fill_rect(25, 12, 1, 7, (235, 245, 255))

    spoke_step = int(t_sec * 8.0) % 4
    spoke_a = ((0, -1), (1, 0), (0, 1), (-1, 0))[spoke_step]
    spoke_b = ((0, 1), (-1, 0), (0, -1), (1, 0))[spoke_step]
    for rx in (10, 21):
        # Warm copper magnetic tape ring around hub
        canvas.fill_rect(rx - 3, 13, 7, 5, (165, 82, 24))
        canvas.fill_rect(rx - 1, 14, 3, 3, (245, 250, 255))
        canvas.set_pixel(rx, 15, (0, 0, 0))
        canvas.set_pixel(rx + spoke_a[0], 15 + spoke_a[1], (255, 42, 165))
        canvas.set_pixel(rx + spoke_b[0], 15 + spoke_b[1], (0, 235, 255))

    # Moving copper/amber tape dashes visible inside center bridge
    dash_shift = int(t_sec * 10.0) % 3
    for tx in range(14, 18):
        col = (255, 175, 65) if (tx + dash_shift) % 2 == 0 else (165, 82, 24)
        canvas.set_pixel(tx, 15, col)

    # Iconic protruding bright-silver bottom trapezoid head-block + capstan holes
    canvas.fill_rect(7, 21, 18, 1, (225, 235, 250))
    canvas.fill_rect(6, 22, 20, 5, (195, 208, 230))
    canvas.fill_rect(7, 22, 18, 4, (130, 142, 168))
    for hx in (9, 13, 18, 22):
        canvas.fill_rect(hx, 23, 2, 2, (0, 0, 0))


# 3. 80s Boombox with Pulsing Woofers + VU Meter
def _render_boombox(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Top carrying handle
    canvas.fill_rect(8, 7, 16, 2, (205, 218, 240))
    canvas.fill_rect(8, 9, 2, 2, (165, 180, 205))
    canvas.fill_rect(22, 9, 2, 2, (165, 180, 205))

    # Iconic bright chrome/silver 80s chassis
    canvas.fill_rect(2, 11, 28, 15, (175, 188, 212))
    canvas.fill_rect(3, 12, 26, 13, (120, 134, 160))

    beat = 0.5 + 0.5 * math.sin(t_sec * 8.0)
    ring_col = (0, 235, 255) if beat > 0.5 else (255, 40, 165)
    # Dual speakers pulsing
    for sx in (7, 24):
        canvas.fill_rect(sx - 3, 15, 7, 7, (0, 0, 0))
        r = 3 if beat > 0.45 else 2
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if abs(dx) == r or abs(dy) == r:
                    canvas.set_pixel(sx + dx, 18 + dy, ring_col)
        canvas.fill_rect(sx - 1, 17, 3, 3, (255, 215, 65))

    # Center tape deck + bouncing VU meter bars
    canvas.fill_rect(12, 13, 8, 5, (0, 0, 0))
    for i in range(4):
        h = 1 + int((0.5 + 0.5 * math.sin(t_sec * 10.0 + i * 1.1)) * 4)
        bx = 12 + i * 2
        canvas.fill_rect(bx, 24 - h, 1, h, (45, 245, 140) if h < 4 else (255, 45, 145))


# 4. Neon Palm Trees Sunset
def _render_neon_palms(canvas: Any, t_sec: float) -> None:
    for y in range(22):
        canvas.fill_rect(0, y, 32, 1, _lerp((88, 22, 148), (255, 92, 52), y / 21.0))
    canvas.fill_rect(11, 12, 10, 10, (255, 225, 65))

    # Shimmering cyan neon water below
    canvas.fill_rect(0, 22, 32, 10, (22, 58, 148))
    for y in range(22, 32, 2):
        shift = int(math.sin(t_sec * 4.0 + y) * 2.0)
        canvas.fill_rect(10 + shift, y, 12, 1, (0, 235, 255) if y % 4 == 0 else (255, 65, 175))

    # Crisp black silhouetted swaying twin palm trees against bright sky
    sway = int(round(math.sin(t_sec * 2.0)))
    for tx, top_y in ((7, 9), (24, 11)):
        _draw_line(canvas, tx, 24, tx + sway, top_y, (0, 0, 0))
        cx, cy = tx + sway, top_y
        for fx, fy in ((-5, 1), (-3, -2), (3, -2), (5, 1), (-4, 3), (4, 3)):
            _draw_line(canvas, cx, cy, cx + fx, cy + fy, (0, 0, 0))


# 5. Spinning Vinyl Record on Warm Wood + Chrome Turntable Plinth
def _render_vinyl_spin(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Bright silver rim & warm walnut turntable deck so black vinyl pops cleanly
    canvas.fill_rect(1, 1, 30, 30, (185, 198, 220))
    canvas.fill_rect(2, 2, 28, 28, (152, 86, 34))
    for wy in range(4, 29, 4):
        canvas.fill_rect(2, wy, 28, 1, (178, 106, 46))
    # Pitch slider + glowing green strobe LED
    canvas.fill_rect(3, 25, 4, 2, (205, 215, 235))
    canvas.set_pixel(4, 28, (55, 255, 115))

    cx, cy = 13.5, 16.0
    ang = t_sec * 3.8
    for py in range(4, 29):
        dy = py - cy
        for px in range(2, 26):
            dx = px - cx
            r = math.sqrt(dx * dx + dy * dy)
            if r <= 12.0:
                if r > 10.7:
                    # Chrome platter rim with animated stroboscope dots
                    pa = math.atan2(dy, dx) + ang
                    tick = int(pa * 6.0) % 2 == 0
                    canvas.set_pixel(px, py, (240, 245, 255) if tick else (155, 165, 185))
                elif r <= 4.3:
                    # Vivid hot-pink center label with rotating yellow indicator wedge
                    pa = (math.atan2(dy, dx) - ang) % (2.0 * math.pi)
                    if r <= 1.2:
                        canvas.set_pixel(px, py, (245, 250, 255))
                    elif pa < 0.65 and r >= 1.8:
                        canvas.set_pixel(px, py, (255, 230, 55))
                    else:
                        canvas.set_pixel(px, py, (255, 36, 158))
                else:
                    # Pure black vinyl grooves with rotating diagonal cyan-silver light sheen
                    pa = (math.atan2(dy, dx) - ang) % math.pi
                    if pa < 0.34 or pa > math.pi - 0.34:
                        canvas.set_pixel(px, py, (120, 235, 255) if r < 7.6 else (180, 245, 255))
                    else:
                        canvas.set_pixel(px, py, (0, 0, 0))

    # Bold chrome tonearm + glowing cyan cartridge stylus
    canvas.fill_rect(25, 3, 5, 5, (200, 212, 232))
    canvas.fill_rect(26, 4, 3, 3, (130, 145, 170))
    canvas.set_pixel(27, 5, (0, 0, 0))
    _draw_line(canvas, 27, 7, 22, 17, (225, 235, 248))
    _draw_line(canvas, 28, 7, 23, 17, (175, 190, 215))
    canvas.fill_rect(20, 17, 3, 2, (0, 245, 255))


# 6. Glowing 80s Arcade Cabinet
def _render_arcade_cab(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Neon side trim cabinet body (bright royal arcade blue inside)
    canvas.fill_rect(7, 3, 18, 28, (255, 38, 160))
    canvas.fill_rect(8, 4, 16, 27, (48, 92, 205))
    # Glowing marquee
    marq_col = (0, 235, 255) if int(t_sec * 4.0) % 2 == 0 else (255, 220, 45)
    canvas.fill_rect(9, 4, 14, 3, marq_col)
    canvas.fill_rect(10, 5, 12, 1, (255, 255, 255))

    # CRT screen with mini animated invader dot
    canvas.fill_rect(10, 9, 12, 9, (0, 0, 0))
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


# 7. Miami Vice Neon Tube Flamingo
def _render_neon_flamingo(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    phase = t_sec % 4.6
    dim = 0.62 if (4.38 <= phase <= 4.46 or 4.50 <= phase <= 4.56) else 1.0
    pink = (_c8(255 * dim), _c8(38 * dim), _c8(168 * dim))
    mid = (_c8(255 * dim), _c8(120 * dim), _c8(205 * dim))
    core = (_c8(255 * dim), _c8(210 * dim), _c8(240 * dim))

    bob = 1 if math.sin(t_sec * 2.2) > 0.3 else 0

    # Shimmering cyan water ripples at base
    for row, ry in enumerate((27, 29, 31)):
        shift = int(round(math.sin(t_sec * 3.0 + row * 1.4) * 2.0))
        w = 18 - row * 4
        x0 = 7 + row * 2 + shift
        canvas.fill_rect(max(0, x0), ry, w, 1, (0, 235, 255) if row == 0 else (40, 185, 220))
    canvas.fill_rect(14, 28, 3, 1, (_c8(255 * dim), _c8(60 * dim), _c8(170 * dim)))

    # Standing straight leg + tucked bent leg
    canvas.fill_rect(15, 18 + bob, 2, 9 - bob, pink)
    canvas.set_pixel(15, 19 + bob, core)
    _draw_line(canvas, 14, 18 + bob, 11, 21 + bob, pink)
    _draw_line(canvas, 11, 21 + bob, 14, 22 + bob, mid)

    # Plump curved body + glowing inner neon tube
    canvas.fill_rect(10, 13 + bob, 11, 5, pink)
    canvas.fill_rect(11, 12 + bob, 9, 6, pink)
    canvas.fill_rect(12, 13 + bob, 7, 4, mid)
    canvas.fill_rect(13, 14 + bob, 5, 2, core)
    canvas.fill_rect(8, 13 + bob, 3, 2, pink)

    # Graceful S-curved neck + head + yellow hooked beak + cyan eye
    _draw_line(canvas, 19, 13 + bob, 21, 10 + bob, pink)
    _draw_line(canvas, 21, 10 + bob, 19, 7 + bob, pink)
    canvas.set_pixel(20, 10 + bob, core)
    canvas.set_pixel(19, 8 + bob, core)
    canvas.fill_rect(18, 4 + bob, 4, 3, pink)
    canvas.fill_rect(19, 5 + bob, 2, 1, core)
    canvas.set_pixel(21, 5 + bob, (0, 245, 255))
    canvas.fill_rect(22, 5 + bob, 2, 2, (255, 215, 45))
    canvas.fill_rect(24, 6 + bob, 1, 2, (255, 130, 30))


# 8. Retro 80s CRT TV with SMPTE Color Bars & Glitch Static
def _render_retro_tv(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Chrome rabbit-ear antennas + glowing cyan ball tips
    _draw_line(canvas, 12, 6, 7, 1, (195, 210, 232))
    _draw_line(canvas, 16, 6, 21, 1, (195, 210, 232))
    canvas.fill_rect(6, 1, 2, 2, (0, 240, 255))
    canvas.fill_rect(21, 1, 2, 2, (0, 240, 255))

    # Brushed-silver 80s TV cabinet + feet
    canvas.fill_rect(2, 7, 28, 21, (215, 225, 240))
    canvas.fill_rect(3, 8, 26, 19, (150, 165, 190))
    canvas.fill_rect(5, 28, 3, 2, (125, 138, 160))
    canvas.fill_rect(24, 28, 3, 2, (125, 138, 160))

    # Right control panel: two tuning dials, speaker grille, green power LED
    for dy in (10, 14):
        canvas.fill_rect(24, dy, 3, 3, (240, 245, 255))
        canvas.set_pixel(25, dy + 1, (45, 55, 75))
    for sy in (19, 21, 23):
        canvas.fill_rect(24, sy, 4, 1, (0, 0, 0))
    canvas.set_pixel(27, 25, (55, 255, 120))

    # Pure-black CRT bezel
    canvas.fill_rect(4, 9, 19, 17, (0, 0, 0))

    # CRT screen (x=5..21, y=10..24): periodic static burst else SMPTE bars
    is_static = (t_sec % 4.5) > 3.85
    if is_static:
        tick = int(t_sec * 30.0)
        for py in range(10, 25):
            for px in range(5, 22):
                h = ((px * 73 + py * 139 + tick * 29) & 7)
                if h == 0:
                    canvas.set_pixel(px, py, (0, 235, 255))
                elif h == 1:
                    canvas.set_pixel(px, py, (255, 45, 185))
                elif h < 5:
                    v = 110 + h * 35
                    canvas.set_pixel(px, py, (v, v, v))
    else:
        bars = (
            (240, 240, 240),
            (255, 225, 35),
            (0, 235, 255),
            (45, 240, 95),
            (255, 40, 210),
            (255, 35, 45),
            (35, 95, 255),
        )
        scan_y = 10 + int(t_sec * 11.0) % 15
        for px in range(5, 22):
            bi = min(6, ((px - 5) * 7) // 17)
            top_col = bars[bi]
            bot_col = bars[6 - bi]
            for py in range(10, 21):
                col = top_col
                if py == scan_y:
                    col = (_c8(col[0] * 0.7 + 75), _c8(col[1] * 0.7 + 75), _c8(col[2] * 0.7 + 75))
                canvas.set_pixel(px, py, col)
            for py in range(21, 25):
                col = bot_col if py != 21 else (0, 0, 0)
                if py == scan_y and py != 21:
                    col = (255, 255, 255)
                canvas.set_pixel(px, py, col)


# 9. Knight Rider K.I.T.T. Sweeping Red Larson Scanner
def _render_kitt_scanner(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    # Night stars
    for sx, sy in ((3, 2), (10, 4), (21, 2), (28, 5), (6, 6), (25, 3)):
        canvas.set_pixel(sx, sy, (160, 185, 235))

    # Neon highway edge dashes at bottom corners
    dash = int(t_sec * 8.0) % 4
    for rx in range(0, 5):
        if (rx + dash) % 2 == 0:
            canvas.set_pixel(rx, 29, (0, 235, 255))
            canvas.set_pixel(31 - rx, 29, (255, 42, 175))

    # High-contrast silver/chrome Trans Am front silhouette so every body line reads on LEDs
    canvas.fill_rect(9, 7, 14, 1, (205, 220, 245))
    canvas.fill_rect(8, 8, 16, 4, (125, 142, 170))
    # Tinted blue windshield + side mirrors
    canvas.fill_rect(10, 8, 12, 3, (75, 148, 225))
    canvas.fill_rect(11, 9, 4, 1, (165, 220, 255))
    canvas.fill_rect(5, 11, 2, 2, (185, 200, 225))
    canvas.fill_rect(25, 11, 2, 2, (185, 200, 225))

    # Sculpted hood wedge & wide fenders
    canvas.fill_rect(4, 12, 24, 3, (175, 190, 215))
    canvas.fill_rect(3, 14, 26, 9, (115, 130, 155))
    canvas.fill_rect(3, 14, 26, 1, (215, 225, 245))
    canvas.fill_rect(15, 12, 2, 3, (235, 242, 255))

    # Bright dual headlights & amber corner markers
    canvas.fill_rect(4, 15, 3, 2, (255, 245, 175))
    canvas.fill_rect(25, 15, 3, 2, (255, 245, 175))
    canvas.set_pixel(4, 17, (255, 140, 25))
    canvas.set_pixel(27, 17, (255, 140, 25))

    # Chrome lower bumper, chin spoiler & tires
    canvas.fill_rect(3, 22, 26, 2, (195, 210, 232))
    canvas.fill_rect(5, 24, 22, 1, (140, 155, 180))
    canvas.fill_rect(3, 24, 4, 4, (95, 108, 128))
    canvas.fill_rect(25, 24, 4, 4, (95, 108, 128))

    # Recessed pure-black nose slot + sweeping red Larson scanner
    canvas.fill_rect(8, 15, 16, 5, (0, 0, 0))
    canvas.fill_rect(9, 15, 14, 1, (230, 240, 255))
    phase = t_sec * 3.4
    pos = 9.0 + (0.5 - 0.5 * math.cos(phase)) * 13.0
    vel = math.sin(phase)
    trail_dir = -1.0 if vel >= 0.0 else 1.0
    for sx in range(9, 23):
        dist = abs(sx - pos)
        ahead = (sx - pos) * trail_dir
        if dist < 0.75:
            canvas.fill_rect(sx, 16, 1, 3, (255, 35, 35))
            canvas.set_pixel(sx, 17, (255, 230, 200))
        elif 0.0 < ahead <= 4.2:
            fade = max(0.0, 1.0 - ahead / 4.4)
            col = (_c8(255 * fade), _c8(22 * fade), _c8(12 * fade))
            canvas.fill_rect(sx, 16, 1, 3, col)
        elif dist < 1.6:
            canvas.fill_rect(sx, 17, 1, 2, (165, 14, 14))

    # Subtle red road glow underneath scanner
    rx = int(round(pos))
    canvas.fill_rect(max(7, rx - 1), 27, 3, 2, (165, 16, 16))
    canvas.set_pixel(rx, 28, (240, 35, 25))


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
    elif sid == "NEON_FLAMINGO":
        _render_neon_flamingo(canvas, t_sec)
    elif sid == "RETRO_TV":
        _render_retro_tv(canvas, t_sec)
    elif sid == "KITT_SCANNER":
        _render_kitt_scanner(canvas, t_sec)
    else:
        return False
    return True
