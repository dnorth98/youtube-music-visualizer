"""MAX9814 analog microphone sampling and 16-band logarithmic FFT for RP2350."""

from array import array
import math
import time

ADC_PIN = 26  # A0 / GP26 (MAX9814 OUT, ~1.25 V DC bias)
NUM_SAMPLES = 64
SAMPLE_RATE_HZ = 12800
NUM_BANDS = 16
DEFAULT_DC_BIAS_U16 = 24824  # ~1.25 V / 3.3 V * 65535

_HAS_VIPER = False
_HAS_NATIVE = False
try:
    import micropython as _micropython

    _HAS_VIPER = hasattr(_micropython, "viper")
    _HAS_NATIVE = hasattr(_micropython, "native")
except ImportError:
    _micropython = None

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


if hasattr(time, "ticks_us"):
    _ticks_us = time.ticks_us
    _ticks_diff = time.ticks_diff
    _ticks_ms = time.ticks_ms
    _ticks_add = time.ticks_add
else:
    def _ticks_us():
        return int(time.monotonic() * 1000000)

    def _ticks_diff(a, b):
        return a - b

    def _ticks_ms():
        return int(time.monotonic() * 1000)

    def _ticks_add(a, b):
        return a + b


if _HAS_VIPER:
    @_micropython.viper
    def _prep_window_viper(samples: ptr16, win_q14: ptr32, real: ptr32, n: int) -> int:
        total: int = 0
        for i in range(n):
            total += int(samples[i])
        mean_i: int = total // n
        for i in range(n):
            real[i] = ((int(samples[i]) - mean_i) * win_q14[i]) >> 14
        return total

    @_micropython.viper
    def _zero_i32_viper(buf: ptr32, n: int):
        for i in range(n):
            buf[i] = 0

    @_micropython.viper
    def _fft_radix2_viper(real: ptr32, imag: ptr32, twiddles: ptr32, n: int):
        j: int = 0
        for i in range(1, n):
            bit: int = n >> 1
            while j & bit:
                j ^= bit
                bit >>= 1
            j ^= bit
            if i < j:
                tr: int = real[i]
                real[i] = real[j]
                real[j] = tr
                ti: int = imag[i]
                imag[i] = imag[j]
                imag[j] = ti

        size: int = 2
        step: int = n >> 1
        while size <= n:
            half: int = size >> 1
            for start in range(0, n, size):
                k: int = 0
                for idx in range(start, start + half):
                    tk: int = k << 1
                    wr: int = twiddles[tk]
                    wi: int = twiddles[tk + 1]
                    jj: int = idx + half
                    rj: int = real[jj]
                    ij: int = imag[jj]
                    tr: int = (wr * rj - wi * ij) >> 14
                    ti: int = (wr * ij + wi * rj) >> 14
                    ri: int = real[idx]
                    ii: int = imag[idx]
                    real[jj] = (ri - tr) >> 1
                    imag[jj] = (ii - ti) >> 1
                    real[idx] = (ri + tr) >> 1
                    imag[idx] = (ii + ti) >> 1
                    k += step
            size <<= 1
            step >>= 1


if _HAS_NATIVE:
    @_micropython.native
    def _sample_adc_native(reader, samples, n, period_us, ticks_us, ticks_diff, ticks_add):
        next_t = ticks_us()
        for i in range(n):
            while ticks_diff(ticks_us(), next_t) < 0:
                pass
            samples[i] = reader()
            next_t = ticks_add(next_t, period_us)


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
        noise_floor=0.016,
        attack_rate=24.0,
        decay_rate=8.5,
        peak_fall_rate=0.65,
        min_agc_floor=0.12,
        sensitivity=1.0,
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
        self.sensitivity = max(0.2, min(3.0, float(sensitivity)))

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

        denom_bands = float(max(1, num_bands - 1))
        self._band_gains = [
            1.0 + 2.0 * ((b_idx / denom_bands) ** 1.15)
            for b_idx in range(num_bands)
        ]
        self._band_floors = [
            noise_floor * 2.2
            if b_idx == 0
            else (noise_floor * 1.5 if b_idx == 1 else noise_floor)
            for b_idx in range(num_bands)
        ]

        self._dc_bias = float(DEFAULT_DC_BIAS_U16)
        self._agc_peak = min_agc_floor
        self._raw_bands = [0.0] * num_bands
        self._ambient = [0.0] * num_bands
        self._bands = [0.0] * num_bands
        self._peaks = [0.0] * num_bands
        self._last_ms = _ticks_ms()

        if _HAS_VIPER:
            self._real_i = array("i", [0] * num_samples)
            self._imag_i = array("i", [0] * num_samples)
            self._win_q14 = array("i", [int(round(w * 16384.0)) for w in self._window])
            tw = array("i", [0] * num_samples)
            for k in range(num_samples // 2):
                tw[k << 1] = int(round(self._cos_tbl[k] * 16384.0))
                tw[(k << 1) + 1] = int(round(self._sin_tbl[k] * 16384.0))
            self._twiddles_q14 = tw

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
        if _HAS_NATIVE:
            _sample_adc_native(reader, samples, n, period_us, _ticks_us, _ticks_diff, _ticks_add)
            return samples
        ticks_us = _ticks_us
        ticks_diff = _ticks_diff
        ticks_add = _ticks_add
        next_t = ticks_us()
        for i in range(n):
            while ticks_diff(ticks_us(), next_t) < 0:
                pass
            samples[i] = reader()
            next_t = ticks_add(next_t, period_us)
        return samples

    def _compute_magnitudes(self, samples):
        n = self.num_samples
        half = n >> 1
        mags = self._mags

        if _HAS_VIPER and isinstance(samples, array):
            real_i = self._real_i
            imag_i = self._imag_i
            total = _prep_window_viper(samples, self._win_q14, real_i, n)
            frame_mean = total / float(n)
            self._dc_bias = self._dc_bias * 0.90 + frame_mean * 0.10
            _zero_i32_viper(imag_i, n)
            _fft_radix2_viper(real_i, imag_i, self._twiddles_q14, n)
            sqrt = math.sqrt
            for k in range(1, half + 1):
                rv = real_i[k]
                iv = imag_i[k]
                mags[k] = sqrt(rv * rv + iv * iv) * 0.0001220703125
            return mags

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

    def set_sensitivity(self, sensitivity):
        """Set live mic sensitivity multiplier (0.2..3.0)."""
        self.sensitivity = max(0.2, min(3.0, float(sensitivity)))

    def process_samples(self, samples, dt=0.025, copy=True):
        """Compute smoothed 16-band spectrum + peak hold from `num_samples` ADC values."""
        dt = max(0.004, min(0.15, float(dt)))
        mags = self._compute_magnitudes(samples)

        inv_sens = 1.0 / max(0.2, min(3.0, float(self.sensitivity)))
        amb_drop = min(1.0, dt * 1.5)
        amb_rise = min(1.0, dt * 0.25)

        raw_bands = self._raw_bands
        frame_peak = 0.0
        for b_idx in range(self.num_bands):
            lo, hi = self._band_edges[b_idx]
            sq_sum = 0.0
            for k in range(lo, hi):
                m = mags[k]
                sq_sum += m * m
            rms = math.sqrt(sq_sum / float(max(1, hi - lo)))

            base_floor = self._band_floors[b_idx] * inv_sens
            ambient_cap = base_floor * 3.5
            amb = self._ambient[b_idx]
            eff_floor = base_floor
            if amb * 1.25 > eff_floor:
                eff_floor = amb * 1.25

            gated = rms - eff_floor
            if gated > 0.0:
                gated *= self._band_gains[b_idx]
            else:
                gated = 0.0

            if rms < amb:
                self._ambient[b_idx] = amb + (rms - amb) * amb_drop
            elif rms <= ambient_cap * 1.5:
                tgt_amb = rms if rms < ambient_cap else ambient_cap
                self._ambient[b_idx] = amb + (tgt_amb - amb) * amb_rise

            raw_bands[b_idx] = gated
            if gated > frame_peak:
                frame_peak = gated

        eff_min_agc = self.min_agc_floor * inv_sens
        if frame_peak > self._agc_peak:
            self._agc_peak += (frame_peak - self._agc_peak) * min(1.0, dt * 8.0)
        else:
            self._agc_peak = max(eff_min_agc, self._agc_peak - dt * 0.08)
        if self._agc_peak < eff_min_agc:
            self._agc_peak = eff_min_agc

        inv_agc = 1.0 / self._agc_peak
        attack = min(1.0, dt * self.attack_rate)
        decay = min(1.0, dt * self.decay_rate)
        peak_fall = dt * self.peak_fall_rate

        for i in range(self.num_bands):
            tgt = raw_bands[i] * inv_agc
            if tgt <= 0.035:
                tgt = 0.0
            elif tgt >= 1.0:
                tgt = 1.0
            else:
                tgt = tgt ** 0.72
            cur = self._bands[i]
            rate = attack if tgt > cur else decay
            nxt = cur + (tgt - cur) * rate
            self._bands[i] = nxt
            if nxt >= self._peaks[i]:
                self._peaks[i] = nxt
            else:
                self._peaks[i] = max(0.0, self._peaks[i] - peak_fall)

        if copy:
            return list(self._bands), list(self._peaks)
        return self._bands, self._peaks

    def step(self, dt=None, copy=True):
        """Capture a fresh MAX9814 buffer from GP26 and return (bands, peaks)."""
        now_ms = _ticks_ms()
        if dt is None:
            dt = max(0.004, min(0.15, _ticks_diff(now_ms, self._last_ms) / 1000.0))
        self._last_ms = now_ms
        samples = self.sample_raw()
        return self.process_samples(samples, dt=dt, copy=copy)

    def apply_external_bands(self, target_bands, dt=0.025, copy=True):
        """Smoothly drive 16-band spectrum + peak hold from remote bands without ADC sampling."""
        now_ms = _ticks_ms()
        if dt is None:
            dt = max(0.004, min(0.15, _ticks_diff(now_ms, self._last_ms) / 1000.0))
        self._last_ms = now_ms
        dt = max(0.004, min(0.15, float(dt)))

        attack = min(1.0, dt * self.attack_rate)
        decay = min(1.0, dt * self.decay_rate)
        peak_fall = dt * self.peak_fall_rate
        n_src = len(target_bands) if target_bands is not None else 0

        for i in range(self.num_bands):
            tgt = float(target_bands[i]) if i < n_src else 0.0
            if tgt < 0.0:
                tgt = 0.0
            elif tgt > 1.0:
                tgt = 1.0
            cur = self._bands[i]
            rate = attack if tgt > cur else decay
            nxt = cur + (tgt - cur) * rate
            if nxt < 0.005 and tgt == 0.0:
                nxt = 0.0
            self._bands[i] = nxt
            if nxt >= self._peaks[i]:
                self._peaks[i] = nxt
            else:
                self._peaks[i] = max(0.0, self._peaks[i] - peak_fall)

        if copy:
            return list(self._bands), list(self._peaks)
        return self._bands, self._peaks

    def decay_to_zero(self, dt=None, copy=True):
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
        if copy:
            return list(self._bands), list(self._peaks)
        return self._bands, self._peaks
