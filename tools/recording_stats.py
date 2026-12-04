#!/usr/bin/env python3
"""Summarise CSV recordings made by axis_test.py.

For each file, one line: how far the axis moved against how far it was told
to, and the motor output the servo needed, in percent of full output (32767).

  traj      time the commanded trajectory ran (status bit 13, "moving")
  cruise    velocity and median, minimum and maximum output over the middle
            half of the trajectory, which leaves out acceleration at both ends
  peak      largest output anywhere in the recording
  sat       share of the trajectory spent at full output
  max|err|  largest position error

With --bin WIDTH the median output is also listed per WIDTH of travel, as
"position:output", which shows where along the travel an axis drags.

A reference move changes direction, so its cruise figures mix both directions;
use --bin for those.

usage: recording_stats.py [--bin WIDTH] FILE.csv...
"""
import argparse
import csv
import os
import statistics

FULL = 327.67   # motor output counts per percent
MOVING = 0x2000


def load(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return {name: [float(r[name]) for r in rows] for name in rows[0]}


def summary(d):
    moving = [i for i, s in enumerate(d["status"]) if int(s) & MOVING]
    if not moving:
        return "no samples with the trajectory running"
    a, b = moving[0], moving[-1]
    q1, q3 = a + (b - a) // 4, a + 3 * (b - a) // 4
    cruise = [o / FULL for o in d["motor_out"][q1:q3 + 1]]
    span = d["t_s"][q3] - d["t_s"][q1]
    velocity = (d["pos"][q3] - d["pos"][q1]) / span if span else 0.0
    out = d["motor_out"][a:b + 1]
    saturated = sum(1 for o in out if abs(o) >= 32700) / len(out)
    return (f"traj {d['t_s'][b] - d['t_s'][a]:.2f} s  "
            f"moved {d['pos'][-1] - d['pos'][0]:+.4f} of {d['cmd_pos'][-1] - d['cmd_pos'][0]:+.4f}  "
            f"cruise {velocity:+.4f}/s at {statistics.median(cruise):+.1f} % "
            f"({min(cruise):+.1f} to {max(cruise):+.1f})  "
            f"peak {max(d['motor_out'], key=abs) / FULL:+.1f} %  sat {saturated * 100:.0f} %  "
            f"max|err| {max(map(abs, d['pos_err'])) * 1000:.1f} um")


def profile(d, width):
    bins = {}
    for pos, out, status in zip(d["pos"], d["motor_out"], d["status"]):
        if int(status) & MOVING:
            bins.setdefault(int(pos // width), []).append(out / FULL)
    cells = [f"{k * width:g}:{statistics.median(v):+.0f}" for k, v in sorted(bins.items())]
    return ["  ".join(cells[i:i + 12]) for i in range(0, len(cells), 12)]


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("files", nargs="+", metavar="FILE.csv")
    parser.add_argument("--bin", type=float, metavar="WIDTH",
                        help="also list the median output per WIDTH of travel")
    args = parser.parse_args()
    for path in args.files:
        d = load(path)
        print(f"{os.path.basename(path)}: {summary(d)}")
        if args.bin:
            for line in profile(d, args.bin):
                print("    " + line)


if __name__ == "__main__":
    main()
