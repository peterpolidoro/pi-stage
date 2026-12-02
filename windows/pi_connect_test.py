#!/usr/bin/env python3
"""Reach a C-884 over USB through PI's own Windows stack, and say where it stops.

The chain on Windows is: PIPython -> PI GCS DLL (PI_GCS2_DLL_x64.dll) -> PI's
USB driver -> controller. This walks the chain one layer at a time and names
the first layer that fails. It is the same path PIMikroMove and other PI
programs use below their user interface.

Query-only: it sends no command that moves an axis or changes a setting.
ERR? is read first because reading it clears the pending error code.

Needs Python 3.12 or newer and `pip install pipython`.

usage: py pi_connect_test.py [SERIAL] [--soak N]

Exit codes: 0 connected and all queries answered, 1 PIPython missing,
2 PI GCS DLL missing, 3 controller not listed on USB, 4 connect failed,
5 connected but a query failed.

Written on Linux against the PIPython 2.14 sources and not yet run on Windows.
"""
import argparse
import os
import platform
import statistics
import sys
import time
import traceback

QUERIES = ["ERR?", "*IDN?", "VER?", "SAI? ALL", "CST?", "SVO?", "FRF?", "POS?", "IFC?", "IFS?", "ERR?"]


def step(title):
    print(f"\n=== {title}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("serial", nargs="?", default="120017558")
    parser.add_argument("--soak", type=int, default=500, help="round trips for the link test (0 to skip)")
    args = parser.parse_args()

    step("environment")
    print(f"python {sys.version.split()[0]} ({platform.architecture()[0]}) on {platform.platform()}")

    step("layer 1: PIPython")
    try:
        import pipython
        from pipython import GCSDevice
        from pipython.pidevice.interfaces.gcsdll import get_dll_name, get_dll_path
    except Exception:
        traceback.print_exc()
        print("STOPPED AT LAYER 1: PIPython is not importable (pip install pipython).")
        return 1
    print(f"pipython {pipython.__version__}")

    step("layer 2: PI GCS DLL")
    dll = get_dll_path(get_dll_name("C-884"))
    print(f"expected at: {dll}")
    if not os.path.isfile(dll):
        print("STOPPED AT LAYER 2: the PI GCS DLL is not installed. It comes with PI's software "
              "(PI Software Suite / PIMikroMove), which also installs the USB driver.")
        return 2
    print("found")

    step("layer 3: USB enumeration through the DLL")
    try:
        device = GCSDevice("C-884")
        found = device.EnumerateUSB()
    except Exception:
        traceback.print_exc()
        print("STOPPED AT LAYER 3: the DLL could not be loaded or could not enumerate USB.")
        return 3
    print(f"devices listed: {found}")
    if not any(args.serial in entry for entry in found):
        print(f"STOPPED AT LAYER 3: the DLL does not list serial {args.serial}. Either Windows has no "
              "working driver bound to the controller, or it is not plugged in / powered.")
        device.close()
        return 3

    step("layer 4: connect")
    try:
        device.ConnectUSB(serialnum=args.serial)
    except Exception:
        traceback.print_exc()
        print("STOPPED AT LAYER 4: the controller is listed but the connection failed "
              "(another program may be holding it).")
        device.close()
        return 4
    print("connected")

    failed = False
    try:
        step("layer 5: queries")
        for query in QUERIES:
            try:
                answer = device.ReadGCSCommand(query)
            except Exception as error:
                answer, failed = f"<FAILED: {error!r}>", True
            lines = answer.rstrip("\n").split("\n")
            print(f"{query:10s} -> {lines[0].rstrip()}")
            for line in lines[1:]:
                print(f"{'':10s}    {line.rstrip()}")

        if args.soak and not failed:
            step(f"link test: {args.soak} round trips")
            reference = device.ReadGCSCommand("*IDN?")
            latencies, bad = [], 0
            for _ in range(args.soak):
                t0 = time.perf_counter()
                try:
                    ok = device.ReadGCSCommand("*IDN?") == reference
                except Exception:
                    ok = False
                latencies.append(time.perf_counter() - t0)
                bad += not ok
            ms = sorted(t * 1000 for t in latencies)
            print(f"failures: {bad} of {args.soak}")
            print(f"latency ms: min {ms[0]:.2f}  median {statistics.median(ms):.2f}  max {ms[-1]:.2f}")
            failed = failed or bad > 0
    finally:
        device.close()

    print("\nRESULT:", "connected, but some queries failed" if failed else "connected, all queries answered")
    return 5 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
