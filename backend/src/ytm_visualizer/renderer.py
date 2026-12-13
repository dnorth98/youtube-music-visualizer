"""Software 32x32 RGB888 LED matrix renderer and simulated audio engine."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .artwork import get_theme_palette


def hsv_to_rgb(h: float, s: float, v: float) -> tuple[int, int, int]:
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
from .models import (
    ArtPack,
    ColorPalette,
    ColorTheme,
    DisplayMode,
    NowPlaying,
    PixelArtScene,
    PlayerState,
    SpeakerOverlay,
    TextStyle,
    VisualizerStyle,
)

NO_MUSIC_INTRO_SEC = 1.6
from .pixel_art import SCENE_OSD_LABELS, render_pixel_art

MATRIX_WIDTH = 32
MATRIX_HEIGHT = 32
FRAME_BYTE_LEN = MATRIX_WIDTH * MATRIX_HEIGHT * 3

FONT_3X5: dict[str, tuple[str, ...]] = {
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


def _clamp8(val: float) -> int:
    return max(0, min(255, int(val)))


def _lerp_rgb(
    c1: tuple[int, int, int], c2: tuple[int, int, int], t: float
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        _clamp8(c1[0] + (c2[0] - c1[0]) * t),
        _clamp8(c1[1] + (c2[1] - c1[1]) * t),
        _clamp8(c1[2] + (c2[2] - c1[2]) * t),
    )


def wrap_text_3x5(text: str, max_chars: int = 8, max_lines: int | None = 3) -> list[str]:
    """Wrap text cleanly into lines of <= max_chars for static 3x5 LED display."""
    clean = " ".join((text or "").strip().upper().split())
    if not clean:
        return []

    words = clean.split(" ")
    tokens: list[str] = []
    for word in words:
        if len(word) <= max_chars:
            tokens.append(word)
        else:
            n_chunks = (len(word) + max_chars - 1) // max_chars
            chunk_len = (len(word) + n_chunks - 1) // n_chunks
            for i in range(0, len(word), chunk_len):
                tokens.append(word[i : i + chunk_len])

    lines: list[str] = []
    current = ""
    for tok in tokens:
        if not current:
            current = tok
        elif len(current) + 1 + len(tok) <= max_chars:
            current = f"{current} {tok}"
        else:
            lines.append(current)
            current = tok
    if current:
        lines.append(current)

    if max_lines is not None and len(lines) > max_lines:
        return lines[:max_lines]
    return lines


def _split_long_word_3x5(word: str, max_chars: int = 8) -> list[str]:
    """Split a word > max_chars into <= max_chars chunks, hyphenating when needed."""
    if len(word) <= max_chars:
        return [word]

    best_idx = -1
    best_dist = float(len(word))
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
    sizes: list[int] = []
    for i in range(n_chunks):
        sz = base + (1 if i < rem else 0)
        if i < n_chunks - 1 and sz > step_max:
            sz = step_max
        sizes.append(sz)
    diff = len(word) - sum(sizes)
    if diff > 0:
        sizes[-1] += diff

    chunks: list[str] = []
    pos = 0
    for i, sz in enumerate(sizes):
        part = word[pos : pos + sz]
        pos += sz
        if i < n_chunks - 1:
            part += "-"
        chunks.append(part)
    return chunks


def _split_static_segments(clean_text: str) -> list[tuple[str, bool]]:
    """Split cleaned uppercase text into (segment_text, is_bracketed) pairs."""
    raw_parts: list[tuple[str, bool]] = []
    buf: list[str] = []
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

    segments: list[tuple[str, bool]] = []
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


def _pack_short_words(words: list[str], max_chars: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for w in words:
        if not current:
            current = w
        elif len(current) + 1 + len(w) <= max_chars:
            current = f"{current} {w}"
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def build_static_cards_3x5(text: str, max_chars: int = 8) -> list[list[str]]:
    """Group text into clean 1-2 line cards without awkward mid-word or subtitle cuts."""
    clean = " ".join((text or "").strip().upper().split())
    if not clean:
        return []

    cards: list[list[str]] = []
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

        run: list[str] = []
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


class Matrix32Canvas:
    """Reusable 32x32 RGB888 software framebuffer."""

    def __init__(self, fill: tuple[int, int, int] = (0, 0, 0)) -> None:
        self.buf = bytearray(FRAME_BYTE_LEN)
        if fill != (0, 0, 0):
            self.clear(fill)

    def clear(self, fill: tuple[int, int, int] = (0, 0, 0)) -> None:
        if fill == (0, 0, 0):
            self.buf[:] = b"\x00" * FRAME_BYTE_LEN
            return
        r, g, b = fill
        row = bytes((_clamp8(r), _clamp8(g), _clamp8(b))) * MATRIX_WIDTH
        for y in range(MATRIX_HEIGHT):
            start = y * MATRIX_WIDTH * 3
            self.buf[start : start + len(row)] = row

    def set_pixel(
        self, x: int, y: int, rgb: tuple[int, int, int], alpha: float = 1.0
    ) -> None:
        if x < 0 or x >= MATRIX_WIDTH or y < 0 or y >= MATRIX_HEIGHT:
            return
        idx = (y * MATRIX_WIDTH + x) * 3
        if alpha >= 0.999:
            self.buf[idx] = _clamp8(rgb[0])
            self.buf[idx + 1] = _clamp8(rgb[1])
            self.buf[idx + 2] = _clamp8(rgb[2])
            return
        if alpha <= 0.0:
            return
        inv = 1.0 - alpha
        self.buf[idx] = _clamp8(self.buf[idx] * inv + rgb[0] * alpha)
        self.buf[idx + 1] = _clamp8(self.buf[idx + 1] * inv + rgb[1] * alpha)
        self.buf[idx + 2] = _clamp8(self.buf[idx + 2] * inv + rgb[2] * alpha)

    def fill_rect(
        self, x: int, y: int, w: int, h: int, rgb: tuple[int, int, int], alpha: float = 1.0
    ) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(MATRIX_WIDTH, x + w)
        y1 = min(MATRIX_HEIGHT, y + h)
        if x0 >= x1 or y0 >= y1 or alpha <= 0.0:
            return
        if alpha >= 0.999:
            row = bytes((_clamp8(rgb[0]), _clamp8(rgb[1]), _clamp8(rgb[2]))) * (x1 - x0)
            for py in range(y0, y1):
                start = (py * MATRIX_WIDTH + x0) * 3
                self.buf[start : start + len(row)] = row
            return
        for py in range(y0, y1):
            for px in range(x0, x1):
                self.set_pixel(px, py, rgb, alpha=alpha)

    def blit_rgb(
        self, rgb_bytes: bytes, src_w: int, src_h: int, dx: int, dy: int, scale: float = 1.0
    ) -> None:
        expected = src_w * src_h * 3
        if len(rgb_bytes) < expected:
            return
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
                self.buf[didx] = _clamp8(rgb_bytes[sidx] * scale)
                self.buf[didx + 1] = _clamp8(rgb_bytes[sidx + 1] * scale)
                self.buf[didx + 2] = _clamp8(rgb_bytes[sidx + 2] * scale)

    @staticmethod
    def measure_text(text: str) -> int:
        if not text:
            return 0
        return len(text) * 4 - 1

    def draw_text(
        self,
        text: str,
        x: int,
        y: int,
        rgb: tuple[int, int, int],
        clip_x0: int = 0,
        clip_x1: int = MATRIX_WIDTH,
        shadow: bool = False,
        alpha: float = 1.0,
    ) -> None:
        if alpha <= 0.0:
            return
        cursor = x
        for ch in text.upper():
            glyph = FONT_3X5.get(ch, FONT_3X5[" "])
            for row_idx, row in enumerate(glyph):
                py = y + row_idx
                if py < 0 or py >= MATRIX_HEIGHT:
                    continue
                for col_idx, bit in enumerate(row):
                    if bit != "1":
                        continue
                    px = cursor + col_idx
                    if clip_x0 <= px < clip_x1:
                        if shadow and px + 1 < clip_x1 and py + 1 < MATRIX_HEIGHT:
                            self.set_pixel(px + 1, py + 1, (0, 0, 0), alpha=0.55 * alpha)
                        self.set_pixel(px, py, rgb, alpha=alpha)
            cursor += 4

    def draw_centered_text(
        self,
        text: str,
        y: int,
        rgb: tuple[int, int, int],
        alpha: float = 1.0,
        clip_x0: int = 0,
        clip_x1: int = MATRIX_WIDTH,
    ) -> None:
        clean = (text or "").strip().upper()
        if not clean:
            return
        avail_w = clip_x1 - clip_x0
        width = self.measure_text(clean)
        x = clip_x0 + max(0, (avail_w - width) // 2)
        self.draw_text(clean, x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, alpha=alpha)

    def draw_marquee_text(
        self,
        text: str,
        y: int,
        rgb: tuple[int, int, int],
        elapsed_sec: float,
        speed_px_per_sec: float = 10.0,
        clip_x0: int = 0,
        clip_x1: int = MATRIX_WIDTH,
        center_if_fits: bool = False,
        shadow: bool = False,
    ) -> None:
        clean = (text or "").strip().upper()
        if not clean:
            return
        avail_w = clip_x1 - clip_x0
        width = self.measure_text(clean)
        if width <= avail_w:
            x = clip_x0 + (avail_w - width) // 2 if center_if_fits else clip_x0
            self.draw_text(clean, x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, shadow=shadow)
            return

        loop_text = f"{clean}   •   "
        cycle_px = len(loop_text) * 4
        offset = int(elapsed_sec * speed_px_per_sec) % cycle_px
        start_x = clip_x0 - offset
        self.draw_text(loop_text, start_x, y, rgb, clip_x0=clip_x0, clip_x1=clip_x1, shadow=shadow)
        self.draw_text(
            loop_text,
            start_x + cycle_px,
            y,
            rgb,
            clip_x0=clip_x0,
            clip_x1=clip_x1,
            shadow=shadow,
        )

    def to_rgb_bytes(self, brightness: float = 1.0) -> bytes:
        factor = max(0.05, min(1.0, float(brightness)))
        if factor >= 0.999:
            return bytes(self.buf)
        out = bytearray(FRAME_BYTE_LEN)
        for i in range(FRAME_BYTE_LEN):
            out[i] = _clamp8(self.buf[i] * factor)
        return bytes(out)


@dataclass
class SimulatedAudioEngine:
    """Smooth 16-band spectrum analyzer generator for live/mock playback & idle breathing."""

    bands: list[float] = field(default_factory=lambda: [0.0] * 16)
    peaks: list[float] = field(default_factory=lambda: [0.0] * 16)
    _external_bands: list[float] | None = None
    _last_t: float | None = None

    def set_external_bands(self, new_bands: list[float]) -> None:
        cleaned = [max(0.0, min(1.0, float(v))) for v in new_bands[:16]]
        while len(cleaned) < 16:
            cleaned.append(0.0)
        self._external_bands = cleaned

    def step(
        self, player_state: PlayerState, audio_mode: str, t_sec: float
    ) -> tuple[list[float], list[float]]:
        dt = 0.04 if self._last_t is None else max(0.005, min(0.25, t_sec - self._last_t))
        self._last_t = t_sec

        if audio_mode == "OFF":
            targets = [0.0] * 16
        elif audio_mode == "MIC" and self._external_bands is not None:
            targets = list(self._external_bands)
        elif player_state == PlayerState.PLAYING:
            beat = 0.5 + 0.5 * math.sin(t_sec * 2.0 * math.pi * 1.9)
            sub_beat = 0.5 + 0.5 * math.sin(t_sec * 2.0 * math.pi * 3.8 + 0.7)
            targets = []
            for i in range(16):
                norm = i / 15.0
                envelope = math.sin(norm * math.pi) * 0.65 + 0.25 * (1.0 - norm * 0.4)
                wave1 = 0.5 + 0.5 * math.sin(t_sec * (3.2 + i * 0.55) + i * 0.65)
                wave2 = 0.5 + 0.5 * math.cos(t_sec * (1.7 + (15 - i) * 0.35) - i * 0.4)
                bass_boost = (beat**1.6) * 0.42 if i < 4 else (sub_beat**1.4) * 0.14
                val = envelope * (0.22 + 0.52 * wave1 + 0.26 * wave2) + bass_boost
                targets.append(max(0.06, min(1.0, val)))
        elif player_state == PlayerState.BUFFERING:
            targets = [
                0.15 + 0.25 * (0.5 + 0.5 * math.sin(t_sec * 5.0 - i * 0.45))
                for i in range(16)
            ]
        else:
            targets = [0.0] * 16

        attack = min(1.0, dt * 18.0)
        release = min(1.0, dt * 7.5)
        peak_fall = dt * 0.55

        for i in range(16):
            cur = self.bands[i]
            tgt = targets[i]
            rate = attack if tgt > cur else release
            nxt = cur + (tgt - cur) * rate
            if nxt < 0.004 and tgt == 0.0:
                nxt = 0.0
            self.bands[i] = nxt

            if nxt >= self.peaks[i]:
                self.peaks[i] = nxt
            else:
                self.peaks[i] = max(nxt, self.peaks[i] - peak_fall)

        return list(self.bands), list(self.peaks)


class MatrixRenderer:
    """Renders NowPlaying + audio bands into a 32x32 RGB888 byte buffer."""

    def __init__(self) -> None:
        self.canvas = Matrix32Canvas()

    def _draw_corner_brackets(
        self, tl_br: tuple[int, int, int], tr_bl: tuple[int, int, int]
    ) -> None:
        c = self.canvas
        c.fill_rect(0, 0, 4, 1, tl_br)
        c.fill_rect(0, 0, 1, 4, tl_br)
        c.fill_rect(28, 28, 4, 1, tl_br)
        c.fill_rect(31, 25, 1, 4, tl_br)
        c.fill_rect(28, 0, 4, 1, tr_bl)
        c.fill_rect(31, 0, 1, 4, tr_bl)
        c.fill_rect(0, 28, 4, 1, tr_bl)
        c.fill_rect(0, 25, 1, 4, tr_bl)

    def _draw_countdown_bar(
        self, remaining_sec: float, duration_sec: float, color: tuple[int, int, int]
    ) -> None:
        c = self.canvas
        dur = max(0.1, float(duration_sec or 1.0))
        ratio = max(0.0, min(1.0, float(remaining_sec or 0.0) / dur))
        filled = max(1, int(round(ratio * MATRIX_WIDTH))) if ratio > 0.0 else 0
        c.fill_rect(0, 30, MATRIX_WIDTH, 2, (16, 20, 30))
        if filled > 0:
            c.fill_rect(0, 30, filled, 2, color)

    def _draw_mode_icon_ytm(self) -> None:
        """Draw crisp YouTube Music badge (red disc, white ring, play triangle) at y=6..19."""
        c = self.canvas
        cx, cy = 15.5, 12.0
        for py in range(6, 19):
            dy = py - cy
            for px in range(9, 23):
                dx = px - cx
                r = math.sqrt(dx * dx + dy * dy)
                if r <= 6.2:
                    if 3.7 <= r <= 4.9:
                        c.set_pixel(px, py, (255, 255, 255))
                    else:
                        c.set_pixel(px, py, (255, 18, 48))

        # Centered white right-pointing play triangle
        tri_rows = ((14, 15), (14, 16), (14, 17), (14, 16), (14, 15))
        for offset, (x0, x1) in enumerate(tri_rows):
            py = 10 + offset
            c.fill_rect(x0, py, x1 - x0 + 1, 1, (255, 255, 255))

    def _draw_mode_icon_no_music(self, t_sec: float) -> None:
        """Draw sleeping double eighth-note (♪/♫) with gently floating animated z Z."""
        c = self.canvas
        glow = 0.78 + 0.22 * math.sin(t_sec * 3.0)
        note_col = (_clamp8(255 * glow), _clamp8(88 * glow), _clamp8(138 * glow))
        hi_col = (255, 195, 220)

        # Sloped double eighth-note beam + two stems
        c.fill_rect(11, 8, 4, 2, note_col)
        c.fill_rect(15, 7, 3, 2, note_col)
        c.fill_rect(11, 10, 1, 6, note_col)
        c.fill_rect(17, 9, 1, 6, note_col)

        # Rounded oval noteheads with soft-pink specular highlights
        c.fill_rect(9, 15, 3, 2, note_col)
        c.set_pixel(10, 17, note_col)
        c.set_pixel(10, 15, hi_col)
        c.fill_rect(15, 14, 3, 2, note_col)
        c.set_pixel(16, 16, note_col)
        c.set_pixel(16, 14, hi_col)

        # Animated floating z (cyan) and Z (lavender)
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

    def _draw_viz_style_icon(self, style_name: str, t_sec: float) -> None:
        """Draw crisp mini preview icon for BARS / MIRROR / DOTS / WAVE in y=7..18."""
        c = self.canvas
        if style_name == "MIRROR":
            c.fill_rect(8, 12, 16, 1, (220, 248, 255))
            heights = (2, 5, 3, 5, 2)
            for idx, h in enumerate(heights):
                x = 9 + idx * 3
                col = (0, 235, 255) if idx % 2 == 0 else (255, 42, 168)
                c.fill_rect(x, 12 - h, 2, h, col)
                c.fill_rect(x, 13, 2, h, col)
        elif style_name == "DOTS":
            blocks = ((1, 2, 3), (1, 2), (1, 2, 3, 4), (1, 2))
            for idx, levels in enumerate(blocks):
                x = 9 + idx * 4
                for lvl in levels:
                    py = 19 - lvl * 3
                    col = (255, 230, 80) if lvl == max(levels) else (0, 225, 255)
                    c.fill_rect(x, py, 2, 2, col)
        elif style_name == "WAVE":
            for x in range(8, 24):
                wy = 12 + int(round(math.sin(t_sec * 5.0 + x * 0.5) * 4.0))
                col = (255, 64, 180) if x % 4 < 2 else (0, 235, 255)
                c.set_pixel(x, wy, (255, 255, 255))
                if wy < 12:
                    c.fill_rect(x, wy + 1, 1, 12 - wy, col)
                elif wy > 12:
                    c.fill_rect(x, 12, 1, wy - 12, col)
        else:
            cols = (
                (4, (0, 235, 255)),
                (9, (50, 235, 140)),
                (6, (255, 220, 40)),
                (11, (255, 42, 168)),
                (5, (255, 95, 40)),
            )
            for idx, (h, col) in enumerate(cols):
                x = 9 + idx * 3
                c.fill_rect(x, 19 - h, 2, h, col)

    def _draw_auto_cycle_icon(self, t_sec: float) -> None:
        """Draw animated dual chasing cycling-arrows icon in y=7..17."""
        c = self.canvas
        mint = (40, 245, 165)
        cyan = (0, 235, 255)
        top_arc = (
            (10, 11), (10, 10), (11, 9), (12, 8), (13, 7),
            (14, 7), (15, 7), (16, 7), (17, 7), (18, 8), (19, 9),
        )
        bot_arc = (
            (21, 13), (21, 14), (20, 15), (19, 16), (18, 17),
            (17, 17), (16, 17), (15, 17), (14, 17), (13, 16), (12, 15),
        )
        for ax, ay in top_arc:
            c.set_pixel(ax, ay, cyan)
        for ax, ay in ((20, 10), (20, 9), (20, 8), (19, 10), (18, 10)):
            c.set_pixel(ax, ay, cyan)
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

    def _draw_mode_icon_turntable(self, t_sec: float) -> None:
        """Draw spinning vinyl turntable deck in y=7..18."""
        c = self.canvas
        # Warm wood plinth
        c.fill_rect(8, 7, 16, 12, (128, 72, 28))
        c.fill_rect(9, 8, 14, 10, (176, 108, 46))

        # Spinning vinyl platter centered at (14, 12)
        vx, vy = 14, 12
        for py in range(8, 17):
            dy = py - vy
            for px in range(9, 19):
                dx = px - vx
                r = math.sqrt(dx * dx + dy * dy)
                if r <= 4.7:
                    if r <= 1.5:
                        c.set_pixel(px, py, (255, 62, 48))
                    else:
                        c.set_pixel(px, py, (22, 24, 34))

        # Rotating groove sheen highlights + center spindle
        sheen_phases = (
            ((-2, -2), (2, 2)),
            ((0, -3), (0, 3)),
            ((2, -2), (-2, 2)),
            ((3, 0), (-3, 0)),
        )
        phase = int(t_sec * 6.0) % len(sheen_phases)
        for sx, sy in sheen_phases[phase]:
            c.set_pixel(vx + sx, vy + sy, (95, 108, 130))
        c.set_pixel(vx, vy, (255, 255, 255))

        # Silver tonearm + cyan stylus tip
        c.fill_rect(20, 8, 2, 2, (200, 210, 225))
        for px, py in ((21, 10), (20, 11), (20, 12), (19, 13)):
            c.set_pixel(px, py, (215, 224, 240))
        c.set_pixel(18, 14, (0, 235, 255))
        c.set_pixel(17, 14, (0, 235, 255))

    def _draw_mode_icon_tetris(self, t_sec: float) -> None:
        """Draw mini Tetris well with colorful bottom blocks & dropping T-piece in y=6..19."""
        c = self.canvas
        well_col = (32, 42, 68)
        c.fill_rect(8, 6, 1, 14, well_col)
        c.fill_rect(23, 6, 1, 14, well_col)
        c.fill_rect(8, 19, 16, 1, well_col)

        # Stacked bottom tetromino blocks (2x2 px cells inside x=9..22, y=13..18)
        c.fill_rect(9, 17, 8, 2, (0, 235, 255))    # Cyan I-bar
        c.fill_rect(17, 15, 4, 4, (255, 220, 40))  # Yellow O-block
        c.fill_rect(9, 15, 4, 2, (50, 235, 110))   # Green L/S base
        c.fill_rect(11, 13, 2, 2, (50, 235, 110))  # Green L/S top
        c.fill_rect(21, 15, 2, 4, (255, 48, 88))   # Red Z/L side
        c.fill_rect(19, 13, 2, 2, (255, 48, 88))   # Red Z/L top

        # Animated falling purple T-piece
        dy = int(t_sec * 3.0) % 3
        purple = (195, 65, 255)
        c.fill_rect(13, 7 + dy, 6, 2, purple)
        c.fill_rect(15, 9 + dy, 2, 2, purple)

    def _render_overlay(self, overlay: SpeakerOverlay, t_sec: float) -> None:
        c = self.canvas
        overlay_type = getattr(overlay, "overlay_type", "speaker")

        if overlay_type == "no_music":
            dur = max(0.01, float(overlay.duration_sec or 4.3))
            rem = max(0.0, float(overlay.remaining_sec))
            elapsed = max(0.0, dur - rem)
            if dur > 3.2 and elapsed < NO_MUSIC_INTRO_SEC:
                primary_col = (255, 18, 48)
                secondary_col = (255, 118, 30)
                self._draw_corner_brackets(primary_col, secondary_col)
                total = min(7, max(1, overlay.total or 3))
                active_dot = (overlay.index if overlay.total else 0) % total
                pips_w = total * 3 - 1
                start_x = (MATRIX_WIDTH - pips_w) // 2
                for i in range(total):
                    dot_col = primary_col if i == active_dot else (44, 52, 72)
                    c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)
                self._draw_mode_icon_ytm()
                c.draw_centered_text("YTM VIS", 22, (255, 255, 255))
                self._draw_countdown_bar(
                    max(0.0, NO_MUSIC_INTRO_SEC - elapsed),
                    NO_MUSIC_INTRO_SEC,
                    primary_col,
                )
                return

            cyan = (0, 220, 255)
            violet = (145, 95, 255)
            self._draw_corner_brackets(cyan, violet)

            total = min(7, max(1, overlay.total or 3))
            active_dot = (overlay.index if overlay.total else 0) % total
            pips_w = total * 3 - 1
            start_x = (MATRIX_WIDTH - pips_w) // 2
            for i in range(total):
                dot_col = cyan if i == active_dot else (44, 52, 72)
                c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)

            self._draw_mode_icon_no_music(t_sec)
            c.draw_centered_text("IDLE", 22, (255, 255, 255))
            phase2_dur = max(0.5, dur - NO_MUSIC_INTRO_SEC) if dur > 3.2 else dur
            self._draw_countdown_bar(rem, phase2_dur, cyan)
            return

        if overlay_type == "viz_style" and getattr(overlay, "mode", None):
            style_name = str(overlay.mode).upper()
            cyan = (0, 235, 255)
            magenta = (255, 42, 168)
            self._draw_corner_brackets(cyan, magenta)

            total = min(7, max(1, overlay.total or 4))
            active_dot = (overlay.index if overlay.total else 0) % total
            pips_w = total * 3 - 1
            start_x = (MATRIX_WIDTH - pips_w) // 2
            for i in range(total):
                dot_col = cyan if i == active_dot else (44, 52, 72)
                c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)

            self._draw_viz_style_icon(style_name, t_sec)
            c.draw_centered_text(style_name, 22, (255, 255, 255))
            self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, cyan)
            return

        if overlay_type == "art" and getattr(overlay, "mode", None):
            raw = str(overlay.mode).upper()
            total = min(10, max(1, overlay.total or 10))
            active_dot = (overlay.index if overlay.total else 0) % total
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
                self._draw_auto_cycle_icon(t_sec)
                c.draw_centered_text("AUTO", 22, (255, 255, 255))
                self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, mint)
                return

            purple = (195, 65, 255)
            cyan = (0, 235, 255)
            self._draw_corner_brackets(purple, cyan)
            for i in range(total):
                dot_col = purple if i == active_dot else (44, 52, 72)
                c.fill_rect(start_x + i * step, 2, dot_w, 2, dot_col)

            label = SCENE_OSD_LABELS.get(raw, raw[:8])
            c.draw_centered_text("ART", 7, cyan)
            c.draw_centered_text(label, 16, (255, 255, 255))
            self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, purple)
            return

        if overlay_type == "mode" and getattr(overlay, "mode", None):
            mode_name = str(overlay.mode).upper()
            if mode_name == DisplayMode.VISUALIZER_ONLY.value:
                primary_col = (0, 235, 255)
                secondary_col = (255, 148, 42)
                label = "VISUAL"
                idx_default = 1
            elif mode_name == DisplayMode.PIXEL_ART.value:
                primary_col = (195, 65, 255)
                secondary_col = (0, 235, 255)
                label = "8-BIT"
                idx_default = 2
            else:
                primary_col = (255, 18, 48)
                secondary_col = (255, 118, 30)
                label = "YTM VIS"
                idx_default = 0

            self._draw_corner_brackets(primary_col, secondary_col)

            total = min(7, max(1, overlay.total or 3))
            active_dot = (overlay.index if overlay.total else idx_default) % total
            pips_w = total * 3 - 1
            start_x = (MATRIX_WIDTH - pips_w) // 2
            for i in range(total):
                dot_col = primary_col if i == active_dot else (44, 52, 72)
                c.fill_rect(start_x + i * 3, 2, 2, 2, dot_col)

            if mode_name == DisplayMode.VISUALIZER_ONLY.value:
                self._draw_mode_icon_turntable(t_sec)
            elif mode_name == DisplayMode.PIXEL_ART.value:
                self._draw_mode_icon_tetris(t_sec)
            else:
                self._draw_mode_icon_ytm()

            c.draw_centered_text(label, 22, (255, 255, 255))
            self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, primary_col)
            return

        if overlay_type == "theme" and getattr(overlay, "theme", None):
            theme = str(overlay.theme).upper()
            pal = get_theme_palette(ColorTheme(theme) if theme in ColorTheme.__members__ else ColorTheme.RAINBOW)
            p, s, a = pal.primary.as_tuple(), pal.secondary.as_tuple(), pal.accent.as_tuple()
            self._draw_corner_brackets(p, s)
            lines = wrap_text_3x5(theme.replace("_", " "), max_chars=8, max_lines=2) or [theme[:8]]
            if len(lines) == 1:
                c.draw_centered_text(lines[0], 7, p)
            else:
                c.draw_centered_text(lines[0], 4, p)
                c.draw_centered_text(lines[1], 10, s)
            if theme == "RAINBOW":
                for x in range(4, 28):
                    c.fill_rect(x, 19, 1, 4, hsv_to_rgb((x - 4) / 24.0 * 0.85, 1.0, 1.0))
            else:
                c.fill_rect(4, 19, 8, 4, p)
                c.fill_rect(12, 19, 8, 4, s)
                c.fill_rect(20, 19, 8, 4, a)
            self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, p)
            return

        pulse = 0.8 + 0.2 * math.sin(t_sec * 6.0)

        if overlay.message:
            amber = (_clamp8(255 * pulse), _clamp8(155 * pulse), 28)
            self._draw_corner_brackets(amber, (255, 72, 64))
            lines = wrap_text_3x5(f"{overlay.message} SPEAKERS", max_chars=8, max_lines=3)
            line_h = 6
            total_h = len(lines) * line_h - 1
            start_y = max(5, (28 - total_h) // 2)
            for idx, line in enumerate(lines):
                col = amber if idx == 0 else (235, 240, 255)
                c.draw_centered_text(line, start_y + idx * line_h, col)
        else:
            cyan = (_clamp8(15 * pulse), _clamp8(235 * pulse), 255)
            magenta = (255, _clamp8(42 * pulse), _clamp8(168 * pulse))
            self._draw_corner_brackets(cyan, magenta if overlay.is_group else cyan)

            total = min(7, max(1, overlay.total))
            active_dot = overlay.index % total if overlay.total > 0 else 0
            pips_w = total * 3 - 1
            start_x = (MATRIX_WIDTH - pips_w) // 2
            for i in range(total):
                dx = start_x + i * 3
                if i == active_dot:
                    dot_col = magenta if overlay.is_group else (0, 245, 255)
                else:
                    dot_col = (44, 52, 72)
                c.fill_rect(dx, 2, 2, 2, dot_col)

            lines = wrap_text_3x5(overlay.speaker_name or "SPEAKER", max_chars=8, max_lines=3)
            if not lines:
                lines = ["SPEAKER"]
            line_step = 7 if len(lines) <= 2 else 6
            block_h = (len(lines) - 1) * line_step + 5
            start_y = 5 + max(0, (22 - block_h) // 2)
            for idx, line in enumerate(lines):
                col = (255, 255, 255) if idx == 0 else (140, 245, 255)
                c.draw_centered_text(line, start_y + idx * line_step, col)

        bar_col = (255, 64, 168) if overlay.is_group else (0, 235, 255)
        self._draw_countdown_bar(overlay.remaining_sec, overlay.duration_sec, bar_col)

    def _draw_progress_bar(
        self,
        now_playing: NowPlaying,
        primary: tuple[int, int, int],
        accent: tuple[int, int, int],
    ) -> None:
        c = self.canvas
        c.fill_rect(0, 31, MATRIX_WIDTH, 1, (16, 18, 24))
        if now_playing.duration_sec and now_playing.duration_sec > 0:
            pos = now_playing.position_sec or 0.0
            ratio = max(0.0, min(1.0, pos / now_playing.duration_sec))
            filled = max(1, int(round(ratio * MATRIX_WIDTH)))
            c.fill_rect(0, 31, filled, 1, primary)
            c.set_pixel(min(MATRIX_WIDTH - 1, filled - 1), 31, accent)

    def _draw_spectrum_bars(
        self,
        bands: list[float],
        peaks: list[float],
        top_y: int,
        bottom_y: int,
        primary: tuple[int, int, int],
        secondary: tuple[int, int, int],
        accent: tuple[int, int, int],
        rainbow: bool = False,
    ) -> None:
        c = self.canvas
        max_h = max(1, bottom_y - top_y + 1)
        for i in range(16):
            val = max(0.0, min(1.0, bands[i] if i < len(bands) else 0.0))
            pk = max(0.0, min(1.0, peaks[i] if i < len(peaks) else val))
            bar_h = int(round(val * max_h))
            x0 = i * 2
            band_hue = (i / 16.0) * 0.85

            for row_offset in range(bar_h):
                py = bottom_y - row_offset
                grad = row_offset / max(1, max_h - 1)
                if rainbow:
                    color = hsv_to_rgb(band_hue, 1.0, 0.65 + 0.35 * grad)
                else:
                    color = _lerp_rgb(secondary, primary, grad)
                c.set_pixel(x0, py, color)
                c.set_pixel(x0 + 1, py, color)

            if pk > 0.08:
                peak_y = max(top_y, bottom_y - int(round(pk * (max_h - 1))))
                peak_color = (255, 255, 255) if rainbow else accent
                c.set_pixel(x0, peak_y, peak_color)
                c.set_pixel(x0 + 1, peak_y, peak_color)

    def _draw_pause_badge(self) -> None:
        c = self.canvas
        c.fill_rect(25, 1, 6, 7, (0, 0, 0), alpha=0.85)
        c.fill_rect(26, 2, 1, 5, (255, 255, 255))
        c.fill_rect(29, 2, 1, 5, (255, 255, 255))

    def _draw_center_pause_icon(
        self, center_y: int, color: tuple[int, int, int], t_sec: float
    ) -> None:
        pulse = 0.72 + 0.28 * math.sin(t_sec * 3.0)
        col = (_clamp8(color[0] * pulse), _clamp8(color[1] * pulse), _clamp8(color[2] * pulse))
        top_y = center_y - 3
        self.canvas.fill_rect(12, top_y, 2, 7, col)
        self.canvas.fill_rect(18, top_y, 2, 7, col)

    @staticmethod
    def _static_fade_alpha(local_t: float, duration: float, fade: float = 0.25) -> float:
        if duration <= fade * 2.0:
            return 1.0
        if local_t < fade:
            return max(0.15, local_t / fade)
        if local_t > duration - fade:
            return max(0.15, (duration - local_t) / fade)
        return 1.0

    def _draw_static_track_cards(
        self, title: str, artist: str, accent: tuple[int, int, int], t_sec: float
    ) -> None:
        c = self.canvas
        title_clean = " ".join((title or "YOUTUBE MUSIC").strip().upper().split())
        artist_clean = " ".join((artist or "PLAYING").strip().upper().split())

        if len(title_clean) <= 8 and len(artist_clean) <= 8:
            c.draw_centered_text(title_clean, 1, (255, 255, 255))
            c.draw_centered_text(artist_clean, 7, accent)
            return

        cards: list[tuple[list[str], tuple[int, int, int], float]] = []
        title_cards = build_static_cards_3x5(title_clean, max_chars=8) or [["MUSIC"]]
        for card_lines in title_cards:
            dur = 3.4 if len(card_lines) > 1 else 2.4
            cards.append((card_lines, (255, 255, 255), dur))

        artist_cards = build_static_cards_3x5(artist_clean, max_chars=8) or [["ARTIST"]]
        for card_lines in artist_cards:
            cards.append((card_lines, accent, 2.8))

        total_dur = sum(dur for _, _, dur in cards)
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

    def _resolve_palette(
        self, now_playing: NowPlaying, artwork: object | None, color_theme: ColorTheme
    ) -> tuple[tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
        art_pal = getattr(artwork, "palette", None)
        if color_theme == ColorTheme.RAINBOW and now_playing.palette is not None:
            return (
                now_playing.palette.primary.as_tuple(),
                now_playing.palette.secondary.as_tuple(),
                now_playing.palette.accent.as_tuple(),
            )
        resolved = get_theme_palette(color_theme, art_pal)
        return (
            resolved.primary.as_tuple(),
            resolved.secondary.as_tuple(),
            resolved.accent.as_tuple(),
        )

    def _render_visualizer_mode(
        self,
        now_playing: NowPlaying,
        artwork: object | None,
        bands: list[float],
        peaks: list[float],
        color_theme: ColorTheme,
        text_style: TextStyle,
        t_sec: float,
    ) -> None:
        primary, secondary, accent = self._resolve_palette(now_playing, artwork, color_theme)
        title = now_playing.title or "YOUTUBE MUSIC"
        artist = now_playing.artist or now_playing.album or "PLAYING"

        if text_style == TextStyle.SCROLL:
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
            rainbow=(color_theme == ColorTheme.RAINBOW),
        )
        if now_playing.player_state == PlayerState.PAUSED:
            self._draw_center_pause_icon(21, accent, t_sec)
        self._draw_progress_bar(now_playing, primary, accent)

    def _render_visualizer_only_mode(
        self,
        now_playing: NowPlaying,
        artwork: object | None,
        bands: list[float],
        peaks: list[float],
        color_theme: ColorTheme,
        t_sec: float = 0.0,
        visualizer_style: VisualizerStyle = VisualizerStyle.BARS,
    ) -> None:
        """Full-screen 16-band audio-reactive visualizer supporting BARS/MIRROR/DOTS/WAVE."""
        primary, secondary, accent = self._resolve_palette(now_playing, artwork, color_theme)
        rainbow = color_theme == ColorTheme.RAINBOW
        style = (
            visualizer_style.value
            if isinstance(visualizer_style, VisualizerStyle)
            else str(visualizer_style or "BARS")
        ).upper()
        c = self.canvas

        if style == "MIRROR":
            any_energy = False
            for i in range(16):
                val = min(1.0, max(0.0, bands[i] if i < len(bands) else 0.0))
                pk = min(1.0, max(0.0, peaks[i] if i < len(peaks) else val))
                if val > 0.02 or pk > 0.05:
                    any_energy = True
                half_h = int(round(val * 14))
                x0 = i * 2
                band_hue = (i / 16.0) * 0.85
                for offset in range(half_h):
                    grad = offset / 13.0
                    col = (
                        hsv_to_rgb(band_hue, 1.0, 0.65 + 0.35 * grad)
                        if rainbow
                        else _lerp_rgb(secondary, primary, grad)
                    )
                    c.set_pixel(x0, 15 - offset, col)
                    c.set_pixel(x0 + 1, 15 - offset, col)
                    c.set_pixel(x0, 16 + offset, col)
                    c.set_pixel(x0 + 1, 16 + offset, col)
                if pk > 0.08:
                    pk_off = min(14, int(round(pk * 14)))
                    pk_col = (255, 255, 255) if rainbow else accent
                    c.set_pixel(x0, 15 - pk_off, pk_col)
                    c.set_pixel(x0 + 1, 15 - pk_off, pk_col)
                    c.set_pixel(x0, 16 + pk_off, pk_col)
                    c.set_pixel(x0 + 1, 16 + pk_off, pk_col)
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
            for i in range(16):
                val = min(1.0, max(0.0, bands[i] if i < len(bands) else 0.0))
                pk = min(1.0, max(0.0, peaks[i] if i < len(peaks) else val))
                n_blocks = int(round(val * 9))
                x0 = i * 2
                band_hue = (i / 16.0) * 0.85
                for b_idx in range(n_blocks):
                    py = 28 - b_idx * 3
                    grad = b_idx / 8.0
                    col = (
                        hsv_to_rgb(band_hue, 1.0, 0.65 + 0.35 * grad)
                        if rainbow
                        else _lerp_rgb(secondary, primary, grad)
                    )
                    c.fill_rect(x0, py, 2, 2, col)
                if pk > 0.08:
                    cap_y = max(2, 29 - int(round(pk * 27)))
                    cap_col = (255, 255, 255) if rainbow else accent
                    c.set_pixel(x0, cap_y, cap_col)
                    c.set_pixel(x0 + 1, cap_y, cap_col)
        elif style == "WAVE":
            prev_y: int | None = None
            for x in range(MATRIX_WIDTH):
                pos = x * 15.0 / 31.0
                idx0 = int(pos)
                idx1 = min(15, idx0 + 1)
                frac = pos - idx0
                v0 = bands[idx0] if idx0 < len(bands) else 0.0
                v1 = bands[idx1] if idx1 < len(bands) else 0.0
                amp = min(1.0, max(0.0, v0 + (v1 - v0) * frac))
                if amp < 0.02:
                    y_val = 15 if (x % 2 == 0) else 16
                    wave_brt = 0.14 + 0.08 * (0.5 + 0.5 * math.sin(t_sec * 1.8 + x * 0.25))
                    if rainbow:
                        col = hsv_to_rgb((x / 32.0) * 0.85, 1.0, wave_brt)
                    else:
                        base = _lerp_rgb(secondary, primary, x / 31.0)
                        col = (_clamp8(base[0] * wave_brt), _clamp8(base[1] * wave_brt), _clamp8(base[2] * wave_brt))
                    c.set_pixel(x, y_val, col)
                    prev_y = y_val
                    continue

                osc = math.sin(t_sec * 7.5 + x * 0.42)
                wy = max(2, min(30, int(round(15.5 + osc * amp * 13.0))))
                if rainbow:
                    body_col = hsv_to_rgb((x / 32.0) * 0.85, 1.0, 0.72)
                    head_col = (255, 255, 255)
                else:
                    body_col = _lerp_rgb(secondary, primary, x / 31.0)
                    head_col = accent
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
                col = (_clamp8(base[0] * wave), _clamp8(base[1] * wave), _clamp8(base[2] * wave))
            x0 = i * 2
            self.canvas.set_pixel(x0, 31, col)
            self.canvas.set_pixel(x0 + 1, 31, col)

    def render(
        self,
        now_playing: NowPlaying,
        artwork: object | None,
        bands: list[float],
        peaks: list[float] | None = None,
        mode: DisplayMode = DisplayMode.VISUALIZER,
        color_theme: ColorTheme = ColorTheme.RAINBOW,
        pixel_art_scene: PixelArtScene = PixelArtScene.AUTO,
        overlay: SpeakerOverlay | None = None,
        t_sec: float = 0.0,
        brightness: float = 0.95,
        text_style: TextStyle = TextStyle.STATIC,
        visualizer_style: VisualizerStyle = VisualizerStyle.BARS,
        art_pack: ArtPack = ArtPack.CLASSIC,
    ) -> bytes:
        """Render the current state into a 32x32 RGB888 byte buffer (3072 bytes)."""
        self.canvas.clear()
        peak_vals = peaks if peaks is not None else bands

        if overlay is not None and overlay.active:
            self._render_overlay(overlay, t_sec)
        elif mode == DisplayMode.VISUALIZER_ONLY:
            self._render_visualizer_only_mode(
                now_playing,
                artwork,
                bands,
                peak_vals,
                color_theme,
                t_sec,
                visualizer_style=visualizer_style,
            )
        elif mode == DisplayMode.PIXEL_ART or not now_playing.active:
            render_pixel_art(self.canvas, pixel_art_scene, t_sec, pack=art_pack)
        else:
            self._render_visualizer_mode(
                now_playing, artwork, bands, peak_vals, color_theme, text_style, t_sec
            )

        return self.canvas.to_rgb_bytes(brightness=brightness)
