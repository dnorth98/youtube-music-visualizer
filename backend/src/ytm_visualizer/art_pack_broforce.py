"""Broforce 32x32 animated 8-bit pixel art pack (9 scenes)."""

from __future__ import annotations

import math
from typing import Any

SCENES: tuple[tuple[str, str, str], ...] = (
    ("RAMBRO", "Rambro", "RAMBRO"),
    ("CHOPPER", "Chopper", "CHOPPER"),
    ("RED_BARREL", "Red Barrel", "BARREL"),
    ("FREEDOM_EAGLE", "Freedom Eagle", "FREEDOM"),
    ("BROMINATOR", "Brominator", "T-800"),
    ("BRODATOR", "Brodator", "BRODATOR"),
    ("THE_BRODE", "The Brode", "BRODE"),
    ("CHECKPOINT", "Checkpoint", "FLAG"),
    ("HELLFIRE", "Hellfire", "HELLFIRE"),
)


def _c8(val: float) -> int:
    return max(0, min(255, int(val)))


def _draw_sprite(
    canvas: Any,
    grid: list[str] | tuple[str, ...],
    pal: dict[str, tuple[int, int, int]],
    dx: int,
    dy: int,
) -> None:
    for r, row in enumerate(grid):
        py = dy + r
        if py < 0 or py >= 32:
            continue
        for c_idx, ch in enumerate(row):
            if ch in (".", " "):
                continue
            col = pal.get(ch)
            if col is not None:
                px = dx + c_idx
                if 0 <= px < 32:
                    canvas.set_pixel(px, py, col)


def _draw_circle(
    canvas: Any, cx: float, cy: float, r: float, col: tuple[int, int, int]
) -> None:
    r2 = r * r
    y0 = max(0, int(cy - r - 1))
    y1 = min(32, int(cy + r + 2))
    x0 = max(0, int(cx - r - 1))
    x1 = min(32, int(cx + r + 2))
    for py in range(y0, y1):
        dy = py - cy
        for px in range(x0, x1):
            dx = px - cx
            if dx * dx + dy * dy <= r2:
                canvas.set_pixel(px, py, col)


# 1. Rambro (Jungle Assault + Machine Gun + Fluttering Headband)
_RAMBRO_SPRITE = (
    "..HHHHHHH...",
    "..RRRRRRR...",
    "..SSSSSSS...",
    "..SKSSKSS...",
    "..SSSSSSS...",
    "..BBBBBBB...",
    ".SSMMMMMSS..",
    ".SSMMMMMSS..",
    "..DMMMMMD...",
    "..GGGGGGGG..",
    "..DDDDDDDD..",
    "...BB..BB...",
    "...KK..KK...",
)


def _render_rambro(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (6, 18, 12))
    # Dark jungle canopy & distant foliage silhouettes
    for x in range(0, 32, 3):
        h = 4 + ((x * 7) % 5)
        canvas.fill_rect(x, 0, 3, h, (12, 42, 22))
    canvas.fill_rect(0, 26, 32, 6, (28, 52, 22))
    canvas.fill_rect(0, 28, 32, 4, (54, 34, 18))

    pal = {
        "H": (48, 28, 16),
        "R": (255, 28, 38),
        "S": (245, 192, 138),
        "K": (20, 20, 28),
        "B": (88, 52, 28),
        "M": (225, 168, 118),
        "D": (52, 74, 38),
        "G": (95, 108, 128),
    }
    bob = int(t_sec * 14.0) % 2
    _draw_sprite(canvas, _RAMBRO_SPRITE, pal, 4, 13 + bob)

    # Fluttering red headband tails
    tail_y = 14 + bob
    wave = int(round(math.sin(t_sec * 16.0)))
    canvas.fill_rect(2, tail_y, 3, 1, (255, 32, 42))
    canvas.fill_rect(0, tail_y + wave, 3, 1, (220, 18, 32))

    # Gun barrel + blazing muzzle flash
    canvas.fill_rect(12, 22 + bob, 6, 2, (110, 125, 145))
    flash = int(t_sec * 18.0) % 3
    if flash != 2:
        fx = 18
        fy = 21 + bob
        canvas.fill_rect(fx, fy, 4 + flash, 3, (255, 165, 25))
        canvas.fill_rect(fx, fy + 1, 3, 1, (255, 255, 210))
        canvas.set_pixel(fx + 2, fy - 1, (255, 230, 80))
        canvas.set_pixel(fx + 2, fy + 3, (255, 230, 80))

    # Flying tracer rounds & brass shells
    for k in range(3):
        tx = 19 + int((t_sec * 42.0 + k * 5.0) % 13)
        canvas.fill_rect(tx, 22 + (k % 2) - 1, 3, 1, (255, 245, 120))
        shell_t = (t_sec * 2.8 + k * 0.33) % 1.0
        sx = 12 - int(shell_t * 7.0)
        sy = 20 - int(math.sin(shell_t * math.pi) * 6.0)
        canvas.set_pixel(sx, sy, (255, 210, 45))


# 2. Extraction Chopper
def _render_chopper(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (20, 10, 28))
    # Fiery sunset horizon + flames below
    canvas.fill_rect(0, 18, 32, 8, (72, 18, 22))
    canvas.fill_rect(0, 26, 32, 6, (20, 14, 18))
    for x in range(32):
        fh = 2 + int(2.5 * (0.5 + 0.5 * math.sin(t_sec * 9.0 + x * 0.7)))
        canvas.fill_rect(x, 26 - fh, 1, fh, (255, 120, 20) if x % 2 == 0 else (255, 210, 45))

    hx = 9
    hy = 8 + int(round(math.sin(t_sec * 3.5)))

    # Spinning top rotor blades
    rotor_w = 13 if int(t_sec * 24.0) % 2 == 0 else 5
    canvas.fill_rect(16 - rotor_w, hy - 2, rotor_w * 2, 1, (215, 225, 240))
    canvas.fill_rect(15, hy - 1, 2, 2, (130, 142, 160))

    # Tail boom & olive body
    canvas.fill_rect(2, hy + 2, 9, 2, (74, 102, 48))
    canvas.fill_rect(2, hy, 2, 4, (58, 84, 38))
    canvas.fill_rect(10, hy, 12, 6, (82, 118, 52))
    canvas.fill_rect(11, hy + 1, 9, 3, (108, 152, 68))
    # Cockpit glass
    canvas.fill_rect(17, hy + 1, 5, 3, (90, 220, 255))
    canvas.set_pixel(20, hy + 1, (220, 250, 255))
    # Landing skids
    canvas.fill_rect(11, hy + 6, 1, 2, (150, 160, 175))
    canvas.fill_rect(19, hy + 6, 1, 2, (150, 160, 175))
    canvas.fill_rect(9, hy + 8, 14, 1, (190, 200, 215))

    # Swaying rope ladder + hanging Bro
    sway = int(round(math.sin(t_sec * 4.5)))
    for ry in range(hy + 7, 25):
        ox = 15 + (sway if ry > hy + 10 else 0)
        canvas.set_pixel(ox, ry, (210, 175, 105))
        if ry % 2 == 0:
            canvas.set_pixel(ox + 1, ry, (165, 130, 75))
    bx = 14 + sway
    canvas.fill_rect(bx, 18, 3, 2, (255, 36, 48))  # red bandana
    canvas.fill_rect(bx, 20, 3, 2, (240, 185, 135))
    canvas.fill_rect(bx, 22, 3, 3, (72, 112, 210))


# 3. Exploding Red Barrel
def _render_red_barrel(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (10, 12, 22))
    canvas.fill_rect(0, 25, 32, 7, (78, 46, 24))
    canvas.fill_rect(0, 24, 32, 2, (46, 118, 42))

    phase = t_sec % 3.2
    if phase < 1.35:
        # Flashing red hazard barrel on ground + incoming tracer
        bx, by = 12, 15
        blink = int(t_sec * 8.0) % 2 == 0
        body = (255, 32, 42) if blink else (195, 22, 32)
        canvas.fill_rect(bx, by, 8, 10, body)
        canvas.fill_rect(bx, by + 2, 8, 1, (220, 225, 235))
        canvas.fill_rect(bx, by + 7, 8, 1, (220, 225, 235))
        canvas.fill_rect(bx + 2, by + 4, 4, 2, (255, 220, 45))
        if phase > 0.85:
            tx = int(((phase - 0.85) / 0.5) * 12.0)
            canvas.fill_rect(tx, 19, 3, 1, (255, 250, 140))
    else:
        # Explosion!
        e = (phase - 1.35) / 1.85
        r_outer = min(13.0, 3.0 + e * 14.0)
        if e < 0.72:
            _draw_circle(canvas, 16, 17, r_outer, (255, 85, 15))
            _draw_circle(canvas, 16, 17, r_outer * 0.68, (255, 210, 35))
            if e < 0.35:
                _draw_circle(canvas, 16, 17, r_outer * 0.38, (255, 255, 235))
        else:
            _draw_circle(canvas, 16, 14 - e * 4, 7.0, (90, 96, 115))
            _draw_circle(canvas, 12, 12 - e * 3, 4.0, (68, 74, 92))
            _draw_circle(canvas, 20, 13 - e * 3, 4.5, (110, 116, 135))
        # Flying pixel debris
        for idx, (vx, vy) in enumerate(((-12, -14), (11, -15), (-8, -19), (9, -18), (-15, -9), (14, -10))):
            dx = int(16 + vx * e)
            dy = int(19 + vy * e + 14.0 * e * e)
            if 0 <= dx < 32 and 0 <= dy < 32:
                col = (255, 220, 60) if idx % 2 == 0 else (255, 60, 40)
                canvas.fill_rect(dx, dy, 2, 2, col)


# 4. Freedom Eagle & Flag
_EAGLE_WINGS_UP = (
    ".KK..........KK.",
    ".KKK........KKK.",
    "..KKK..WW..KKK..",
    "...KKKKKKKKKK...",
    "....KKKYYKKK....",
    "......KKKK......",
    "......YYYY......",
)

_EAGLE_WINGS_DOWN = (
    ".......WW.......",
    "......WWWW......",
    "....KKKYYKKK....",
    "..KKKKKKKKKKKK..",
    ".KKK..KKKK..KKK.",
    ".KK...YYYY...KK.",
)


def _render_freedom_eagle(canvas: Any, t_sec: float) -> None:
    # Waving US flag backdrop
    for x in range(32):
        wave = int(round(math.sin(t_sec * 5.0 - x * 0.35)))
        for y in range(32):
            wy = y + wave
            if x < 14 and wy < 16:
                is_star = (x % 3 == 1 and wy % 3 == 1) and x > 1 and wy > 1
                col = (255, 255, 255) if is_star else (22, 58, 175)
            else:
                stripe = (wy // 3) % 2 == 0
                col = (210, 28, 42) if stripe else (225, 232, 245)
            canvas.set_pixel(x, y, col)

    # Golden twinkling freedom sparkles
    for i in range(6):
        if int(t_sec * 6.0 + i) % 3 == 0:
            sx = (i * 7 + int(t_sec * 4)) % 30 + 1
            sy = (i * 5 + 3) % 28 + 2
            canvas.set_pixel(sx, sy, (255, 235, 65))

    # Flapping bald eagle in center
    pal = {"K": (58, 36, 20), "W": (255, 255, 255), "Y": (255, 210, 35)}
    flap = int(t_sec * 6.0) % 2 == 0
    sprite = _EAGLE_WINGS_UP if flap else _EAGLE_WINGS_DOWN
    _draw_sprite(canvas, sprite, pal, 8, 13 if flap else 14)


# 5. Brominator (Chrome T-800 + Red Eye + Minigun Sparks)
def _render_brominator(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (12, 8, 18))
    # Backlit fiery glow
    for y in range(20, 32):
        fade = (y - 20) / 11.0
        canvas.fill_rect(0, y, 32, 1, (_c8(90 + 140 * fade), _c8(20 + 50 * fade), 18))

    # Leather shoulders & chrome skull/jaw
    canvas.fill_rect(7, 21, 18, 11, (30, 32, 42))
    canvas.fill_rect(9, 21, 14, 11, (48, 52, 66))
    canvas.fill_rect(10, 5, 12, 15, (145, 158, 178))
    canvas.fill_rect(11, 4, 10, 2, (195, 210, 228))
    # Cheek highlights & dark sunglasses
    canvas.fill_rect(10, 10, 12, 4, (14, 16, 22))
    canvas.fill_rect(11, 11, 4, 2, (28, 34, 46))
    canvas.fill_rect(17, 11, 4, 2, (28, 34, 46))
    # Metallic grin teeth
    canvas.fill_rect(12, 17, 8, 2, (235, 240, 248))
    for tx in range(13, 20, 2):
        canvas.set_pixel(tx, 17, (65, 72, 88))

    # Glowing red Terminator eye scanning behind shattered shade
    pulse = 0.65 + 0.35 * math.sin(t_sec * 8.0)
    eye_col = (255, _c8(40 * pulse), _c8(40 * pulse))
    canvas.fill_rect(18, 11, 2, 2, eye_col)
    canvas.set_pixel(19, 11, (255, 220, 220))
    scan_x = 11 + int((t_sec * 8.0) % 10)
    canvas.set_pixel(scan_x, 12, (255, 45, 55))

    # Spinning minigun on right firing sparks
    canvas.fill_rect(21, 23, 8, 4, (88, 96, 112))
    canvas.fill_rect(21, 24 if int(t_sec * 20) % 2 == 0 else 25, 8, 1, (175, 190, 210))
    if int(t_sec * 16.0) % 2 == 0:
        canvas.fill_rect(29, 23, 3, 4, (255, 185, 35))
        canvas.set_pixel(30, 24, (255, 255, 220))


# 6. Brodator (Jungle Canopy + Sweeping Red 3-Dot Laser + Plasma)
def _render_brodator(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (4, 16, 10))
    # Deep jungle canopy
    for y in range(0, 16, 2):
        for x in range(0, 32, 4):
            canvas.fill_rect(x + (y % 4), y, 3, 2, (10, 38, 18))

    # Dark cloaked Predator silhouette
    canvas.fill_rect(10, 7, 12, 13, (24, 34, 38))
    canvas.fill_rect(11, 8, 10, 10, (52, 62, 74))
    canvas.fill_rect(8, 20, 16, 12, (26, 32, 40))
    # Visor slits + dreadlock strands
    canvas.fill_rect(12, 11, 3, 2, (8, 12, 18))
    canvas.fill_rect(17, 11, 3, 2, (8, 12, 18))
    for lx in (9, 22):
        canvas.fill_rect(lx, 9, 1, 10, (16, 20, 26))

    # Signature glowing red 3-dot triangular laser sight sweeping
    aim_x = 16 + int(round(math.sin(t_sec * 2.2) * 8.0))
    aim_y = 20 + int(round(math.cos(t_sec * 3.1) * 4.0))
    for dx, dy in ((0, -2), (-2, 1), (2, 1)):
        px, py = aim_x + dx, aim_y + dy
        if 0 <= px < 32 and 0 <= py < 32:
            canvas.set_pixel(px, py, (255, 20, 28))

    # Shoulder plasma cannon charging & firing cyan-green bolt
    cannon_cycle = t_sec % 2.4
    canvas.fill_rect(6, 15, 4, 3, (125, 138, 155))
    if cannon_cycle < 1.2:
        canvas.fill_rect(5, 15, 2, 2, (60, 255, 185))
    else:
        p = (cannon_cycle - 1.2) / 1.2
        bx = max(0, int(6 - p * 8))
        by = min(31, int(16 + p * 8))
        canvas.fill_rect(bx, by, 3, 3, (60, 255, 200))
        canvas.set_pixel(bx + 1, by + 1, (255, 255, 255))


# 7. The Brode (Yellow Jumpsuit + Gleaming Katana Slash)
def _render_the_brode(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (8, 6, 14))

    # Iconic yellow jumpsuit hero
    canvas.fill_rect(11, 14, 10, 11, (255, 215, 22))
    canvas.fill_rect(15, 14, 2, 11, (24, 24, 30))  # black stripe
    canvas.fill_rect(12, 6, 8, 8, (245, 192, 138))
    canvas.fill_rect(12, 5, 8, 3, (245, 212, 72))   # blonde hair
    canvas.fill_rect(13, 9, 2, 1, (20, 20, 28))
    canvas.fill_rect(17, 9, 2, 1, (20, 20, 28))
    canvas.fill_rect(12, 25, 3, 6, (255, 215, 22))
    canvas.fill_rect(17, 25, 3, 6, (255, 215, 22))

    # Flashing katana slash arc every 1.4s
    phase = t_sec % 1.4
    if phase < 0.55:
        prog = phase / 0.55
        limit = int(prog * 24)
        for i in range(limit):
            sx = 4 + i
            sy = 26 - i
            if 0 <= sx < 32 and 0 <= sy < 32:
                canvas.set_pixel(sx, sy, (255, 255, 255))
                if sx + 1 < 32:
                    canvas.set_pixel(sx + 1, sy, (0, 235, 255))
                if sy + 1 < 32 and i % 2 == 0:
                    canvas.set_pixel(sx, sy + 1, (195, 65, 255))
    else:
        # Held gleaming katana blade
        for i in range(10):
            canvas.set_pixel(21 + i, 15 - i, (220, 235, 255))
        canvas.fill_rect(19, 15, 3, 2, (255, 210, 45))


# 8. Checkpoint Flag + Fireworks
def _render_checkpoint(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (10, 16, 36))
    # Grass mound & rocky base
    canvas.fill_rect(0, 27, 32, 5, (72, 44, 24))
    canvas.fill_rect(0, 26, 32, 2, (48, 175, 58))
    canvas.fill_rect(10, 23, 12, 3, (118, 126, 145))

    # Flagpole & golden finial orb
    canvas.fill_rect(14, 5, 2, 19, (205, 215, 232))
    canvas.fill_rect(14, 3, 2, 2, (255, 220, 45))

    # Flag rises smoothly & waves at top
    cycle = t_sec % 4.0
    rise = min(1.0, cycle / 1.4)
    fy = int(19 - rise * 14)
    for dx in range(10):
        wave = int(round(math.sin(t_sec * 7.0 - dx * 0.6)))
        for dy in range(6):
            py = fy + dy + wave
            if dx < 4 and dy < 3:
                col = (28, 72, 215)
            else:
                col = (255, 32, 48) if dy % 2 == 0 else (250, 250, 255)
            if 0 <= py < 32:
                canvas.set_pixel(16 + dx, py, col)

    # Bursting freedom fireworks once flag hits peak
    if cycle > 1.4:
        burst_t = (cycle - 1.4) / 2.6
        r = burst_t * 10.0
        for idx in range(10):
            ang = idx * (2.0 * math.pi / 10.0)
            fx = int(round(15 + math.cos(ang) * r))
            fy_p = int(round(8 + math.sin(ang) * r))
            if 0 <= fx < 32 and 0 <= fy_p < 26:
                col = (255, 225, 65) if idx % 2 == 0 else (0, 235, 255)
                canvas.set_pixel(fx, fy_p, col)


# 9. Hellfire Boss (Devil + Lava + Embers)
def _render_hellfire(canvas: Any, t_sec: float) -> None:
    canvas.fill_rect(0, 0, 32, 32, (24, 4, 8))
    # Glowing crimson sky bands
    canvas.fill_rect(0, 14, 32, 11, (54, 10, 14))

    # Rising/bobbing horned devil silhouette
    dy = int(round(math.sin(t_sec * 2.5)))
    # Curved horns
    canvas.fill_rect(8, 4 + dy, 2, 4, (255, 210, 65))
    canvas.fill_rect(10, 6 + dy, 2, 2, (235, 165, 42))
    canvas.fill_rect(22, 4 + dy, 2, 4, (255, 210, 65))
    canvas.fill_rect(20, 6 + dy, 2, 2, (235, 165, 42))
    # Crimson head & shoulders
    canvas.fill_rect(11, 7 + dy, 10, 9, (220, 24, 36))
    canvas.fill_rect(7, 16 + dy, 18, 9, (180, 16, 28))
    # Glowing yellow eyes
    canvas.fill_rect(13, 10 + dy, 2, 2, (255, 245, 70))
    canvas.fill_rect(17, 10 + dy, 2, 2, (255, 245, 70))
    # Grin fangs
    canvas.fill_rect(13, 14 + dy, 6, 1, (255, 240, 220))

    # Bubbling orange lava along bottom
    for x in range(32):
        lh = 4 + int(2.0 * (0.5 + 0.5 * math.sin(t_sec * 5.0 + x * 0.5)))
        canvas.fill_rect(x, 32 - lh, 1, lh, (255, 95, 12))
        if (x + int(t_sec * 6)) % 5 == 0:
            canvas.set_pixel(x, 32 - lh, (255, 235, 75))

    # Rising embers
    for e in range(7):
        ex = (e * 5 + int(math.sin(t_sec * 3 + e) * 2)) % 30 + 1
        ey = 25 - int((t_sec * 8.0 + e * 4.0) % 24)
        canvas.set_pixel(ex, ey, (255, 195, 45))


def render_scene(canvas: Any, scene_id: str, t_sec: float) -> bool:
    """Render one of the 9 Broforce scenes. Returns True if handled."""
    sid = (scene_id or "").upper()
    if sid == "RAMBRO":
        _render_rambro(canvas, t_sec)
    elif sid == "CHOPPER":
        _render_chopper(canvas, t_sec)
    elif sid == "RED_BARREL":
        _render_red_barrel(canvas, t_sec)
    elif sid == "FREEDOM_EAGLE":
        _render_freedom_eagle(canvas, t_sec)
    elif sid == "BROMINATOR":
        _render_brominator(canvas, t_sec)
    elif sid == "BRODATOR":
        _render_brodator(canvas, t_sec)
    elif sid == "THE_BRODE":
        _render_the_brode(canvas, t_sec)
    elif sid == "CHECKPOINT":
        _render_checkpoint(canvas, t_sec)
    elif sid == "HELLFIRE":
        _render_hellfire(canvas, t_sec)
    else:
        return False
    return True
