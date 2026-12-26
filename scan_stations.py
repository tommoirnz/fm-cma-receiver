# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the best station and gain for this antenna.  Uses the list in stations.txt.  Takes a few minutes.
Close the receiver first, then in the radioconda Prompt, in this folder:   python scan_stations.py"""
import os
import subprocess
import sys
import tempfile
import numpy as np
from scipy.signal import firwin, oaconvolve
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fm_info

RATE = 960000
TAPS = firwin(165, 100e3, fs=RATE)
TEMP = os.path.join(tempfile.gettempdir(), "fm_scan.bin")


def measure(mhz, gain):
    """carrier to noise (dB), level (% of full scale), clipping (%), from 1 s of signal"""
    if os.path.exists(TEMP):
        os.remove(TEMP)
    r = subprocess.run(["rtl_sdr", "-f", str(int(round(mhz * 1e6 - 200e3))), "-s", str(RATE), "-g", str(gain),
                        "-n", "1152000", TEMP], capture_output=True, text=True, timeout=30)
    if not os.path.exists(TEMP) or os.path.getsize(TEMP) < 1000000:
        sys.exit("The receiver gave no samples.  Is GNU Radio still open?\n" + r.stderr)
    x = np.fromfile(TEMP, np.uint8).astype(np.float32) - 127.4
    x = x[384000:]                                          # let the tuner settle for 0.2 s
    clip = 100 * np.mean((x < -126) | (x > 126))
    level = 100 * np.sqrt(np.mean(x ** 2)) / 127
    x = x[0::2] + 1j * x[1::2]
    x = x * np.exp(-2j * np.pi * 200e3 / RATE * np.arange(x.size))
    p = np.abs(oaconvolve(x, TAPS, "same")[::4]) ** 2
    m2, m4 = p.mean(), np.mean(p ** 2)
    s = np.sqrt(max(2 * m2 * m2 - m4, 1e-9 * m2 * m2))
    return 10 * np.log10(s / max(m2 - s, 1e-5 * s)), level, clip


if __name__ == "__main__":
    for note in fm_info.NOTES:
        print(note)
    if not fm_info.FREQS:
        sys.exit("There are no stations to scan: add some to stations.txt")
    found = []
    print("Gain 30:   station                                   carrier to noise   level")
    for f, name in zip(fm_info.FREQS, fm_info.LABELS):
        c, l, k = measure(f, 30)
        found.append((c, f, name))
        print("   %-50s %6s dB %6.0f%%" % (name, "%.0f" % c if c > -5 else "none", l), flush=True)
    found.sort(reverse=True)
    print("\nThe best three, at different gains (carrier to noise in dB):")
    gains = (0, 9, 16, 23, 30, 37, 45)
    print("   %-40s" % "gain" + "".join("%6d" % g for g in gains))
    best = (-99, 0, 0, "")
    for c, f, name in found[:3]:
        row = []
        for g in gains:
            c, l, k = measure(f, max(g, 0.1))
            row.append(c)
            if k < 1 and c > best[0]:
                best = (c, f, g, name)
        print("   %-40s" % name + "".join("%6.0f" % c for c in row), flush=True)
    os.remove(TEMP)
    c, f, g, name = best
    print("\nBest: %s at gain %s, carrier to noise %.0f dB (10 is usable, 20 or more is good)." % (name, g, c))
    print("To record it and test it:")
    print("   rtl_sdr -f %d -s 960000 -g %s -n 11520000 station.bin" % (round(f * 1e6 - 200e3), max(g, 0.1)))
    print("   python offline_test.py station.bin")
