# FM broadcast receiver with CMA multipath correction (GNU Radio)

A GNU Radio 3.10 receiver for broadcast FM that removes multipath distortion (echoes from hills
and buildings) with the constant modulus algorithm (CMA). It runs in real time with a cheap
RTL-SDR dongle, and it can also be tried without any radio hardware.

![Waveforms: ordinary demodulator in red, CMA in blue](docs/waveforms.png)

*A real station with a strong artificial echo added. Red: ordinary FM demodulator, with spikes
where the carrier fades. Blue: after CMA.*

## How it works

An FM signal has constant amplitude. An echo makes the amplitude vary, and the demodulator
produces a noise spike whenever the two signals nearly cancel. CMA passes I and Q through a 32-tap
adaptive filter whose taps are chosen to make the amplitude constant again, which undoes the echo.
No training signal is needed, and no hard limiter is applied to the signal.

GNU Radio has its own CMA, inside the Linear Equalizer and Adaptive Algorithm blocks. This block
is different: it finds the taps by regularised least squares, afresh every 2 ms, following
Agee (1986), and it includes the FM demodulator. See the [comparison](#comparison-with-gnu-radios-own-cma).

## Installation

1. Install GNU Radio 3.10. On Windows the easiest way is
   [radioconda](https://github.com/ryanvolz/radioconda).
2. Install Numba and SciPy. With radioconda, open its prompt and type
   `mamba install numba scipy`. On Debian or Ubuntu: `sudo apt install python3-numba python3-scipy`.
3. For an RTL-SDR dongle on Windows, run [Zadig](https://zadig.akeo.ie) and install the WinUSB
   driver for *Bulk-In, Interface (Interface 0)*.
4. Download this repository (green **Code** button, **Download ZIP**) and unzip it.

## Try it without a radio

In the folder, type `python make_test_iq.py`. This makes 20 s of a simulated stereo station with a
severe moving echo. Then open `fm_cma_test_file.grc` in GNU Radio Companion, press Run, and switch
the correction on and off.

## Listen to real stations

Open `fm_cma_receiver.grc` in GNU Radio Companion and press Run.

**On Windows, from a desktop icon:** with radioconda installed, double-click `make_desktop_icon.bat`
once. It puts an *FM Radio* icon on the desktop that starts the receiver without the radioconda
prompt or GNU Radio Companion. You can also double-click `start_radio.bat` directly. A black window
stays open while the radio runs; it shows any messages. If you move the folder, make the icon again.
If radioconda is not found, open `start_radio.bat` in Notepad and put its folder after `RC=`.

| Control | Meaning |
|---|---|
| Multipath correction | On, Off (ordinary receiver), or only what is removed, 10 times louder |
| Tune, RF gain, Volume | Use enough gain for a clean signal, but not so much that it overloads |
| Multipath index | Near 0: no echo, or only noise. 10 to 20: slight. Above about 30: a definite echo |
| Change made to the sound | Size of the removed part, in dB relative to the sound |
| Computing load | Must stay below about 70%. Letters `O` in the message window mean lost samples |
| Extra path, SCAM | Distance between nulls for an assumed echo path |

While it runs, the receiver records what you hear in `live_sound.wav`, about 6 MB a minute. Each run
replaces the last recording. To stop it, disable the Wav File Sink block in GNU Radio Companion.

## Use your own stations

The list supplied is for Auckland, New Zealand. To change it, open **`stations.txt`** in any text
editor, put in your own stations, save, and run the receiver again. Nothing else needs changing:

```
start = 98.8
deemphasis = 50

98.8   My Local Station, Church Hill
101.1  Another Station
```

- `start` is the frequency tuned when the receiver starts.
- `deemphasis` is 75 in the Americas and South Korea, and 50 nearly everywhere else.
- The transmitter site, after the comma, is optional.
- Keep `stations.txt` in the same folder as the flowgraphs. You can always use the Tune slider for
  a station that is not in the list.

## The echo test

Real multipath is hard to find on demand, so the *Echo test* tab makes some: it adds a delayed,
slowly rotating copy of the station to itself, and compares both sounds with the station before
the echo was added.

![Audio spectrum: ordinary demodulator in red, CMA in blue](docs/echo_test.png)

*Audio spectrum of a real station with the artificial echo switched on. Red: ordinary FM
demodulator. Blue: after CMA. From about 5 to 13 kHz, CMA is roughly 10 dB lower.*

## Results

Signal to distortion, after de-emphasis. Echo at 0.99 of the direct signal, 1500 m extra path,
one null per second. The recordings are of a real station in Auckland, made with an RTL2832/R820T
dongle at a carrier-to-noise ratio of about 15 dB.

| | CMA off | CMA on |
|---|---|---|
| Recording 1 | 9.2 dB | 23.4 dB |
| Recording 2 | 7.1 dB | 23.4 dB |
| Simulated clean station | 10.7 dB | 13 dB |

With no artificial echo, the sound with CMA matched the sound without it to 50 dB and 36 dB on the
two recordings.

## Comparison with GNU Radio's own CMA

Signal to distortion or noise in dB, after de-emphasis. The echoes are artificial, added to recording 2,
with 1500 m extra path. GNU Radio's Linear Equalizer with the CMA algorithm (32 taps, 1 sample per
symbol) was given the best of six step sizes, from 0.0001 to 0.03, separately for each test.
These tests used a 7 s section of the recording, so the figures differ a little from those above.

| Test | No CMA | GNU Radio's CMA, best step | This block |
|---|---|---|---|
| Echo 0.99, 0.2 nulls per second | 6.1 | 17.2 | **26.1** |
| Echo 0.99, 1 null per second | 6.2 | 14.9 | **26.4** |
| Echo 0.99, 9 nulls per second | 6.0 | 12.0 | **16.3** |
| Echo 0.70, not moving | 17.4 | 34.2 | **37.1** |
| Echo 0.70, 9 nulls per second | 12.5 | 20.2 | **31.3** |
| Simulated weak station, no echo, carrier to noise 6 dB | 19.4 | **23.8** | 21.5 |

Over 14 echo tests on the two recordings, this block was better by 1.6 to 11.5 dB. GNU Radio's CMA
corrects its taps a little at each sample, so its step size is a compromise between following a moving
echo and adding noise. This block solves for the taps every 2 ms and has no step size.

Some cautions: GNU Radio's equaliser is meant for digital signals, not FM; this block was tuned partly on
the same two recordings; and GNU Radio's uses less computing.

## Limitations

- Output is mono. There is no stereo or RDS decoder.
- The echoes in these results are artificial. It has not been measured in a moving car.
- When the echo is almost as strong as the direct signal, short bursts of noise remain. They grow
  as the echo moves faster.
- On a weak signal without an echo, CMA helps only when the noise is bad enough to cause clicks. In
  simulation, audio signal to noise rose from 5.8 to 13.3 dB at a carrier-to-noise ratio of 4 dB, and
  from 12.9 to 16.2 dB at 6 dB. From 8 dB upwards it made little difference, and it slightly lowers
  the highest frequencies.

## Files

| File | Purpose |
|---|---|
| `fm_cma_receiver.grc` | Receiver for an RTL-SDR dongle |
| `fm_cma_test_file.grc` | The same, for a recorded file |
| `stations.txt` | Your station list and de-emphasis: edit this |
| `fm_cma.py` | The CMA block |
| `start_radio.bat`, `make_desktop_icon.bat`, `radio.ico` | Windows: start the receiver from a desktop icon |
| `make_test_iq.py` | Makes the simulated station |
| `self_check.py` | Tests CMA on your computer, without the GNU Radio window |
| `offline_test.py` | Tests CMA on a recording of a real station |
| `scan_stations.py` | Compares the signal quality of the listed stations (needs `rtl_sdr`) |
| `scan_stations.bat` | Windows: runs `scan_stations.py` with a double-click. Close the radio first |
| `echo_maker.py`, `quality_meter.py`, `fm_info.py` | Copies of the other blocks inside the flowgraphs |

**To use the block in your own flowgraph**, add a *Python Block* and paste in `fm_cma.py`. Its input
is one station at 240 kHz (complex). It replaces the FM demodulator, so follow it with a 15 kHz
low-pass filter and de-emphasis.

## Related work

- [airspy-fmradion](https://github.com/jj1bdx/airspy-fmradion) by Kenji Rikitake: a command-line FM
  receiver for Linux and macOS with a CMA multipath filter.
- [FM-SDR-Tuner](https://github.com/bkram/FM-SDR-Tuner): an FM tuner with an optional CMA equaliser.

## References

- J. R. Treichler and B. G. Agee, "A new approach to multipath correction of constant modulus
  signals," *IEEE Trans. Acoust., Speech, Signal Process.*, 1983.
- B. G. Agee, "The least-squares CMA: a new technique for rapid correction of constant modulus
  signals," *Proc. IEEE ICASSP*, 1986.
- T. J. Moir and A. M. Pettigrew, "A Multiplicative Cancellation Approach to Multipath Suppression
  in FM Radio," 2014.

## Author and licence

T. J. Moir. The code was written with the help of an AI assistant (Claude, Anthropic).

Licensed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).
