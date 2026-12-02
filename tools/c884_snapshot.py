#!/usr/bin/env python3
"""Save a query-only snapshot of a C-884's state and configuration.

Writes one text file per GCS query into OUTDIR, holding the raw reply. Useful
as a configuration backup and for comparing a controller before and after a
change, or against another unit.

usage: c884_snapshot.py OUTDIR [--tcp HOST | --serial SN]     (USB by default)
"""
import argparse
import pathlib
import re
import sys

# ERR? comes first because reading it clears the code.
QUERIES = [
    "ERR?", "*IDN?", "VER?", "CSV?", "CCL?",
    "SAI? ALL", "CST?", "SVO?", "FRF?", "RON?", "POS?", "MOV?", "ONT?",
    "LIM?", "TRS?", "TMN?", "TMX?", "VEL?", "ACC?", "DEC?", "BRA?", "DFH?",
    "SRG? 1 1", "SRG? 2 1", "SRG? 3 1",
    "TIO?", "DIO?", "TAC?", "TAV?", "TRO?", "CTO?",
    "TNR?", "RTR?", "DRC?", "DRT?", "HDR?",
    "HIN?", "HIA?", "HDT?",
    "IFC?", "IFS?",
    "MAC?", "MAC DEF?", "RMC?", "VAR?",
    "HLP?", "HPA?", "SPA?", "SEP?",
]


def filename(cmd):
    return re.sub(r"[^A-Za-z0-9]+", "_", cmd.replace("*", "").replace("?", "")).strip("_") + ".txt"


def open_client(args):
    if args.tcp:
        from gcs_tcp import GCSTCP
        return GCSTCP(args.tcp)
    from gcs_usb import GCSUSB
    return GCSUSB(serial=args.serial)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("outdir", type=pathlib.Path)
    parser.add_argument("--tcp", metavar="HOST", help="connect over Ethernet instead of USB")
    parser.add_argument("--serial", help="USB serial number, if several controllers are attached")
    args = parser.parse_args()
    args.outdir.mkdir(parents=True, exist_ok=True)
    with open_client(args) as gcs:
        for cmd in QUERIES:
            reply = gcs.ask(cmd, timeout=8.0)
            (args.outdir / filename(cmd)).write_bytes(reply)
            print(f"{cmd:10s} {len(reply):6d} bytes")
        leftover = gcs.ask("ERR?").decode().strip()
    if leftover != "0":
        print(f"note: queries left error code {leftover} (now cleared)", file=sys.stderr)


if __name__ == "__main__":
    main()
