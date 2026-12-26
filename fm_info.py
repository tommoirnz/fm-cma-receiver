# Copyright (C) 2026 T. J. Moir
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reads the station list, stations.txt, and works out SCAM distances for the receiver display.
To use your own stations edit stations.txt, not this file."""
import os

NOTES = []                                                  # problems found in stations.txt


def _read():
    stations, start, deemphasis = [], None, 50.0
    folder = os.path.dirname(os.path.abspath(globals().get("__file__") or "x"))
    for path in (os.path.join(folder, "stations.txt"), "stations.txt"):
        if os.path.isfile(path):
            break
    else:
        NOTES.append("stations.txt was not found: use the Tune slider")
        return stations, 100.0, deemphasis
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for number, line in enumerate(f, 1):
            line = line.strip()
            if not line or line[0] == "#":
                continue
            try:
                key, _, value = line.partition("=")
                if key.strip().lower() == "start":
                    start = float(value)
                elif key.strip().lower() == "deemphasis":
                    deemphasis = float(value)
                    if not 10 <= deemphasis <= 200:
                        deemphasis = 50.0
                        raise ValueError
                else:
                    freq, name = line.split(None, 1)
                    freq = float(freq)
                    if not 60 <= freq <= 110:
                        raise ValueError
                    name, _, site = name.partition(",")
                    stations.append((freq, name.strip(), site.strip()))
            except ValueError:
                NOTES.append("stations.txt, line %d not understood: %s" % (number, line))
    stations.sort()
    if start is None or not 60 <= start <= 110:
        start = stations[0][0] if stations else 100.0
    return stations, start, deemphasis


STATIONS, START, DEEMPHASIS = _read()
FREQS = [s[0] for s in STATIONS]
LABELS = ["%.1f  %s" % s[:2] + ("  (%s)" % s[2] if s[2] else "") for s in STATIONS]
LOW = min([87.5, START] + FREQS)                            # range of the Tune slider
HIGH = max([108.0, START] + FREQS)


def station(freq):
    """Name of the station within 0.05 MHz of freq."""
    if not STATIONS:
        return "%.1f MHz" % freq
    f, name, site = min(STATIONS, key=lambda s: abs(s[0] - freq))
    if abs(f - freq) <= 0.051:
        return "%.1f MHz:  %s" % (freq, name) + (",  from " + site if site else "")
    return "%.1f MHz:  not in stations.txt (nearest is %.1f %s)" % (freq, f, name)


def _length(metres):
    return "%.1f cm" % (100 * metres) if metres < 1 else "%.2f m" % metres


def scam(freq, extra_path):
    """Null spacing and zone size for antenna movement, reflection opposite to the direct signal."""
    lam = 299.792458 / freq
    zone = extra_path * 0.075 / freq                     # 75 kHz peak deviation
    text = "wavelength %.2f m;  nulls every %.2f m;  " % (lam, lam / 2)
    if zone >= lam / 2:
        return text + "SCAM zones overlap: spikes possible everywhere"
    return text + "each SCAM zone %s long (%.0f%% of the way)" % (_length(zone), 200 * zone / lam)
