#!/usr/bin/env python3
"""Reach a C-884 over Ethernet, with no PI USB driver and no PI GCS DLL.

The controller serves GCS on TCP port 50000 (IPv4). This talks to it twice:

  step 1  with a plain socket, so it needs nothing from PI at all;
  step 2  through PIPython's own TCP gateway (PISocket), which is how a
          Python program written for PI's package would connect.

It is the Ethernet counterpart of pi_connect_test.py and was written on the
Windows side on 2026-12-02.

Query-only: every line sent has a first word that ends in "?". Step 2 sends
through a gateway that refuses anything else, so whatever PIPython sends by
itself is checked too, and every line it sends is printed.
ERR? is read first because reading it clears the pending error code.

The controller accepts one TCP connection at a time, so close PIMikroMove and
the like first.

Needs Python 3.12 or newer. Step 2 also needs `pip install pipython`.

usage: python pi_tcp_test.py HOST [--port 50000] [--soak N]

Exit codes: 0 both steps answered every query, 1 TCP connection failed,
2 a query failed in step 1, 3 PIPython missing (step 1 passed),
4 step 2 failed.
"""
import argparse
import platform
import socket
import statistics
import sys
import time
import traceback

QUERIES = ["ERR?", "*IDN?", "VER?", "SAI? ALL", "CST?", "SVO?", "FRF?", "POS?", "IFC?", "IFS?", "ERR?"]
CODEPAGE = "cp1252"


def step(title):
    print(f"\n=== {title}", flush=True)


def is_query_only(message):
    """True if every non-empty line of 'message' is a query (its first word ends in '?')."""
    lines = [line for line in message.split("\n") if line.strip()]
    return bool(lines) and all(line.split()[0].endswith("?") for line in lines)


def show(query, answer):
    lines = answer.rstrip("\n").split("\n")
    print(f"{query:10s} -> {lines[0].rstrip()}")
    for line in lines[1:]:
        print(f"{'':10s}    {line.rstrip()}")


def connect(host, port, tries=4):
    """Open a TCP connection, retrying briefly: the controller frees its one slot a moment after a close."""
    last = None
    for _ in range(tries):
        try:
            return socket.create_connection((host, port), timeout=5)
        except OSError as error:
            last = error
            time.sleep(0.5)
    raise last


def raw_query(sock, query, timeout=3.0):
    """Send one query and return the reply. A reply ends with a line feed that no space precedes."""
    assert is_query_only(query), query
    sock.sendall((query + "\n").encode(CODEPAGE))
    sock.settimeout(timeout)
    reply = b""
    while not (reply.endswith(b"\n") and not reply.endswith(b" \n")):
        try:
            chunk = sock.recv(4096)
        except socket.timeout:
            raise TimeoutError(f"no complete reply within {timeout} s, got {reply!r}") from None
        if not chunk:
            raise ConnectionError(f"connection closed by the controller, got {reply!r}")
        reply += chunk
    return reply.decode(CODEPAGE, errors="replace")


def step_raw(host, port):
    step(f"step 1: plain socket to {host}:{port}")
    try:
        sock = connect(host, port)
    except OSError:
        traceback.print_exc()
        print("STOPPED: no TCP connection. Wrong address, the controller has no IPv4 address, "
              "or another program holds its one connection.")
        return 1
    print("connected")
    failed = False
    try:
        for query in QUERIES:
            try:
                show(query, raw_query(sock, query))
            except Exception as error:  # noqa: BLE001 - the failure is the result
                show(query, f"<FAILED: {error!r}>")
                failed = True
    finally:
        sock.close()
    return 2 if failed else 0


def step_pipython(host, port, soak):
    step("step 2: PIPython through its TCP gateway")
    try:
        import pipython
        from pipython import GCSDevice
        from pipython.pidevice.interfaces.pisocket import PISocket
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        print("STOPPED: PIPython is not importable (pip install pipython).")
        return 3
    print(f"pipython {pipython.__version__}")

    class QueryOnlySocket(PISocket):
        """PISocket that prints what it sends and refuses anything that is not a query."""

        quiet = False

        def send(self, msg):
            if not self.quiet:
                print(f"    sent: {msg!r}")
            if not is_query_only(msg):
                raise RuntimeError(f"refused to send a non-query: {msg!r}")
            super().send(msg)

        def close(self):
            if self.connected:
                super().close()

    failed = False
    gateway = None
    try:
        last = None
        for _ in range(4):
            try:
                gateway = QueryOnlySocket(host=host, port=port)
                break
            except OSError as error:
                last = error
                time.sleep(0.5)
        if gateway is None:
            raise last
        print("connected")
        device = GCSDevice(gateway=gateway)
        print(f"device object: {type(device.gcsdevice).__name__}")
        for query in QUERIES:
            try:
                show(query, device.ReadGCSCommand(query))
            except Exception as error:  # noqa: BLE001
                show(query, f"<FAILED: {error!r}>")
                failed = True

        if soak and not failed:
            step(f"link test: {soak} round trips of *IDN? through PIPython")
            gateway.quiet = True
            reference = device.ReadGCSCommand("*IDN?")
            latencies, bad = [], 0
            for _ in range(soak):
                t0 = time.perf_counter()
                try:
                    ok = device.ReadGCSCommand("*IDN?") == reference
                except Exception:  # noqa: BLE001
                    ok = False
                latencies.append(time.perf_counter() - t0)
                bad += not ok
            ms = sorted(t * 1000 for t in latencies)
            print(f"failures: {bad} of {soak}")
            print(f"latency ms: min {ms[0]:.2f}  median {statistics.median(ms):.2f}  max {ms[-1]:.2f}")
            failed = failed or bad > 0
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        failed = True
    finally:
        if gateway is not None:
            gateway.close()
    return 4 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("host", help="the controller's IPv4 address")
    parser.add_argument("--port", type=int, default=50000)
    parser.add_argument("--soak", type=int, default=500, help="round trips for the link test (0 to skip)")
    args = parser.parse_args()

    step("environment")
    print(f"python {sys.version.split()[0]} ({platform.architecture()[0]}) on {platform.platform()}")

    code = step_raw(args.host, args.port)
    if code:
        print("\nRESULT: step 1 failed" if code == 2 else "\nRESULT: no connection")
        return code
    code = step_pipython(args.host, args.port, args.soak)
    print("\nRESULT:", {0: "connected over TCP, all queries answered in both steps",
                        3: "step 1 passed; PIPython is not installed",
                        4: "step 1 passed; step 2 failed"}[code])
    return code


if __name__ == "__main__":
    sys.exit(main())
