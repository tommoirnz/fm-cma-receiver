# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""
FM demodulator with a constant modulus equaliser (CMA)  -  GNU Radio Embedded Python Block.

An FM signal has constant amplitude; an echo spoils that.  This block passes I and Q through an
adaptive filter whose taps are chosen to make the amplitude constant again, which removes the
echo, and then demodulates.  The taps are solved afresh by least squares every 2 ms
(after B. G. Agee, 1986).  No hard limiter is applied to the signal.

Use it in place of the FM demodulator.  Input: complex samples at 240 kHz, already filtered to
one station.  mode: 0 = CMA off, 1 = CMA on, 2 = listen only to what CMA removes.
Outputs, all at 240 kHz (audio: 1.0 = 75 kHz deviation, before de-emphasis):
    0  corrected signal
    1  ordinary FM demodulator, with the same delay, for comparison
    2  what goes to the loudspeaker
    3  frequency (real part) and carrier power (imaginary part), for an X-Y plot:
       an echo gives a curve, receiver noise gives a shapeless cloud
    4  multipath index, 0 to 100: how much of the carrier variation follows the frequency
    5  size of the change made to the sound, in dB relative to the sound (-99 = none)
    6  computing load of this block, per cent of real time (must stay well below 100)
    7  corrected signal for the waveform plot; 99 (off the scale) while CMA is off
It needs numba (conda install numba).
"""
import time
import numpy as np
from gnuradio import gr

try:
    import numba
except ImportError:
    numba = None

CL = 32                                                     # taps
CB = 480                                                    # block: 2 ms at 240 kHz
KEEP = 0.6                                                  # memory of earlier blocks
REG = 0.001                                                 # regularisation
DELAY = CL - 1 - CL // 2                                    # delay of the equaliser, samples


def _cma(x, w, R, out):
    """Block least-squares constant modulus equaliser (after Agee, 1986).
    x: CL-1 old samples, then CB new ones.  w: taps.  R: correlation matrix with memory."""
    N = np.zeros((CL, CL), np.complex128)
    for j in range(CL):
        a = 0j
        for k in range(CB):
            a += np.conj(x[k]) * x[k + j]
        N[0, j] = a
        N[j, 0] = np.conj(a)
    for i in range(1, CL):                                  # the rest follows from the shift structure
        for j in range(i, CL):
            v = (N[i - 1, j - 1] - np.conj(x[i - 1]) * x[j - 1]
                 + np.conj(x[i - 1 + CB]) * x[j - 1 + CB])
            N[i, j] = v
            N[j, i] = np.conj(v)
    t = 0.0
    for i in range(CL):
        for j in range(CL):
            R[i, j] = KEEP * R[i, j] + N[i, j]
        t += R[i, i].real
    Q = R.copy()
    for i in range(CL):
        Q[i, i] += REG * t / CL + 1e-9
    b = np.zeros(CL, np.complex128)
    for it in range(4):                                     # three improvements, then the output
        for i in range(CL):
            b[i] = 0
        for k in range(CB):
            u = 0j
            for i in range(CL):
                u += x[k + i] * w[i]
            out[k] = u
            e = u / (np.abs(u) + 1e-9) - u                  # target: the same phase, amplitude 1
            for i in range(CL):
                b[i] += np.conj(x[k + i]) * e
        if it < 3:
            w += np.linalg.solve(Q, b)


if numba is not None:
    _cma = numba.njit(cache=False, fastmath=True, nogil=True, error_model="numpy")(_cma)


class blk(gr.sync_block):
    """mode 0 = CMA off, 1 = CMA on, 2 = only what CMA removes (amplified by "boost")"""

    def __init__(self, mode=1, sample_rate=240000.0, boost=10.0):
        gr.sync_block.__init__(self, name="FM demodulator with CMA",
                               in_sig=[np.complex64],
                               out_sig=[np.float32, np.float32, np.float32, np.complex64,
                                        np.float32, np.float32, np.float32, np.float32])
        self.mode = mode
        self.sample_rate = sample_rate
        self.boost = boost
        k = np.arange(-60, 61)                              # 15 kHz low-pass for the readout
        self._lp = np.sinc(k / 8.0) * np.hamming(121)
        self._lp /= self._lp.sum()
        self.load = 0.0
        self.set_output_multiple(2400)                      # 10 ms, a whole number of blocks
        self._reset()

    def _reset(self):
        self._fresh()
        self._x = np.zeros(CL - 1, complex)                 # last input samples
        self._last = 0j
        self._lasteq = 0j
        self._late = np.zeros(DELAY)
        self._mean = 0.0
        self._mix = 0.0
        self._pairs = np.zeros((0, 2))
        self._stats = []
        self._hist = np.zeros((2, 120))
        self._pow = [0.0, 0.0]
        self.index = 0.0

    def _fresh(self):
        """start with a filter that changes nothing"""
        self._w = np.zeros(CL, complex)
        self._w[CL // 2] = 1.0
        self._R = np.zeros((CL, CL), complex)

    def start(self):
        if numba is None:
            print("CMA needs numba, which was not found: type  mamba install numba  "
                  "in the radioconda prompt.  Until then you hear the ordinary receiver.")
        else:                                               # compile now, not while the radio is running
            _cma(np.ones(CL - 1 + CB, complex), np.zeros(CL, complex), np.zeros((CL, CL), complex),
                 np.zeros(CB, complex))
        self._reset()
        return True

    def _equalise(self, z):
        """z with an average power of 1; returns the same number of samples"""
        x = np.r_[self._x, z]
        q = np.empty(z.size, complex)
        for i in range(0, z.size, CB):
            _cma(x[i:i + CL - 1 + CB].copy(), self._w, self._R, q[i:i + CB])
        if not np.isfinite(q).all():                        # never let a bad sample stop the sound
            self._fresh()
            q = np.nan_to_num(x[DELAY:DELAY + z.size], nan=0.0, posinf=0.0, neginf=0.0)
        return q

    def _measure(self, t):
        """multipath index: share of the carrier variation that follows the frequency"""
        self._pairs = np.r_[self._pairs, t]
        while len(self._pairs) >= 1500:                     # every 50 ms
            a, b = self._pairs[:1500].T
            self._pairs = self._pairs[1500:]
            e = np.quantile(b, np.linspace(0, 1, 21))       # 20 frequency bins
            j = np.clip(np.searchsorted(e, b) - 1, 0, 19)
            m = np.bincount(j, a, 20) / np.maximum(np.bincount(j, minlength=20), 1)
            rest = np.mean((a - m[j]) ** 2) * 1500 / 1480
            self._stats = (self._stats + [max(0.0, 1 - rest / (a.var() + 1e-12))])[-10:]
            self.index = float(np.median(self._stats))

    def work(self, input_items, output_items):
        began = time.perf_counter()
        z = np.nan_to_num(input_items[0].astype(np.complex128))
        n = z.size
        fs = self.sample_rate
        scale = fs / (2 * np.pi * 75e3)                     # 1 = 75 kHz
        # ordinary demodulator
        v = z * np.conj(np.r_[self._last, z[:-1]])
        self._last = z[-1]
        w = np.angle(v) * scale
        t = np.r_[self._late, w]                            # same delay as the equaliser
        raw, self._late = t[:n], t[n:]
        # level control: divide by the running mean power (time constant 0.5 s)
        d = np.abs(v)
        m = float(d.mean())
        c = np.exp(-n / (0.5 * fs))
        self._mean = m if self._mean == 0 else c * self._mean + (1 - c) * m
        g = 1 / (self._mean + 1e-30)
        d = d * g
        z = z * np.sqrt(g)
        # equaliser, faded in and out over 10 ms so that switching is silent
        on = self.mode != 0 and numba is not None
        if on or self._mix > 0:
            q = self._equalise(z)
            eq = np.angle(q * np.conj(np.r_[self._lasteq, q[:-1]])) * scale
            self._lasteq = q[-1]
            k = np.arange(1, n + 1) / (0.01 * fs)
            mix = np.minimum(self._mix + k, 1.0) if on else np.maximum(self._mix - k, 0.0)
            self._mix = float(mix[-1])
            out = raw + mix * (eq - raw)
        else:
            self._fresh()
            out = raw
        self._x = np.r_[self._x, z][-(CL - 1):]
        diff = out - raw
        output_items[0][:] = out
        output_items[1][:] = raw
        output_items[2][:] = np.clip(self.boost * diff, -1.5, 1.5) if self.mode == 2 else out
        # plot and index: averages over 8 samples
        t = np.c_[d, d * w].reshape(-1, 8, 2).mean(1)
        t[:, 1] = np.clip(t[:, 1] / (t[:, 0] + 1e-9), -1.5, 1.5)
        self._measure(t)
        output_items[3][:] = np.repeat(t[:, 1] + 1j * t[:, 0], 8)
        output_items[4][:] = 100 * self.index
        # size of the change in the audio band, averaged over 0.5 s
        for i, x in enumerate((raw, diff)):
            t = np.r_[self._hist[i], x]
            self._hist[i] = t[-120:]
            a = np.convolve(t, self._lp, "valid")
            a = a - a.mean() if i == 0 else a
            self._pow[i] = c * self._pow[i] + (1 - c) * float(np.mean(a * a))
        output_items[5][:] = max(-99.0, 10 * np.log10(self._pow[1] / (self._pow[0] + 1e-12) + 1e-12))
        output_items[7][:] = out if np.any(diff) else 99.0
        # computing time, averaged over about 1 s
        used = 100 * (time.perf_counter() - began) * fs / n
        self.load += (1 - np.exp(-n / fs)) * (used - self.load)
        output_items[6][:] = self.load
        return n
