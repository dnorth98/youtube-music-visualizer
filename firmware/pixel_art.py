"""Animated 32x32 8-bit art pack dispatcher for MicroPython & host tests."""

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
        "TARDIS",
        "HAL_9000",
    ),
    "SYNTHWAVE": (
        "OUTRUN_SUN",
        "CASSETTE",
        "BOOMBOX",
        "NEON_PALMS",
        "VINYL_SPIN",
        "ARCADE_CAB",
        "NEON_FLAMINGO",
        "RETRO_TV",
        "KITT_SCANNER",
    ),
    "CHRISTMAS": (
        "STRING_LIGHTS",
        "COZY_HEARTH",
        "SNOW_GLOBE",
        "PIXEL_WREATH",
        "REINDEER_SLEIGH",
        "CANDY_CANE",
        "PINE_TREE",
        "WINDOW_CANDLE",
        "PRESENT_TRAIN",
    ),
}

ALL_SCENES = (
    PACK_SCENES["CLASSIC"]
    + PACK_SCENES["BROFORCE"]
    + PACK_SCENES["SCIFI"]
    + PACK_SCENES["SYNTHWAVE"]
    + PACK_SCENES["CHRISTMAS"]
)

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
    "TARDIS": "TARDIS",
    "HAL_9000": "HAL 9000",
    "OUTRUN_SUN": "OUTRUN",
    "CASSETTE": "TAPE",
    "BOOMBOX": "BOOMBOX",
    "NEON_PALMS": "PALMS",
    "VINYL_SPIN": "VINYL",
    "ARCADE_CAB": "ARCADE",
    "NEON_FLAMINGO": "FLAMINGO",
    "RETRO_TV": "RETRO TV",
    "KITT_SCANNER": "K.I.T.T.",
    "STRING_LIGHTS": "LIGHTS",
    "COZY_HEARTH": "HEARTH",
    "SNOW_GLOBE": "GLOBE",
    "PIXEL_WREATH": "WREATH",
    "REINDEER_SLEIGH": "SLEIGH",
    "CANDY_CANE": "CANDY",
    "PINE_TREE": "TREE",
    "WINDOW_CANDLE": "CANDLE",
    "PRESENT_TRAIN": "TRAIN",
}

_PACK_MODULES = {
    "CLASSIC": "art_classic",
    "BROFORCE": "art_broforce",
    "SCIFI": "art_scifi",
    "SYNTHWAVE": "art_synthwave",
    "CHRISTMAS": "art_christmas",
}
_ACTIVE_PACK_MOD_NAME = None
_ACTIVE_PACK_MOD = None
_FAILED_PACK_NAME = None
_FAILED_PACK_UNTIL_T = 0.0


def get_pack_scenes(pack="CLASSIC"):
    """Return the ordered tuple of scene ids belonging to `pack`."""
    key = (pack or "CLASSIC").strip().upper()
    if key == "ALL":
        return ALL_SCENES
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


def unload_packs(keep=None):
    """Unload cached art pack modules from `sys.modules` (except `keep`) and collect GC."""
    global _ACTIVE_PACK_MOD_NAME, _ACTIVE_PACK_MOD, _FAILED_PACK_NAME, _FAILED_PACK_UNTIL_T

    if keep is None and _ACTIVE_PACK_MOD_NAME is None and _ACTIVE_PACK_MOD is None:
        if (
            "art_classic" not in sys.modules
            and "art_broforce" not in sys.modules
            and "art_scifi" not in sys.modules
            and "art_synthwave" not in sys.modules
            and "art_christmas" not in sys.modules
        ):
            _FAILED_PACK_NAME = None
            _FAILED_PACK_UNTIL_T = 0.0
            return False

    unloaded = False
    if _ACTIVE_PACK_MOD_NAME != keep:
        _ACTIVE_PACK_MOD_NAME = None
        _ACTIVE_PACK_MOD = None

    for mod_name in _PACK_MODULES.values():
        if mod_name == keep:
            continue
        if mod_name in sys.modules:
            del sys.modules[mod_name]
            unloaded = True

    if keep is None or _FAILED_PACK_NAME != keep:
        _FAILED_PACK_NAME = None
        _FAILED_PACK_UNTIL_T = 0.0

    if unloaded:
        gc.collect()
    return unloaded


def _load_pack_module(pack_name, t_sec=0.0):
    global _ACTIVE_PACK_MOD_NAME, _ACTIVE_PACK_MOD, _FAILED_PACK_NAME, _FAILED_PACK_UNTIL_T

    mod_name = _PACK_MODULES.get(pack_name, "art_classic")
    if (
        _ACTIVE_PACK_MOD_NAME == mod_name
        and _ACTIVE_PACK_MOD is not None
        and mod_name in sys.modules
    ):
        return _ACTIVE_PACK_MOD

    if _FAILED_PACK_NAME == mod_name:
        if t_sec < _FAILED_PACK_UNTIL_T:
            return None
        _FAILED_PACK_NAME = None
        _FAILED_PACK_UNTIL_T = 0.0
    elif _FAILED_PACK_NAME is not None:
        _FAILED_PACK_NAME = None
        _FAILED_PACK_UNTIL_T = 0.0

    unload_packs(keep=mod_name)
    gc.collect()

    last_exc = None
    for attempt in range(2):
        try:
            mod = __import__(mod_name)
            _ACTIVE_PACK_MOD_NAME = mod_name
            _ACTIVE_PACK_MOD = mod
            _FAILED_PACK_NAME = None
            _FAILED_PACK_UNTIL_T = 0.0
            return mod
        except (MemoryError, ImportError, OSError) as exc:
            last_exc = exc
            _ACTIVE_PACK_MOD_NAME = None
            _ACTIVE_PACK_MOD = None
            sys.modules.pop(mod_name, None)
            gc.collect()
            if not isinstance(exc, MemoryError) or attempt >= 1:
                break

    _FAILED_PACK_NAME = mod_name
    _FAILED_PACK_UNTIL_T = t_sec + 5.0
    free_mem = gc.mem_free() if hasattr(gc, "mem_free") else "?"
    print("Art pack err:", pack_name, last_exc, "free=", free_mem)
    return None


def _render_fallback(canvas, t_sec):
    """Minimal zero-allocation animation shown if a pack fails to load."""
    canvas.fill_rect(0, 0, 32, 32, (4, 6, 14))
    pulse = int(round(120 + 100 * math.sin(t_sec * 4.0)))
    cyan = (0, pulse, 255)
    purple = (185, 50, pulse)
    canvas.fill_rect(0, 0, 4, 1, cyan)
    canvas.fill_rect(0, 0, 1, 4, cyan)
    canvas.fill_rect(28, 0, 4, 1, purple)
    canvas.fill_rect(31, 0, 1, 4, purple)
    canvas.fill_rect(0, 31, 4, 1, purple)
    canvas.fill_rect(0, 28, 1, 4, purple)
    canvas.fill_rect(28, 31, 4, 1, cyan)
    canvas.fill_rect(31, 28, 1, 4, cyan)
    phase = int(t_sec * 6.0) % 4
    pts = ((14, 14), (17, 14), (17, 17), (14, 17))
    for i, (px, py) in enumerate(pts):
        col = (255, 255, 255) if i == phase else cyan
        canvas.fill_rect(px, py, 2, 2, col)


def resolve_scene(scene, t_sec, pack="CLASSIC"):
    """Resolve AUTO (or cross-pack fallback) into the active cycling scene."""
    scenes = get_pack_scenes(pack)
    name = (scene or "AUTO").strip().upper()
    if name != "AUTO" and name in scenes:
        return name
    idx = int(max(0.0, t_sec) // SCENE_DURATION_SEC) % len(scenes)
    return scenes[idx]


def render_pixel_art(canvas, scene, t_sec, pack="CLASSIC"):
    """Render the selected (or auto-cycling) 8-bit game art scene and return its id."""
    owner_pack = pack_for_scene(scene)
    active_pack = owner_pack if owner_pack is not None else ((pack or "CLASSIC").strip().upper())
    active = resolve_scene(scene, t_sec, pack=active_pack)
    mod_pack = pack_for_scene(active) or "CLASSIC"
    mod = _load_pack_module(mod_pack, t_sec=t_sec)
    if mod is not None and mod.render_scene(canvas, active, t_sec):
        return active.lower()
    _render_fallback(canvas, t_sec)
    return active.lower()
