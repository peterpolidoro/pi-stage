#!/usr/bin/env python3
"""Minimal PI GCS client for the C-884's native USB interface.

The C-884 enumerates as USB 1a72:101c with one vendor-specific interface and
two bulk endpoints. GCS ASCII commands go straight over them: write the command
plus LF to EP 0x01, read the reply from EP 0x81. No PI driver or DLL is needed
on Linux, only libusb and write access to the device node (see udev/).

By default only query commands are allowed, so nothing can move an axis or
change a stored parameter by accident. Note that ERR? clears the error code
(and the red ERR LED) as a side effect of reading it.

usage:
  gcs_usb.py                      run the standard diagnostic query set
  gcs_usb.py 'CMD' ['CMD' ...]    send specific queries and print the replies
  gcs_usb.py --allow-write 'CMD'  also permit commands that change state

Run under Guix with:  guix shell -m manifest.scm -- python3 tools/gcs_usb.py
"""
import argparse
import sys
import time

import usb.core
import usb.util

VID = 0x1A72  # Physik Instrumente
PID = 0x101C  # C-884
EP_OUT = 0x01
EP_IN = 0x81

# Single-byte commands that only report state. #24 (stop all axes) is excluded.
SAFE_SINGLE_BYTE = {"#4", "#5", "#7", "#8"}

DIAGNOSTIC_QUERIES = [
    "*IDN?",     # identity and firmware version
    "ERR?",      # pending error code; this is what the red ERR LED reflects
    "VER?",      # ARM / DSP / FPGA firmware versions
    "#7",        # controller ready? (0xB1 = ready, 0xB0 = busy)
    "#4",        # status register, 16 bits per axis
    "#5",        # motion status bitmask
    "SAI? ALL",  # all axis identifiers, including deactivated ones
    "CST?",      # stage type assigned to each axis
    "SVO?",      # servo state
    "FRF?",      # referenced?
    "POS?",      # positions
    "LIM?",      # has limit switches?
    "IFC?",      # interface settings in use (IP address etc.)
    "IFS?",      # interface settings stored as power-on defaults
    "MAC?",      # stored macros
    "MAC DEF?",  # startup macro
    "ERR?",      # anything raised by the queries above
]


def is_query(cmd):
    """True if cmd only reads state (ERR? does clear the error it reports)."""
    words = cmd.split()
    if not words:
        return False
    if words[0].startswith("#"):
        return words[0] in SAFE_SINGLE_BYTE
    if words[0].endswith("?"):
        return True
    # MAC DEF? and MAC ERR? are queries spelled as sub-commands.
    return words[0].upper() == "MAC" and len(words) > 1 and words[1].endswith("?")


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

        Every line ends in LF. In a multi-line reply all lines but the last end
        in space + LF, so a bare LF marks the end. Replies to single-byte
        commands may be binary (#7 answers 0xB1), so those end on a quiet bus.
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
            if buf.endswith(b"\n") and not buf.endswith(b" \n"):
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


def format_reply(cmd, reply):
    text = reply.decode("latin-1")
    if cmd.startswith("#") and not text.strip().isprintable():
        text = reply.hex(" ")
    lines = text.rstrip("\n").split("\n") if reply else ["<no reply>"]
    out = [f"{cmd:10s} -> {lines[0].rstrip()}"]
    out += [f"{'':10s}    {line.rstrip()}" for line in lines[1:]]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("commands", nargs="*", help="GCS commands (default: diagnostic set)")
    parser.add_argument("--serial", help="USB serial number, if several controllers are attached")
    parser.add_argument("--allow-write", action="store_true",
                        help="permit commands that are not queries (motion, parameter changes, RBT)")
    args = parser.parse_args()
    try:
        gcs = GCSUSB(serial=args.serial, allow_write=args.allow_write)
    except (RuntimeError, usb.core.USBError) as e:
        sys.exit(f"cannot open controller: {e}")
    with gcs:
        for cmd in args.commands or DIAGNOSTIC_QUERIES:
            if is_query(cmd) or cmd.startswith("#"):
                print(format_reply(cmd, gcs.ask(cmd)))
            else:
                gcs.send(cmd)
                print(f"{cmd:10s} -> (sent)")


if __name__ == "__main__":
    main()
