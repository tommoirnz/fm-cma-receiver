# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests the multipath correction on a recording of a REAL station, not in real time.

1. Close the receiver.  In the radioconda Prompt, in this folder, record 12 s.  The frequency is
   the station LESS 0.2 MHz, so for 101.4 MHz:
       rtl_sdr -f 101200000 -s 960000 -g 30 -n 11520000 station.bin
2. Then:
       python offline_test.py station.bin
It measures the signal, adds a severe artificial echo, corrects it with CMA, and writes real_*.wav"""
import os
import sys
import time
import wave
import numpy as np
from scipy.signal import firwin, oaconvolve, lfilter
name = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "station.bin")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)
import fm_cma as F
import echo_maker
FS, B, LATE = 240000, 4800, 15
x = np.fromfile(name, np.uint8).astype(np.float32) - 127.4
clip = np.mean((x < -126) | (x > 126)) * 100
level = np.sqrt(np.mean(x ** 2)) / 127
x = x[0::2] + 1j * x[1::2]
x = x[96000:]                                               # the tuner settles in the first 0.1 s
x = x * np.exp(-2j * np.pi * 200e3 / 960e3 * np.arange(x.size))
z = oaconvolve(x, firwin(165, 100e3, fs=960e3), "same")[::4]
z = z[:z.size // B * B]
p = np.abs(z) ** 2
m2, m4 = p.mean(), np.mean(p ** 2)
s = np.sqrt(max(2 * m2 ** 2 - m4, 1e-12))
cnr = 10 * np.log10(s / max(m2 - s, 1e-9 * s))
z = (z / np.sqrt(m2)).astype(np.complex64)
dem = lambda q: np.angle(q * np.conj(np.r_[q[0], q[:-1]])) * FS / (2 * np.pi * 75e3)
w = dem(z)
print("Recording %.1f s | receiver level %.0f%% of full scale, clipped %.2f%%" % (z.size / FS, 100 * level, clip))
print("Carrier to noise about %.0f dB (10 is usable, 20 or more is good)" % cnr)
print("Deviation %.0f kHz r.m.s. | tuning error %.1f kHz" % (75 * w.std(), 75 * w.mean()))
lp = firwin(401, 15000, fs=FS)
c = np.exp(-1 / (48000 * 50e-6))


def sound(y):
    a = lfilter([1 - c], [1, -c], oaconvolve(y, lp, "same")[::5])
    return a - a[4800:-4800].mean()


def run(q, mode):
    b = F.blk(mode)
    b.start()
    out = [np.empty(B, np.complex64 if i == 3 else np.float32) for i in range(8)]
    y = []
    for i in range(0, q.size, B):
        b.work([q[i:i + B]], out)
        y.append(out[0].copy())
    y = np.concatenate(y)
    return np.r_[y[LATE:], np.zeros(LATE)], 100 * b.index


e = echo_maker.blk(on=True, strength=0.99, extra_path_m=1500.0, rotate_hz=1.0, cnr_db=60.0)
o = [np.empty(z.size, np.complex64), np.empty(z.size, np.complex64)]
e.work([z], o)
ref = sound(dem(o[1]))
gain = 0.5 / np.quantile(np.abs(ref), 0.999)


def save(tag, a):
    with wave.open("real_%s.wav" % tag, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes((np.clip(a * gain, -1, 1) * 32767).astype("<i2").tobytes())


save("station", ref)
print("Multipath index of the station itself: %.0f" % run(o[1], 0)[1])
print()
print("                                quality (dB)   noisy bursts")
k = slice(24000, ref.size - 4800)
r = ref[k]
for q, mode, tag, name in ((o[0], 0, "off", "artificial echo, CMA off"), (o[0], 1, "cma", "artificial echo, CMA on"),
                           (o[1], 1, "station_cma", "station as received, CMA on *")):
    y = run(q, mode)[0]
    save(tag, sound(y))
    d = min((sound(np.roll(y, -j))[k] - r for j in range(-12, 13)), key=lambda v: np.sum(v * v))   # any small delay is harmless
    n = d.size // 240 * 240
    bad = np.mean(np.sqrt(np.mean(d[:n].reshape(-1, 240) ** 2, 1)) > 0.1 * r.std()) * 100
    print("%-30s %10.1f %13.0f%%" % (name, 10 * np.log10(np.sum(r * r) / np.sum(d * d)), bad))
print()
print("* how closely the sound with CMA matches the sound without it, when no echo is added.")
print("Play real_station.wav (no echo), real_off.wav and real_cma.wav.")
