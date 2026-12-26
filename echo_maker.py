# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Adds an artificial echo to a real station: out = z(t) + m * exp(j*phase) * z(t - delay) + noise.
The noise is added AFTER the echo, as in a real receiver, so a null exposes it.
Output 0: station with the echo.  Output 1: the same station without it, for comparison."""
import numpy as np
from gnuradio import gr

HALF = 16


class blk(gr.sync_block):
    def __init__(self, on=False, strength=0.99, extra_path_m=1500.0, phase_deg=180.0,
                 rotate_hz=1.0, cnr_db=40.0,
                 sample_rate=240000.0):
        gr.sync_block.__init__(self, name="Artificial echo", in_sig=[np.complex64],
                               out_sig=[np.complex64, np.complex64])
        self.on = on
        self.strength = strength
        self.extra_path_m = extra_path_m
        self.phase_deg = phase_deg
        self.rotate_hz = rotate_hz
        self.cnr_db = cnr_db                                # carrier to noise ratio, 240 kHz bandwidth
        self.sample_rate = sample_rate
        self.set_output_multiple(2400)
        self._rng = np.random.default_rng(1)
        self._hist = np.zeros(64, np.complex128)
        self._turn = 0.0
        self._amp = 0.0

    def work(self, input_items, output_items):
        z = input_items[0]
        n = len(z)
        t = np.r_[self._hist, z]
        self._hist = t[-64:]
        direct = t[64 - HALF:64 - HALF + n]                 # both paths delayed by HALF samples
        d = min(max(self.extra_path_m, 0.0) / 2.998e8 * self.sample_rate, 30.0)
        k = np.arange(2 * HALF + 1) - HALF                  # fractional delay filter
        whole = int(d)
        h = np.sinc(k - (d - whole)) * np.hanning(2 * HALF + 3)[1:-1]
        h /= h.sum()
        i = 64 - 2 * HALF - whole
        delayed = np.convolve(t[i:i + n + 2 * HALF], h, "valid")
        step = 2 * np.pi * self.rotate_hz / self.sample_rate
        ang = self._turn + step * np.arange(n) + np.radians(self.phase_deg)
        self._turn = (self._turn + step * n) % (2 * np.pi)
        goal = self.strength if self.on else 0.0            # fade in and out over 20 ms
        amp = self._amp + np.clip(goal - self._amp, -1, 1) * np.minimum(1.0, np.arange(1, n + 1) / 4800.0)
        self._amp = float(amp[-1])
        out = direct + amp * np.exp(1j * ang) * delayed
        if self.on:
            size = np.sqrt(np.mean(abs(direct) ** 2) * 10 ** (-self.cnr_db / 10) / 2)
            out = out + size * (self._rng.standard_normal(n) + 1j * self._rng.standard_normal(n))
        output_items[0][:] = out
        output_items[1][:] = direct
        return n
