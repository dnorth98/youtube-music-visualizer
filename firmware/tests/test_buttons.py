"""Unit tests for debounced Button A/B short-press, long-press, and A+B chord gestures."""

from buttons import ButtonController


class FakeRawButtons:
    def __init__(self):
        self.a = False
        self.b = False

    def read(self):
        return self.a, self.b


def test_debounce_rejects_short_glitches():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=25, long_press_ms=800, chord_hold_ms=3000)

    # 15 ms glitch must not trigger press
    raw.a = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(15) == []
    raw.a = False
    assert ctrl.poll(20) == []
    assert ctrl.poll(60) == []


def test_short_press_a_and_b_fire_on_release():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=25, long_press_ms=800, chord_hold_ms=3000)

    raw.a = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(25) == []  # debounced press starts
    assert ctrl.poll(400) == []
    raw.a = False
    assert ctrl.poll(410) == []  # waiting debounce for release
    assert ctrl.poll(435) == ["a_short"]

    raw.b = True
    assert ctrl.poll(500) == []
    assert ctrl.poll(525) == []
    raw.b = False
    assert ctrl.poll(600) == []
    assert ctrl.poll(625) == ["b_short"]


def test_long_press_fires_once_at_800ms_without_trailing_short():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=25, long_press_ms=800, chord_hold_ms=3000)

    raw.a = True
    ctrl.poll(0)
    ctrl.poll(25)
    assert ctrl.poll(824) == []
    assert ctrl.poll(825) == ["a_long"]
    assert ctrl.poll(1200) == []
    raw.a = False
    ctrl.poll(1210)
    assert ctrl.poll(1235) == []

    raw.b = True
    ctrl.poll(2000)
    ctrl.poll(2025)
    assert ctrl.poll(2825) == ["b_long"]
    raw.b = False
    ctrl.poll(2900)
    assert ctrl.poll(2925) == []


def test_ab_chord_fires_once_at_3s_and_suppresses_short_long():
    raw = FakeRawButtons()
    ctrl = ButtonController(raw.read, debounce_ms=25, long_press_ms=800, chord_hold_ms=3000)

    raw.a = True
    raw.b = True
    assert ctrl.poll(0) == []
    assert ctrl.poll(25) == []
    assert ctrl.poll(1000) == []
    assert ctrl.poll(3024) == []
    assert ctrl.poll(3025) == ["ab_chord"]
    assert ctrl.poll(3500) == []

    # Release A slightly before B: no spurious short/long events
    raw.a = False
    assert ctrl.poll(3600) == []
    assert ctrl.poll(3625) == []
    raw.b = False
    assert ctrl.poll(3700) == []
    assert ctrl.poll(3725) == []
