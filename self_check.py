# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks the CMA multipath correction on this computer, without the GNU Radio window.
In the radioconda Prompt, in this folder:   python self_check.py
Needs fm_cma.py and make_test_iq.py in the same folder."""
import os
import sys
import time
import wave
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())
import fm_cma as F

if not os.path.exists("test_station.iq"):
    import make_test_iq
    make_test_iq.make()
z = np.fromfile("test_station.iq", np.complex64)
FS, B = 240000, 4800
k = np.arange(-200, 201)
LP = np.sinc(k / 8.0) * np.hamming(401)
LP /= LP.sum()
print("Python", sys.version.split()[0], "| numba:", "MISSING" if F.numba is None else F.numba.__version__)
print("Recording: %.0f s.  First 3 s of every 10 s are clean, the other 7 s have a severe echo." % (z.size / FS))
print()
print("setting               spikes during echo   speed (must be well below 100%)")
for mode, name, tag in ((0, "CMA off", "off"), (1, "CMA on", "cma")):
    b = F.blk(mode)
    b.start()
    out = [np.empty(B, np.complex64 if i == 3 else np.float32) for i in range(8)]
    y = []
    t = time.time()
    for i in range(0, z.size - B + 1, B):
        b.work([z[i:i + B]], out)
        y.append(out[0].copy())
    t = time.time() - t
    y = np.concatenate(y)
    s = np.arange(y.size) / FS % 10
    spikes = np.sum(abs(y[s > 3.2]) > 1.1) / (np.sum(s > 3.2) / FS)
    n = y.size + LP.size                                    # 15 kHz filter, then 50 us de-emphasis
    a = np.fft.irfft(np.fft.rfft(y, n) * np.fft.rfft(LP, n), n)[200:200 + y.size][::5]
    c = np.exp(-1 / (48000 * 50e-6))
    f = (1 - c) * c ** np.arange(200)
    a = np.convolve(a, f)[:a.size]
    with wave.open("check_%s.wav" % tag, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes((np.clip(a * 1.5, -1, 1) * 32767).astype("<i2").tobytes())
    print("%-20s %8.0f a second   %8.0f%%" % (name, spikes, 100 * t / (y.size / FS)))
print()
print("Now play check_off.wav and check_cma.wav and compare them.")
