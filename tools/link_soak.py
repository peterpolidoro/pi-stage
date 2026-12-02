#!/usr/bin/env python3
"""Query-only soak test of the link to a C-884, over USB or Ethernet.

Sends many small queries and a few large multi-packet ones, then reports
failures and round-trip latency. A healthy link shows zero failures and about
1 ms per round trip on either transport.

usage: link_soak.py [ROUNDS] [--tcp HOST | --serial SN]
       (4 queries per round, default 500 rounds, USB by default)
"""
import argparse
import hashlib
import statistics
import time

SMALL = ("*IDN?", "POS?", "SRG? 1 1", "TIM?")
STABLE = ("*IDN?", "SRG? 1 1")  # replies that must not change between rounds


def open_client(args):
    if args.tcp:
        from gcs_tcp import GCSTCP
        return GCSTCP(args.tcp)
    from gcs_usb import GCSUSB
    return GCSUSB(serial=args.serial)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("rounds", nargs="?", type=int, default=500)
    parser.add_argument("--tcp", metavar="HOST", help="connect over Ethernet instead of USB")
    parser.add_argument("--serial", help="USB serial number, if several controllers are attached")
    args = parser.parse_args()

    latencies, failures, first = [], 0, {}
    with open_client(args) as gcs:
        start = time.monotonic()
        for i in range(args.rounds):
            for cmd in SMALL:
                t0 = time.perf_counter()
                reply = gcs.ask(cmd, timeout=2.0)
                latencies.append(time.perf_counter() - t0)
                ok = reply.endswith(b"\n") and len(reply) > 2
                if cmd in STABLE:
                    ok = ok and first.setdefault(cmd, reply) == reply
                if not ok:
                    failures += 1
                    print(f"  bad reply in round {i} to {cmd}: {reply[:80]!r}")
        elapsed = time.monotonic() - start

        big = [gcs.ask("HPA?", timeout=8.0) for _ in range(8)]
        error = gcs.ask("ERR?").decode().strip()

    ms = sorted(t * 1000 for t in latencies)
    print(f"{len(ms)} round trips in {elapsed:.1f} s, failures: {failures}")
    print(f"latency ms: min {ms[0]:.2f}  median {statistics.median(ms):.2f}  "
          f"p99 {ms[int(len(ms) * 0.99)]:.2f}  max {ms[-1]:.2f}")
    print(f"HPA? x{len(big)}: sizes {sorted({len(r) for r in big})} bytes, "
          f"distinct contents {len({hashlib.md5(r).hexdigest() for r in big})}, "
          f"all complete: {all(r.rstrip().endswith(b'end of help') for r in big)}")
    print(f"ERR? after test: {error}")


if __name__ == "__main__":
    main()
