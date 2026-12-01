"""Unit tests for MAX9814 DC bias removal and 16-band log-spaced FFT."""

from array import array
import math

from audio_fft import AudioFFTAnalyzer, DEFAULT_DC_BIAS_U16, build_log_band_edges


def _make_sine_samples(freq_hz, amp_u16=9000, dc_u16=DEFAULT_DC_BIAS_U16, n=128, fs=12800):
    buf = array("H", [0] * n)
    for i in range(n):
        val = int(round(dc_u16 + amp_u16 * math.sin(2.0 * math.pi * freq_hz * i / fs)))
        buf[i] = max(0, min(65535, val))
    return buf


def test_log_band_edges_cover_spectrum_contiguously():
    edges = build_log_band_edges(128, 16)
    assert len(edges) == 16
    assert edges[0][0] == 1
    assert edges[-1][1] == 64
    for idx, (lo, hi) in enumerate(edges):
        assert lo < hi
        if idx > 0:
            assert lo == edges[idx - 1][1]


def test_silence_with_125v_dc_bias_produces_zero_bars():
    analyzer = AudioFFTAnalyzer()
    silence = array("H", [DEFAULT_DC_BIAS_U16] * 128)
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

    # Midrange tone (~1200 Hz -> bin 12)
    mid_analyzer = AudioFFTAnalyzer()
    mid_samples = _make_sine_samples(1200.0)
    mid_bands, _ = mid_analyzer.process_samples(mid_samples, dt=0.05)
    mid_peak_idx = max(range(16), key=lambda i: mid_bands[i])
    assert 6 <= mid_peak_idx <= 11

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
