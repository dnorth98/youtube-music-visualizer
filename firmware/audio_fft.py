"""MAX9814 analog microphone sampling and 16-band logarithmic FFT for RP2350."""

from array import array
import math
import time

ADC_PIN = 26  # A0 / GP26 (MAX9814 OUT, ~1.25 V DC bias)
NUM_SAMPLES = 128
SAMPLE_RATE_HZ = 12800
NUM_BANDS = 16
DEFAULT_DC_BIAS_U16 = 24824  # ~1.25 V / 3.3 V * 65535

_ULAB_NP = None
_ULAB_FFT = None
try:
    from ulab import numpy as _ulab_np_mod

    if hasattr(_ulab_np_mod, "fft") and hasattr(_ulab_np_mod.fft, "fft"):
        _ULAB_NP = _ulab_np_mod
        _ULAB_FFT = _ulab_np_mod.fft.fft
except ImportError:
    try:
        import ulab.fft as _ulab_fft_mod

        if hasattr(_ulab_fft_mod, "fft"):
            _ULAB_FFT = _ulab_fft_mod.fft
    except ImportError:
        pass


def _ticks_us():
    if hasattr(time, "ticks_us"):
        return time.ticks_us()
    return int(time.monotonic() * 1000000)


def _ticks_diff(a, b):
    if hasattr(time, "ticks_diff"):
        return time.ticks_diff(a, b)
    return a - b


def _ticks_ms():
    if hasattr(time, "ticks_ms"):
        return time.ticks_ms()
    return int(time.monotonic() * 1000)


def build_log_band_edges(num_samples=NUM_SAMPLES, num_bands=NUM_BANDS):
    """Return `num_bands` contiguous non-empty (lo, hi) FFT bin slices over 1..N//2."""
    max_bin = num_samples // 2
    edges = [1]
    for i in range(1, num_bands):
        raw = int(round(max_bin ** (i / float(num_bands))))
        min_allowed = edges[-1] + 1
        max_allowed = max_bin - (num_bands - i)
        if raw < min_allowed:
            raw = min_allowed
        elif raw > max_allowed:
            raw = max_allowed
        edges.append(raw)
    edges.append(max_bin)
    return [(edges[i], edges[i + 1]) for i in range(num_bands)]


def _build_twiddles(n):
    cos_tbl = []
    sin_tbl = []
    half = n // 2
    for k in range(half):
        angle = -2.0 * math.pi * k / float(n)
        cos_tbl.append(math.cos(angle))
        sin_tbl.append(math.sin(angle))
    return cos_tbl, sin_tbl


def _bit_reverse_permute(real, imag, n):
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            real[i], real[j] = real[j], real[i]
            imag[i], imag[j] = imag[j], imag[i]


def _fft_radix2(real, imag, cos_tbl, sin_tbl):
    """In-place iterative radix-2 Cooley-Tukey FFT."""
    n = len(real)
    _bit_reverse_permute(real, imag, n)
    size = 2
    while size <= n:
        half = size >> 1
        step = n // size
        for start in range(0, n, size):
            k = 0
            for i in range(start, start + half):
                wr = cos_tbl[k]
                wi = sin_tbl[k]
                j = i + half
                tr = wr * real[j] - wi * imag[j]
                ti = wr * imag[j] + wi * real[j]
                real[j] = real[i] - tr
                imag[j] = imag[i] - ti
                real[i] += tr
                imag[i] += ti
                k += step
        size <<= 1


class AudioFFTAnalyzer:
    """16-band log-spaced FFT spectrum analyzer for MAX9814 on GP26 (ADC0)."""

    def __init__(
        self,
        adc_pin=ADC_PIN,
        num_samples=NUM_SAMPLES,
        sample_rate_hz=SAMPLE_RATE_HZ,
        num_bands=NUM_BANDS,
        noise_floor=0.012,
        attack_rate=18.0,
        decay_rate=7.5,
        peak_fall_rate=0.55,
        min_agc_floor=0.06,
        adc_reader=None,
    ):
        if num_samples & (num_samples - 1) != 0 or num_samples < 32:
            raise ValueError("num_samples must be a power of 2 >= 32")

        self.adc_pin = adc_pin
        self.num_samples = num_samples
        self.sample_rate_hz = sample_rate_hz
        self.num_bands = num_bands
        self.noise_floor = noise_floor
        self.attack_rate = attack_rate
        self.decay_rate = decay_rate
        self.peak_fall_rate = peak_fall_rate
        self.min_agc_floor = min_agc_floor

        self._adc = None
        self._adc_reader = adc_reader

        self._samples = array("H", [DEFAULT_DC_BIAS_U16] * num_samples)
        self._real = [0.0] * num_samples
        self._imag = [0.0] * num_samples
        self._mags = [0.0] * (num_samples // 2 + 1)

        denom = float(num_samples - 1)
        self._window = [
            0.5 * (1.0 - math.cos(2.0 * math.pi * i / denom)) for i in range(num_samples)
        ]
        self._cos_tbl, self._sin_tbl = _build_twiddles(num_samples)
        self._band_edges = build_log_band_edges(num_samples, num_bands)

        self._dc_bias = float(DEFAULT_DC_BIAS_U16)
        self._agc_peak = min_agc_floor
        self._bands = [0.0] * num_bands
        self._peaks = [0.0] * num_bands
        self._last_ms = _ticks_ms()

    def _ensure_reader(self):
        if self._adc_reader is not None:
            return self._adc_reader
        from machine import ADC, Pin

        self._adc = ADC(Pin(self.adc_pin))
        self._adc_reader = self._adc.read_u16
        return self._adc_reader

    def sample_raw(self):
        """Capture `num_samples` ADC readings paced at `sample_rate_hz`."""
        reader = self._ensure_reader()
        samples = self._samples
        n = self.num_samples
        period_us = 1000000 // self.sample_rate_hz
        next_t = _ticks_us()
        for i in range(n):
            while _ticks_diff(_ticks_us(), next_t) < 0:
                pass
            samples[i] = reader()
            next_t += period_us
        return samples

    def _compute_magnitudes(self, samples):
        n = self.num_samples
        total = 0
        for i in range(n):
            total += samples[i]
        frame_mean = total / float(n)
        self._dc_bias = self._dc_bias * 0.90 + frame_mean * 0.10

        inv_scale = 1.0 / 32768.0
        norm_gain = 4.0 / float(n)
        win = self._window
        real = self._real
        imag = self._imag
        for i in range(n):
            real[i] = (samples[i] - frame_mean) * inv_scale * win[i]
            imag[i] = 0.0

        half = n // 2
        mags = self._mags

        if _ULAB_FFT is not None and _ULAB_NP is not None:
            re_arr, im_arr = _ULAB_FFT(_ULAB_NP.array(real))
            for k in range(1, half + 1):
                rv = float(re_arr[k])
                iv = float(im_arr[k])
                mags[k] = math.sqrt(rv * rv + iv * iv) * norm_gain
        else:
            _fft_radix2(real, imag, self._cos_tbl, self._sin_tbl)
            for k in range(1, half + 1):
                rv = real[k]
                iv = imag[k]
                mags[k] = math.sqrt(rv * rv + iv * iv) * norm_gain

        return mags

    def process_samples(self, samples, dt=0.025):
        """Compute smoothed 16-band spectrum + peak hold from `num_samples` ADC values."""
        dt = max(0.004, min(0.15, float(dt)))
        mags = self._compute_magnitudes(samples)

        raw_bands = [0.0] * self.num_bands
        frame_peak = 0.0
        for b_idx in range(self.num_bands):
            lo, hi = self._band_edges[b_idx]
            sq_sum = 0.0
            for k in range(lo, hi):
                m = mags[k]
                sq_sum += m * m
            rms = math.sqrt(sq_sum / float(max(1, hi - lo)))
            rms *= 1.0 + 0.08 * b_idx
            gated = rms - self.noise_floor
            if gated < 0.0:
                gated = 0.0
            raw_bands[b_idx] = gated
            if gated > frame_peak:
                frame_peak = gated

        if frame_peak > self._agc_peak:
            self._agc_peak += (frame_peak - self._agc_peak) * min(1.0, dt * 8.0)
        else:
            self._agc_peak = max(self.min_agc_floor, self._agc_peak - dt * 0.08)

        inv_agc = 1.0 / self._agc_peak
        attack = min(1.0, dt * self.attack_rate)
        decay = min(1.0, dt * self.decay_rate)
        peak_fall = dt * self.peak_fall_rate

        for i in range(self.num_bands):
            tgt = raw_bands[i] * inv_agc
            if tgt > 1.0:
                tgt = 1.0
            cur = self._bands[i]
            rate = attack if tgt > cur else decay
            nxt = cur + (tgt - cur) * rate
            self._bands[i] = nxt
            if nxt >= self._peaks[i]:
                self._peaks[i] = nxt
            else:
                self._peaks[i] = max(0.0, self._peaks[i] - peak_fall)

        return list(self._bands), list(self._peaks)

    def step(self, dt=None):
        """Capture a fresh MAX9814 buffer from GP26 and return (bands, peaks)."""
        now_ms = _ticks_ms()
        if dt is None:
            dt = max(0.004, min(0.15, _ticks_diff(now_ms, self._last_ms) / 1000.0))
        self._last_ms = now_ms
        samples = self.sample_raw()
        return self.process_samples(samples, dt=dt)

    def decay_to_zero(self, dt=None):
        """Decay bars and peak indicators smoothly when paused or idle."""
        now_ms = _ticks_ms()
        if dt is None:
            dt = max(0.004, min(0.15, _ticks_diff(now_ms, self._last_ms) / 1000.0))
        self._last_ms = now_ms
        dt = max(0.004, min(0.15, float(dt)))
        decay = min(1.0, dt * self.decay_rate)
        peak_fall = dt * self.peak_fall_rate
        for i in range(self.num_bands):
            self._bands[i] = max(0.0, self._bands[i] * (1.0 - decay))
            if self._bands[i] < 0.005:
                self._bands[i] = 0.0
            self._peaks[i] = max(0.0, self._peaks[i] - peak_fall)
        return list(self._bands), list(self._peaks)
