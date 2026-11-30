"""Pure-Python 32x32 RGB LED matrix framebuffer renderer, pixel font, and audio engine."""

from __future__ import annotations

import colorsys
import math
import time

from .artwork import ArtworkResult
from .models import (
    AudioMode,
    ColorTheme,
    DisplayMode,
    NowPlaying,
    PixelArtScene,
    PlayerState,
    SpeakerOverlay,
    TextStyle,
)
from .pixel_art import render_pixel_art

MATRIX_WIDTH = 32
MATRIX_HEIGHT = 32
FRAME_BYTE_LEN = MATRIX_WIDTH * MATRIX_HEIGHT * 3

# 3x5 bitmap font (each row is 3 bits wide)
FONT_3X5: dict[str, list[str]] = {
    "A": ["010", "101", "111", "101", "101"],
    "B": ["110", "101", "110", "101", "110"],
    "C": ["011", "100", "100", "100", "011"],
    "D": ["110", "101", "101", "101", "110"],
    "E": ["111", "100", "110", "100", "111"],
    "F": ["111", "100", "110", "100", "100"],
    "G": ["011", "100", "101", "101", "011"],
    "H": ["101", "101", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"],
    "J": ["001", "001", "001", "101", "010"],
    "K": ["101", "101", "110", "101", "101"],
    "L": ["100", "100", "100", "100", "111"],
    "M": ["101", "111", "111", "101", "101"],
    "N": ["101", "111", "111", "111", "101"],
    "O": ["010", "101", "101", "101", "010"],
    "P": ["110", "101", "110", "100", "100"],
    "Q": ["010", "101", "101", "111", "011"],
    "R": ["110", "101", "110", "101", "101"],
    "S": ["011", "100", "010", "001", "110"],
    "T": ["111", "010", "010", "010", "010"],
    "U": ["101", "101", "101", "101", "111"],
    "V": ["101", "101", "101", "101", "010"],
    "W": ["101", "101", "111", "111", "101"],
    "X": ["101", "101", "010", "101", "101"],
    "Y": ["101", "101", "010", "010", "010"],
    "Z": ["111", "001", "010", "100", "111"],
    "0": ["111", "101", "101", "101", "111"],
    "1": ["010", "110", "010", "010", "111"],
    "2": ["110", "001", "010", "100", "111"],
    "3": ["110", "001", "010", "001", "110"],
    "4": ["101", "101", "111", "001", "001"],
    "5": ["111", "100", "110", "001", "110"],
    "6": ["011", "100", "111", "101", "111"],
    "7": ["111", "001", "010", "010", "010"],
    "8": ["111", "101", "111", "101", "111"],
    "9": ["111", "101", "111", "001", "110"],
    " ": ["000", "000", "000", "000", "000"],
    "-": ["000", "000", "111", "000", "000"],
    ":": ["000", "010", "000", "010", "000"],
    ".": ["000", "000", "000", "000", "010"],
    ",": ["000", "000", "000", "010", "100"],
    "/": ["001", "001", "010", "100", "100"],
    "!": ["010", "010", "010", "000", "010"],
    "?": ["110", "001", "010", "000", "010"],
    "&": ["010", "101", "010", "101", "011"],
    "'": ["010", "010", "000", "000", "000"],
    "(": ["001", "010", "010", "010", "001"],
    ")": ["100", "010", "010", "010", "100"],
    "+": ["000", "010", "111", "010", "000"],
    "[": ["011", "010", "010", "010", "011"],
    "]": ["110", "010", "010", "010", "110"],
    "#": ["101", "111", "101", "111", "101"],
    "•": ["000", "010", "111", "010", "000"],
}


def _clamp8(v: float) -> int:
    if v <= 0:
        return 0
    if v >= 255:
        return 255
    return int(v)


def _lerp_rgb(
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    t: float,
) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        _clamp8(c1[0] + (c2[0] - c1[0]) * t),
        _clamp8(c1[1] + (c2[1] - c1[1]) * t),
        _clamp8(c1[2] + (c2[2] - c1[2]) * t),
    )


def wrap_text_3x5(
    text: str,
    max_chars: int = 8,
    max_lines: int | None = 3,
) -> list[str]:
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
            # Split long words into balanced chunks (avoid 1-char trailing orphan)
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


class Matrix32Canvas:
    """32x32 RGB888 software framebuffer."""

    def __init__(self, fill: tuple[int, int, int] = (0, 0, 0)) -> None:
        self.buf = bytearray(FRAME_BYTE_LEN)
        if fill != (0, 0, 0):
            r, g, b = fill
            for i in range(0, FRAME_BYTE_LEN, 3):
                self.buf[i] = r
                self.buf[i + 1] = g
                self.buf[i + 2] = b

    def set_pixel(
        self,
        x: int,
        y: int,
        rgb: tuple[int, int, int],
        alpha: float = 1.0,
    ) -> None:
        if not (0 <= x < MATRIX_WIDTH and 0 <= y < MATRIX_HEIGHT):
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
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        rgb: tuple[int, int, int],
        alpha: float = 1.0,
    ) -> None:
        for py in range(max(0, y), min(MATRIX_HEIGHT, y + h)):
            for px in range(max(0, x), min(MATRIX_WIDTH, x + w)):
                self.set_pixel(px, py, rgb, alpha=alpha)

    def blit_rgb(
        self,
        rgb_bytes: bytes,
        src_w: int,
        src_h: int,
        dx: int,
        dy: int,
        scale: float = 1.0,
    ) -> None:
        expected = src_w * src_h * 3
        if len(rgb_bytes) < expected:
            return
        for sy in range(src_h):
            ty = dy + sy
            if not (0 <= ty < MATRIX_HEIGHT):
                continue
            for sx in range(src_w):
                tx = dx + sx
                if not (0 <= tx < MATRIX_WIDTH):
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
                if not (0 <= py < MATRIX_HEIGHT):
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

    def apply_brightness(self, factor: float) -> bytes:
        factor = max(0.05, min(1.0, factor))
        if factor < 0.999:
            for i in range(FRAME_BYTE_LEN):
                self.buf[i] = _clamp8(self.buf[i] * factor)
        return bytes(self.buf)


class SimulatedAudioEngine:
    """Generates smooth 16-band spectrum + peak hold values from simulated beat or live mic FFT."""

    NUM_BANDS = 16

    def __init__(self) -> None:
        self._bands = [0.0] * self.NUM_BANDS
        self._peaks = [0.0] * self.NUM_BANDS
        self._external_bands = [0.0] * self.NUM_BANDS
        self._external_ts = 0.0
        self._last_update = time.monotonic()

    def set_external_bands(self, bands: list[float]) -> None:
        cleaned = [max(0.0, min(1.0, float(v))) for v in bands[: self.NUM_BANDS]]
        while len(cleaned) < self.NUM_BANDS:
            cleaned.append(0.0)
        self._external_bands = cleaned
        self._external_ts = time.monotonic()

    def step(
        self,
        player_state: PlayerState,
        audio_mode: AudioMode,
        t_sec: float,
    ) -> tuple[list[float], list[float]]:
        now = time.monotonic()
        dt = max(0.005, min(0.15, now - self._last_update))
        self._last_update = now

        targets = [0.0] * self.NUM_BANDS
        if audio_mode == AudioMode.OFF:
            pass
        elif audio_mode == AudioMode.MIC:
            # Decay gracefully if browser mic stream paused
            if now - self._external_ts < 0.8:
                targets = list(self._external_bands)
        elif player_state == PlayerState.PLAYING:
            # Synthesize believable bass kick + midrange melody + sparkling highs
            beat_phase = (t_sec * 2.15) % 1.0
            kick = math.exp(-beat_phase * 5.2)
            snare_phase = ((t_sec * 2.15) + 0.5) % 1.0
            snare = math.exp(-snare_phase * 7.0) * 0.75
            for i in range(self.NUM_BANDS):
                freq_norm = i / (self.NUM_BANDS - 1)
                bass_weight = max(0.0, 1.0 - freq_norm * 2.1)
                mid_weight = math.exp(-((freq_norm - 0.45) ** 2) / 0.08)
                high_weight = max(0.0, (freq_norm - 0.52) * 1.9)

                ripple = 0.5 + 0.5 * math.sin(t_sec * (4.2 + i * 0.65) + i * 0.9)
                shimmer = 0.5 + 0.5 * math.cos(t_sec * (7.5 + i * 0.4) - i * 1.3)
                level = (
                    0.12
                    + bass_weight * (0.68 * kick + 0.22 * ripple)
                    + mid_weight * (0.45 * snare + 0.42 * ripple)
                    + high_weight * (0.58 * shimmer * (0.4 + 0.6 * snare))
                )
                targets[i] = max(0.05, min(1.0, level))
        elif player_state == PlayerState.BUFFERING:
            for i in range(self.NUM_BANDS):
                targets[i] = 0.15 + 0.15 * (0.5 + 0.5 * math.sin(t_sec * 6.0 - i * 0.45))

        attack = min(1.0, dt * 18.0)
        decay = min(1.0, dt * 7.5)
        peak_fall = dt * 0.55

        for i in range(self.NUM_BANDS):
            cur = self._bands[i]
            tgt = targets[i]
            rate = attack if tgt > cur else decay
            self._bands[i] = cur + (tgt - cur) * rate
            if self._bands[i] >= self._peaks[i]:
                self._peaks[i] = self._bands[i]
            else:
                self._peaks[i] = max(0.0, self._peaks[i] - peak_fall)

        return list(self._bands), list(self._peaks)


class MatrixRenderer:
    """Renders NowPlaying, 8-bit pixel art, speaker OSD, and 16-band spectrum to 32x32 RGB888."""

    def render(
        self,
        now_playing: NowPlaying,
        artwork: ArtworkResult | None,
        bands: list[float],
        peaks: list[float] | None,
        mode: DisplayMode,
        color_theme: ColorTheme,
        pixel_art_scene: PixelArtScene,
        overlay: SpeakerOverlay | None,
        t_sec: float,
        brightness: float = 1.0,
        text_style: TextStyle = TextStyle.STATIC,
    ) -> bytes:
        canvas = Matrix32Canvas()

        if overlay is not None and overlay.active:
            self._render_speaker_overlay(canvas, overlay, t_sec)
            return canvas.apply_brightness(brightness)

        if mode == DisplayMode.PIXEL_ART or not now_playing.active:
            render_pixel_art(canvas, pixel_art_scene, t_sec)
            return canvas.apply_brightness(brightness)

        peak_vals = peaks if peaks is not None else bands

        if mode == DisplayMode.ARTWORK:
            self._render_artwork_mode(canvas, now_playing, artwork)
        elif mode == DisplayMode.SPECTRUM:
            self._render_spectrum_mode(
                canvas, now_playing, bands, peak_vals, color_theme, text_style, t_sec
            )
        else:
            self._render_visualizer_mode(
                canvas, now_playing, bands, peak_vals, color_theme, text_style, t_sec
            )

        return canvas.apply_brightness(brightness)

    def _draw_corner_brackets(
        self,
        canvas: Matrix32Canvas,
        tl_br: tuple[int, int, int],
        tr_bl: tuple[int, int, int],
    ) -> None:
        # Top-left & Bottom-right L-brackets
        canvas.fill_rect(0, 0, 4, 1, tl_br)
        canvas.fill_rect(0, 0, 1, 4, tl_br)
        canvas.fill_rect(28, 28, 4, 1, tl_br)
        canvas.fill_rect(31, 25, 1, 4, tl_br)
        # Top-right & Bottom-left L-brackets
        canvas.fill_rect(28, 0, 4, 1, tr_bl)
        canvas.fill_rect(31, 0, 1, 4, tr_bl)
        canvas.fill_rect(0, 28, 4, 1, tr_bl)
        canvas.fill_rect(0, 25, 1, 4, tr_bl)

    def _render_speaker_overlay(
        self,
        canvas: Matrix32Canvas,
        overlay: SpeakerOverlay,
        t_sec: float,
    ) -> None:
        # 100% static full-screen speaker confirmation OSD (no scrolling!)
        pulse = 0.8 + 0.2 * math.sin(t_sec * 6.0)
        if overlay.message:
            amber = (_clamp8(255 * pulse), _clamp8(155 * pulse), 28)
            self._draw_corner_brackets(canvas, amber, (255, 72, 64))
            lines = wrap_text_3x5(f"{overlay.message} SPEAKERS", max_chars=8, max_lines=3)
            line_h = 6
            total_h = len(lines) * line_h - 1
            start_y = max(5, (28 - total_h) // 2)
            for idx, line in enumerate(lines):
                col = amber if idx == 0 else (235, 240, 255)
                canvas.draw_centered_text(line, start_y + idx * line_h, col)
        else:
            cyan = (_clamp8(15 * pulse), _clamp8(235 * pulse), 255)
            magenta = (255, _clamp8(42 * pulse), _clamp8(168 * pulse))
            self._draw_corner_brackets(canvas, cyan, magenta if overlay.is_group else cyan)

            # Top-center pagination pips across active speakers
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
                canvas.fill_rect(dx, 2, 2, 2, dot_col)

            # Wrapped static speaker name centered across full screen
            lines = wrap_text_3x5(overlay.speaker_name or "SPEAKER", max_chars=8, max_lines=3)
            if not lines:
                lines = ["SPEAKER"]
            line_step = 7 if len(lines) <= 2 else 6
            block_h = (len(lines) - 1) * line_step + 5
            start_y = 5 + max(0, (22 - block_h) // 2)
            for idx, line in enumerate(lines):
                col = (255, 255, 255) if idx == 0 else (140, 245, 255)
                canvas.draw_centered_text(line, start_y + idx * line_step, col)

        # Glowing bottom countdown bar showing when OSD settles back to visualizer
        dur = max(0.1, overlay.duration_sec)
        ratio = max(0.0, min(1.0, overlay.remaining_sec / dur))
        filled = max(1, int(round(ratio * MATRIX_WIDTH))) if ratio > 0 else 0
        canvas.fill_rect(0, 30, MATRIX_WIDTH, 2, (16, 20, 30))
        if filled > 0:
            bar_col = (255, 64, 168) if overlay.is_group else (0, 235, 255)
            canvas.fill_rect(0, 30, filled, 2, bar_col)

    def _draw_progress_bar(self, canvas: Matrix32Canvas, now_playing: NowPlaying) -> None:
        primary = now_playing.palette.primary.as_tuple()
        accent = now_playing.palette.accent.as_tuple()
        canvas.fill_rect(0, 31, MATRIX_WIDTH, 1, (16, 18, 24))
        duration = now_playing.duration_sec or 0.0
        pos = now_playing.position_sec or 0.0
        if duration > 0:
            ratio = max(0.0, min(1.0, pos / duration))
            filled = max(1, int(round(ratio * MATRIX_WIDTH)))
            canvas.fill_rect(0, 31, filled, 1, primary)
            canvas.set_pixel(min(MATRIX_WIDTH - 1, filled - 1), 31, accent)

    def _draw_spectrum_bars(
        self,
        canvas: Matrix32Canvas,
        bands: list[float],
        peaks: list[float],
        top_y: int,
        bottom_y: int,
        primary: tuple[int, int, int],
        secondary: tuple[int, int, int],
        accent: tuple[int, int, int],
        rainbow: bool = False,
    ) -> None:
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
                    v = 0.65 + 0.35 * grad
                    r_f, g_f, b_f = colorsys.hsv_to_rgb(band_hue, 1.0, v)
                    color = (_clamp8(r_f * 255), _clamp8(g_f * 255), _clamp8(b_f * 255))
                else:
                    color = _lerp_rgb(secondary, primary, grad)
                canvas.set_pixel(x0, py, color)
                canvas.set_pixel(x0 + 1, py, color)

            if pk > 0.08:
                peak_y = max(top_y, bottom_y - int(round(pk * (max_h - 1))))
                peak_color = (255, 255, 255) if rainbow else accent
                canvas.set_pixel(x0, peak_y, peak_color)
                canvas.set_pixel(x0 + 1, peak_y, peak_color)

    def _draw_pause_badge(self, canvas: Matrix32Canvas) -> None:
        canvas.fill_rect(25, 1, 6, 7, (0, 0, 0), alpha=0.85)
        canvas.fill_rect(26, 2, 1, 5, (255, 255, 255))
        canvas.fill_rect(29, 2, 1, 5, (255, 255, 255))

    def _draw_center_pause_icon(
        self,
        canvas: Matrix32Canvas,
        center_y: int,
        color: tuple[int, int, int],
        t_sec: float,
    ) -> None:
        """Draw a pulsing centered pause icon (||) in the empty lower spectrum region."""
        pulse = 0.72 + 0.28 * math.sin(t_sec * 3.0)
        col = (_clamp8(color[0] * pulse), _clamp8(color[1] * pulse), _clamp8(color[2] * pulse))
        top_y = center_y - 3
        canvas.fill_rect(12, top_y, 2, 7, col)
        canvas.fill_rect(18, top_y, 2, 7, col)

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
        self,
        canvas: Matrix32Canvas,
        title: str,
        artist: str,
        accent: tuple[int, int, int],
        t_sec: float,
    ) -> None:
        title_clean = " ".join((title or "YOUTUBE MUSIC").strip().upper().split())
        artist_clean = " ".join((artist or "PLAYING").strip().upper().split())

        # If both fit cleanly on single lines (<= 8 chars), show both statically at once
        if len(title_clean) <= 8 and len(artist_clean) <= 8:
            canvas.draw_centered_text(title_clean, 1, (255, 255, 255))
            canvas.draw_centered_text(artist_clean, 7, accent)
            return

        # Otherwise build 2-line static flip-cards: Title card(s) then Artist card(s)
        cards: list[tuple[list[str], tuple[int, int, int], float]] = []
        title_lines = wrap_text_3x5(title_clean, max_chars=8, max_lines=4) or ["MUSIC"]
        for i in range(0, len(title_lines), 2):
            cards.append((title_lines[i : i + 2], (255, 255, 255), 3.4))

        artist_lines = wrap_text_3x5(artist_clean, max_chars=8, max_lines=4) or ["ARTIST"]
        for i in range(0, len(artist_lines), 2):
            cards.append((artist_lines[i : i + 2], accent, 2.8))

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
            canvas.draw_centered_text(chosen_lines[0], 4, chosen_col, alpha=alpha)
        else:
            canvas.draw_centered_text(chosen_lines[0], 1, chosen_col, alpha=alpha)
            canvas.draw_centered_text(chosen_lines[1], 7, chosen_col, alpha=alpha)

    def _render_visualizer_mode(
        self,
        canvas: Matrix32Canvas,
        now_playing: NowPlaying,
        bands: list[float],
        peaks: list[float],
        color_theme: ColorTheme,
        text_style: TextStyle,
        t_sec: float,
    ) -> None:
        # Pure black background with full top area for Track Title + Artist (no speaker clutter)
        primary = now_playing.palette.primary.as_tuple()
        secondary = now_playing.palette.secondary.as_tuple()
        accent = now_playing.palette.accent.as_tuple()

        title = now_playing.title or "YOUTUBE MUSIC"
        artist = now_playing.artist or now_playing.album or "PLAYING"

        if text_style == TextStyle.SCROLL:
            canvas.draw_marquee_text(title, 1, (255, 255, 255), t_sec, speed_px_per_sec=11.5)
            canvas.draw_marquee_text(artist, 7, accent, t_sec, speed_px_per_sec=12.5)
        else:
            self._draw_static_track_cards(canvas, title, artist, accent, t_sec)

        self._draw_spectrum_bars(
            canvas,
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
            self._draw_center_pause_icon(canvas, center_y=21, color=accent, t_sec=t_sec)
        self._draw_progress_bar(canvas, now_playing)

    def _render_artwork_mode(
        self,
        canvas: Matrix32Canvas,
        now_playing: NowPlaying,
        artwork: ArtworkResult | None,
    ) -> None:
        if artwork is not None:
            canvas.blit_rgb(artwork.rgb32, 32, 32, 0, 0, scale=0.95)
        else:
            p = now_playing.palette.primary.as_tuple()
            s = now_playing.palette.secondary.as_tuple()
            for y in range(MATRIX_HEIGHT):
                c = _lerp_rgb(p, s, y / 31.0)
                canvas.fill_rect(0, y, MATRIX_WIDTH, 1, c)
        canvas.fill_rect(0, 30, MATRIX_WIDTH, 1, (0, 0, 0), alpha=0.7)
        if now_playing.player_state == PlayerState.PAUSED:
            self._draw_pause_badge(canvas)
        self._draw_progress_bar(canvas, now_playing)

    def _render_spectrum_mode(
        self,
        canvas: Matrix32Canvas,
        now_playing: NowPlaying,
        bands: list[float],
        peaks: list[float],
        color_theme: ColorTheme,
        text_style: TextStyle,
        t_sec: float,
    ) -> None:
        # Pure black background, single compact TITLE / ARTIST header, tall 16-band spectrum
        primary = now_playing.palette.primary.as_tuple()
        secondary = now_playing.palette.secondary.as_tuple()
        accent = now_playing.palette.accent.as_tuple()

        if text_style == TextStyle.SCROLL:
            banner_parts = [p for p in (now_playing.title, now_playing.artist) if p]
            banner = " - ".join(banner_parts) if banner_parts else "YOUTUBE MUSIC"
            canvas.draw_marquee_text(banner, 1, (255, 255, 255), t_sec, speed_px_per_sec=12.5)
        else:
            chunks: list[tuple[str, tuple[int, int, int]]] = []
            for line in wrap_text_3x5(now_playing.title or "MUSIC", max_chars=8, max_lines=3):
                chunks.append((line, (255, 255, 255)))
            for line in wrap_text_3x5(now_playing.artist or "", max_chars=8, max_lines=2):
                chunks.append((line, accent))
            if not chunks:
                chunks = [("MUSIC", (255, 255, 255))]
            slot = 2.2
            idx = int(t_sec // slot) % len(chunks)
            local_t = t_sec % slot
            alpha = self._static_fade_alpha(local_t, slot, fade=0.2)
            canvas.draw_centered_text(chunks[idx][0], 1, chunks[idx][1], alpha=alpha)

        self._draw_spectrum_bars(
            canvas,
            bands=bands,
            peaks=peaks,
            top_y=8,
            bottom_y=29,
            primary=primary,
            secondary=secondary,
            accent=accent,
            rainbow=(color_theme == ColorTheme.RAINBOW),
        )
        if now_playing.player_state == PlayerState.PAUSED:
            self._draw_center_pause_icon(canvas, center_y=18, color=accent, t_sec=t_sec)
        self._draw_progress_bar(canvas, now_playing)
