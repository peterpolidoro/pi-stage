#!/usr/bin/env python3
"""Minimal PI GCS client for the C-884 over Ethernet (TCP port 50000).

Needs nothing from PI and nothing beyond the Python standard library, so it
works the same on Linux and Windows. The controller must have an IPv4 address:
it asks for a DHCP lease when it is switched on, so the Ethernet cable has to
be attached before power-on. `search()` finds controllers by PI's UDP
broadcast.

The controller accepts one TCP connection at a time. By default only query
commands are allowed; ERR? clears the error code it reports.

usage:
  gcs_tcp.py --search             list controllers that answer PI's UDP search
  gcs_tcp.py HOST                 run the standard diagnostic query set
  gcs_tcp.py HOST 'CMD' ...       send specific queries and print the replies
  gcs_tcp.py HOST --allow-write 'CMD'   also permit commands that change state
"""
import select
import socket
import sys
import time

from gcs_common import is_query, reply_complete, run_cli

PORT = 50000


def search(wait=2.0):
    """Broadcast PI's search datagram and return [(ip, description)].

    A C-884 answers "C-884.4DC SN 120017558[1] -- listening on port 50000 --".
    Only controllers with an IPv4 address on this subnet can answer.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.bind(("", 0))
    s.sendto(b"PI", ("255.255.255.255", PORT))
    found = []
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        if select.select([s], [], [], 0.2)[0]:
            data, addr = s.recvfrom(2048)
            entry = (addr[0], data.decode("latin-1").strip())
            if entry not in found:
                found.append(entry)
    s.close()
    return found


class GCSTCP:
    """GCS over TCP. Usable as a context manager."""

    def __init__(self, host, port=PORT, allow_write=False):
        self.allow_write = allow_write
        self.sock = socket.create_connection((host, port), timeout=5)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.sock.close()

    def read_reply(self, timeout=3.0, single_byte=False):
        """Read one complete GCS reply; see GCSUSB.read_reply for the framing."""
        buf = b""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not select.select([self.sock], [], [], 0.3)[0]:
                if buf and single_byte:
                    break
                continue
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("controller closed the connection")
            buf += chunk
            if reply_complete(buf):
                break
        return buf

    def ask(self, cmd, timeout=3.0):
        """Send one command and return the raw reply bytes (b'' if none)."""
        if not self.allow_write and not is_query(cmd):
            raise PermissionError(f"refusing non-query command {cmd!r} (allow_write is off)")
        if cmd.startswith("#"):
            self.sock.sendall(bytes([int(cmd[1:])]))
            return self.read_reply(timeout, single_byte=True)
        self.sock.sendall(cmd.encode("ascii") + b"\n")
        return self.read_reply(timeout)

    def send(self, cmd):
        """Send a command that produces no reply (requires allow_write)."""
        if not self.allow_write:
            raise PermissionError(f"refusing {cmd!r} (allow_write is off)")
        self.sock.sendall(cmd.encode("ascii") + b"\n")


def main():
    if "--search" in sys.argv[1:]:
        found = search()
        for ip, description in found:
            print(f"{ip}  {description}")
        if not found:
            print("no controller answered (it needs an IPv4 address on this subnet; "
                  "see lan_find.py for one that has none)")
        return
    run_cli(
        __doc__.split("\n")[0],
        lambda parser: parser.add_argument("host", help="the controller's IPv4 address or name"),
        lambda args: GCSTCP(args.host, allow_write=args.allow_write),
    )


if __name__ == "__main__":
    main()
