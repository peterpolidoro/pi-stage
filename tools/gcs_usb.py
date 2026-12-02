#!/usr/bin/env python3
"""Minimal PI GCS client for the C-884's native USB interface.

The C-884 enumerates as USB 1a72:101c with one vendor-specific interface and
two bulk endpoints. GCS ASCII commands go straight over them: write the command
plus LF to EP 0x01, read the reply from EP 0x81. No PI driver or DLL is needed
on Linux, only libusb and write access to the device node (see udev/). On
Windows this route does not exist; use gcs_tcp.py or PI's own software there.

By default only query commands are allowed, so nothing can move an axis or
change a stored parameter by accident. Note that ERR? clears the error code
(and the red ERR LED) as a side effect of reading it.

usage:
  gcs_usb.py                      run the standard diagnostic query set
  gcs_usb.py 'CMD' ['CMD' ...]    send specific queries and print the replies
  gcs_usb.py --allow-write 'CMD'  also permit commands that change state

Run under Guix with:  guix shell -m manifest.scm -- python3 tools/gcs_usb.py
"""
import time

import usb.core
import usb.util

from gcs_common import is_query, reply_complete, run_cli

VID = 0x1A72  # Physik Instrumente
PID = 0x101C  # C-884
EP_OUT = 0x01
EP_IN = 0x81


class GCSUSB:
    """GCS over the C-884's bulk endpoints. Usable as a context manager."""

    def __init__(self, serial=None, allow_write=False):
        kwargs = {"idVendor": VID, "idProduct": PID}
        if serial:
            kwargs["serial_number"] = str(serial)
        self.dev = usb.core.find(**kwargs)
        if self.dev is None:
            raise RuntimeError("C-884 not found on USB (looked for 1a72:101c)")
        self.allow_write = allow_write
        try:
            if self.dev.is_kernel_driver_active(0):
                self.dev.detach_kernel_driver(0)
        except (NotImplementedError, usb.core.USBError):
            pass
        # The OS has normally selected configuration 1 already. Setting it
        # again would reset the endpoints for no benefit.
        try:
            self.dev.get_active_configuration()
        except usb.core.USBError:
            self.dev.set_configuration()
        usb.util.claim_interface(self.dev, 0)
        self.drain()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        usb.util.release_interface(self.dev, 0)
        usb.util.dispose_resources(self.dev)

    def drain(self):
        """Discard a reply left over from an earlier, interrupted exchange."""
        stale = b""
        while True:
            try:
                stale += bytes(self.dev.read(EP_IN, 4096, timeout=150))
            except usb.core.USBTimeoutError:
                return stale

    def read_reply(self, timeout=3.0, single_byte=False):
        """Read one complete GCS reply.

        Replies to single-byte commands may be binary (#7 answers 0xB1), so
        those end on a quiet bus instead of on the GCS end-of-reply marker.
        """
        buf = b""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                buf += bytes(self.dev.read(EP_IN, 4096, timeout=300))
            except usb.core.USBTimeoutError:
                if buf and single_byte:
                    break
                continue
            if reply_complete(buf):
                break
        return buf

    def ask(self, cmd, timeout=3.0):
        """Send one command and return the raw reply bytes (b'' if none)."""
        if not self.allow_write and not is_query(cmd):
            raise PermissionError(f"refusing non-query command {cmd!r} (allow_write is off)")
        if cmd.startswith("#"):
            self.dev.write(EP_OUT, bytes([int(cmd[1:])]), timeout=2000)
            return self.read_reply(timeout, single_byte=True)
        self.dev.write(EP_OUT, cmd.encode("ascii") + b"\n", timeout=2000)
        return self.read_reply(timeout)

    def send(self, cmd):
        """Send a command that produces no reply (requires allow_write)."""
        if not self.allow_write:
            raise PermissionError(f"refusing {cmd!r} (allow_write is off)")
        self.dev.write(EP_OUT, cmd.encode("ascii") + b"\n", timeout=2000)


def main():
    run_cli(
        __doc__.split("\n")[0],
        lambda parser: parser.add_argument(
            "--serial", help="USB serial number, if several controllers are attached"),
        lambda args: GCSUSB(serial=args.serial, allow_write=args.allow_write),
    )


if __name__ == "__main__":
    main()
