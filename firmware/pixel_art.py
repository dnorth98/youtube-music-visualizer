"""Animated 32x32 8-bit video game art scenes for MicroPython & host tests."""

import gc
import math
import sys

PIXEL_ART_CYCLE = (
    "MARIO",
    "ZELDA_CAVE",
    "DONKEY_KONG",
    "GALAGA",
    "SPACE_INVADERS",
    "TETRIS",
    "PACMAN",
    "DUCK_HUNT",
    "BREAKOUT",
)
SCENE_DURATION_SEC = 12.0

PACK_SCENES = {
    "CLASSIC": PIXEL_ART_CYCLE,
    "BROFORCE": (
        "RAMBRO",
        "CHOPPER",
        "RED_BARREL",
        "FREEDOM_EAGLE",
        "BROMINATOR",
        "BRODATOR",
        "THE_BRODE",
        "CHECKPOINT",
        "HELLFIRE",
    ),
    "SCIFI": (
        "LIGHTSABER",
        "DELOREAN",
        "GHOSTBUSTERS",
        "MATRIX_RAIN",
        "TRON_CYCLES",
        "ET_MOON",
        "TREX_STORM",
        "JAWS_WAVE",
        "STRANGER_WALL",
    ),
    "SYNTHWAVE": (
        "OUTRUN_SUN",
        "CASSETTE",
        "BOOMBOX",
        "NEON_PALMS",
        "VINYL_SPIN",
        "ARCADE_CAB",
        "LASER_PYRAMID",
        "CYBER_ROAD",
        "VAPOR_SUN",
    ),
}

SCENE_OSD_LABELS = {
    "AUTO": "AUTO",
    "MARIO": "MARIO",
    "ZELDA_CAVE": "ZELDA",
    "DONKEY_KONG": "DK",
    "GALAGA": "GALAGA",
    "SPACE_INVADERS": "INVADERS",
    "TETRIS": "TETRIS",
    "PACMAN": "PACMAN",
    "DUCK_HUNT": "DUCK",
    "BREAKOUT": "BREAKOUT",
    "RAMBRO": "RAMBRO",
    "CHOPPER": "CHOPPER",
    "RED_BARREL": "BARREL",
    "FREEDOM_EAGLE": "FREEDOM",
    "BROMINATOR": "T-800",
    "BRODATOR": "BRODATOR",
    "THE_BRODE": "BRODE",
    "CHECKPOINT": "FLAG",
    "HELLFIRE": "HELLFIRE",
    "LIGHTSABER": "SABER",
    "DELOREAN": "DELOREAN",
    "GHOSTBUSTERS": "GHOST",
    "MATRIX_RAIN": "MATRIX",
    "TRON_CYCLES": "TRON",
    "ET_MOON": "ET MOON",
    "TREX_STORM": "T-REX",
    "JAWS_WAVE": "JAWS",
    "STRANGER_WALL": "STRANGER",
    "OUTRUN_SUN": "OUTRUN",
    "CASSETTE": "TAPE",
    "BOOMBOX": "BOOMBOX",
    "NEON_PALMS": "PALMS",
    "VINYL_SPIN": "VINYL",
    "ARCADE_CAB": "ARCADE",
    "LASER_PYRAMID": "PYRAMID",
    "CYBER_ROAD": "HIGHWAY",
    "VAPOR_SUN": "VAPOR",
}

_EXTRA_PACK_MODULES = {
    "BROFORCE": "art_broforce",
    "SCIFI": "art_scifi",
    "SYNTHWAVE": "art_synthwave",
}
_ACTIVE_PACK_MOD_NAME = None
_ACTIVE_PACK_MOD = None


def get_pack_scenes(pack="CLASSIC"):
    """Return the ordered tuple of 9 scene ids belonging to `pack`."""
    key = (pack or "CLASSIC").strip().upper()
    return PACK_SCENES.get(key, PIXEL_ART_CYCLE)


def pack_for_scene(scene):
    """Return the pack name owning `scene`, or None for AUTO / unknown."""
    name = (scene or "").strip().upper()
    if not name or name == "AUTO":
        return None
    for pack_name, scenes in PACK_SCENES.items():
        if name in scenes:
            return pack_name
    return None


def _unload_extra_packs(keep=None):
    global _ACTIVE_PACK_MOD_NAME, _ACTIVE_PACK_MOD
    unloaded = False
    for mod_name in _EXTRA_PACK_MODULES.values():
        if mod_name == keep:
            continue
        if mod_name in sys.modules:
            del sys.modules[mod_name]
            unloaded = True
    if _ACTIVE_PACK_MOD_NAME != keep:
        _ACTIVE_PACK_MOD_NAME = None
        _ACTIVE_PACK_MOD = None
    if unloaded:
        gc.collect()


def _load_pack_module(pack_name):
    global _ACTIVE_PACK_MOD_NAME, _ACTIVE_PACK_MOD
    mod_name = _EXTRA_PACK_MODULES.get(pack_name)
    if mod_name is None:
        _unload_extra_packs(keep=None)
        return None
    _unload_extra_packs(keep=mod_name)
    if (
        _ACTIVE_PACK_MOD_NAME == mod_name
        and _ACTIVE_PACK_MOD is not None
        and mod_name in sys.modules
    ):
        return _ACTIVE_PACK_MOD
    mod = __import__(mod_name)
    _ACTIVE_PACK_MOD_NAME = mod_name
    _ACTIVE_PACK_MOD = mod
    return mod


def resolve_scene(scene, t_sec, pack="CLASSIC"):
    """Resolve AUTO (or cross-pack fallback) into the active cycling scene."""
    scenes = get_pack_scenes(pack)
    name = (scene or "AUTO").strip().upper()
    if name != "AUTO" and name in scenes:
        return name
    idx = int(max(0.0, t_sec) // SCENE_DURATION_SEC) % len(scenes)
    return scenes[idx]


_SPRITE_CACHE = {}


def _compile_sprite(grid, palette):
    key = (grid, tuple(sorted(palette.items())))
    compiled = _SPRITE_CACHE.get(key)
    if compiled is not None:
        return compiled
    pts = []
    for row_idx, row in enumerate(grid):
        for col_idx, ch in enumerate(row):
            if ch == "." or ch == " ":
                continue
            color = palette.get(ch)
            if color is not None:
                pts.append((col_idx, row_idx, color[0], color[1], color[2]))
    compiled = tuple(pts)
    _SPRITE_CACHE[key] = compiled
    return compiled


def _draw_sprite(canvas, grid, palette, dx, dy):
    buf = canvas.buf
    for ox, oy, r, g, b in _compile_sprite(grid, palette):
        px = dx + ox
        py = dy + oy
        if 0 <= px < 32 and 0 <= py < 32:
            idx = (py * 32 + px) * 3
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b


# ---------------------------------------------------------------------------
# 1. Mario Scene
# ---------------------------------------------------------------------------
_MARIO_IDLE_SPRITE = (
    "...RRRRR....",
    "..RRRRRRRRR.",
    "..BBBYBY....",
    ".BYBYYYBYYY.",
    ".BYBBYYYBYYY",
    ".BBYYYYBBBB.",
    "...YYYYYYY..",
    "..RBRRRBR...",
    ".RRRBRRRBR..",
    "RRRRBBBBRRRR",
    "YYRBYBBYBRYY",
    "YYYBBBBBBYYY",
    "YY.BBBBBB.YY",
    "...BBB.BBB..",
    "..BBBB.BBBB.",
)

_MARIO_JUMP_SPRITE = (
    "...RRRRR..YY",
    "..RRRRRRRRRY",
    "..BBBYBY..YY",
    ".BYBYYYBYYY.",
    ".BYBBYYYBYYY",
    ".BBYYYYBBBB.",
    "...YYYYYYY..",
    ".RRRRBRRRY..",
    "RRRRRBRRR...",
    "YY..BBBBBR..",
    "....BBBBBB..",
    "...BBBB.BBB.",
    "..BBBB...BBB",
    "..BBB.......",
)

_CLOUD_SPRITE = (
    "..WWWW..",
    ".WWWWWW.",
    "WWWWWWWW",
    ".WWWWWW.",
)

_QBLOCK_SPRITE = (
    "OOOOOOOO",
    "OYYYYYYO",
    "OYBBBBYO",
    "OYBYYBYO",
    "OYYBBYYO",
    "OYYBYYYO",
    "OYYYYYYO",
    "OOOOOOOO",
)


def _render_mario(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 27, (8, 22, 92))

    cloud_x = int((t_sec * 3.0) % 40) - 8
    _draw_sprite(canvas, _CLOUD_SPRITE, {"W": (245, 250, 255)}, cloud_x, 3)
    _draw_sprite(canvas, _CLOUD_SPRITE, {"W": (225, 238, 255)}, (cloud_x + 20) % 40 - 8, 6)

    brick = (196, 82, 28)
    mortar = (52, 24, 12)
    canvas.fill_rect(0, 27, 32, 5, brick)
    canvas.fill_rect(0, 27, 32, 1, (235, 118, 56))
    for y in (29, 31):
        canvas.fill_rect(0, y, 32, 1, mortar)
    for x in range(0, 32, 4):
        canvas.set_pixel(x, 28, mortar)
        canvas.set_pixel((x + 2) % 32, 30, mortar)

    cycle = (t_sec % 2.4) / 2.4
    jump_arc = 0.0
    if 0.35 <= cycle <= 0.75:
        phase = (cycle - 0.35) / 0.40
        jump_arc = math.sin(phase * math.pi)
    jump_dy = int(round(jump_arc * 6.0))

    block_bump = 1 if (0.50 <= cycle <= 0.62) else 0
    block_y = 8 - block_bump
    pulse = int(20 * math.sin(t_sec * 5.0))
    q_palette = {
        "O": (150, 80, 12),
        "Y": (255, min(255, max(165, 205 + pulse)), 20),
        "B": (95, 48, 8),
    }
    _draw_sprite(canvas, _QBLOCK_SPRITE, q_palette, 18, block_y)

    if 0.54 <= cycle <= 0.92:
        coin_p = (cycle - 0.54) / 0.38
        coin_y = int(round(7 - math.sin(coin_p * math.pi) * 6))
        spin = int(t_sec * 14) % 3
        coin_c = (255, 232, 48)
        if spin == 1:
            canvas.fill_rect(21, coin_y, 2, 4, coin_c)
        else:
            canvas.fill_rect(20, coin_y, 4, 4, coin_c)
            canvas.set_pixel(21, coin_y + 1, (255, 255, 190))

    mario_palette = {
        "R": (255, 32, 32),
        "B": (64, 162, 255),
        "Y": (255, 208, 142),
    }
    if jump_dy > 1:
        _draw_sprite(canvas, _MARIO_JUMP_SPRITE, mario_palette, 6, 13 - jump_dy)
    else:
        _draw_sprite(canvas, _MARIO_IDLE_SPRITE, mario_palette, 6, 12)


# ---------------------------------------------------------------------------
# 2. Space Invaders Scene
# ---------------------------------------------------------------------------
_INVADER_A = (
    "..X.....X..",
    "...X...X...",
    "..XXXXXXX..",
    ".XX.XXX.XX.",
    "XXXXXXXXXXX",
    "X.XXXXXXX.X",
    "X.X.....X.X",
    "...XX.XX...",
)

_INVADER_B = (
    "..X.....X..",
    "X..X...X..X",
    "X.XXXXXXX.X",
    "XXX.XXX.XXX",
    "XXXXXXXXXXX",
    ".XXXXXXXXX.",
    "..X.....X..",
    ".X.......X.",
)

_CANNON_SPRITE = (
    "...C...",
    "..CCC..",
    "CCCCCCC",
    "CCCCCCC",
)


def _render_space_invaders(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (2, 3, 8))

    for sx, sy in ((3, 2), (14, 1), (28, 5), (9, 13), (24, 15)):
        canvas.set_pixel(sx, sy, (45, 55, 85))

    frame_b = int(t_sec * 2.2) % 2 == 1
    march = int(round(math.sin(t_sec * 1.4) * 3.0))
    sprite = _INVADER_B if frame_b else _INVADER_A

    _draw_sprite(canvas, sprite, {"X": (255, 42, 165)}, 3 + march, 2)
    _draw_sprite(canvas, sprite, {"X": (255, 42, 165)}, 18 + march, 2)
    _draw_sprite(canvas, sprite, {"X": (64, 255, 96)}, 3 - march, 12)
    _draw_sprite(canvas, sprite, {"X": (64, 255, 96)}, 18 - march, 12)

    for bx in (5, 22):
        canvas.fill_rect(bx, 22, 5, 3, (48, 225, 92))
        canvas.fill_rect(bx + 1, 24, 3, 1, (2, 3, 8))

    cannon_x = 12 + int(round(math.sin(t_sec * 1.9) * 8.0))
    _draw_sprite(canvas, _CANNON_SPRITE, {"C": (48, 235, 255)}, cannon_x, 27)

    shot_phase = (t_sec * 1.8) % 1.0
    shot_y = int(26 - shot_phase * 24)
    canvas.fill_rect(cannon_x + 3, shot_y, 1, 3, (255, 255, 160))


# ---------------------------------------------------------------------------
# 3. Tetris Scene
# ---------------------------------------------------------------------------
_TETRIS_COLORS = {
    "I": (0, 235, 255),
    "O": (255, 225, 32),
    "T": (195, 48, 255),
    "S": (52, 240, 72),
    "Z": (255, 42, 64),
    "J": (48, 96, 255),
    "L": (255, 145, 24),
}

_TETRIS_STACK = (
    "..........",
    "..........",
    "..........",
    "..........",
    "..........",
    "..........",
    "..........",
    "..........",
    "......TT..",
    "..LL.TTT..",
    "..L..SSOO.",
    ".JJSSZZOO.",
    "IIJJZZLLJ.",
    "IIZZSSLLJJ",
)


def _render_tetris(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (4, 6, 12))

    border = (85, 102, 142)
    canvas.fill_rect(5, 2, 1, 30, border)
    canvas.fill_rect(26, 2, 1, 30, border)
    canvas.fill_rect(5, 31, 22, 1, border)

    cycle = t_sec % 4.0
    clearing = cycle >= 3.3 and int(t_sec * 16) % 2 == 0

    for gy, row in enumerate(_TETRIS_STACK):
        for gx, ch in enumerate(row):
            if ch == ".":
                continue
            color = (255, 255, 255) if (clearing and gy >= 12) else _TETRIS_COLORS[ch]
            canvas.fill_rect(6 + gx * 2, 3 + gy * 2, 2, 2, color)

    if cycle < 3.3:
        drop_rows = min(7, int((cycle / 3.0) * 8))
        piece_cells = ((4, 0), (3, 1), (4, 1), (5, 1))
        col = _TETRIS_COLORS["T"]
        for cx, cy in piece_cells:
            py = 3 + (cy + drop_rows) * 2
            if py < 30:
                canvas.fill_rect(6 + cx * 2, py, 2, 2, col)


# ---------------------------------------------------------------------------
# 4. Pac-Man Scene
# ---------------------------------------------------------------------------
def _render_pacman(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (3, 4, 10))

    wall = (32, 74, 245)
    canvas.fill_rect(0, 7, 32, 2, wall)
    canvas.fill_rect(0, 23, 32, 2, wall)
    canvas.fill_rect(3, 2, 8, 2, wall)
    canvas.fill_rect(20, 2, 9, 2, wall)
    canvas.fill_rect(4, 27, 10, 2, wall)
    canvas.fill_rect(19, 27, 10, 2, wall)

    cycle = (t_sec % 4.8) / 4.8
    pac_x = int(round(cycle * 38)) - 6
    powered = pac_x >= 25

    for px in range(2, 25, 4):
        if px > pac_x + 3:
            canvas.fill_rect(px, 15, 2, 2, (255, 210, 175))
    if not powered and int(t_sec * 6) % 2 == 0:
        canvas.fill_rect(26, 14, 3, 3, (255, 220, 185))

    mouth_open = int(t_sec * 10) % 2 == 0
    pac_color = (255, 224, 24)
    for dy in range(-3, 4):
        for dx in range(-3, 4):
            if dx * dx + dy * dy > 10:
                continue
            if mouth_open and dx > 0 and abs(dy) <= dx - 1:
                continue
            canvas.set_pixel(pac_x + 3 + dx, 15 + dy, pac_color)

    ghost_x = pac_x - 10
    ghost_color = (42, 88, 255) if powered else (255, 38, 64)
    ghost_grid = (
        ".GGGGG.",
        "GGGGGGG",
        "GWWGWWG",
        "GBBGBBG",
        "GGGGGGG",
        "GGGGGGG",
        "G.G.G.G" if int(t_sec * 8) % 2 == 0 else ".G.G.G.",
    )
    _draw_sprite(
        canvas,
        ghost_grid,
        {
            "G": ghost_color,
            "W": (245, 248, 255),
            "B": (24, 48, 190),
        },
        ghost_x,
        12,
    )


# ---------------------------------------------------------------------------
# 5. Zelda Cave Scene
# ---------------------------------------------------------------------------
_OLD_MAN_SPRITE = (
    "..RR..",
    ".RRRR.",
    ".WSSW.",
    ".WWWW.",
    "RRRRRR",
    "RRRRRR",
    ".B..B.",
)

_LINK_WALK_SPRITE = (
    "..GG..",
    ".GGGG.",
    ".BSSSB",
    ".GGGG.",
    "GGYYGG",
    ".GGGG.",
    ".B..B.",
)

_LINK_HOLD_SPRITE = (
    "G.GG.G",
    "GGGGGG",
    ".BSSSB",
    ".GGGG.",
    ".GYYG.",
    ".GGGG.",
    ".B..B.",
)

_SWORD_SPRITE = (
    ".M.",
    ".M.",
    ".M.",
    "GGG",
    ".G.",
    ".G.",
)

_FIRE_FRAMES = (
    (
        ".Y..",
        "OYO.",
        "RORY",
        "RRRR",
    ),
    (
        "..Y.",
        ".OYO",
        "RORR",
        "RRRR",
    ),
    (
        ".YY.",
        "OYOY",
        "ROOR",
        "RRRR",
    ),
)


def _render_zelda_cave(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))

    stone = (176, 78, 28)
    mortar = (112, 42, 14)
    canvas.fill_rect(0, 0, 32, 2, stone)
    canvas.fill_rect(0, 0, 2, 32, stone)
    canvas.fill_rect(30, 0, 2, 32, stone)
    canvas.fill_rect(0, 30, 12, 2, stone)
    canvas.fill_rect(20, 30, 12, 2, stone)
    for p in range(0, 32, 4):
        canvas.set_pixel(p, 1, mortar)
        canvas.set_pixel(1, p, mortar)
        canvas.set_pixel(30, (p + 2) % 32, mortar)

    fire_idx = int(t_sec * 9.0) % len(_FIRE_FRAMES)
    fire_pal = {
        "Y": (255, 236, 80),
        "O": (255, 132, 24),
        "R": (235, 42, 16),
    }
    for fx in (4, 24):
        _draw_sprite(canvas, _FIRE_FRAMES[fire_idx], fire_pal, fx, 9)
        canvas.fill_rect(fx, 13, 4, 1, (118, 62, 24))

    cycle = t_sec % 8.0

    show_old_man = cycle < 5.6 or (cycle < 6.4 and int(t_sec * 18) % 2 == 0)
    if show_old_man:
        _draw_sprite(
            canvas,
            _OLD_MAN_SPRITE,
            {
                "R": (228, 44, 36),
                "W": (245, 245, 250),
                "S": (255, 198, 138),
                "B": (128, 72, 28),
            },
            13,
            8,
        )

    if cycle < 2.8 and hasattr(canvas, "draw_text"):
        pulse = 0.78 + 0.22 * math.sin(t_sec * 8.0)
        gold = (int(255 * pulse), int(218 * pulse), int(64 * pulse))
        canvas.draw_text("TAKE!", 7, 3, gold)

    link_pal = {
        "G": (48, 208, 68),
        "S": (255, 204, 140),
        "B": (132, 74, 26),
        "Y": (245, 208, 48),
    }
    sword_pulse = 0.8 + 0.2 * math.sin(t_sec * 10.0)
    sword_pal = {
        "M": (int(225 * sword_pulse), int(245 * sword_pulse), 255),
        "G": (255, 205, 36),
    }

    if cycle < 2.8:
        _draw_sprite(canvas, _SWORD_SPRITE, sword_pal, 14, 16)
        progress = min(1.0, cycle / 2.4)
        link_y = int(round(27 - progress * 6))
        _draw_sprite(canvas, _LINK_WALK_SPRITE, link_pal, 13, link_y)
    else:
        _draw_sprite(canvas, _LINK_HOLD_SPRITE, link_pal, 13, 21)
        _draw_sprite(canvas, _SWORD_SPRITE, sword_pal, 14, 15)

        spark_phase = int(t_sec * 10.0) % 4
        spark_coords = (
            ((12, 15), (19, 17), (15, 12)),
            ((11, 17), (19, 14), (16, 13)),
            ((12, 18), (18, 15), (14, 12)),
            ((13, 14), (20, 17), (15, 13)),
        )[spark_phase]
        for sx, sy in spark_coords:
            canvas.set_pixel(sx, sy, (255, 250, 180))


# ---------------------------------------------------------------------------
# 6. Donkey Kong Scene
# ---------------------------------------------------------------------------
_DK_SPRITE_A = (
    "..BBBB...",
    ".BTTTTB..",
    "BTWWBWTB.",
    ".BTTTTB..",
    "BBBBBBBBB",
    "BBTTTTTBB",
    ".BBBBBBB.",
    ".BB...BB.",
    "BBB...BBB",
)

_DK_SPRITE_B = (
    "..BBBB...",
    ".BTTTTB..",
    "BTWWBWTB.",
    ".BTTTTB..",
    "BBBBBBB..",
    "BBTTTTTBB",
    ".BBBBBBBB",
    ".BB...BB.",
    "BBB...BBB",
)

_JUMPMAN_MINI = (
    ".RRR.",
    "RRYY.",
    ".BBB.",
    "RBBBR",
    ".B.B.",
)


def _dk_barrel_pos(phase):
    p = phase % 1.0
    if p < 0.28:
        return (11 + int(round((p / 0.28) * 14)), 8)
    if p < 0.36:
        return (24, 8 + int(round(((p - 0.28) / 0.08) * 9)))
    if p < 0.64:
        return (24 - int(round(((p - 0.36) / 0.28) * 16)), 17)
    if p < 0.72:
        return (8, 17 + int(round(((p - 0.64) / 0.08) * 9)))
    return (8 + int(round(((p - 0.72) / 0.28) * 23)), 26)


def _render_donkey_kong(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))

    girder = (210, 32, 72)
    rivet = (120, 14, 38)
    for gy in (11, 20, 29):
        canvas.fill_rect(0, gy, 32, 2, girder)
        for rx in range(1, 32, 4):
            canvas.set_pixel(rx, gy + 1, rivet)

    ladder = (0, 220, 255)
    for ly in range(11, 20):
        canvas.set_pixel(23, ly, ladder)
        canvas.set_pixel(26, ly, ladder)
        if ly % 2 == 0:
            canvas.fill_rect(23, ly, 4, 1, ladder)
    for ly in range(20, 29):
        canvas.set_pixel(7, ly, ladder)
        canvas.set_pixel(10, ly, ladder)
        if ly % 2 == 0:
            canvas.fill_rect(7, ly, 4, 1, ladder)

    canvas.fill_rect(1, 26, 4, 3, (36, 110, 245))
    canvas.fill_rect(1, 27, 4, 1, (220, 235, 255))
    flame = (255, 195, 32) if int(t_sec * 10) % 2 == 0 else (255, 82, 24)
    canvas.fill_rect(2, 24, 2, 2, flame)
    canvas.set_pixel(2 + (int(t_sec * 8) % 2), 23, (255, 240, 140))

    dk_toss = (t_sec % 1.8) < 0.45
    _draw_sprite(
        canvas,
        _DK_SPRITE_B if dk_toss else _DK_SPRITE_A,
        {
            "B": (168, 72, 24),
            "T": (235, 178, 118),
            "W": (248, 248, 255),
        },
        2,
        2,
    )

    barrel_spin = int(t_sec * 12) % 2
    for offset in (0.0, 0.5):
        bx, by = _dk_barrel_pos(t_sec / 5.4 + offset)
        canvas.fill_rect(bx, by, 3, 3, (212, 118, 36))
        canvas.set_pixel(bx + 1, by + 1, (255, 224, 130) if barrel_spin == 0 else (130, 62, 16))

    jump_dy = 0
    for offset in (0.0, 0.5):
        bx, by = _dk_barrel_pos(t_sec / 5.4 + offset)
        if by >= 25 and 15 <= bx <= 23:
            jump_dy = 4
            break
    _draw_sprite(
        canvas,
        _JUMPMAN_MINI,
        {"R": (255, 32, 48), "Y": (255, 204, 142), "B": (42, 112, 255)},
        18,
        24 - jump_dy,
    )


# ---------------------------------------------------------------------------
# 7. Galaga Scene
# ---------------------------------------------------------------------------
_GALAGA_BOSS_A = (
    ".G...G.",
    "GGGGGGG",
    "GYGYGYG",
    "GGGGGGG",
    ".GGGGG.",
    "G.G.G.G",
)

_GALAGA_BOSS_B = (
    "G.....G",
    "GGGGGGG",
    "GYGYGYG",
    ".GGGGG.",
    "GGGGGGG",
    ".G...G.",
)

_GALAGA_BUG = (
    ".R...R.",
    ".RRRRR.",
    "RRYYRRR",
    "RRRRRRR",
    ".R...R.",
)

_GALAGA_SHIP = (
    "...W...",
    "...W...",
    "..WRW..",
    ".BWWWB.",
    "WRWWWRW",
    "W.WRW.W",
)

_GALAGA_STARS = (
    (3, 2, (120, 160, 255)),
    (11, 9, (255, 255, 255)),
    (21, 5, (255, 110, 140)),
    (28, 14, (100, 240, 255)),
    (6, 21, (255, 230, 110)),
    (17, 25, (140, 180, 255)),
    (26, 28, (255, 255, 255)),
)


def _render_galaga(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))

    for sx, sy, col in _GALAGA_STARS:
        py = (sy + int(t_sec * 11)) % 32
        canvas.set_pixel(sx, py, col)

    beam_cycle = t_sec % 4.5
    boss_x = 12 + int(round(math.sin(t_sec * 1.4) * 3.0))
    if 1.6 <= beam_cycle <= 3.1:
        for row in range(10):
            half_w = 1 + row // 2
            wave = ((row - int(t_sec * 14)) % 3) == 0
            col = (0, 245, 255) if wave else (36, 95, 245)
            canvas.fill_rect(boss_x + 3 - half_w, 9 + row, half_w * 2 + 1, 1, col)

    boss_sprite = _GALAGA_BOSS_A if int(t_sec * 4) % 2 == 0 else _GALAGA_BOSS_B
    _draw_sprite(
        canvas,
        boss_sprite,
        {"G": (56, 235, 96), "Y": (255, 224, 48)},
        boss_x,
        2,
    )

    bob = int(round(math.sin(t_sec * 3.0)))
    _draw_sprite(
        canvas,
        _GALAGA_BUG,
        {"R": (255, 42, 72), "Y": (255, 225, 64)},
        2,
        6 + bob,
    )
    _draw_sprite(
        canvas,
        _GALAGA_BUG,
        {"R": (64, 185, 255), "Y": (255, 225, 64)},
        23,
        6 - bob,
    )

    ship_x = 12 + int(round(math.sin(t_sec * 2.1) * 9.0))
    _draw_sprite(
        canvas,
        _GALAGA_SHIP,
        {"W": (245, 248, 255), "R": (255, 36, 56), "B": (48, 128, 255)},
        ship_x,
        25,
    )
    shot_y = 24 - int(((t_sec * 2.4) % 1.0) * 22)
    canvas.fill_rect(ship_x + 1, shot_y, 1, 2, (255, 245, 110))
    canvas.fill_rect(ship_x + 5, shot_y, 1, 2, (255, 245, 110))


# ---------------------------------------------------------------------------
# 8. Duck Hunt Scene
# ---------------------------------------------------------------------------
_DUCK_FLY_A = (
    "....GG...",
    "...GGWGG.",
    "....GGYY.",
    ".BBBB....",
    "BBWWBBBB.",
    ".BBBBBBB.",
    "...OO....",
)

_DUCK_FLY_B = (
    "...BBB...",
    ".BBBBGG..",
    "..BBGGWGG",
    "....GGYY.",
    ".BBWWBBBB",
    "...BBBB..",
    "...OO....",
)

_DH_DOG = (
    ".BB...BB.",
    "BBBBBBBBB",
    "BBWWBWWBB",
    "BBBBKBBBB",
    ".BTTTTTB.",
    "..BBBBB..",
)


def _render_duck_hunt(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 23, (76, 178, 255))

    canvas.fill_rect(2, 13, 3, 10, (126, 68, 28))
    canvas.fill_rect(0, 6, 7, 8, (32, 148, 48))
    canvas.fill_rect(1, 4, 5, 2, (64, 196, 68))

    cycle = t_sec % 6.0

    if cycle < 3.2:
        p = cycle / 3.2
        duck_x = 3 + int(round(p * 21))
        duck_y = 14 - int(round(math.sin(p * math.pi) * 10))
        sprite = _DUCK_FLY_A if int(t_sec * 10) % 2 == 0 else _DUCK_FLY_B
        _draw_sprite(
            canvas,
            sprite,
            {
                "G": (24, 152, 62),
                "W": (248, 250, 255),
                "Y": (255, 196, 32),
                "B": (146, 82, 34),
                "O": (255, 118, 24),
            },
            duck_x,
            duck_y,
        )
    elif cycle < 4.0:
        hit_p = (cycle - 3.2) / 0.8
        duck_x = 24
        duck_y = 12 + int(round(hit_p * 11))
        if hit_p < 0.35:
            cx, cy = 26, 14
            canvas.fill_rect(cx - 2, cy, 5, 1, (255, 42, 42))
            canvas.fill_rect(cx, cy - 2, 1, 5, (255, 42, 42))
            canvas.set_pixel(cx, cy, (255, 255, 255))
        else:
            canvas.fill_rect(duck_x, duck_y, 4, 4, (146, 82, 34))
            canvas.fill_rect(duck_x + 1, duck_y, 2, 2, (24, 152, 62))
    else:
        dog_p = (cycle - 4.0) / 2.0
        pop = math.sin(dog_p * math.pi)
        dog_y = int(round(24 - pop * 7))
        _draw_sprite(
            canvas,
            _DH_DOG,
            {
                "B": (176, 98, 38),
                "T": (235, 186, 128),
                "W": (250, 250, 255),
                "K": (20, 20, 24),
            },
            12,
            dog_y,
        )

    canvas.fill_rect(0, 23, 32, 9, (48, 178, 48))
    for gx in range(0, 32, 4):
        canvas.fill_rect(gx, 22, 2, 1, (92, 224, 68))
    canvas.fill_rect(0, 26, 32, 6, (164, 96, 36))
    canvas.fill_rect(0, 26, 32, 1, (212, 138, 62))


# ---------------------------------------------------------------------------
# 9. Breakout / Arkanoid Scene
# ---------------------------------------------------------------------------
_BREAKOUT_ROW_COLORS = (
    (255, 36, 68),
    (255, 136, 20),
    (255, 228, 32),
    (44, 235, 96),
    (0, 224, 255),
)


def _build_breakout_steps():
    """Precompute 160 deterministic 50ms physics frames for an 8.0s Breakout loop."""
    steps = []
    bricks_mask = (1 << 25) - 1
    bx, by = 15.0, 26.0
    vx, vy = 0.72, -0.88
    paddle_x = 12.0
    spark_ttl = 0
    spark_x = -1
    spark_y = -1

    for _ in range(160):
        bx += vx
        by += vy

        if bx <= 1.0:
            bx = 1.0
            vx = abs(vx)
        elif bx >= 30.0:
            bx = 30.0
            vx = -abs(vx)

        if by <= 2.0:
            by = 2.0
            vy = abs(vy)

        hit_any = False
        for r in range(5):
            for c in range(5):
                idx = r * 5 + c
                bit = 1 << idx
                if not (bricks_mask & bit):
                    continue
                x0 = 1 + c * 6
                y0 = 3 + r * 3
                if (x0 - 0.5) <= bx <= (x0 + 4.5) and (y0 - 0.5) <= by <= (y0 + 1.5):
                    bricks_mask &= ~bit
                    vy = -vy
                    spark_ttl = 4
                    spark_x = x0 + 2
                    spark_y = y0 + 1
                    hit_any = True
                    break
            if hit_any:
                break

        if vy > 0 and by >= 27.2:
            by = 27.2
            vy = -abs(vy)
            offset = (bx - (paddle_x + 3.5)) * 0.08
            vx = max(-1.1, min(1.1, vx + offset))
            if abs(vx) < 0.35:
                vx = 0.55 if vx >= 0 else -0.55

        target_p = max(1.0, min(24.0, bx - 3.0))
        paddle_x += (target_p - paddle_x) * 0.45

        sx = spark_x if spark_ttl > 0 else -1
        sy = spark_y if spark_ttl > 0 else -1
        if spark_ttl > 0:
            spark_ttl -= 1

        steps.append(
            (
                int(round(bx)),
                int(round(by)),
                int(round(paddle_x)),
                bricks_mask,
                sx,
                sy,
            )
        )
    return tuple(steps)


_BREAKOUT_STEPS = _build_breakout_steps()


def _render_breakout(canvas, t_sec):
    canvas.fill_rect(0, 0, 32, 32, (0, 0, 0))

    wall = (110, 128, 165)
    canvas.fill_rect(0, 0, 32, 1, wall)
    canvas.fill_rect(0, 0, 1, 32, wall)
    canvas.fill_rect(31, 0, 1, 32, wall)

    step_idx = int((t_sec % 8.0) / 0.05) % len(_BREAKOUT_STEPS)
    bx, by, paddle_x, bricks_mask, sx, sy = _BREAKOUT_STEPS[step_idx]

    for r in range(5):
        col = _BREAKOUT_ROW_COLORS[r]
        y0 = 3 + r * 3
        row_base = r * 5
        for c in range(5):
            if bricks_mask & (1 << (row_base + c)):
                canvas.fill_rect(1 + c * 6, y0, 5, 2, col)

    if sx >= 0:
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            canvas.set_pixel(sx + dx, sy + dy, (255, 255, 220))

    canvas.fill_rect(paddle_x, 28, 7, 2, (225, 238, 255))
    canvas.fill_rect(paddle_x, 28, 1, 2, (255, 42, 72))
    canvas.fill_rect(paddle_x + 6, 28, 1, 2, (255, 42, 72))

    canvas.fill_rect(bx, by, 2, 2, (255, 255, 255))


def render_pixel_art(canvas, scene, t_sec, pack="CLASSIC"):
    """Render the selected (or auto-cycling) 8-bit game art scene and return its id."""
    owner_pack = pack_for_scene(scene)
    active_pack = owner_pack if owner_pack is not None else ((pack or "CLASSIC").strip().upper())
    active = resolve_scene(scene, t_sec, pack=active_pack)
    mod = _load_pack_module(active_pack)
    if mod is not None and mod.render_scene(canvas, active, t_sec):
        return active.lower()
    if active == "ZELDA_CAVE":
        _render_zelda_cave(canvas, t_sec)
    elif active == "DONKEY_KONG":
        _render_donkey_kong(canvas, t_sec)
    elif active == "GALAGA":
        _render_galaga(canvas, t_sec)
    elif active == "SPACE_INVADERS":
        _render_space_invaders(canvas, t_sec)
    elif active == "TETRIS":
        _render_tetris(canvas, t_sec)
    elif active == "PACMAN":
        _render_pacman(canvas, t_sec)
    elif active == "DUCK_HUNT":
        _render_duck_hunt(canvas, t_sec)
    elif active == "BREAKOUT":
        _render_breakout(canvas, t_sec)
    else:
        _render_mario(canvas, t_sec)
    return active.lower()
