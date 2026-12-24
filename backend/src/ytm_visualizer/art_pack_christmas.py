"""Christmas 32x32 animated 8-bit pixel art pack (9 scenes)."""

from __future__ import annotations

import math
from typing import Any

SCENES: tuple[tuple[str, str, str], ...] = (
    ("STRING_LIGHTS", "String Lights", "LIGHTS"),
    ("COZY_HEARTH", "Cozy Hearth", "HEARTH"),
    ("SNOW_GLOBE", "Snow Globe", "GLOBE"),
    ("PIXEL_WREATH", "Pixel Wreath", "WREATH"),
    ("REINDEER_SLEIGH", "Reindeer Sleigh", "SLEIGH"),
    ("CANDY_CANE", "Candy Cane", "CANDY"),
    ("PINE_TREE", "Pine Tree", "TREE"),
    ("WINDOW_CANDLE", "Window Candle", "CANDLE"),
    ("PRESENT_TRAIN", "Present Train", "TRAIN"),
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


def _set_px(canvas: Any, x: int, y: int, col: tuple[int, int, int]) -> None:
    if 0 <= x < 32 and 0 <= y < 32:
        canvas.set_pixel(x, y, col)


# 1. Tangled String Lights & Blinking Bulbs
def _render_string_lights(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))
    for sx, sy in ((3, 25), (27, 23), (8, 29), (22, 27)):
        canvas.set_pixel(sx, sy, (75, 90, 135))

    # Top sagging garland cord + lower swagged loop
    wire_main = (22, 118, 34)
    wire_dark = (14, 72, 22)
    for x in range(32):
        # Top garland: y=3 at edges -> y=9 in center
        norm = (x - 15.5) / 15.5
        y_top = int(round(9.0 - 6.0 * (norm * norm)))
        _set_px(canvas, x, y_top, wire_main)
        if x % 2 == 0:
            _set_px(canvas, x, y_top - 1, wire_dark)

        # Lower tangled swag loop: y=14 at edges -> y=19 in center
        y_low = int(round(19.0 - 5.0 * (norm * norm)))
        _set_px(canvas, x, y_low, wire_main)

    bulb_colors = (
        (255, 22, 28),    # Red
        (255, 220, 130),  # Warm-White
        (24, 235, 64),    # Green
        (55, 195, 255),   # Ice-Blue
    )
    phase = int(t_sec * 3.0) % 4

    # Bulbs along top garland and lower swag
    bulbs: list[tuple[int, int, int]] = []
    for i, bx in enumerate((2, 6, 10, 14, 18, 22, 26, 30)):
        norm = (bx - 15.5) / 15.5
        by = int(round(9.0 - 6.0 * (norm * norm))) + 2
        bulbs.append((bx, by, i % 4))
    for i, bx in enumerate((4, 9, 14, 20, 25, 29)):
        norm = (bx - 15.5) / 15.5
        by = int(round(19.0 - 5.0 * (norm * norm))) + 2
        bulbs.append((bx, by, (i + 2) % 4))

    for bx, by, c_idx in bulbs:
        base_col = bulb_colors[c_idx]
        lit = c_idx == phase
        _set_px(canvas, bx, by - 1, (115, 125, 138))  # socket
        if lit:
            halo = (_c8(base_col[0] * 0.35), _c8(base_col[1] * 0.35), _c8(base_col[2] * 0.35))
            for hx, hy in ((bx - 1, by), (bx + 1, by), (bx, by + 2)):
                _set_px(canvas, hx, hy, halo)
            _set_px(canvas, bx, by, base_col)
            _set_px(canvas, bx, by + 1, _lerp(base_col, (255, 255, 255), 0.45))
        else:
            dim = (_c8(base_col[0] * 0.45), _c8(base_col[1] * 0.45), _c8(base_col[2] * 0.45))
            _set_px(canvas, bx, by, dim)
            _set_px(canvas, bx, by + 1, dim)

    # Loose dangling bulb occasionally swinging +-1px
    swing_cyc = t_sec % 2.4
    dx = 0
    if swing_cyc < 0.75:
        step = int(swing_cyc * 8.0) % 4
        dx = (-1, 0, 1, 0)[step]
    for cy in range(19, 24):
        _set_px(canvas, 16 + (dx if cy >= 21 else 0), cy, wire_main)
    lx = 16 + dx
    _set_px(canvas, lx, 24, (115, 125, 138))
    l_col = bulb_colors[(phase + 1) % 4]
    _set_px(canvas, lx, 25, l_col)
    _set_px(canvas, lx, 26, _lerp(l_col, (255, 255, 255), 0.4))


# 2. Cozy Hearth & Stockings
def _render_cozy_hearth(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 11, (12, 10, 18))

    # Three tiny stockings pinned along top edge
    stockings = (
        (4, (205, 24, 38), (245, 120, 125)),
        (13, (28, 138, 52), (110, 210, 125)),
        (22, (205, 24, 38), (245, 120, 125)),
    )
    for sx, col, hi in stockings:
        canvas.set_pixel(sx + 1, 1, (220, 185, 70))  # brass pin
        canvas.fill_rect(sx, 2, 4, 2, (240, 238, 230))  # cuff
        canvas.fill_rect(sx, 4, 3, 5, col)
        canvas.fill_rect(sx, 8, 5, 2, col)  # foot
        canvas.set_pixel(sx, 7, hi)  # heel highlight
        canvas.set_pixel(sx + 4, 8, hi)  # toe highlight

    # Walnut wood mantel
    canvas.fill_rect(0, 11, 32, 1, (165, 98, 48))
    canvas.fill_rect(0, 12, 32, 2, (125, 68, 30))

    # Brick fireplace surround
    canvas.fill_rect(0, 14, 32, 18, (42, 16, 14))
    for by in range(14, 32, 3):
        offset = 3 if ((by - 14) // 3) % 2 else 0
        for bx in range(-offset, 32, 6):
            brick_col = (130, 38, 28) if ((bx + by) % 4 == 0) else (102, 28, 22)
            x0 = max(0, bx)
            w = min(5, 32 - x0)
            if w > 0:
                canvas.fill_rect(x0, by, w, 2, brick_col)

    # Dark firebox with warm inner glow
    canvas.fill_rect(8, 16, 16, 14, (14, 8, 10))
    canvas.fill_rect(9, 25, 14, 4, (55, 18, 10))

    # Logs & coal bed
    canvas.fill_rect(10, 27, 12, 2, (70, 38, 18))
    canvas.fill_rect(11, 28, 10, 1, (220, 58, 10))

    # Compact 3-frame pixel fireplace
    frame = int(t_sec * 6.0) % 3
    flame_y = (
        (22, 20, 19, 20, 21, 23),
        (23, 21, 18, 19, 22, 22),
        (21, 19, 20, 18, 21, 23),
    )[frame]
    for i, fy in enumerate(flame_y):
        fx = 12 + i * 1 + (i // 2)
        _draw_line(canvas, fx, 26, fx, fy + 2, (255, 125, 18))
        _set_px(canvas, fx, fy + 1, (225, 42, 10))
        _set_px(canvas, fx, fy, (225, 42, 10))
    # Bright yellow core
    canvas.fill_rect(14, 24, 4, 3, (255, 240, 95))
    if frame == 1:
        canvas.set_pixel(15, 23, (255, 240, 95))
    else:
        canvas.set_pixel(16, 23, (255, 240, 95))

    # 5 drifting 1px embers rising and fading out
    for i in range(5):
        prog = (t_sec * 0.85 + i * 0.21) % 1.0
        ey = int(round(25 - prog * 9.0))
        ex = 12 + (i * 2) % 8 + int(round(math.sin(prog * 6.2 + i) * 1.0))
        if 8 <= ex < 24 and 16 <= ey < 26:
            fade = max(0.0, 1.0 - prog)
            ecol = (_c8(255 * fade), _c8(150 * fade * fade), _c8(20 * fade))
            canvas.set_pixel(ex, ey, ecol)


# 3. Snow Globe Shake
def _render_snow_globe(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (2, 5, 16))

    cycle = t_sec % 4.0
    jx = 0
    if cycle < 0.75:
        jx = 1 if int(cycle * 18.0) % 2 == 0 else -1

    cx = 15.5 + jx
    cy = 14.5

    # Wooden base
    bx = 7 + jx
    canvas.fill_rect(bx, 26, 18, 5, (110, 58, 26))
    canvas.fill_rect(bx + 1, 26, 16, 1, (145, 82, 38))
    canvas.fill_rect(bx, 30, 18, 1, (65, 32, 14))
    canvas.fill_rect(bx + 4, 27, 10, 2, (235, 190, 55))  # gold plaque

    # Glass dome interior & rim
    for py in range(2, 27):
        dy = py - cy
        for px in range(3, 29):
            dx = px - cx
            d2 = dx * dx + dy * dy
            if d2 <= 144.0:  # r=12
                if d2 >= 121.0:  # glass rim
                    rim_col = (225, 248, 255) if (dx < -3 and dy < -2) else (135, 210, 245)
                    canvas.set_pixel(px, py, rim_col)
                else:
                    if py >= 21:
                        canvas.set_pixel(px, py, (220, 236, 250))  # snow mound
                    else:
                        canvas.set_pixel(px, py, _lerp((10, 24, 58), (24, 52, 98), py / 21.0))

    # Miniature pine tree inside left
    tx = 11 + jx
    canvas.fill_rect(tx, 20, 2, 2, (88, 50, 24))
    canvas.fill_rect(tx - 2, 18, 6, 2, (22, 118, 42))
    canvas.fill_rect(tx - 1, 15, 4, 3, (32, 148, 54))
    _set_px(canvas, tx, 14, (42, 172, 66))
    _set_px(canvas, tx, 13, (255, 215, 60))

    # Miniature cabin inside right
    kx = 16 + jx
    canvas.fill_rect(kx, 17, 6, 4, (135, 78, 38))
    canvas.fill_rect(kx - 1, 16, 8, 1, (235, 245, 255))
    canvas.fill_rect(kx, 15, 6, 1, (235, 245, 255))
    canvas.fill_rect(kx + 2, 18, 2, 2, (255, 210, 65))  # warm window

    # Swirling snow settling after shake
    swirl = max(0.0, 1.0 - (cycle - 0.5) / 3.5) if cycle > 0.5 else 1.0
    for i in range(20):
        ang = t_sec * (1.2 + 3.2 * swirl) + i * 1.7
        rad = 2.0 + (i % 7) * 1.25
        sx_f = cx + math.cos(ang) * rad * (0.4 + 0.6 * swirl)
        base_y = 6.0 + (i * 3.7 % 14.0)
        settle_y = base_y + (1.0 - swirl) * 8.0
        sy_f = min(21.0, settle_y + math.sin(ang * 1.3) * 2.2 * swirl)
        px = int(round(sx_f))
        py = int(round(sy_f))
        if (px - cx) ** 2 + (py - cy) ** 2 < 112.0:
            col = (245, 252, 255) if i % 2 == 0 else (145, 232, 255)
            _set_px(canvas, px, py, col)


# 4. Pixel Wreath with Twinkling Bow
def _render_pixel_wreath(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (2, 4, 10))
    breath = 0.88 + 0.12 * math.sin(t_sec * 2.2)

    cx, cy = 15.5, 15.5
    for py in range(2, 29):
        dy = py - cy
        for px in range(2, 29):
            dx = px - cx
            d2 = dx * dx + dy * dy
            if 46.0 <= d2 <= 156.0:
                tex = (px * 3 + py * 5) % 5
                if tex == 0:
                    base = (44, 178, 66)
                elif tex in (1, 2):
                    base = (26, 138, 48)
                else:
                    base = (16, 92, 34)
                canvas.set_pixel(px, py, (_c8(base[0] * breath), _c8(base[1] * breath), _c8(base[2] * breath)))

    # 5 holly berry clusters
    for bx, by in ((9, 8), (21, 8), (6, 16), (25, 16), (15, 5)):
        _set_px(canvas, bx, by, (225, 20, 40))
        _set_px(canvas, bx + 1, by, (225, 20, 40))
        _set_px(canvas, bx, by + 1, (255, 120, 120))

    # Crisp red ribbon bow at bottom-center
    canvas.fill_rect(10, 23, 4, 3, (230, 22, 36))
    canvas.fill_rect(18, 23, 4, 3, (230, 22, 36))
    canvas.fill_rect(11, 24, 2, 1, (255, 78, 86))
    canvas.fill_rect(19, 24, 2, 1, (255, 78, 86))
    canvas.fill_rect(14, 23, 4, 3, (255, 210, 60))  # gold knot
    _draw_line(canvas, 14, 26, 11, 30, (215, 18, 32))
    _draw_line(canvas, 17, 26, 20, 30, (215, 18, 32))

    # 12 sequential twinkling fairy lights around the ring
    active = (t_sec * 5.0) % 12.0
    for i in range(12):
        ang = i * (2.0 * math.pi / 12.0) - math.pi / 2.0
        lx = int(round(cx + math.cos(ang) * 9.6))
        ly = int(round(cy + math.sin(ang) * 9.6))
        dist = min(abs(i - active), 12.0 - abs(i - active))
        if dist < 1.2:
            col = (255, 252, 220)
        else:
            col = (210, 165, 65) if i % 2 == 0 else (90, 215, 255)
            col = (_c8(col[0] * 0.55), _c8(col[1] * 0.55), _c8(col[2] * 0.55))
        _set_px(canvas, lx, ly, col)


# 5. Reindeer Nose & Sleigh Silhouette
def _render_reindeer_sleigh(canvas: Any, t_sec: float) -> None:
    sky_top = (12, 18, 86)
    sky_bot = (28, 38, 132)
    for y in range(27):
        canvas.fill_rect(0, y, 32, 1, _lerp(sky_top, sky_bot, y / 25.0))

    # Crescent moon
    canvas.fill_rect(3, 3, 3, 3, (255, 248, 205))
    canvas.set_pixel(5, 3, _lerp(sky_top, sky_bot, 3 / 25.0))
    canvas.set_pixel(5, 4, _lerp(sky_top, sky_bot, 4 / 25.0))

    # 2-layer parallax starfield
    for i in range(10):
        sx = int((i * 7 + 5 - t_sec * 2.5) % 32)
        sy = (i * 5 + 2) % 21
        _set_px(canvas, sx, sy, (165, 190, 245))
    for i in range(6):
        sx = int((i * 11 + 3 - t_sec * 6.0) % 32)
        sy = (i * 7 + 4) % 19
        tw = 215 + int(40 * math.sin(t_sec * 4.0 + i))
        _set_px(canvas, sx, sy, (tw, tw, 255))

    # Snowy ground & scrolling dark pine treeline silhouette at bottom
    canvas.fill_rect(0, 27, 32, 1, (225, 240, 255))
    canvas.fill_rect(0, 28, 32, 4, (180, 208, 245))
    for x in range(32):
        tx = int((x + t_sec * 8.0) % 32)
        h = 2 + (tx * 3 % 4)
        canvas.fill_rect(x, 27 - h, 1, h, (10, 24, 52))

    bob = int(round(math.sin(t_sec * 5.0)))
    sy = 14 + bob

    # Gold contrail behind sleigh
    for cx in range(0, 4):
        fade = (cx + 1) / 4.0 * (0.65 + 0.35 * math.sin(t_sec * 12.0 + cx))
        _set_px(canvas, cx, sy + 4, (_c8(255 * fade), _c8(215 * fade), _c8(55 * fade)))

    # Vivid red sleigh + Santa + gold runner
    canvas.fill_rect(4, sy + 1, 8, 3, (235, 18, 28))
    _set_px(canvas, 4, sy, (255, 65, 65))
    _set_px(canvas, 4, sy + 1, (255, 65, 65))
    _set_px(canvas, 11, sy + 1, (255, 65, 65))
    canvas.fill_rect(6, sy - 1, 3, 2, (255, 24, 34))  # Santa coat/hat
    _set_px(canvas, 6, sy - 2, (255, 255, 255))  # hat pom
    _set_px(canvas, 7, sy, (255, 205, 150))  # face
    _set_px(canvas, 8, sy, (255, 250, 240))  # beard
    canvas.fill_rect(4, sy + 4, 9, 1, (255, 210, 45))
    _set_px(canvas, 13, sy + 3, (255, 210, 45))

    # Rein line
    _draw_line(canvas, 12, sy + 1, 19, sy + 1, (235, 195, 85))

    # Warm chestnut leaping reindeer
    rx = 19
    canvas.fill_rect(rx, sy + 1, 6, 3, (185, 98, 36))
    canvas.fill_rect(rx, sy + 1, 6, 1, (215, 128, 52))
    canvas.fill_rect(rx + 5, sy - 1, 3, 2, (205, 118, 48))
    _set_px(canvas, rx + 5, sy - 2, (235, 185, 105))  # antlers
    _set_px(canvas, rx + 6, sy - 3, (235, 185, 105))
    _set_px(canvas, rx + 4, sy - 3, (235, 185, 105))
    if int(t_sec * 6.0) % 2 == 0:
        _set_px(canvas, rx, sy + 4, (165, 84, 28))
        _set_px(canvas, rx + 5, sy + 4, (165, 84, 28))
    else:
        _set_px(canvas, rx + 1, sy + 4, (165, 84, 28))
        _set_px(canvas, rx + 4, sy + 4, (165, 84, 28))

    # Blazing pulsing red Rudolph nose
    p = 0.5 + 0.5 * math.sin(t_sec * 7.0)
    _set_px(canvas, rx + 8, sy, (_c8(235 + 20 * p), _c8(15 + 60 * p), _c8(20 + 55 * p)))
    if p > 0.65:
        _set_px(canvas, rx + 9, sy, (255, 75, 75))


# 6. Melting Candy Cane & Peppermint Swirl
def _render_candy_cane(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (4, 14, 12))

    # Diagonal peppermint rod from (5, 26) to (26, 5)
    scroll = t_sec * 3.5
    for py in range(3, 29):
        for px in range(3, 29):
            # Distance to diagonal x + y = 31
            dist_axis = abs((px + py) - 31.0) / 1.414
            along = (px - py) * 0.5 + 16.0
            if dist_axis <= 4.2 and 2.5 <= along <= 29.5:
                shade = 1.0 - 0.28 * (dist_axis / 4.2) ** 2
                band = ((px - py) * 0.45 - scroll) % 4.0
                if band < 1.8:
                    base = (240, 22, 36)
                elif band < 2.2:
                    base = (85, 235, 165)
                else:
                    base = (248, 248, 255)
                canvas.set_pixel(px, py, (_c8(base[0] * shade), _c8(base[1] * shade), _c8(base[2] * shade)))

    # Soft peppermint sparkles in corners
    corners = (
        (4, 5, (255, 155, 195), 0.0),
        (27, 26, (125, 255, 200), 1.5),
        (5, 26, (255, 255, 255), 3.0),
        (26, 5, (255, 155, 195), 4.5),
    )
    for sx, sy, col, off in corners:
        tw = 0.5 + 0.5 * math.sin(t_sec * 4.0 + off)
        c = (_c8(col[0] * tw), _c8(col[1] * tw), _c8(col[2] * tw))
        _set_px(canvas, sx, sy, c)
        if tw > 0.72:
            dim = (_c8(c[0] * 0.45), _c8(c[1] * 0.45), _c8(c[2] * 0.45))
            for nx, ny in ((sx - 1, sy), (sx + 1, sy), (sx, sy - 1), (sx, sy + 1)):
                _set_px(canvas, nx, ny, dim)


# 7. Mini Pine Tree & Starburst
def _render_pine_tree(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 29, (3, 6, 18))
    canvas.fill_rect(0, 29, 32, 3, (215, 232, 250))  # snowy ground

    # Trunk
    canvas.fill_rect(14, 26, 3, 3, (110, 62, 28))

    # Stepped 4-tier pine tree
    tiers = (
        (8, 12, 1),
        (12, 17, 2),
        (16, 22, 3),
        (20, 26, 4),
    )
    for y0, y1, base_half in tiers:
        for y in range(y0, y1):
            half = base_half + (y - y0)
            col = (24, 132, 48) if (y - y0) % 2 == 0 else (38, 168, 62)
            canvas.fill_rect(15 - half, y, half * 2 + 1, 1, col)

    # 5-pixel cross-star topper alternating 1px core <-> 5px flare
    flare = int(t_sec * 3.0) % 2 == 1
    _set_px(canvas, 15, 5, (255, 248, 200))
    if flare:
        for nx, ny in ((14, 5), (16, 5), (15, 4), (15, 6)):
            _set_px(canvas, nx, ny, (255, 215, 50))

    # Cycling ornaments
    orn_cols = (
        (255, 32, 42),
        (255, 210, 45),
        (60, 205, 255),
        (235, 65, 210),
    )
    orn_pts = (
        (15, 10), (13, 14), (17, 15), (11, 18), (16, 19),
        (19, 19), (10, 23), (14, 23), (18, 24), (21, 24),
    )
    shift = int(t_sec * 2.5)
    for i, (ox, oy) in enumerate(orn_pts):
        _set_px(canvas, ox, oy, orn_cols[(i + shift) % 4])


# 8. Window Sill Candle
def _render_window_candle(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 26, (5, 10, 26))

    # Slow outdoor snowflakes
    for i in range(6):
        fx = (i * 5 + 4) % 26 + 3
        fy = int((t_sec * 4.5 + i * 4.0) % 22) + 3
        _set_px(canvas, fx, fy, (135, 165, 215))

    # Dark wooden window frame & muntins
    frame_col = (42, 26, 18)
    canvas.fill_rect(0, 0, 32, 3, frame_col)
    canvas.fill_rect(0, 0, 3, 26, frame_col)
    canvas.fill_rect(29, 0, 3, 26, frame_col)
    canvas.fill_rect(15, 3, 1, 23, (28, 18, 14))
    canvas.fill_rect(3, 14, 26, 1, (28, 18, 14))

    # Swaying teardrop flame
    sway = int(round(math.sin(t_sec * 4.2)))
    fx = 15 + sway

    # Radial ordered dither onto sill & inner frame
    for py in range(25, 32):
        for px in range(32):
            dx = px - fx
            dy = (py - 20) * 1.4
            dist = math.sqrt(dx * dx + dy * dy)
            bayer = ((px & 1) * 2 + (py & 1)) * 0.25
            glow = max(0.0, 1.0 - dist / 15.0)
            base_sill = (58, 34, 20)
            if glow > bayer * 0.45:
                col = _lerp(base_sill, (235, 145, 42), glow * 0.75)
            else:
                col = base_sill
            canvas.set_pixel(px, py, col)

    # Brass holder & taper candle
    canvas.fill_rect(11, 24, 10, 2, (195, 150, 48))
    canvas.fill_rect(14, 13, 4, 11, (245, 232, 195))
    canvas.fill_rect(17, 15, 1, 4, (225, 205, 160))  # wax drip
    _set_px(canvas, 15, 12, (50, 35, 25))  # wick

    # Flame
    _set_px(canvas, fx, 7, (255, 135, 25))
    canvas.fill_rect(fx - 1, 8, 3, 3, (255, 205, 55))
    canvas.fill_rect(fx, 9, 1, 2, (255, 250, 225))


# 9. Train Loop Around a Present
def _render_present_train(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 12, 20))

    # 1px track border + crossties
    for i in range(2, 30, 3):
        _set_px(canvas, i, 2, (85, 55, 34))
        _set_px(canvas, i, 29, (85, 55, 34))
        _set_px(canvas, 2, i, (85, 55, 34))
        _set_px(canvas, 29, i, (85, 55, 34))
    rail = (130, 145, 165)
    canvas.fill_rect(3, 3, 26, 1, rail)
    canvas.fill_rect(3, 28, 26, 1, rail)
    canvas.fill_rect(3, 3, 1, 26, rail)
    canvas.fill_rect(28, 3, 1, 26, rail)

    # Centered wrapped gift box
    canvas.fill_rect(9, 10, 14, 13, (210, 24, 42))
    canvas.fill_rect(10, 10, 12, 1, (240, 75, 85))
    canvas.fill_rect(15, 10, 2, 13, (245, 200, 50))  # gold ribbon V
    canvas.fill_rect(9, 15, 14, 2, (245, 200, 50))  # gold ribbon H
    canvas.fill_rect(12, 8, 3, 2, (245, 200, 50))
    canvas.fill_rect(17, 8, 3, 2, (245, 200, 50))
    canvas.fill_rect(15, 9, 2, 1, (255, 235, 120))

    # Perimeter path (25*4 = 100 steps)
    def _track_xy(pos: float) -> tuple[int, int]:
        p = pos % 100.0
        if p < 25.0:
            return int(round(3 + p)), 3
        if p < 50.0:
            return 28, int(round(3 + (p - 25.0)))
        if p < 75.0:
            return int(round(28 - (p - 50.0))), 28
        return 3, int(round(28 - (p - 75.0)))

    head = (t_sec * 16.0) % 100.0
    # Caboose (trailing 6 units behind)
    cx, cy = _track_xy(head - 6.0)
    canvas.fill_rect(cx - 1, cy - 1, 3, 3, (195, 28, 38))
    _set_px(canvas, cx, cy, (255, 225, 95))

    # Locomotive
    lx, ly = _track_xy(head)
    canvas.fill_rect(lx - 1, ly - 1, 3, 3, (48, 56, 72))
    _set_px(canvas, lx, ly - 1, (220, 175, 55))  # brass stack
    _set_px(canvas, lx + 1, ly, (255, 235, 110))  # headlight

    # 2-frame expanding white smoke puff
    puff_phase = int(t_sec * 4.0) % 3
    if puff_phase == 0:
        _set_px(canvas, lx, ly - 2, (245, 248, 255))
    elif puff_phase == 1:
        for sx, sy in ((lx, ly - 3), (lx - 1, ly - 3), (lx, ly - 4)):
            _set_px(canvas, sx, sy, (165, 175, 195))


def render_scene(canvas: Any, scene_id: str, t_sec: float) -> bool:
    """Render one of the 9 Christmas scenes. Returns True if handled."""
    sid = (scene_id or "").upper()
    if sid == "STRING_LIGHTS":
        _render_string_lights(canvas, t_sec)
    elif sid == "COZY_HEARTH":
        _render_cozy_hearth(canvas, t_sec)
    elif sid == "SNOW_GLOBE":
        _render_snow_globe(canvas, t_sec)
    elif sid == "PIXEL_WREATH":
        _render_pixel_wreath(canvas, t_sec)
    elif sid == "REINDEER_SLEIGH":
        _render_reindeer_sleigh(canvas, t_sec)
    elif sid == "CANDY_CANE":
        _render_candy_cane(canvas, t_sec)
    elif sid == "PINE_TREE":
        _render_pine_tree(canvas, t_sec)
    elif sid == "WINDOW_CANDLE":
        _render_window_candle(canvas, t_sec)
    elif sid == "PRESENT_TRAIN":
        _render_present_train(canvas, t_sec)
    else:
        return False
    return True
