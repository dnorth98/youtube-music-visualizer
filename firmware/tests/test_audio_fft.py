"""Unit tests for MAX9814 DC bias removal and 16-band log-spaced FFT."""

from array import array
import math

from audio_fft import (
    AudioFFTAnalyzer,
    DEFAULT_DC_BIAS_U16,
    NUM_SAMPLES,
    SAMPLE_RATE_HZ,
    build_log_band_edges,
)


def _make_sine_samples(
    freq_hz,
    amp_u16=9000,
    dc_u16=DEFAULT_DC_BIAS_U16,
    n=NUM_SAMPLES,
    fs=SAMPLE_RATE_HZ,
):
    buf = array("H", [0] * n)
    for i in range(n):
        val = int(round(dc_u16 + amp_u16 * math.sin(2.0 * math.pi * freq_hz * i / fs)))
        buf[i] = max(0, min(65535, val))
    return buf


def test_log_band_edges_cover_spectrum_contiguously():
    for n_samples in (64, 128):
        edges = build_log_band_edges(n_samples, 16)
        assert len(edges) == 16
        assert edges[0][0] == 1
        assert edges[-1][1] == n_samples // 2
        for idx, (lo, hi) in enumerate(edges):
            assert lo < hi
            if idx > 0:
                assert lo == edges[idx - 1][1]


def test_silence_with_125v_dc_bias_produces_zero_bars():
    analyzer = AudioFFTAnalyzer()
    silence = array("H", [DEFAULT_DC_BIAS_U16] * NUM_SAMPLES)
    for _ in range(5):
        bands, peaks = analyzer.process_samples(silence, dt=0.025)
    assert len(bands) == 16
    assert all(b == 0.0 for b in bands)
    assert all(p == 0.0 for p in peaks)


def test_low_mid_high_tones_peak_in_expected_bands():
    # Low bass tone (~200 Hz -> bin 2)
    low_analyzer = AudioFFTAnalyzer()
    low_samples = _make_sine_samples(200.0)
    low_bands, _ = low_analyzer.process_samples(low_samples, dt=0.05)
    low_peak_idx = max(range(16), key=lambda i: low_bands[i])
    assert low_peak_idx <= 3

    # Midrange tone (~1200 Hz)
    mid_analyzer = AudioFFTAnalyzer()
    mid_samples = _make_sine_samples(1200.0)
    mid_bands, _ = mid_analyzer.process_samples(mid_samples, dt=0.05)
    mid_peak_idx = max(range(16), key=lambda i: mid_bands[i])
    assert 4 <= mid_peak_idx <= 11

    # High treble tone (~4500 Hz -> bin 45)
    hi_analyzer = AudioFFTAnalyzer()
    hi_samples = _make_sine_samples(4500.0)
    hi_bands, _ = hi_analyzer.process_samples(hi_samples, dt=0.05)
    hi_peak_idx = max(range(16), key=lambda i: hi_bands[i])
    assert hi_peak_idx >= 13


def test_peak_hold_and_decay_to_zero():
    analyzer = AudioFFTAnalyzer()
    tone = _make_sine_samples(800.0)
    bands_loud, peaks_loud = analyzer.process_samples(tone, dt=0.05)
    assert max(bands_loud) > 0.2
    assert max(peaks_loud) >= max(bands_loud)

    bands_decayed, peaks_decayed = analyzer.decay_to_zero(dt=0.1)
    assert max(bands_decayed) < max(bands_loud)
    assert max(peaks_decayed) < max(peaks_loud)

    bands_ref, peaks_ref = analyzer.process_samples(tone, dt=0.05, copy=False)
    assert len(bands_ref) == 16
    assert len(peaks_ref) == 16


def test_pink_noise_eq_tilt_and_low_band_rumble_gate():
    # Equal-amplitude mixed 200 Hz + 4500 Hz tone: pink-noise tilt boosts band 14 over band 0
    n = NUM_SAMPLES
    fs = SAMPLE_RATE_HZ
    mixed = array("H", [0] * n)
    for i in range(n):
        val = int(
            round(
                DEFAULT_DC_BIAS_U16
                + 4500 * math.sin(2.0 * math.pi * 200.0 * i / fs)
                + 4500 * math.sin(2.0 * math.pi * 4500.0 * i / fs)
            )
        )
        mixed[i] = max(0, min(65535, val))

    analyzer = AudioFFTAnalyzer()
    bands, _ = analyzer.process_samples(mixed, dt=0.05)
    assert bands[14] > bands[0]

    # Low-level 200 Hz rumble stays gated at 0.0 on band 0, while same-amplitude 1200 Hz passes
    rumble = _make_sine_samples(200.0, amp_u16=700)
    rumble_analyzer = AudioFFTAnalyzer()
    rumble_bands, _ = rumble_analyzer.process_samples(rumble, dt=0.05)
    assert rumble_bands[0] == 0.0

    mid_quiet = _make_sine_samples(1200.0, amp_u16=700)
    mid_analyzer = AudioFFTAnalyzer()
    mid_bands, _ = mid_analyzer.process_samples(mid_quiet, dt=0.05)
    assert max(mid_bands) > 0.0


def test_apply_external_bands_smoothing_and_peak_hold():
    def _fail_adc():
        raise AssertionError("ADC should not be sampled when applying external bands")

    analyzer = AudioFFTAnalyzer(adc_reader=_fail_adc)
    targets = [0.8 if i % 2 == 0 else 0.2 for i in range(16)]
    bands1, peaks1 = analyzer.apply_external_bands(targets, dt=0.025)
    assert len(bands1) == 16
    assert 0.0 < bands1[0] < 0.8
    assert peaks1[0] >= bands1[0]

    bands2, peaks2 = analyzer.apply_external_bands([0.0] * 16, dt=0.05)
    assert bands2[0] < bands1[0]
    assert peaks2[0] >= bands2[0]


def test_gate_before_eq_tilt_rejects_high_freq_idle_noise():
    analyzer = AudioFFTAnalyzer()
    quiet_high = _make_sine_samples(4500.0, amp_u16=600)
    for _ in range(5):
        bands, _ = analyzer.process_samples(quiet_high, dt=0.025)
    assert all(b == 0.0 for b in bands)


def test_adaptive_ambient_silences_steady_fan_noise_but_passes_music():
    analyzer = AudioFFTAnalyzer()
    fan_hum = _make_sine_samples(1800.0, amp_u16=1100)
    first_bands, _ = analyzer.process_samples(fan_hum, dt=0.05)
    assert max(first_bands) > 0.0

    for _ in range(180):
        bands, _ = analyzer.process_samples(fan_hum, dt=0.05)
    assert max(bands) < 0.01

    music_tone = _make_sine_samples(1800.0, amp_u16=6000)
    music_bands, _ = analyzer.process_samples(music_tone, dt=0.05)
    assert max(music_bands) > 0.5


def test_mic_sensitivity_scales_noise_gate():
    tone = _make_sine_samples(1200.0, amp_u16=1200)

    low_sens = AudioFFTAnalyzer(sensitivity=0.3)
    low_bands, _ = low_sens.process_samples(tone, dt=0.05)
    assert max(low_bands) == 0.0

    high_sens = AudioFFTAnalyzer(sensitivity=2.0)
    high_bands, _ = high_sens.process_samples(tone, dt=0.05)
    assert max(high_bands) > 0.1
