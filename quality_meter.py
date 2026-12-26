# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Measures the damage done by the artificial echo, against the same station without it.
Inputs: 0 clean station, 1 ordinary demodulator, 2 corrected output (both 15 samples late).
Outputs: signal to distortion in dB for the ordinary and corrected sound (60 = clean)."""
from collections import deque
import numpy as np
from gnuradio import gr

N = 120000                                                  # half a second at 240 kHz


class blk(gr.sync_block):
    def __init__(self, sample_rate=240000.0):
        gr.sync_block.__init__(self, name="Quality meter",
                               in_sig=[np.complex64, np.float32, np.float32],
                               out_sig=[np.float32, np.float32])
        self.sample_rate = sample_rate
        self.set_output_multiple(2400)
        self._last = 0j
        self._tail = np.zeros(15)
        self._buf = np.zeros((3, 0))
        self._q = [60.0, 60.0]
        self._sig = [deque(maxlen=16), deque(maxlen=16)]    # the last 4 seconds
        self._err = [deque(maxlen=16), deque(maxlen=16)]
        f = np.fft.rfftfreq(N, 1 / sample_rate)
        self._band = (f > 40) & (f < 15000)
        self._weight = 1 / (1 + (2 * np.pi * f[self._band] * 50e-6) ** 2)      # 50 us de-emphasis
        # an equaliser may add a small delay that wanders: harmless, so allow for up to 20 samples
        shifts = np.arange(-80, 81) / 4.0
        self._ramps = np.exp(2j * np.pi * np.outer(shifts, f[self._band]) / sample_rate).astype(np.complex64)
        self._win = np.sin(np.pi * (np.arange(N) + 0.5) / N)          # with half overlap, every moment counts equally

    def work(self, input_items, output_items):
        z = input_items[0].astype(np.complex128)
        n = len(z)
        v = z * np.conj(np.r_[self._last, z[:-1]])
        self._last = z[-1]
        w = np.r_[self._tail, np.angle(v) * self.sample_rate / (2 * np.pi * 75e3)]
        self._tail = w[n:]
        self._buf = np.c_[self._buf, np.stack([w[:n], input_items[1], input_items[2]])]
        while self._buf.shape[1] >= N:
            x = np.fft.rfft(self._buf[:, :N] * self._win)[:, self._band]
            self._buf = self._buf[:, N // 2:]
            r = x[0]
            p = np.sum(self._weight * abs(r) ** 2) + 1e-12
            for i in (0, 1):
                c = self._weight * np.conj(r) * x[i + 1]
                if i == 0:
                    g = c.sum().real / p
                else:
                    g = float((self._ramps @ c.astype(np.complex64)).real.max()) / p
                e = max(np.sum(self._weight * abs(x[i + 1]) ** 2) - g * g * p, 0.0)   # what is left over
                self._sig[i].append(g * g * p)
                self._err[i].append(e)
                q = 10 * np.log10((sum(self._sig[i]) + 1e-12) / (sum(self._err[i]) + 1e-12))
                self._q[i] = min(max(q, -20.0), 60.0)
        output_items[0][:] = self._q[0]
        output_items[1][:] = self._q[1]
        return n
