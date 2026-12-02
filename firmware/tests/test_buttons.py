"""Unit tests for debounced Button A/B short-press, long-press, and A+B chord gestures."""

from buttons import (
    ButtonController,
    CHORD_HOLD_MS,
    DEBOUNCE_MS,
    LONG_PRESS_MS,
    PIN_BUTTON_A,
    PIN_BUTTON_B,
)


class FakeRawButtons:
    def __init__(self):
        self.a = False
        self.b = False

    def read(self):
        return self.a, self.b


def test_hardware_gpio_pin_assignments():
    # PIM727 Interstate 75 W (RP2350): A1=GP27, INT=GP19 (GP28 is internal 5V_SENSE)
    assert PIN_BUTTON_A == 27
    assert PIN_BUTTON_B == 19


def test_debounce_filters_release_bounce_and_post_release_repress():
    assert DEBOUNCE_MS == 20
    assert LONG_PRESS_MS == 850
    assert CHORD_HOLD_MS == 3000

    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=20, long_press_ms=850, chord_hold_ms=3000)

    # Instant press at t=0; bounce release at t=10 (< 20 ms) is ignored while held
    raw.a = True
    assert ctrl.poll(0) == []
    raw.a = False
    assert ctrl.poll(10) == []

    # Release accepted once held >= 20 ms -> emits a_short
    assert ctrl.poll(20) == ["a_short"]

    # Immediate re-press bounce at t=30 (< 20 ms after release) is locked out
    raw.a = True
    assert ctrl.poll(30) == []
    raw.a = False
    assert ctrl.poll(35) == []
    assert ctrl.poll(60) == []

    # Clean press after lockout window works normally
    raw.a = True
    assert ctrl.poll(100) == []
    raw.a = False
    assert ctrl.poll(130) == ["a_short"]


def test_short_press_a_and_b_fire_on_release():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=20, long_press_ms=850, chord_hold_ms=3000)

    raw.a = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(15) == []
    assert ctrl.poll(400) == []
    raw.a = False
    assert ctrl.poll(420) == ["a_short"]

    raw.b = True
    assert ctrl.poll(500) == []
    assert ctrl.poll(510) == []
    raw.b = False
    assert ctrl.poll(530) == ["b_short"]


def test_long_press_fires_once_at_850ms_without_trailing_short():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=20, long_press_ms=850, chord_hold_ms=3000)

    raw.a = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(849) == []
    assert ctrl.poll(850) == ["a_long"]
    assert ctrl.poll(1200) == []
    raw.a = False
    assert ctrl.poll(1220) == []

    raw.b = True
    assert ctrl.poll(2000) == []
    assert ctrl.poll(2849) == []
    assert ctrl.poll(2850) == ["b_long"]
    raw.b = False
    assert ctrl.poll(2900) == []


def test_ab_chord_fires_once_at_3s_and_suppresses_short_long():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=20, long_press_ms=850, chord_hold_ms=3000)

    raw.a = True
    raw.b = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(1000) == []
    assert ctrl.poll(2999) == []
    assert ctrl.poll(3000) == ["ab_chord"]
    assert ctrl.poll(3500) == []

    # Release A slightly before B: no spurious short/long events
    raw.a = False
    assert ctrl.poll(3600) == []
    raw.b = False
    assert ctrl.poll(3700) == []
