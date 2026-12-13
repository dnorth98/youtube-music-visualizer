"""32x32 HUB75 display renderer for Interstate 75 W (RP2350) MicroPython & host tests."""

from array import array
import math

import pixel_art

_HAS_VIPER = False
_HAS_NATIVE = False
try:
    import micropython as _micropython

    _HAS_VIPER = hasattr(_micropython, "viper")
    _HAS_NATIVE = hasattr(_micropython, "native")
except ImportError:
    _micropython = None

MATRIX_WIDTH = 32
MATRIX_HEIGHT = 32
FRAME_BYTE_LEN = MATRIX_WIDTH * MATRIX_HEIGHT * 3
_ZERO_FRAME = bytes(FRAME_BYTE_LEN)

BRIGHTNESS_LEVELS = (1.0, 0.65, 0.35, 0.15)

DISPLAY_MODE_ORDER = (
    "VISUALIZER",
    "VISUALIZER_ONLY",
    "PIXEL_ART",
)

VISUALIZER_STYLE_ORDER = (
    "BARS",
    "MIRROR",
    "DOTS",
    "WAVE",
)

PIXEL_ART_SCENE_LABELS = pixel_art.SCENE_OSD_LABELS

COLOR_THEME_ORDER = (
    "RAINBOW",
    "NEON",
    "CYBERPUNK",
    "FIRE",
    "OCEAN",
    "YTM_RED",
)

THEME_PALETTES = {
    "RAINBOW": ((255, 45, 95), (0, 235, 255), (255, 230, 80)),
    "NEON": ((255, 20, 145), (0, 235, 255), (255, 245, 110)),
    "CYBERPUNK": ((255, 0, 115), (145, 35, 255), (0, 255, 195)),
    "FIRE": ((255, 24, 12), (255, 138, 0), (255, 248, 110)),
    "OCEAN": ((25, 105, 255), (0, 245, 230), (210, 252, 255)),
    "YTM_RED": ((255, 18, 48), (255, 118, 30), (255, 255, 255)),
}

FONT_3X5 = {
    "A": ("010", "101", "111", "101", "101"),
    "B": ("110", "101", "110", "101", "110"),
    "C": ("011", "100", "100", "100", "011"),
    "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"),
    "F": ("111", "100", "110", "100", "100"),
    "G": ("011", "100", "101", "101", "011"),
    "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"),
    "J": ("001", "001", "001", "101", "010"),
    "K": ("101", "101", "110", "101", "101"),
    "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "111", "101", "101"),
    "N": ("101", "111", "111", "111", "101"),
    "O": ("010", "101", "101", "101", "010"),
    "P": ("110", "101", "110", "100", "100"),
    "Q": ("010", "101", "101", "111", "011"),
    "R": ("110", "101", "110", "101", "101"),
    "S": ("011", "100", "010", "001", "110"),
    "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"),
    "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "111", "111", "101"),
    "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"),
    "Z": ("111", "001", "010", "100", "111"),
    "0": ("111", "101", "101", "101", "111"),
    "1": ("010", "110", "010", "010", "111"),
    "2": ("110", "001", "010", "100", "111"),
    "3": ("110", "001", "010", "001", "110"),
    "4": ("101", "101", "111", "001", "001"),
    "5": ("111", "100", "110", "001", "110"),
    "6": ("011", "100", "111", "101", "111"),
    "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"),
    "9": ("111", "101", "111", "001", "110"),
    " ": ("000", "000", "000", "000", "000"),
    "-": ("000", "000", "111", "000", "000"),
    "_": ("000", "000", "000", "000", "111"),
    ":": ("000", "010", "000", "010", "000"),
    ".": ("000", "000", "000", "000", "010"),
    ",": ("000", "000", "000", "010", "100"),
    "/": ("001", "001", "010", "100", "100"),
    "!": ("010", "010", "010", "000", "010"),
    "?": ("110", "001", "010", "000", "010"),
    "&": ("010", "101", "010", "101", "011"),
    "'": ("010", "010", "000", "000", "000"),
    "(": ("001", "010", "010", "010", "001"),
    ")": ("100", "010", "010", "010", "100"),
    "+": ("000", "010", "111", "010", "000"),
    "[": ("011", "010", "010", "010", "011"),
    "]": ("110", "010", "010", "010", "110"),
    "#": ("101", "111", "101", "111", "101"),
    "%": ("101", "001", "010", "100", "101"),
    "•": ("000", "010", "111", "010", "000"),
}

_FONT_3X5_BITS = {
    ch: tuple(
        (4 if row[0] == "1" else 0) | (2 if row[1] == "1" else 0) | (1 if row[2] == "1" else 0)
        for row in glyph
    )
    for ch, glyph in FONT_3X5.items()
}
_SPACE_GLYPH_BITS = _FONT_3X5_BITS[" "]


def _clamp8(v):
    if v <= 0:
        return 0
    if v >= 255:
        return 255
    return int(v)


def _lerp_rgb(c1, c2, t):
    if t <= 0.0:
        return c1
    if t >= 1.0:
        return c2
    return (
        _clamp8(c1[0] + (c2[0] - c1[0]) * t),
        _clamp8(c1[1] + (c2[1] - c1[1]) * t),
        _clamp8(c1[2] + (c2[2] - c1[2]) * t),
    )


def hsv_to_rgb(h, s, v):
    """Pure-Python HSV (0..1) -> 8-bit RGB tuple."""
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


def get_theme_palette(theme, artwork_palette=None):
    """Return (primary, secondary, accent) RGB tuples for a ColorTheme name."""
    name = (theme or "RAINBOW").strip().upper()
    return THEME_PALETTES.get(name, THEME_PALETTES["RAINBOW"])


def next_brightness_level(current):
    """Return the next brightness step in 1.0 -> 0.65 -> 0.35 -> 0.15."""
    for step in BRIGHTNESS_LEVELS:
        if step < current - 0.02:
            return step
    return BRIGHTNESS_LEVELS[0]


def next_color_theme(current):
    """Return the next theme in COLOR_THEME_ORDER."""
    name = (current or "RAINBOW").strip().upper()
    try:
        idx = COLOR_THEME_ORDER.index(name)
        return COLOR_THEME_ORDER[(idx + 1) % len(COLOR_THEME_ORDER)]
    except ValueError:
        return COLOR_THEME_ORDER[0]


def next_display_mode(current):
    """Return `(next_mode, next_index)` cycling VISUALIZER -> VISUALIZER_ONLY -> PIXEL_ART."""
    name = (current or "VISUALIZER").strip().upper()
    try:
        idx = DISPLAY_MODE_ORDER.index(name)
        next_idx = (idx + 1) % len(DISPLAY_MODE_ORDER)
    except ValueError:
        next_idx = 0
    return DISPLAY_MODE_ORDER[next_idx], next_idx


def next_visualizer_style(current):
    """Return `(next_style, next_index)` cycling BARS -> MIRROR -> DOTS -> WAVE."""
    name = (current or "BARS").strip().upper()
    try:
        idx = VISUALIZER_STYLE_ORDER.index(name)
        next_idx = (idx + 1) % len(VISUALIZER_STYLE_ORDER)
    except ValueError:
        next_idx = 0
    return VISUALIZER_STYLE_ORDER[next_idx], next_idx


def next_pixel_art_scene(current, t_sec=0.0, pack="CLASSIC"):
    """Return `(next_scene, next_index)` cycling the active pack's 9 scenes -> AUTO."""
    scenes = pixel_art.get_pack_scenes(pack)
    name = (current or "AUTO").strip().upper()
    if name == "AUTO" or name not in scenes:
        displayed = pixel_art.resolve_scene(name, t_sec, pack=pack)
        try:
            idx = scenes.index(displayed)
        except ValueError:
            idx = 0
        next_scene = scenes[(idx + 1) % len(scenes)]
        return next_scene, scenes.index(next_scene) + 1
    idx = scenes.index(name)
    if idx + 1 >= len(scenes):
        return "AUTO", 0
    next_scene = scenes[idx + 1]
    return next_scene, idx + 2


def wrap_text_3x5(text, max_chars=8, max_lines=3):
    """Wrap text cleanly into lines of <= max_chars for static 3x5 LED display."""
    clean = " ".join((text or "").strip().upper().split())
    if not clean:
        return []

    words = clean.split(" ")
    tokens = []
    for word in words:
        if len(word) <= max_chars:
            tokens.append(word)
        else:
            n_chunks = (len(word) + max_chars - 1) // max_chars
            chunk_len = (len(word) + n_chunks - 1) // n_chunks
            for i in range(0, len(word), chunk_len):
                tokens.append(word[i : i + chunk_len])

    lines = []
    current = ""
    for tok in tokens:
        if not current:
            current = tok
        elif len(current) + 1 + len(tok) <= max_chars:
            current = current + " " + tok
        else:
            lines.append(current)
            current = tok
    if current:
        lines.append(current)

    if max_lines is not None and len(lines) > max_lines:
        return lines[:max_lines]
    return lines


def _split_long_word_3x5(word, max_chars=8):
    """Split a word > max_chars into <= max_chars chunks, hyphenating when needed."""
    if len(word) <= max_chars:
        return [word]

    best_idx = -1
    best_dist = len(word)
    mid = len(word) / 2.0
    for idx, ch in enumerate(word):
        if ch in ("-", "/") and 0 < idx < len(word) - 1:
            left_len = idx + 1
            right_len = len(word) - left_len
            if left_len <= max_chars and (left_len >= 3 or right_len <= max_chars):
                dist = abs(left_len - mid)
                if dist < best_dist:
                    best_dist = dist
                    best_idx = idx
    if best_idx != -1:
        left = word[: best_idx + 1]
        right = word[best_idx + 1 :]
        return [left] + _split_long_word_3x5(right, max_chars=max_chars)

    step_max = max(1, max_chars - 1)
    n_chunks = max(2, ((len(word) - 1) + step_max - 1) // step_max)
    base, rem = divmod(len(word), n_chunks)
    sizes = []
    for i in range(n_chunks):
        sz = base + (1 if i < rem else 0)
        if i < n_chunks - 1 and sz > step_max:
            sz = step_max
        sizes.append(sz)
    diff = len(word) - sum(sizes)
    if diff > 0:
        sizes[-1] += diff

    chunks = []
    pos = 0
    for i, sz in enumerate(sizes):
        part = word[pos : pos + sz]
        pos += sz
        if i < n_chunks - 1:
            part += "-"
        chunks.append(part)
    return chunks


def _split_static_segments(clean_text):
    """Split cleaned uppercase text into (segment_text, is_bracketed) pairs."""
    raw_parts = []
    buf = []
    depth = 0
    open_ch = ""
    close_ch = ""
    for ch in clean_text:
        if depth == 0 and ch in ("(", "["):
            if buf:
                part = "".join(buf).strip()
                if part:
                    raw_parts.append((part, False))
                buf = []
            depth = 1
            open_ch = ch
            close_ch = ")" if ch == "(" else "]"
            buf.append(ch)
        elif depth > 0:
            buf.append(ch)
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth == 0:
                    part = "".join(buf).strip()
                    if part:
                        raw_parts.append((part, True))
                    buf = []
        else:
            buf.append(ch)
    if buf:
        part = "".join(buf).strip()
        if part:
            raw_parts.append((part, depth > 0))

    segments = []
    for part, is_bracketed in raw_parts:
        if is_bracketed:
            segments.append((part, True))
            continue
        trimmed = part
        if trimmed.startswith("- "):
            trimmed = trimmed[2:].strip()
        if trimmed.endswith(" -"):
            trimmed = trimmed[:-2].strip()
        if not trimmed or trimmed == "-":
            continue
        for sub in trimmed.split(" - "):
            sub = sub.strip()
            if sub and sub != "-":
                segments.append((sub, False))
    return segments


def _pack_short_words(words, max_chars):
    lines = []
    current = ""
    for w in words:
        if not current:
            current = w
        elif len(current) + 1 + len(w) <= max_chars:
            current = current + " " + w
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def build_static_cards_3x5(text, max_chars=8):
    """Group text into clean 1-2 line cards without awkward mid-word or subtitle cuts."""
    clean = " ".join((text or "").strip().upper().split())
    if not clean:
        return []

    cards = []
    last_card_mergeable = False
    for seg_text, is_bracketed in _split_static_segments(clean):
        words = seg_text.split(" ")
        has_long = any(len(w) > max_chars for w in words)
        if not has_long:
            lines = _pack_short_words(words, max_chars)
            if is_bracketed and len(lines) == 1 and last_card_mergeable and len(cards[-1]) == 1:
                cards[-1].append(lines[0])
                last_card_mergeable = False
            else:
                for i in range(0, len(lines), 2):
                    cards.append(lines[i : i + 2])
                last_card_mergeable = bool(cards) and len(cards[-1]) == 1
            continue

        run = []
        for w in words:
            if len(w) <= max_chars:
                run.append(w)
            else:
                if run:
                    run_lines = _pack_short_words(run, max_chars)
                    for i in range(0, len(run_lines), 2):
                        cards.append(run_lines[i : i + 2])
                    run = []
                word_lines = _split_long_word_3x5(w, max_chars=max_chars)
                for i in range(0, len(word_lines), 2):
                    cards.append(word_lines[i : i + 2])
                last_card_mergeable = False
        if run:
            run_lines = _pack_short_words(run, max_chars)
            for i in range(0, len(run_lines), 2):
                cards.append(run_lines[i : i + 2])
            last_card_mergeable = bool(cards) and len(cards[-1]) == 1

    return cards


def rotate_xy(x, y, rotation):
    """Map logical (x, y) on 32x32 panel to rotated coordinates (0/90/180/270)."""
    rot = rotation % 360
    if rot == 90:
        return (31 - y, x)
    if rot == 180:
        return (31 - x, 31 - y)
    if rot == 270:
        return (y, 31 - x)
    return (x, y)


class Matrix32Canvas:
    """Reusable 32x32 RGB888 software framebuffer."""

    def __init__(self, fill=(0, 0, 0)):
        self.buf = bytearray(FRAME_BYTE_LEN)
        self._row_buf = bytearray(MATRIX_WIDTH * 3)
        self._row_mv = memoryview(self._row_buf)
        self._brt_factor = -1.0
        self._brt_lut = bytearray(256)
        if fill != (0, 0, 0):
            self.clear(fill)

    def clear(self, fill=(0, 0, 0)):
        if fill == (0, 0, 0):
            self.buf[:] = _ZERO_FRAME
            return
        r, g, b = fill
        buf = self.buf
        for i in range(0, FRAME_BYTE_LEN, 3):
            buf[i] = r
            buf[i + 1] = g
            buf[i + 2] = b

    def set_pixel(self, x, y, rgb, alpha=1.0):
        if x < 0 or x >= MATRIX_WIDTH or y < 0 or y >= MATRIX_HEIGHT:
            return
        idx = (y * MATRIX_WIDTH + x) * 3
        buf = self.buf
        if alpha >= 0.999:
            buf[idx] = _clamp8(rgb[0])
            buf[idx + 1] = _clamp8(rgb[1])
            buf[idx + 2] = _clamp8(rgb[2])
            return
        if alpha <= 0.0:
            return
        inv = 1.0 - alpha
        buf[idx] = _clamp8(buf[idx] * inv + rgb[0] * alpha)
        buf[idx + 1] = _clamp8(buf[idx + 1] * inv + rgb[1] * alpha)
        buf[idx + 2] = _clamp8(buf[idx + 2] * inv + rgb[2] * alpha)

    def fill_rect(self, x, y, w, h, rgb, alpha=1.0):
        x0 = 0 if x < 0 else x
        y0 = 0 if y < 0 else y
        x1 = MATRIX_WIDTH if x + w > MATRIX_WIDTH else x + w
        y1 = MATRIX_HEIGHT if y + h > MATRIX_HEIGHT else y + h
        if x0 >= x1 or y0 >= y1 or alpha <= 0.0:
            return
        if alpha >= 0.999:
            r = _clamp8(rgb[0])
            g = _clamp8(rgb[1])
            b = _clamp8(rgb[2])
            row_buf = self._row_buf
            span = (x1 - x0) * 3
            for i in range(0, span, 3):
                row_buf[i] = r
                row_buf[i + 1] = g
                row_buf[i + 2] = b
            slice_mv = self._row_mv[:span]
            buf = self.buf
            for py in range(y0, y1):
                start = (py * MATRIX_WIDTH + x0) * 3
                buf[start : start + span] = slice_mv
            return
        for py in range(y0, y1):
            for px in range(x0, x1):
                self.set_pixel(px, py, rgb, alpha=alpha)

    def blit_rgb(self, rgb_bytes, src_w, src_h, dx, dy, scale=1.0):
        expected = src_w * src_h * 3
        if not rgb_bytes or len(rgb_bytes) < expected:
            return
        buf = self.buf
        for sy in range(src_h):
            ty = dy + sy
            if ty < 0 or ty >= MATRIX_HEIGHT:
                continue
            for sx in range(src_w):
                tx = dx + sx
                if tx < 0 or tx >= MATRIX_WIDTH:
                    continue
                sidx = (sy * src_w + sx) * 3
                didx = (ty * MATRIX_WIDTH + tx) * 3
                buf[didx] = _clamp8(rgb_bytes[sidx] * scale)
                buf[didx + 1] = _clamp8(rgb_bytes[sidx + 1] * scale)
                buf[didx + 2] = _clamp8(rgb_bytes[sidx + 2] * scale)

    @staticmethod
    def measure_text(text):
        if not text:
            return 0
        return len(text) * 4 - 1

    def draw_text(
        self,
        text,
        x,
        y,
        rgb,
        clip_x0=0,
        clip_x1=MATRIX_WIDTH,
        shadow=False,
        alpha=1.0,
    ):
        if alpha <= 0.0 or not text:
            return
        if clip_x0 < 0:
            clip_x0 = 0
        if clip_x1 > MATRIX_WIDTH:
            clip_x1 = MATRIX_WIDTH
        if x >= clip_x1 or clip_x0 >= clip_x1 or y >= MATRIX_HEIGHT or y + 5 <= 0:
            return

        start_idx = (clip_x0 - x - 3) // 4 + 1 if x + 3 <= clip_x0 else 0
        if start_idx >= len(text):
            return
        cursor = x + start_idx * 4
        end_idx = start_idx + (clip_x1 - cursor + 3) // 4
        if end_idx > len(text):
            end_idx = len(text)
        visible = text[start_idx:end_idx].upper()

        glyph_map = _FONT_3X5_BITS
        space_bits = _SPACE_GLYPH_BITS
        if alpha >= 0.999 and not shadow:
            buf = self.buf
            r = _clamp8(rgb[0])
            g = _clamp8(rgb[1])
            b = _clamp8(rgb[2])
            for ch in visible:
                bits = glyph_map.get(ch, space_bits)
                for row_idx in range(5):
                    py = y + row_idx
                    if 0 <= py < MATRIX_HEIGHT:
                        row_bits = bits[row_idx]
                        if row_bits:
                            row_base = py * MATRIX_WIDTH
                            if (row_bits & 4) and clip_x0 <= cursor < clip_x1:
                                idx = (row_base + cursor) * 3
                                buf[idx] = r
                                buf[idx + 1] = g
                                buf[idx + 2] = b
                            px1 = cursor + 1
                            if (row_bits & 2) and clip_x0 <= px1 < clip_x1:
                                idx = (row_base + px1) * 3
                                buf[idx] = r
                                buf[idx + 1] = g
                                buf[idx + 2] = b
                            px2 = cursor + 2
                            if (row_bits & 1) and clip_x0 <= px2 < clip_x1:
                                idx = (row_base + px2) * 3
                                buf[idx] = r
                                buf[idx + 1] = g
                                buf[idx + 2] = b
                cursor += 4
            return

        for ch in visible:
            bits = glyph_map.get(ch, space_bits)
            for row_idx in range(5):
                py = y + row_idx
                if py < 0 or py >= MATRIX_HEIGHT:
                    continue
                row_bits = bits[row_idx]
                if not row_bits:
                    continue
                for col_idx in range(3):
                    if row_bits & (4 >> col_idx):
                        px = cursor + col_idx
                        if clip_x0 <= px < clip_x1:
                            if shadow and px + 1 < clip_x1 and py + 1 < MATRIX_HEIGHT:
                                self.set_pixel(px + 1, py + 1, (0, 0, 0), alpha=0.55 * alpha)
                            self.set_pixel(px, py, rgb, alpha=alpha)
            cursor += 4

    def draw_centered_text(
        self,
        text,
        y,
        rgb,
        alpha=1.0,
        clip_x0=0,
        clip_x1=MATRIX_WIDTH,
    ):
        clean = (text or "").strip().upper()
        if not clean:
            return
        avail_w = clip_x1 - clip_x0
        width = self.measure_text(clean)
        x = clip_x0 + max(0, (avail_w - width) // 2)
        self.draw_text(clean, x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, alpha=alpha)

    def draw_marquee_text(
        self,
        text,
        y,
        rgb,
        elapsed_sec,
        speed_px_per_sec=10.0,
        clip_x0=0,
        clip_x1=MATRIX_WIDTH,
        center_if_fits=False,
        shadow=False,
    ):
        clean = (text or "").strip().upper()
        if not clean:
            return
        avail_w = clip_x1 - clip_x0
        width = self.measure_text(clean)
        if width <= avail_w:
            x = clip_x0 + (avail_w - width) // 2 if center_if_fits else clip_x0
            self.draw_text(clean, x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, shadow=shadow)
            return

        loop_text = clean + "   •   "
        cycle_px = len(loop_text) * 4
        offset = int(elapsed_sec * speed_px_per_sec) % cycle_px
        start_x = clip_x0 - offset
        self.draw_text(loop_text, start_x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, shadow=shadow)
        if start_x + cycle_px < clip_x1:
            self.draw_text(
                loop_text,
                start_x + cycle_px,
                y,
                rgb,
                clip_x0=clip_x0,
                clip_x1=clip_x1,
                shadow=shadow,
            )

    def get_brightness_lut(self, factor):
        if factor < 0.05:
            factor = 0.05
        elif factor > 1.0:
            factor = 1.0
        if factor != self._brt_factor:
            lut = self._brt_lut
            for v in range(256):
                lut[v] = _clamp8(v * factor)
            self._brt_factor = factor
        return self._brt_lut

    def apply_brightness(self, factor):
        if factor < 0.05:
            factor = 0.05
        elif factor > 1.0:
            factor = 1.0
        if factor < 0.999:
            lut = self.get_brightness_lut(factor)
            buf = self.buf
            if _HAS_VIPER:
                _apply_lut_viper(buf, lut, FRAME_BYTE_LEN)
            else:
                for i in range(FRAME_BYTE_LEN):
                    buf[i] = lut[buf[i]]
        return self.buf


if _HAS_VIPER:
    @_micropython.viper
    def _apply_lut_viper(buf: ptr8, lut: ptr8, n: int):
        for i in range(n):
            buf[i] = lut[buf[i]]

    @_micropython.viper
    def _diff_pixels_viper(buf: ptr8, prev: ptr8, out_px: ptr16, n_px: int) -> int:
        count: int = 0
        idx: int = 0
        for px in range(n_px):
            r: int = buf[idx]
            g: int = buf[idx + 1]
            b: int = buf[idx + 2]
            if r != prev[idx] or g != prev[idx + 1] or b != prev[idx + 2]:
                prev[idx] = r
                prev[idx + 1] = g
                prev[idx + 2] = b
                out_px[count] = px
                count += 1
            idx += 3
        return count


def _diff_pixels_py(buf, prev, out_px, n_px):
    count = 0
    idx = 0
    for px in range(n_px):
        r = buf[idx]
        g = buf[idx + 1]
        b = buf[idx + 2]
        if r != prev[idx] or g != prev[idx + 1] or b != prev[idx + 2]:
            prev[idx] = r
            prev[idx + 1] = g
            prev[idx + 2] = b
            out_px[count] = px
            count += 1
        idx += 3
    return count


_diff_pixels = _diff_pixels_viper if _HAS_VIPER else _diff_pixels_py


if _HAS_NATIVE:
    @_micropython.native
    def _present_full_native(g, buf, lut, rot):
        create_pen = g.create_pen
        set_pen = g.set_pen
        pixel = g.pixel
        last_key = 0
        idx = 0
        if rot == 0:
            for y in range(MATRIX_HEIGHT):
                for x in range(MATRIX_WIDTH):
                    r = lut[buf[idx]]
                    gc = lut[buf[idx + 1]]
                    b = lut[buf[idx + 2]]
                    idx += 3
                    key = (r << 16) | (gc << 8) | b
                    if key == 0:
                        continue
                    if key != last_key:
                        last_key = key
                        set_pen(create_pen(r, gc, b))
                    pixel(x, y)
        else:
            for y in range(MATRIX_HEIGHT):
                for x in range(MATRIX_WIDTH):
                    r = lut[buf[idx]]
                    gc = lut[buf[idx + 1]]
                    b = lut[buf[idx + 2]]
                    idx += 3
                    key = (r << 16) | (gc << 8) | b
                    if key == 0:
                        continue
                    if key != last_key:
                        last_key = key
                        set_pen(create_pen(r, gc, b))
                    if rot == 90:
                        pixel(31 - y, x)
                    elif rot == 180:
                        pixel(31 - x, 31 - y)
                    else:
                        pixel(y, 31 - x)

    @_micropython.native
    def _present_dirty_native(g, buf, lut, dirty_px, count, rot, black_pen):
        create_pen = g.create_pen
        set_pen = g.set_pen
        pixel = g.pixel
        last_key = -1
        last_fg_key = -1
        last_fg_pen = black_pen
        for i in range(count):
            px = dirty_px[i]
            idx = px * 3
            r = lut[buf[idx]]
            gc = lut[buf[idx + 1]]
            b = lut[buf[idx + 2]]
            key = (r << 16) | (gc << 8) | b
            if key != last_key:
                last_key = key
                if key == 0:
                    set_pen(black_pen)
                else:
                    if key != last_fg_key:
                        last_fg_key = key
                        last_fg_pen = create_pen(r, gc, b)
                    set_pen(last_fg_pen)
            y = px >> 5
            x = px & 31
            if rot == 0:
                pixel(x, y)
            elif rot == 90:
                pixel(31 - y, x)
            elif rot == 180:
                pixel(31 - x, 31 - y)
            else:
                pixel(y, 31 - x)
else:
    def _present_full_native(g, buf, lut, rot):
        create_pen = g.create_pen
        set_pen = g.set_pen
        pixel = g.pixel
        last_key = 0
        idx = 0
        for y in range(MATRIX_HEIGHT):
            for x in range(MATRIX_WIDTH):
                r = lut[buf[idx]]
                gc = lut[buf[idx + 1]]
                b = lut[buf[idx + 2]]
                idx += 3
                key = (r << 16) | (gc << 8) | b
                if key == 0:
                    continue
                if key != last_key:
                    last_key = key
                    set_pen(create_pen(r, gc, b))
                if rot == 0:
                    pixel(x, y)
                elif rot == 90:
                    pixel(31 - y, x)
                elif rot == 180:
                    pixel(31 - x, 31 - y)
                else:
                    pixel(y, 31 - x)

    def _present_dirty_native(g, buf, lut, dirty_px, count, rot, black_pen):
        create_pen = g.create_pen
        set_pen = g.set_pen
        pixel = g.pixel
        last_key = -1
        last_fg_key = -1
        last_fg_pen = black_pen
        for i in range(count):
            px = dirty_px[i]
            idx = px * 3
            r = lut[buf[idx]]
            gc = lut[buf[idx + 1]]
            b = lut[buf[idx + 2]]
            key = (r << 16) | (gc << 8) | b
            if key != last_key:
                last_key = key
                if key == 0:
                    set_pen(black_pen)
                else:
                    if key != last_fg_key:
                        last_fg_key = key
                        last_fg_pen = create_pen(r, gc, b)
                    set_pen(last_fg_pen)
            y = px >> 5
            x = px & 31
            if rot == 0:
                pixel(x, y)
            elif rot == 90:
                pixel(31 - y, x)
            elif rot == 180:
                pixel(31 - x, 31 - y)
            else:
                pixel(y, 31 - x)


class Interstate75Driver:
    """Hardware HUB75 presenter wrapping Pimoroni `interstate75` + `picographics`."""

    supports_brightness_lut = True

    def __init__(self, rotation=0):
        import interstate75 as i75_mod

        display_const = getattr(
            i75_mod,
            "DISPLAY_INTERSTATE75_32X32",
            getattr(i75_mod.Interstate75, "DISPLAY_INTERSTATE75_32X32", None),
        )
        self.i75 = i75_mod.Interstate75(display=display_const)
        self.graphics = self.i75.display
        self.rotation = rotation % 360
        self._black_pen = self.graphics.create_pen(0, 0, 0)
        self._prev_buf = bytearray(FRAME_BYTE_LEN)
        self._dirty_px = array("H", [0] * (MATRIX_WIDTH * MATRIX_HEIGHT))
        self._has_prev = False
        self._prev_rot = -1
        self._prev_brt = -1.0
        self._brt_lut = bytearray(range(256))
        self._lut_brt = 1.0

    def present(self, buf, brightness=1.0):
        brt = 0.05 if brightness < 0.05 else (1.0 if brightness > 1.0 else float(brightness))
        if brt != self._lut_brt:
            lut = self._brt_lut
            if brt >= 0.999:
                for v in range(256):
                    lut[v] = v
            else:
                for v in range(256):
                    lut[v] = _clamp8(v * brt)
            self._lut_brt = brt

        if (not self._has_prev) or (self.rotation != self._prev_rot) or (brt != self._prev_brt):
            g = self.graphics
            g.set_pen(self._black_pen)
            g.clear()
            _present_full_native(g, buf, self._brt_lut, self.rotation)
            self._prev_buf[:] = buf
            self._prev_rot = self.rotation
            self._prev_brt = brt
            self._has_prev = True
            self.i75.update()
            return

        count = _diff_pixels(buf, self._prev_buf, self._dirty_px, MATRIX_WIDTH * MATRIX_HEIGHT)
        if count > 0:
            _present_dirty_native(
                self.graphics,
                buf,
                self._brt_lut,
                self._dirty_px,
                count,
                self.rotation,
                self._black_pen,
            )
            self.i75.update()


class MatrixDisplay:
    """High-level 32x32 LED matrix renderer matching the backend prototype."""

    def __init__(self, driver=None, rotation=0):
        self.driver = driver
        self.rotation = rotation % 360
        self.canvas = Matrix32Canvas()
        self._bar_lut_key = None
        self._bar_lut = None
        self._wave_lut_key = None
        self._wave_lut = None

    def _get_bar_lut(self, max_h, rainbow, primary, secondary):
        key = (max_h, rainbow, primary, secondary)
        if key != self._bar_lut_key:
            denom = max(1, max_h - 1)
            if rainbow:
                lut = []
                for i in range(16):
                    band_hue = (i / 16.0) * 0.85
                    lut.append(
                        [hsv_to_rgb(band_hue, 1.0, 0.65 + 0.35 * (r / denom)) for r in range(max_h)]
                    )
            else:
                lut = [_lerp_rgb(secondary, primary, r / denom) for r in range(max_h)]
            self._bar_lut_key = key
            self._bar_lut = lut
        return self._bar_lut

    def _get_wave_lut(self, rainbow, primary, secondary):
        key = (rainbow, primary, secondary)
        if key != self._wave_lut_key:
            if rainbow:
                lut = [hsv_to_rgb((x / 32.0) * 0.85, 1.0, 0.72) for x in range(MATRIX_WIDTH)]
            else:
                lut = [_lerp_rgb(secondary, primary, x / 31.0) for x in range(MATRIX_WIDTH)]
            self._wave_lut_key = key
            self._wave_lut = lut
        return self._wave_lut

    def _present_canvas(self, brt):
        if self.driver is not None:
            if getattr(self.driver, "supports_brightness_lut", False):
                self.driver.present(self.canvas.buf, brightness=brt)
                return self.canvas.buf
            buf = self.canvas.apply_brightness(brt)
            self.driver.present(buf)
            return buf
        return self.canvas.apply_brightness(brt)

    def set_rotation(self, rotation):
        self.rotation = rotation % 360
        if self.driver is not None and hasattr(self.driver, "rotation"):
            self.driver.rotation = self.rotation

    def _draw_corner_brackets(self, tl_br, tr_bl, bottom_y=28):
        c = self.canvas
        c.fill_rect(0, 0, 4, 1, tl_br)
        c.fill_rect(0, 0, 1, 4, tl_br)
        c.fill_rect(28, bottom_y, 4, 1, tl_br)
        c.fill_rect(31, bottom_y - 3, 1, 4, tl_br)
        c.fill_rect(28, 0, 4, 1, tr_bl)
        c.fill_rect(31, 0, 1, 4, tr_bl)
        c.fill_rect(0, bottom_y, 4, 1, tr_bl)
        c.fill_rect(0, bottom_y - 3, 1, 4, tr_bl)

    def _draw_countdown_bar(self, remaining_sec, duration_sec, color):
        c = self.canvas
        dur = max(0.1, float(duration_sec or 1.0))
        ratio = max(0.0, min(1.0, float(remaining_sec or 0.0) / dur))
        filled = max(1, int(round(ratio * MATRIX_WIDTH))) if ratio > 0.0 else 0
        c.fill_rect(0, 30, MATRIX_WIDTH, 2, (16, 20, 30))
        if filled > 0:
            c.fill_rect(0, 30, filled, 2, color)

    def _render_speaker_overlay(self, overlay, t_sec):
        c = self.canvas
        pulse = 0.8 + 0.2 * math.sin(t_sec * 6.0)
        msg = overlay.get("message")
        is_group = bool(overlay.get("is_group", False))

        if msg:
            amber = (_clamp8(255 * pulse), _clamp8(155 * pulse), 28)
            self._draw_corner_brackets(amber, (255, 72, 64))
            label = str(msg).strip().upper()
            if label == "NO ACTIVE":
                label = "NO ACTIVE SPEAKERS"
            lines = wrap_text_3x5(label, max_chars=8, max_lines=3)
            line_h = 6
            total_h = len(lines) * line_h - 1
            start_y = max(5, (28 - total_h) // 2)
            for idx, line in enumerate(lines):
                col = amber if idx == 0 else (235, 240, 255)
                c.draw_centered_text(line, start_y + idx * line_h, col)
        else:
            cyan = (_clamp8(15 * pulse), _clamp8(235 * pulse), 255)
            magenta = (255, _clamp8(42 * pulse), _clamp8(168 * pulse))
            self._draw_corner_brackets(cyan, magenta if is_group else cyan)

            raw_total = int(overlay.get("total") or 0)
            total = min(7, max(1, raw_total))
            idx_raw = int(overlay.get("index") or 0)
            active_dot = idx_raw % total if raw_total > 0 else 0
            pips_w = total * 3 - 1
            start_x = (MATRIX_WIDTH - pips_w) // 2
            for i in range(total):
                dx = start_x + i * 3
                if i == active_dot:
                    dot_col = magenta if is_group else (0, 245, 255)
                else:
                    dot_col = (44, 52, 72)
                c.fill_rect(dx, 2, 2, 2, dot_col)

            lines = wrap_text_3x5(overlay.get("speaker_name") or "SPEAKER", max_chars=8, max_lines=3)
            if not lines:
                lines = ["SPEAKER"]
            line_step = 7 if len(lines) <= 2 else 6
            block_h = (len(lines) - 1) * line_step + 5
            start_y = 5 + max(0, (22 - block_h) // 2)
            for idx, line in enumerate(lines):
                col = (255, 255, 255) if idx == 0 else (140, 245, 255)
                c.draw_centered_text(line, start_y + idx * line_step, col)

        bar_col = (255, 64, 168) if is_group else (0, 235, 255)
        self._draw_countdown_bar(
            overlay.get("remaining_sec", 0.0),
            overlay.get("duration_sec", 3.0),
            bar_col,
        )

    def _render_local_osd(self, osd, t_sec):
        c = self.canvas
        kind = osd.get("kind", "status")

        if kind == "brightness":
            val = max(0.1, min(1.0, float(osd.get("value", 1.0))))
            pct = int(round(val * 100))
            amber = (255, 200, 48)
            white = (255, 255, 255)
            self._draw_corner_brackets(amber, (0, 235, 255))
            c.draw_centered_text("BRIGHT", 4, amber)
            c.draw_centered_text(str(pct) + "%", 11, white)
            c.fill_rect(4, 20, 24, 3, (28, 34, 48))
            meter_w = max(2, int(round(val * 24)))
            c.fill_rect(4, 20, meter_w, 3, amber)
            self._draw_countdown_bar(osd.get("remaining_sec", 1.0), osd.get("duration_sec", 1.8), amber)
            return

        if kind == "theme":
            theme = (osd.get("theme") or "RAINBOW").upper()
            p, s, a = get_theme_palette(theme, osd.get("palette"))
            self._draw_corner_brackets(p, s)
            label = theme.replace("_", " ")
            lines = wrap_text_3x5(label, max_chars=8, max_lines=2) or [theme[:8]]
            if len(lines) == 1:
                c.draw_centered_text(lines[0], 7, p)
            else:
                c.draw_centered_text(lines[0], 4, p)
                c.draw_centered_text(lines[1], 10, s)

            # Theme preview swatch strip
            if theme == "RAINBOW":
                for x in range(4, 28):
                    col = hsv_to_rgb((x - 4) / 24.0 * 0.85, 1.0, 1.0)
                    c.fill_rect(x, 19, 1, 4, col)
            else:
                c.fill_rect(4, 19, 8, 4, p)
                c.fill_rect(12, 19, 8, 4, s)
                c.fill_rect(20, 19, 8, 4, a)

            self._draw_countdown_bar(osd.get("remaining_sec", 1.0), osd.get("duration_sec", 1.8), p)
            return

        if kind == "mode":
            self._draw_mode_osd(osd, t_sec)
            return

        if kind == "no_music":
            self._draw_no_music_osd(osd, t_sec)
            return

        if kind == "viz_style":
            self._draw_viz_style_osd(osd, t_sec)
            return

        if kind == "art":
            self._draw_art_osd(osd, t_sec)
            return

        line1 = osd.get("line1") or ""
        line2 = osd.get("line2") or ""
        col = tuple(osd.get("color") or (0, 235, 255))
        self._draw_corner_brackets(col, (255, 255, 255))
        if line2:
            c.draw_centered_text(line1, 8, col)
            c.draw_centered_text(line2, 16, (255, 255, 255))
        else:
            c.draw_centered_text(line1, 13, col)

    def _draw_no_music_osd(self, osd, t_sec):
        c = self.canvas
        dur = max(0.01, float(osd.get("duration_sec", 4.3)))
        rem = max(0.0, float(osd.get("remaining_sec", dur)))
        elapsed = max(0.0, dur - rem)

        # Phase 1: show YTM VIS mode splash first when total duration > 3.2s
        if dur > 3.2 and elapsed < 1.6:
            phase1_osd = {
                "mode": "VISUALIZER",
                "index": int(osd.get("index") or 0),
                "total": int(osd.get("total") or 3),
                "remaining_sec": max(0.0, 1.6 - elapsed),
                "duration_sec": 1.6,
            }
            self._draw_mode_osd(phase1_osd, t_sec)
            return

        # Phase 2: Sleeping double eighth-note (♪/♫ + z Z) + NO MUSIC
        cyan = (0, 220, 255)
        violet = (145, 95, 255)
        self._draw_corner_brackets(cyan, violet)

        total = min(7, max(1, int(osd.get("total") or 3)))
        active_dot = int(osd.get("index") or 0) % total
        pips_w = total * 3 - 1
        start_x = (MATRIX_WIDTH - pips_w) // 2
        for i in range(total):
            dot_col = cyan if i == active_dot else (44, 52, 72)
            c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)

        glow = 0.78 + 0.22 * math.sin(t_sec * 3.0)
        note_col = (_clamp8(255 * glow), _clamp8(88 * glow), _clamp8(138 * glow))
        hi_col = (255, 195, 220)
        c.fill_rect(11, 8, 4, 2, note_col)
        c.fill_rect(15, 7, 3, 2, note_col)
        c.fill_rect(11, 10, 1, 6, note_col)
        c.fill_rect(17, 9, 1, 6, note_col)
        c.fill_rect(9, 15, 3, 2, note_col)
        c.set_pixel(10, 17, note_col)
        c.set_pixel(10, 15, hi_col)
        c.fill_rect(15, 14, 3, 2, note_col)
        c.set_pixel(16, 16, note_col)
        c.set_pixel(16, 14, hi_col)

        bob = int(t_sec * 2.5) % 3
        z_col = (80, 230, 255)
        zx, zy = 20, 13 - bob
        c.fill_rect(zx, zy, 3, 1, z_col)
        c.set_pixel(zx + 1, zy + 1, z_col)
        c.fill_rect(zx, zy + 2, 3, 1, z_col)

        Z_col = (175, 135, 255)
        Zx, Zy = 22, 8 - ((bob + 1) % 3)
        c.fill_rect(Zx, Zy, 4, 1, Z_col)
        c.set_pixel(Zx + 2, Zy + 1, Z_col)
        c.set_pixel(Zx + 1, Zy + 2, Z_col)
        c.fill_rect(Zx, Zy + 3, 4, 1, Z_col)

        c.draw_centered_text("IDLE", 22, (255, 255, 255))
        phase2_dur = max(0.5, dur - 1.6) if dur > 3.2 else dur
        self._draw_countdown_bar(rem, phase2_dur, cyan)

    def _draw_viz_style_osd(self, osd, t_sec):
        c = self.canvas
        style_name = (osd.get("mode") or "BARS").strip().upper()
        cyan = (0, 235, 255)
        magenta = (255, 42, 168)
        self._draw_corner_brackets(cyan, magenta)

        total = min(7, max(1, int(osd.get("total") or 4)))
        active_dot = int(osd.get("index") or 0) % total
        pips_w = total * 3 - 1
        start_x = (MATRIX_WIDTH - pips_w) // 2
        for i in range(total):
            dot_col = cyan if i == active_dot else (44, 52, 72)
            c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)

        if style_name == "MIRROR":
            c.fill_rect(8, 12, 16, 1, (220, 248, 255))
            heights = (2, 5, 3, 5, 2)
            for idx, h in enumerate(heights):
                x = 9 + idx * 3
                col = cyan if idx % 2 == 0 else magenta
                c.fill_rect(x, 12 - h, 2, h, col)
                c.fill_rect(x, 13, 2, h, col)
        elif style_name == "DOTS":
            blocks = ((1, 2, 3), (1, 2), (1, 2, 3, 4), (1, 2))
            for idx, levels in enumerate(blocks):
                x = 9 + idx * 4
                for lvl in levels:
                    py = 19 - lvl * 3
                    col = (255, 230, 80) if lvl == max(levels) else cyan
                    c.fill_rect(x, py, 2, 2, col)
        elif style_name == "WAVE":
            for x in range(8, 24):
                wy = 12 + int(round(math.sin(t_sec * 5.0 + x * 0.5) * 4.0))
                col = (255, 64, 180) if x % 4 < 2 else cyan
                c.set_pixel(x, wy, (255, 255, 255))
                if wy < 12:
                    c.fill_rect(x, wy + 1, 1, 12 - wy, col)
                elif wy > 12:
                    c.fill_rect(x, 12, 1, wy - 12, col)
        else:
            cols = (
                (4, cyan),
                (9, (50, 235, 140)),
                (6, (255, 220, 40)),
                (11, magenta),
                (5, (255, 95, 40)),
            )
            for idx, (h, col) in enumerate(cols):
                x = 9 + idx * 3
                c.fill_rect(x, 19 - h, 2, h, col)

        c.draw_centered_text(style_name, 22, (255, 255, 255))
        self._draw_countdown_bar(osd.get("remaining_sec", 1.8), osd.get("duration_sec", 1.8), cyan)

    def _draw_art_osd(self, osd, t_sec):
        c = self.canvas
        raw = (osd.get("mode") or "AUTO").strip().upper()
        total = min(10, max(1, int(osd.get("total") or 10)))
        active_dot = int(osd.get("index") or 0) % total
        step = 2 if total > 7 else 3
        dot_w = 1 if step == 2 else 2
        pips_w = (total - 1) * step + dot_w
        start_x = (MATRIX_WIDTH - pips_w) // 2

        if raw == "AUTO":
            mint = (40, 245, 165)
            cyan = (0, 225, 255)
            self._draw_corner_brackets(mint, cyan)
            for i in range(total):
                dot_col = mint if i == active_dot else (44, 52, 72)
                c.fill_rect(start_x + i * step, 2, dot_w, 2, dot_col)

            top_arc = (
                (10, 11), (10, 10), (11, 9), (12, 8), (13, 7),
                (14, 7), (15, 7), (16, 7), (17, 7), (18, 8), (19, 9),
            )
            bot_arc = (
                (21, 13), (21, 14), (20, 15), (19, 16), (18, 17),
                (17, 17), (16, 17), (15, 17), (14, 17), (13, 16), (12, 15),
            )
            for ax, ay in top_arc:
                c.set_pixel(ax, ay, (0, 235, 255))
            for ax, ay in ((20, 10), (20, 9), (20, 8), (19, 10), (18, 10)):
                c.set_pixel(ax, ay, (0, 235, 255))
            for ax, ay in bot_arc:
                c.set_pixel(ax, ay, mint)
            for ax, ay in ((11, 14), (11, 15), (11, 16), (12, 14), (13, 14)):
                c.set_pixel(ax, ay, mint)

            n_pts = len(top_arc)
            pos = int(t_sec * 10.0) % n_pts
            prev_pos = (pos - 1) % n_pts
            for arc in (top_arc, bot_arc):
                px1, py1 = arc[pos]
                px0, py0 = arc[prev_pos]
                c.set_pixel(px1, py1, (255, 255, 255))
                c.set_pixel(px0, py0, (255, 255, 255))

            c.draw_centered_text("AUTO", 22, (255, 255, 255))
            self._draw_countdown_bar(osd.get("remaining_sec", 1.8), osd.get("duration_sec", 1.8), mint)
            return

        purple = (195, 65, 255)
        cyan = (0, 235, 255)
        self._draw_corner_brackets(purple, cyan)
        for i in range(total):
            dot_col = purple if i == active_dot else (44, 52, 72)
            c.fill_rect(start_x + i * step, 2, dot_w, 2, dot_col)

        label = pixel_art.SCENE_OSD_LABELS.get(raw, raw[:8])
        c.draw_centered_text("ART", 7, cyan)
        c.draw_centered_text(label, 16, (255, 255, 255))
        self._draw_countdown_bar(osd.get("remaining_sec", 1.8), osd.get("duration_sec", 1.8), purple)

    def _draw_mode_osd(self, osd, t_sec):
        c = self.canvas
        mode = (osd.get("mode") or "VISUALIZER").strip().upper()
        total = min(5, max(1, int(osd.get("total") or 3)))
        idx_raw = int(osd.get("index") or 0)
        active_dot = idx_raw % total

        if mode == "VISUALIZER_ONLY":
            tl_br = (0, 235, 255)
            tr_bl = (255, 148, 42)
            accent = (0, 235, 255)
            label = "VISUAL"
        elif mode == "PIXEL_ART":
            tl_br = (195, 65, 255)
            tr_bl = (0, 235, 255)
            accent = (195, 65, 255)
            label = "8-BIT"
        else:
            tl_br = (255, 18, 48)
            tr_bl = (255, 118, 30)
            accent = (255, 18, 48)
            label = "YTM VIS"

        self._draw_corner_brackets(tl_br, tr_bl)

        # 3 top pagination pips at y=2..3 (x=12..19 for total=3)
        pips_w = total * 3 - 1
        start_x = (MATRIX_WIDTH - pips_w) // 2
        for i in range(total):
            dx = start_x + i * 3
            dot_col = accent if i == active_dot else (44, 52, 72)
            c.fill_rect(dx, 2, 2, 2, dot_col)

        if mode == "VISUALIZER_ONLY":
            # Record player / turntable at x=8..23, y=7..18
            c.fill_rect(8, 7, 16, 12, (128, 72, 28))
            c.fill_rect(9, 8, 14, 10, (176, 108, 46))
            cx, cy = 14, 12
            for dy in range(-5, 6):
                for dx in range(-5, 6):
                    r = math.sqrt(dx * dx + dy * dy)
                    if r <= 4.7:
                        c.set_pixel(cx + dx, cy + dy, (22, 24, 34))
            # Rotating vinyl sheen pixels
            phase = int(t_sec * 6.0) % 4
            sheen_offsets = (
                ((-3, -1), (-2, -2), (3, 1), (2, 2)),
                ((-1, -3), (1, -3), (1, 3), (-1, 3)),
                ((2, -2), (3, -1), (-2, 2), (-3, 1)),
                ((3, 0), (2, -1), (-3, 0), (-2, 1)),
            )[phase]
            for sdx, sdy in sheen_offsets:
                c.set_pixel(cx + sdx, cy + sdy, (95, 108, 130))
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    if math.sqrt(dx * dx + dy * dy) <= 1.5:
                        c.set_pixel(cx + dx, cy + dy, (255, 62, 48))
            c.set_pixel(cx, cy, (255, 255, 255))
            # Silver tonearm pivot (2x2 at 21,8) angled down-left to stylus (18,14)
            silver = (205, 215, 230)
            c.fill_rect(21, 8, 2, 2, silver)
            for ax, ay in ((20, 10), (20, 11), (19, 12), (19, 13)):
                c.set_pixel(ax, ay, silver)
            c.set_pixel(18, 14, (0, 235, 255))
        elif mode == "PIXEL_ART":
            # Mini Tetris U-shaped well at x=8..23, y=6..19
            well = (32, 42, 68)
            c.fill_rect(8, 6, 1, 14, well)
            c.fill_rect(23, 6, 1, 14, well)
            c.fill_rect(8, 19, 16, 1, well)
            # Stacked 2x2 tetrominoes along bottom
            c.fill_rect(9, 17, 6, 2, (0, 235, 255))   # Cyan I
            c.fill_rect(9, 15, 4, 2, (255, 42, 64))   # Red
            c.fill_rect(15, 15, 4, 4, (255, 225, 32)) # Yellow O
            c.fill_rect(19, 15, 2, 2, (52, 240, 72))  # Green
            c.fill_rect(19, 17, 4, 2, (52, 240, 72))
            # Falling purple T-piece
            dy = int(t_sec * 3.0) % 3
            ty = 7 + dy * 2
            purple = (195, 65, 255)
            c.fill_rect(15, ty, 2, 2, purple)
            c.fill_rect(13, ty + 2, 6, 2, purple)
        else:
            # YouTube Music logo centered at (16, 12)
            cx, cy = 16, 12
            red = (255, 18, 48)
            white = (255, 255, 255)
            for dy in range(-6, 7):
                for dx in range(-6, 7):
                    r = math.sqrt(dx * dx + dy * dy)
                    if r <= 6.2:
                        if 3.8 <= r <= 4.9:
                            c.set_pixel(cx + dx, cy + dy, white)
                        else:
                            c.set_pixel(cx + dx, cy + dy, red)
            # Crisp white right-pointing play triangle (x=14..18, y=10..14)
            c.fill_rect(14, 10, 2, 5, white)
            c.fill_rect(16, 11, 2, 3, white)
            c.set_pixel(18, 12, white)

        c.draw_centered_text(label, 22, (255, 255, 255))
        self._draw_countdown_bar(osd.get("remaining_sec", 1.0), osd.get("duration_sec", 2.5), accent)

    def _draw_progress_bar(self, state, primary, accent):
        c = self.canvas
        c.fill_rect(0, 31, MATRIX_WIDTH, 1, (16, 18, 24))
        duration = state.get("duration_sec") or 0.0
        pos = state.get("position_sec") or 0.0
        if duration > 0.0:
            ratio = max(0.0, min(1.0, float(pos) / float(duration)))
            filled = max(1, int(round(ratio * MATRIX_WIDTH)))
            c.fill_rect(0, 31, filled, 1, primary)
            c.set_pixel(min(MATRIX_WIDTH - 1, filled - 1), 31, accent)

    def _draw_spectrum_bars(
        self,
        bands,
        peaks,
        top_y,
        bottom_y,
        primary,
        secondary,
        accent,
        rainbow=False,
    ):
        c = self.canvas
        buf = c.buf
        max_h = max(1, bottom_y - top_y + 1)
        lut = self._get_bar_lut(max_h, rainbow, primary, secondary)
        peak_color = (255, 255, 255) if rainbow else accent
        pr, pg, pb = peak_color

        for i in range(16):
            val = bands[i] if i < len(bands) else 0.0
            if val < 0.0:
                val = 0.0
            elif val > 1.0:
                val = 1.0

            pk = peaks[i] if i < len(peaks) else val
            if pk < 0.0:
                pk = 0.0
            elif pk > 1.0:
                pk = 1.0

            bar_h = int(round(val * max_h))
            x0 = i * 2
            col_lut = lut[i] if rainbow else lut

            for row_offset in range(bar_h):
                py = bottom_y - row_offset
                if 0 <= py < MATRIX_HEIGHT:
                    r, g_c, b = col_lut[row_offset]
                    idx = (py * MATRIX_WIDTH + x0) * 3
                    buf[idx] = r
                    buf[idx + 1] = g_c
                    buf[idx + 2] = b
                    buf[idx + 3] = r
                    buf[idx + 4] = g_c
                    buf[idx + 5] = b

            if pk > 0.08:
                peak_y = max(top_y, bottom_y - int(round(pk * (max_h - 1))))
                if 0 <= peak_y < MATRIX_HEIGHT:
                    idx = (peak_y * MATRIX_WIDTH + x0) * 3
                    buf[idx] = pr
                    buf[idx + 1] = pg
                    buf[idx + 2] = pb
                    buf[idx + 3] = pr
                    buf[idx + 4] = pg
                    buf[idx + 5] = pb

    def _draw_pause_badge(self):
        c = self.canvas
        c.fill_rect(25, 1, 6, 7, (0, 0, 0), alpha=0.85)
        c.fill_rect(26, 2, 1, 5, (255, 255, 255))
        c.fill_rect(29, 2, 1, 5, (255, 255, 255))

    def _draw_center_pause_icon(self, center_y, color, t_sec):
        pulse = 0.72 + 0.28 * math.sin(t_sec * 3.0)
        col = (_clamp8(color[0] * pulse), _clamp8(color[1] * pulse), _clamp8(color[2] * pulse))
        top_y = center_y - 3
        self.canvas.fill_rect(12, top_y, 2, 7, col)
        self.canvas.fill_rect(18, top_y, 2, 7, col)

    @staticmethod
    def _static_fade_alpha(local_t, duration, fade=0.25):
        if duration <= fade * 2.0:
            return 1.0
        if local_t < fade:
            return max(0.15, local_t / fade)
        if local_t > duration - fade:
            return max(0.15, (duration - local_t) / fade)
        return 1.0

    def _draw_static_track_cards(self, title, artist, accent, t_sec):
        c = self.canvas
        title_clean = " ".join((title or "YOUTUBE MUSIC").strip().upper().split())
        artist_clean = " ".join((artist or "PLAYING").strip().upper().split())

        if len(title_clean) <= 8 and len(artist_clean) <= 8:
            c.draw_centered_text(title_clean, 1, (255, 255, 255))
            c.draw_centered_text(artist_clean, 7, accent)
            return

        cards = []
        title_cards = build_static_cards_3x5(title_clean, max_chars=8) or [["MUSIC"]]
        for card_lines in title_cards:
            dur = 3.4 if len(card_lines) > 1 else 2.4
            cards.append((card_lines, (255, 255, 255), dur))

        artist_cards = build_static_cards_3x5(artist_clean, max_chars=8) or [["ARTIST"]]
        for card_lines in artist_cards:
            cards.append((card_lines, accent, 2.8))

        total_dur = 0.0
        for _, _, dur in cards:
            total_dur += dur

        pos = t_sec % total_dur
        acc = 0.0
        chosen_lines, chosen_col, chosen_dur, local_t = cards[0][0], cards[0][1], cards[0][2], 0.0
        for lines, col, dur in cards:
            if pos < acc + dur:
                chosen_lines, chosen_col, chosen_dur = lines, col, dur
                local_t = pos - acc
                break
            acc += dur

        alpha = self._static_fade_alpha(local_t, chosen_dur)
        if len(chosen_lines) == 1:
            c.draw_centered_text(chosen_lines[0], 4, chosen_col, alpha=alpha)
        else:
            c.draw_centered_text(chosen_lines[0], 1, chosen_col, alpha=alpha)
            c.draw_centered_text(chosen_lines[1], 7, chosen_col, alpha=alpha)

    def _resolve_palette(self, state, color_theme):
        raw_pal = state.get("palette")
        if color_theme == "RAINBOW" and raw_pal and len(raw_pal) >= 3:
            return (
                tuple(raw_pal[0]),
                tuple(raw_pal[1]),
                tuple(raw_pal[2]),
            )
        return get_theme_palette(color_theme, raw_pal)

    def _render_visualizer_mode(self, state, bands, peaks, color_theme, text_style, t_sec):
        primary, secondary, accent = self._resolve_palette(state, color_theme)
        title = state.get("title") or "YOUTUBE MUSIC"
        artist = state.get("artist") or state.get("album") or "PLAYING"

        if text_style == "SCROLL":
            self.canvas.draw_marquee_text(title, 1, (255, 255, 255), t_sec, speed_px_per_sec=11.5)
            self.canvas.draw_marquee_text(artist, 7, accent, t_sec, speed_px_per_sec=12.5)
        else:
            self._draw_static_track_cards(title, artist, accent, t_sec)

        self._draw_spectrum_bars(
            bands=bands,
            peaks=peaks,
            top_y=14,
            bottom_y=29,
            primary=primary,
            secondary=secondary,
            accent=accent,
            rainbow=(color_theme == "RAINBOW"),
        )
        if state.get("state") == "PAUSED":
            self._draw_center_pause_icon(21, accent, t_sec)
        self._draw_progress_bar(state, primary, accent)

    def _render_visualizer_only_mode(self, state, bands, peaks, color_theme, t_sec=0.0):
        primary, secondary, accent = self._resolve_palette(state, color_theme)
        rainbow = color_theme == "RAINBOW"
        style = (state.get("visualizer_style") or "BARS").strip().upper()
        c = self.canvas

        if style == "MIRROR":
            any_energy = False
            buf = c.buf
            lut = self._get_bar_lut(14, rainbow, primary, secondary)
            pk_col = (255, 255, 255) if rainbow else accent
            pr, pg, pb = pk_col
            for i in range(16):
                val = bands[i] if i < len(bands) else 0.0
                if val < 0.0:
                    val = 0.0
                elif val > 1.0:
                    val = 1.0
                pk = peaks[i] if i < len(peaks) else val
                if pk < 0.0:
                    pk = 0.0
                elif pk > 1.0:
                    pk = 1.0
                if val > 0.02 or pk > 0.05:
                    any_energy = True
                half_h = int(round(val * 14))
                x0 = i * 2
                col_lut = lut[i] if rainbow else lut
                for offset in range(half_h):
                    r, g_c, b = col_lut[offset]
                    idx1 = ((15 - offset) * MATRIX_WIDTH + x0) * 3
                    buf[idx1] = r
                    buf[idx1 + 1] = g_c
                    buf[idx1 + 2] = b
                    buf[idx1 + 3] = r
                    buf[idx1 + 4] = g_c
                    buf[idx1 + 5] = b
                    idx2 = ((16 + offset) * MATRIX_WIDTH + x0) * 3
                    buf[idx2] = r
                    buf[idx2 + 1] = g_c
                    buf[idx2 + 2] = b
                    buf[idx2 + 3] = r
                    buf[idx2 + 4] = g_c
                    buf[idx2 + 5] = b
                if pk > 0.08:
                    pk_off = min(14, int(round(pk * 14)))
                    idx1 = ((15 - pk_off) * MATRIX_WIDTH + x0) * 3
                    buf[idx1] = pr
                    buf[idx1 + 1] = pg
                    buf[idx1 + 2] = pb
                    buf[idx1 + 3] = pr
                    buf[idx1 + 4] = pg
                    buf[idx1 + 5] = pb
                    idx2 = ((16 + pk_off) * MATRIX_WIDTH + x0) * 3
                    buf[idx2] = pr
                    buf[idx2 + 1] = pg
                    buf[idx2 + 2] = pb
                    buf[idx2 + 3] = pr
                    buf[idx2 + 4] = pg
                    buf[idx2 + 5] = pb
            if not any_energy:
                for i in range(16):
                    wave = 0.14 + 0.08 * (0.5 + 0.5 * math.sin(t_sec * 1.8 + i * 0.4))
                    if rainbow:
                        col = hsv_to_rgb((i / 16.0) * 0.85, 1.0, wave)
                    else:
                        base = _lerp_rgb(secondary, primary, i / 15.0)
                        col = (_clamp8(base[0] * wave), _clamp8(base[1] * wave), _clamp8(base[2] * wave))
                    x0 = i * 2
                    c.set_pixel(x0, 15, col)
                    c.set_pixel(x0 + 1, 15, col)
                    c.set_pixel(x0, 16, col)
                    c.set_pixel(x0 + 1, 16, col)
            return

        if style == "DOTS":
            lut = self._get_bar_lut(9, rainbow, primary, secondary)
            cap_col = (255, 255, 255) if rainbow else accent
            for i in range(16):
                val = bands[i] if i < len(bands) else 0.0
                if val < 0.0:
                    val = 0.0
                elif val > 1.0:
                    val = 1.0
                pk = peaks[i] if i < len(peaks) else val
                if pk < 0.0:
                    pk = 0.0
                elif pk > 1.0:
                    pk = 1.0
                n_blocks = int(round(val * 9))
                x0 = i * 2
                col_lut = lut[i] if rainbow else lut
                for b_idx in range(n_blocks):
                    py = 28 - b_idx * 3
                    c.fill_rect(x0, py, 2, 2, col_lut[b_idx])
                if pk > 0.08:
                    cap_y = max(2, 29 - int(round(pk * 27)))
                    c.set_pixel(x0, cap_y, cap_col)
                    c.set_pixel(x0 + 1, cap_y, cap_col)
        elif style == "WAVE":
            prev_y = None
            wave_lut = self._get_wave_lut(rainbow, primary, secondary)
            head_col = (255, 255, 255) if rainbow else accent
            for x in range(MATRIX_WIDTH):
                pos = x * 15.0 / 31.0
                idx0 = int(pos)
                idx1 = min(15, idx0 + 1)
                frac = pos - idx0
                v0 = bands[idx0] if idx0 < len(bands) else 0.0
                v1 = bands[idx1] if idx1 < len(bands) else 0.0
                amp = v0 + (v1 - v0) * frac
                if amp < 0.0:
                    amp = 0.0
                elif amp > 1.0:
                    amp = 1.0
                if amp < 0.02:
                    y_val = 15 if (x % 2 == 0) else 16
                    wave_brt = 0.14 + 0.08 * (0.5 + 0.5 * math.sin(t_sec * 1.8 + x * 0.25))
                    if rainbow:
                        col = hsv_to_rgb((x / 32.0) * 0.85, 1.0, wave_brt)
                    else:
                        base = wave_lut[x]
                        col = (_clamp8(base[0] * wave_brt), _clamp8(base[1] * wave_brt), _clamp8(base[2] * wave_brt))
                    c.set_pixel(x, y_val, col)
                    prev_y = y_val
                    continue

                osc = math.sin(t_sec * 7.5 + x * 0.42)
                wy = int(round(15.5 + osc * amp * 13.0))
                if wy < 2:
                    wy = 2
                elif wy > 30:
                    wy = 30
                body_col = wave_lut[x]
                if wy < 15:
                    c.fill_rect(x, wy, 1, 16 - wy, body_col)
                elif wy > 16:
                    c.fill_rect(x, 16, 1, wy - 15, body_col)
                if prev_y is not None and abs(wy - prev_y) > 1:
                    y_lo = min(wy, prev_y)
                    y_hi = max(wy, prev_y)
                    c.fill_rect(x, y_lo, 1, y_hi - y_lo + 1, body_col)
                c.set_pixel(x, wy, head_col)
                prev_y = wy
            return
        else:
            self._draw_spectrum_bars(
                bands=bands,
                peaks=peaks,
                top_y=2,
                bottom_y=30,
                primary=primary,
                secondary=secondary,
                accent=accent,
                rainbow=rainbow,
            )

        for i in range(16):
            wave = 0.14 + 0.08 * (0.5 + 0.5 * math.sin(t_sec * 1.8 + i * 0.4))
            if rainbow:
                col = hsv_to_rgb((i / 16.0) * 0.85, 1.0, wave)
            else:
                base = _lerp_rgb(secondary, primary, i / 15.0)
                col = (
                    _clamp8(base[0] * wave),
                    _clamp8(base[1] * wave),
                    _clamp8(base[2] * wave),
                )
            x0 = i * 2
            c.set_pixel(x0, 31, col)
            c.set_pixel(x0 + 1, 31, col)

    def render_frame(
        self,
        state,
        bands,
        peaks=None,
        t_sec=0.0,
        overlay=None,
        local_osd=None,
        brightness=None,
    ):
        """Render the current frame into canvas.buf, scale brightness, and present."""
        self.canvas.clear()

        brt = state.get("brightness", 0.95) if brightness is None else brightness

        if local_osd is not None:
            self._render_local_osd(local_osd, t_sec)
        elif overlay is not None and overlay.get("active"):
            self._render_speaker_overlay(overlay, t_sec)
        else:
            mode = (state.get("display_mode") or "VISUALIZER").upper()
            active = bool(state.get("active", False))
            color_theme = (state.get("color_theme") or "RAINBOW").upper()
            peak_vals = peaks if peaks is not None else bands
            if mode == "VISUALIZER_ONLY":
                pixel_art.unload_packs()
                self._render_visualizer_only_mode(state, bands, peak_vals, color_theme, t_sec)
            elif mode == "PIXEL_ART" or not active:
                scene = state.get("pixel_art_scene") or "AUTO"
                art_pack = state.get("art_pack") or "CLASSIC"
                pixel_art.render_pixel_art(self.canvas, scene, t_sec, pack=art_pack)
            else:
                pixel_art.unload_packs()
                text_style = (state.get("text_style") or "STATIC").upper()
                self._render_visualizer_mode(
                    state, bands, peak_vals, color_theme, text_style, t_sec
                )

        return self._present_canvas(brt)

    def render_setup_screen(self, ap_ssid, ip_addr="192.168.4.1", t_sec=0.0, brightness=0.8):
        """Render the captive Soft-AP provisioning screen (`SETUP` + AP SSID)."""
        c = self.canvas
        c.clear()

        pulse = 0.75 + 0.25 * math.sin(t_sec * 5.0)
        cyan = (_clamp8(20 * pulse), _clamp8(230 * pulse), 255)
        amber = (255, _clamp8(180 * pulse), 40)

        self._draw_corner_brackets(cyan, amber, bottom_y=31)
        c.draw_centered_text("SETUP", 4, amber)
        c.draw_marquee_text(ap_ssid or "YTM-MATRIX", 13, (255, 255, 255), t_sec, speed_px_per_sec=10.0, clip_x0=2, clip_x1=30, center_if_fits=True)
        c.draw_marquee_text(ip_addr or "192.168.4.1", 21, cyan, t_sec, speed_px_per_sec=9.0, clip_x0=2, clip_x1=30, center_if_fits=True)

        return self._present_canvas(brightness)

    def _draw_wifi_icon(self, cx, cy, color, t_sec):
        """Draw an animated upward-facing Wi-Fi radar icon centered around (cx, cy)."""
        c = self.canvas
        level = int(t_sec * 3.0) % 4
        dim = (24, 36, 52)
        white = (255, 255, 255)

        # Base dot
        c.fill_rect(cx - 1, cy - 1, 2, 2, white)

        # 3 concentric upward-facing arcs
        arcs = (
            (1, 3.0, 4.3),
            (2, 5.8, 7.1),
            (3, 8.6, 9.9),
        )
        for ring_idx, r_min, r_max in arcs:
            col = color if level >= ring_idx else dim
            max_r = int(r_max) + 1
            for dy in range(-max_r, 0):
                for dx in range(-max_r, max_r + 1):
                    if abs(dx) > (-dy + 1):
                        continue
                    r = math.sqrt(dx * dx + dy * dy)
                    if r_min <= r <= r_max:
                        c.set_pixel(cx + dx, cy + dy, col)

    def render_wifi_status_screen(self, attempt, total, t_sec=0.0, brightness=0.8):
        """Render boot Wi-Fi connecting screen with animated Wi-Fi radar icon."""
        c = self.canvas
        c.clear()
        cyan = (0, 235, 255)
        self._draw_corner_brackets(cyan, (255, 255, 255), bottom_y=31)
        c.draw_centered_text("WIFI", 2, cyan)
        self._draw_wifi_icon(16, 20, cyan, t_sec)
        c.draw_centered_text(str(attempt) + "/" + str(total), 24, (255, 255, 255))
        return self._present_canvas(brightness)

    def render_status_screen(self, line1, line2="", color=(0, 235, 255), t_sec=0.0, brightness=0.8):
        """Render a concise 1-2 line status message (e.g. WIFI / CONNECT)."""
        c = self.canvas
        c.clear()
        self._draw_corner_brackets(color, (255, 255, 255), bottom_y=31)
        if line2:
            c.draw_centered_text(line1, 8, color)
            c.draw_marquee_text(line2, 16, (255, 255, 255), t_sec, speed_px_per_sec=10.0, clip_x0=2, clip_x1=30, center_if_fits=True)
        else:
            c.draw_centered_text(line1, 13, color)
        return self._present_canvas(brightness)
