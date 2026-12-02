"""Debounced Button A/B gesture controller for Interstate 75 W (GP27/GP19 + SW_A/SW_B)."""

import time

PIN_BUTTON_A = 27  # Header A1  / GP27 (external case switch, active-low)
PIN_BUTTON_B = 19  # Header INT / GP19 (external case switch, active-low)

DEBOUNCE_MS = 20
LONG_PRESS_MS = 850
CHORD_HOLD_MS = 3000


def ticks_ms():
    """Return monotonic millisecond counter compatible with MicroPython and CPython."""
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def ticks_diff(a, b):
    """Return signed difference (a - b) in milliseconds."""
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(a, b)
    return a - b


class ButtonController:
    """Instant-press, release-debounced short-press, ~0.85s long-press, and ~3s A+B chord detector."""

    def __init__(
        self,
        read_raw_fn,
        debounce_ms=DEBOUNCE_MS,
        long_press_ms=LONG_PRESS_MS,
        chord_hold_ms=CHORD_HOLD_MS,
    ):
        self._read_raw = read_raw_fn
        self.debounce_ms = debounce_ms
        self.long_press_ms = long_press_ms
        self.chord_hold_ms = chord_hold_ms

        self._stable_a = False
        self._stable_b = False
        self._press_a_ms = None
        self._press_b_ms = None
        self._release_a_ms = None
        self._release_b_ms = None

        self._long_a_fired = False
        self._long_b_fired = False
        self._suppress_a = False
        self._suppress_b = False

        self._chord_active = False
        self._chord_start_ms = None
        self._chord_fired = False

    def _update_channel(self, raw, stable, press_ms, release_ms, now_ms):
        if raw and not stable:
            # Register press immediately unless still inside post-release bounce lockout
            if release_ms is None or ticks_diff(now_ms, release_ms) >= self.debounce_ms:
                stable = True
                press_ms = now_ms
        elif not raw and stable:
            # Require at least debounce_ms since press before accepting release (filters contact bounce)
            if press_ms is None or ticks_diff(now_ms, press_ms) >= self.debounce_ms:
                stable = False
                release_ms = now_ms
        return stable, press_ms, release_ms

    def poll(self, now_ms=None):
        """Sample buttons once and return any triggered gesture event strings."""
        if now_ms is None:
            now_ms = ticks_ms()

        raw_a, raw_b = self._read_raw()
        raw_a = bool(raw_a)
        raw_b = bool(raw_b)

        prev_a = self._stable_a
        prev_b = self._stable_b

        self._stable_a, self._press_a_ms, self._release_a_ms = self._update_channel(
            raw_a, self._stable_a, self._press_a_ms, self._release_a_ms, now_ms
        )
        self._stable_b, self._press_b_ms, self._release_b_ms = self._update_channel(
            raw_b, self._stable_b, self._press_b_ms, self._release_b_ms, now_ms
        )

        events = []

        # Rising edge transitions
        if self._stable_a and not prev_a:
            self._long_a_fired = False
        if self._stable_b and not prev_b:
            self._long_b_fired = False

        # Falling edge transitions
        if not self._stable_a and prev_a:
            if not self._long_a_fired and not self._suppress_a:
                events.append("a_short")
            self._press_a_ms = None
            self._long_a_fired = False
            self._suppress_a = False

        if not self._stable_b and prev_b:
            if not self._long_b_fired and not self._suppress_b:
                events.append("b_short")
            self._press_b_ms = None
            self._long_b_fired = False
            self._suppress_b = False

        # Chord handling when both A and B are simultaneously held
        if self._stable_a and self._stable_b:
            if not self._chord_active:
                self._chord_active = True
                self._chord_start_ms = now_ms
                self._chord_fired = False
                self._suppress_a = True
                self._suppress_b = True
            elif not self._chord_fired and self._chord_start_ms is not None:
                if ticks_diff(now_ms, self._chord_start_ms) >= self.chord_hold_ms:
                    self._chord_fired = True
                    events.append("ab_chord")
            return events

        if self._chord_active:
            self._chord_active = False
            self._chord_start_ms = None

        # Single-button long-press detection
        if (
            self._stable_a
            and not self._suppress_a
            and not self._long_a_fired
            and self._press_a_ms is not None
            and ticks_diff(now_ms, self._press_a_ms) >= self.long_press_ms
        ):
            self._long_a_fired = True
            events.append("a_long")

        if (
            self._stable_b
            and not self._suppress_b
            and not self._long_b_fired
            and self._press_b_ms is not None
            and ticks_diff(now_ms, self._press_b_ms) >= self.long_press_ms
        ):
            self._long_b_fired = True
            events.append("b_long")

        return events

    def both_held_raw(self):
        """Return True if both buttons read pressed right now (useful at boot)."""
        raw_a, raw_b = self._read_raw()
        return bool(raw_a) and bool(raw_b)


def make_hardware_button_controller(i75=None):
    """Build a ButtonController wired to GP27/GP19 + onboard Interstate 75 SW_A/SW_B."""
    from machine import Pin

    pin_a = Pin(PIN_BUTTON_A, Pin.IN, Pin.PULL_UP)
    pin_b = Pin(PIN_BUTTON_B, Pin.IN, Pin.PULL_UP)

    sw_a = None
    sw_b = None
    if i75 is not None:
        sw_a = getattr(i75, "SWITCH_A", None)
        sw_b = getattr(i75, "SWITCH_B", None)
        if sw_a is None or sw_b is None:
            try:
                import interstate75 as i75_mod

                cls = getattr(i75_mod, "Interstate75", None)
                if sw_a is None:
                    sw_a = getattr(cls, "SWITCH_A", getattr(i75_mod, "SWITCH_A", 0))
                if sw_b is None:
                    sw_b = getattr(cls, "SWITCH_B", getattr(i75_mod, "SWITCH_B", 1))
            except ImportError:
                sw_a = 0 if sw_a is None else sw_a
                sw_b = 1 if sw_b is None else sw_b

    def _read_raw():
        pressed_a = pin_a.value() == 0
        pressed_b = pin_b.value() == 0
        if i75 is not None:
            try:
                if sw_a is not None and i75.switch_pressed(sw_a):
                    pressed_a = True
                if sw_b is not None and i75.switch_pressed(sw_b):
                    pressed_b = True
            except Exception:
                pass
        return pressed_a, pressed_b

    return ButtonController(_read_raw)
