# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes test_station.iq: 20 s of a simulated stereo FM station with a strong moving echo,
as complex 32-bit samples at 240 kHz.  Lets you try the receiver without any radio hardware.
Optional: python make_test_iq.py music.wav   uses your own 16-bit WAV file."""
import sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly, firwin, fftconvolve, lfilter

FA, FS, UP = 48000, 960000, 20
SEC = 20


def tune(shift):
    n = SEC * FA
    x = np.zeros(n + 2 * FA)
    t = np.arange(int(1.5 * FA)) / FA
    for k in range(int(SEC / 0.25)):
        semi = [0, 2, 4, 7, 9, 12, 14, 16][[0, 2, 4, 5, 3, 4, 2, 1, 0, 3, 5, 6, 4, 2, 3, 1][k % 16]] + shift
        f = 261.63 * 2 ** (semi / 12)
        y = sum(np.sin(2 * np.pi * f * h * t) * np.exp(-3.5 * h ** 0.7 * t) / h for h in range(1, 10))
        x[int(k * 0.25 * FA):][:t.size] += y * np.minimum(1, t / 0.004)
    return x[:n]


def make(path="test_station.iq", wav=None, m=0.99, tau=3e-6, rotate=1.5, cnr=35.0, seed=1):
    if wav:
        r, x = wavfile.read(wav)
        x = np.atleast_2d(x.T).astype(float)[:, :r * SEC]
        g = np.gcd(r, FA)
        L, R = (resample_poly(c, FA // g, r // g) for c in (x[0], x[-1]))
    else:
        L, R = tune(0), tune(-12)
    h = firwin(301, 15000, fs=FA)
    a = np.exp(-1 / (FA * 50e-6))
    L, R = (fftconvolve(lfilter([1, -a], [1 - a], c), h, "same") for c in (L, R))
    M, S = (L + R) / 2, (L - R) / 2
    k = 0.8 / (np.abs(M).max() + np.abs(S).max())
    clean = M * k
    M, S = (resample_poly(c * k, UP, 1) for c in (M, S))
    t = np.arange(M.size) / FS
    mpx = M + S * np.sin(4 * np.pi * 19000 * t) + 0.09 * np.sin(2 * np.pi * 19000 * t)
    ph = 2 * np.pi * 75000 * np.cumsum(mpx) / FS
    pos = np.arange(ph.size) - tau * FS
    echo = np.interp(pos, np.arange(ph.size), ph)
    on = (t % 10 > 3).astype(float)                         # 3 s without an echo, then 7 s with one
    z = np.exp(1j * ph) - on * m * np.exp(1j * (echo + 2 * np.pi * rotate * t))
    rng = np.random.default_rng(seed)
    z += (rng.standard_normal(z.size) + 1j * rng.standard_normal(z.size)) \
        * np.sqrt(FS / 200e3 / 2) * 10 ** (-cnr / 20)
    z = fftconvolve(z, firwin(129, 100e3, fs=FS), "same")[::4].astype(np.complex64) * 0.3
    z.tofile(path)
    return clean


if __name__ == "__main__":
    make(wav=sys.argv[1] if len(sys.argv) > 1 else None)
    print("Wrote test_station.iq")
