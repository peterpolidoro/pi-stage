#!/usr/bin/env python3
"""Run one bounded motion on one axis of a C-884 and record what happened.

The controller's data recorder captures commanded position, encoder position,
position error, motor output, motor current and the status register during
the motion. That tells apart the ways an axis can fail to move: motor not
driven, motor driven but not turning, encoder not counting, encoder counting
backwards.

tests:
  step DISTANCE   closed-loop relative move by DISTANCE (axis units, signed).
                  Works on an unreferenced axis: reference mode is switched
                  off for the test and the position is set to mid-travel, so
                  the position values are then arbitrary.
  ref             reference move (FRF) to the reference switch
  move POSITION   closed-loop absolute move; the axis must be referenced
  pulse VALUE     open-loop motor output VALUE (-32767..32767) for --time
                  seconds, servo off. Only the limit switches bound this one.

The servo is switched off again at the end unless --hold is given. Ctrl-C or
any failure stops all axes. Everything set here is volatile.

The exit status is 0 only if the motion finished without an error code, so a
shell sequence joined with && stops at the first axis that does not follow.
Do not send an axis that has just stalled further in the same direction: an
M-405.CG driven twice into its end stop stayed jammed there.

Limit and reference switch changes are printed as they happen. On C-884
120017558 the motor-current channel reads mid-scale whatever the motor does,
so ignore it there. The pulse test has not been run against hardware.

usage: axis_test.py AXIS TEST [VALUE] [--tcp HOST | --serial SN] [--csv FILE]
"""
import argparse
import csv
import math
import sys
import time

NPOINTS = 8192  # points per record table

# (record option, column name); the options are listed by HDR?
CHANNELS = [
    (1, "cmd_pos"),
    (2, "pos"),
    (3, "pos_err"),
    (73, "motor_out"),
    (91, "motor_current"),
    (80, "status"),
]

ERROR_TEXT = {
    0: "no error",
    2: "unknown command",
    5: "move attempted on unreferenced axis or with servo off",
    7: "position out of limits",
    8: "velocity out of limits",
    10: "controller was stopped by command",
    17: "parameter out of range",
    21: "axis has no brake",
    23: "illegal axis or channel",
    24: "incorrect number of parameters",
    45: "referencing failed",
    49: "move to limit switch failed",
    216: "the connected stage has driven into a limit switch",
    1024: "motion error: position error too large, servo switched off automatically",
    1025: "maximum motor output reached",
    # The C-884 reports its motion error with a negative sign.
    -1024: "motion error: position error too large, servo switched off automatically",
}


class GCSError(RuntimeError):
    pass


def error_text(code):
    return f"{code} ({ERROR_TEXT.get(code, 'see gcserror.py')})"


class Axis:
    """One axis of a controller, addressed through a GCS client."""

    def __init__(self, gcs, axis):
        self.gcs = gcs
        self.axis = axis

    def query(self, cmd, timeout=3.0):
        return self.gcs.ask(cmd, timeout=timeout).decode("latin-1").strip()

    def value(self, cmd, *more):
        """Value part of a 'CMD? axis [more]' reply such as '1=0.00030'."""
        full = " ".join([cmd, str(self.axis), *map(str, more)])
        reply = self.query(full)
        if "=" not in reply:
            raise GCSError(f"{full!r} gave {reply!r}; ERR? = {error_text(self.error())}")
        return reply.split("=", 1)[1].strip()

    def error(self):
        """Pending error code. Reading it clears it."""
        return int(self.query("ERR?"))

    def command(self, text):
        """Send a command that has no reply and check that it was accepted."""
        self.gcs.send(text)
        code = self.error()
        if code:
            raise GCSError(f"{text!r} refused: error {error_text(code)}")

    def moving(self):
        """#5 answers a hex bitmask with one bit per axis."""
        return bool(int(self.query("#5"), 16) >> (self.axis - 1) & 1)

    def position(self):
        return float(self.value("POS?"))

    def stop_all(self):
        """Best effort, for use when something has already gone wrong."""
        for text in ("STP", f"SVO {self.axis} 0"):
            try:
                self.gcs.send(text)
            except Exception:
                pass
        time.sleep(0.3)
        try:
            self.gcs.drain() if hasattr(self.gcs, "drain") else None
            self.error()
        except Exception:
            pass


def arm_recorder(ax, duration):
    """Set the recorder to cover `duration` seconds, starting at the next command.

    Returns the sample period in seconds. Nothing may be sent between this
    call and the motion command, because any command is the trigger.
    """
    servo_time = float(ax.query("SPA? 1 0xE000200").split("=", 1)[1])
    rate = max(1, math.ceil(duration / (NPOINTS * servo_time)))
    ax.command(f"RTR {rate}")
    for table, (option, _) in enumerate(CHANNELS, 1):
        ax.command(f"DRC {table} {ax.axis} {option}")
    ax.gcs.send("DRT 0 2 0")  # trigger: next command
    return rate * servo_time


def read_recorder(ax):
    """Return (header dict, rows) for the points recorded so far."""
    # DRL? takes at most four table IDs (error 24 beyond that), so ask for all.
    counts = dict(line.split("=") for line in ax.query("DRL?").splitlines())
    n = min(int(counts[str(t)]) for t in range(1, len(CHANNELS) + 1))
    if n == 0:
        return {}, []
    tables = " ".join(str(t) for t in range(1, len(CHANNELS) + 1))
    reply = ax.query(f"DRR? 1 {n} {tables}", timeout=120.0)
    header, rows = {}, []
    for line in reply.splitlines():
        line = line.strip()
        if line.startswith("#"):
            if "=" in line:
                key, val = line[1:].split("=", 1)
                header[key.strip()] = val.strip()
        elif line:
            rows.append([float(x) if "x" not in x.lower() else float(int(x, 16))
                         for x in line.split()])
    return header, rows


def run(ax, args):
    a = ax.axis
    pending = ax.error()
    if pending:
        print(f"note: error {error_text(pending)} was pending and is now cleared")

    stage = ax.value("CST?")
    tmn, tmx = float(ax.value("TMN?")), float(ax.value("TMX?"))
    velocity = float(ax.value("VEL?"))
    accel = float(ax.value("ACC?"))
    ref_velocity = float(ax.value("SPA?", "0x50"))
    max_error = float(ax.value("SPA?", "0x8"))
    counts_per_unit = float(ax.value("SPA?", "0xE")) / float(ax.value("SPA?", "0xF"))
    referenced = ax.value("FRF?") == "1"
    start = ax.position()
    print(f"axis {a}: {stage}, travel {tmn:g}..{tmx:g}, velocity {velocity:g}, "
          f"max position error {max_error:g}, {counts_per_unit:g} counts/unit")
    print(f"before: POS {start:.6f}  referenced {int(referenced)}  "
          f"servo {ax.value('SVO?')}  status {ax.value('SRG?', 1)}")

    restore = []
    if args.velocity and args.test != "pulse":
        ax.command(f"VEL {a} {args.velocity}")
        restore.append(f"VEL {a} {velocity}")
        velocity = args.velocity

    if args.test == "step":
        if not referenced:
            ax.command(f"RON {a} 0")
            restore.append(f"RON {a} 1")
            start = (tmn + tmx) / 2
            ax.command(f"POS {a} {start}")
            print(f"unreferenced: reference mode off, position set to {start:g}")
        distance = abs(args.value)
        motion = f"MVR {a} {args.value}"
        duration = distance / velocity + velocity / accel + 0.5
        guard = 2 * distance + 5 * max_error
    elif args.test == "move":
        if not referenced:
            sys.exit("axis is not referenced; run the ref test first")
        distance = abs(args.value - start)
        motion = f"MOV {a} {args.value}"
        duration = distance / velocity + velocity / accel + 0.5
        guard = distance + 5 * max_error + 0.1
    elif args.test == "ref":
        motion = f"FRF {a}"
        duration = (tmx - tmn) / ref_velocity + 3
        guard = (tmx - tmn) + 1
    else:  # pulse
        if abs(args.value) > 32767:
            sys.exit("pulse value must be within -32767..32767")
        motion = f"SMO {a} {int(args.value)}"
        duration = args.time + 0.5
        guard = args.guard

    timeout = duration * 1.5 + 2
    if args.test == "pulse":
        if ax.value("SVO?") != "0":
            ax.command(f"SVO {a} 0")
    else:
        ax.command(f"SVO {a} 1")
        time.sleep(0.3)
        if ax.value("SVO?") != "1":
            raise GCSError(f"servo did not stay on: error {error_text(ax.error())}")
        held = ax.position()
        print(f"servo on: POS {held:.6f} (moved {(held - start) * counts_per_unit:+.0f} "
              f"counts on switching on)")
        start = held

    for text in args.pre:
        ax.command(text)
    if args.pre:
        print(f"sent {'; '.join(args.pre)}; brake state is now {ax.value('BRA?')}")

    period = arm_recorder(ax, duration)
    print(f"recording {NPOINTS} points at {period * 1e3:g} ms; sending {motion!r}")
    t0 = time.monotonic()
    ax.gcs.send(motion)

    outcome = "finished"
    lo = hi = start
    switches = None
    while True:
        t = time.monotonic() - t0
        pos = ax.position()
        lo, hi = min(lo, pos), max(hi, pos)
        # Bits 0..2 of status register 1: negative limit, reference, positive limit.
        now = int(ax.value("SRG?", 1), 16) & 0x7
        if now != switches:
            if switches is not None:
                print(f"  t {t:7.2f} s  POS {pos:10.5f}  switches {switches:#x} -> {now:#x} "
                      f"(neg limit {now & 1}, reference {now >> 1 & 1}, pos limit {now >> 2 & 1})")
            switches = now
        if abs(pos - start) > guard:
            ax.gcs.send("STP")
            outcome = f"STOPPED: moved more than the guard distance {guard:g}"
            break
        if t > timeout:
            ax.gcs.send("STP")
            outcome = f"STOPPED: not finished after {timeout:.1f} s"
            break
        if args.test == "pulse":
            if t >= args.time:
                break
        elif t > 0.1 and not ax.moving():
            if args.test == "ref" or ax.value("SVO?") == "0" or ax.value("ONT?") == "1":
                break
    if args.test == "pulse":
        ax.gcs.send(f"SMO {a} 0")
    elapsed = time.monotonic() - t0
    time.sleep(0.5)

    code = ax.error()
    end = ax.position()
    print(f"{outcome} after {elapsed:.2f} s; ERR? = {error_text(code)}")
    print(f"after:  POS {end:.6f}  referenced {ax.value('FRF?')}  servo {ax.value('SVO?')}  "
          f"on target {ax.value('ONT?')}  status {ax.value('SRG?', 1)}")
    print(f"moved {end - start:+.6f} units = {(end - start) * counts_per_unit:+.0f} counts; "
          f"range seen {lo:.6f}..{hi:.6f}")

    # Servo off before the readout, which takes seconds: a servo that has not
    # reached its target would keep driving the motor at full output meanwhile.
    if not args.hold and ax.value("SVO?") == "1":
        ax.command(f"SVO {a} 0")
    header, rows = read_recorder(ax)
    for text in restore:
        ax.command(text)
    if restore:
        print(f"restored: {'; '.join(restore)}; referenced is now {ax.value('FRF?')}")

    report(header, rows, period, args.csv)
    return code == 0 and outcome == "finished"


def report(header, rows, period, csv_path):
    names = [name for _, name in CHANNELS]
    if not rows:
        print("recorder: no points recorded")
        return
    period = float(header.get("SAMPLE_TIME", period))
    for key in sorted(k for k in header if k.startswith("NAME")):
        print(f"  {key} = {header[key]}")
    columns = list(zip(*rows))
    print(f"recorder: {len(rows)} points, {period * 1e3:g} ms apart")
    for name, column in zip(names, columns):
        if name == "status":
            seen = list(dict.fromkeys(int(v) for v in column))
            print(f"  {name:14s} values in order of appearance: "
                  + " ".join(f"{v:#06x}" for v in seen[:12]))
        else:
            print(f"  {name:14s} first {column[0]:12.6f}  last {column[-1]:12.6f}  "
                  f"min {min(column):12.6f}  max {max(column):12.6f}")
    print("  " + " ".join(f"{n:>13s}" for n in ["t_s"] + names))
    shown = sorted({round(i * (len(rows) - 1) / 24) for i in range(25)})
    for i in shown:
        cells = [f"{i * period:13.4f}"]
        for name, v in zip(names, rows[i]):
            cells.append(f"{int(v):#13x}" if name == "status" else f"{v:13.6f}")
        print("  " + " ".join(cells))
    if csv_path:
        with open(csv_path, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["t_s"] + names)
            for i, row in enumerate(rows):
                writer.writerow([f"{i * period:.6f}"] + [f"{v:g}" for v in row])
        print(f"saved {csv_path}")


def open_client(args):
    if args.tcp:
        from gcs_tcp import GCSTCP
        return GCSTCP(args.tcp, allow_write=True)
    from gcs_usb import GCSUSB
    return GCSUSB(serial=args.serial, allow_write=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("axis", type=int)
    parser.add_argument("test", choices=["step", "ref", "move", "pulse"])
    parser.add_argument("value", type=float, nargs="?",
                        help="distance (step), position (move) or motor output (pulse)")
    parser.add_argument("--time", type=float, default=0.2,
                        help="length of an open-loop pulse in seconds (default 0.2)")
    parser.add_argument("--guard", type=float, default=1.0,
                        help="stop an open-loop pulse after this much travel (default 1.0)")
    parser.add_argument("--velocity", type=float, help="closed-loop velocity for this test")
    parser.add_argument("--hold", action="store_true", help="leave the servo on afterwards")
    parser.add_argument("--pre", action="append", default=[], metavar="CMD",
                        help="GCS command to send once the servo is on, before the motion "
                             "(repeatable), e.g. 'BRA 1 1'")
    parser.add_argument("--csv", help="save the recorded data to this file")
    parser.add_argument("--tcp", metavar="HOST", help="connect over Ethernet instead of USB")
    parser.add_argument("--serial", help="USB serial number, if several controllers are attached")
    args = parser.parse_args()
    if args.test != "ref" and args.value is None:
        parser.error(f"the {args.test} test needs a value")
    try:
        client = open_client(args)
    except Exception as error:
        sys.exit(f"cannot open controller: {error}")
    with client:
        ax = Axis(client, args.axis)
        try:
            ok = run(ax, args)
        except BaseException:
            ax.stop_all()
            raise
    if not ok:
        sys.exit(2)


if __name__ == "__main__":
    main()
