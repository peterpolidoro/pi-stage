#!/usr/bin/env python3
"""Step a C-884 axis through open-loop output values and capture the motor
socket's PWM pins with a Kingst LA5032 through sigrok-cli.

usage: pwm_probe.py AXIS OUTDIR [--values v,v,...] [--threshold V] [--rate HZ] [--samples N]
Channel map (set by hand at the socket): CH0 = pin 3 MAGN, CH1 = pin 4 +5 V, CH2 = pin 11 SIGN.
"""
import argparse
import pathlib
import statistics
import subprocess
import sys
import time

import os  # noqa: E402

# gcs_usb comes from this repository's tools/. The .sr reader is the
# logic_analyzer_interface package; if it is not installed, point LAI_SRC at
# the src/ directory of a checkout.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[4] / "tools"))
if os.environ.get("LAI_SRC"):
    sys.path.insert(0, os.environ["LAI_SRC"])
from gcs_usb import GCSUSB  # noqa: E402
from logic_analyzer_interface.srzip import SrCapture, falling_edges, rising_edges  # noqa: E402

CHANNELS = {"CH0": "pin3 MAGN", "CH1": "pin4 +5V", "CH2": "pin11 SIGN"}


def capture(path, rate, samples, threshold):
    config = f"samplerate={rate}"
    if threshold:
        config += f":voltage_threshold={threshold}-{threshold}"
    cmd = ["sigrok-cli", "--driver", "kingst-la2016", "--config", config,
           "--samples", str(samples), "--channels", ",".join(CHANNELS), "-o", str(path)]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if done.returncode != 0 or not path.exists():
        raise RuntimeError(f"sigrok-cli failed: {done.stderr.strip() or done.stdout.strip()}")


def describe(plane, rate):
    n = len(plane)
    high = plane.count(b"\x01") / n
    rise, fall = rising_edges(plane), falling_edges(plane)
    text = f"high {high * 100:6.2f}%  edges {len(rise):6d}"
    if len(rise) >= 3:
        periods = [b - a for a, b in zip(rise, rise[1:])]
        period = statistics.median(periods)
        widths = []
        j = 0
        for r in rise:
            while j < len(fall) and fall[j] <= r:
                j += 1
            if j < len(fall):
                widths.append(fall[j] - r)
        text += (f"  f {rate / period / 1e3:8.3f} kHz  period {min(periods) / rate * 1e6:.2f}"
                 f"..{max(periods) / rate * 1e6:.2f} us")
        if widths:
            text += (f"  pulse {statistics.median(widths) / rate * 1e6:8.3f} us "
                     f"({min(widths) / rate * 1e6:.3f}..{max(widths) / rate * 1e6:.3f})"
                     f"  duty {statistics.median(widths) / period * 100:6.2f}%")
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("axis", type=int)
    parser.add_argument("outdir", type=pathlib.Path)
    parser.add_argument("--values", default="0,16384,32767,8192,1000,-16384,-32767,0")
    parser.add_argument("--threshold", default="")
    parser.add_argument("--rate", type=int, default=50_000_000)
    parser.add_argument("--samples", type=int, default=5_000_000)
    parser.add_argument("--tag", default="")
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    values = [int(v) for v in args.values.split(",")]
    a = args.axis
    with GCSUSB(allow_write=True) as g:
        def q(c):
            return g.ask(c).decode().strip()
        q("ERR?")
        g.send(f"SPA {a} 0x32 1")       # no stage attached: ignore the floating limit inputs
        print(f"prepare: ERR? {q('ERR?')}  SVO? {q(f'SVO? {a}')}  status {q(f'SRG? {a} 1')}")
        try:
            for v in values:
                g.send(f"SMO {a} {v}")
                err = q("ERR?")
                time.sleep(0.3)
                path = args.outdir / f"ax{a}_smo_{v}{args.tag}.sr"
                capture(path, args.rate, args.samples, args.threshold)
                cap = SrCapture(path)
                planes = cap.planes(list(CHANNELS))
                print(f"SMO {v:6d} (SMO? {q(f'SMO? {a}')}, ERR? {err}); {len(planes['CH0'])} samples at "
                      f"{cap.samplerate / 1e6:g} MHz, threshold {args.threshold or 'default'} V")
                for ch, label in CHANNELS.items():
                    print(f"    {ch} {label:11s} {describe(planes[ch], cap.samplerate)}")
        finally:
            g.send(f"SMO {a} 0")
            print(f"output back to 0: ERR? {q('ERR?')}  SMO? {q(f'SMO? {a}')}")


if __name__ == "__main__":
    main()
