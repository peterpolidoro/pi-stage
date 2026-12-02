#!/usr/bin/env python3
"""Find a C-884 on the local Ethernet segment even when it has no IPv4 address.

The controller's command processor runs Linux, which always brings up an IPv6
link-local address. Pinging the all-nodes group (ff02::1) makes every such host
on the wire answer, whatever its IPv4 configuration. Each responder is then
asked for its telnet banner; the C-884's reads "C884 login:".

This finds the controller when DHCP has failed and PI's own search cannot see
it. It needs no root, only a kernel that allows unprivileged ICMP sockets
(net.ipv4.ping_group_range, the default on current distributions).

usage: lan_find.py IFACE            e.g.  lan_find.py enp4s0f0
"""
import select
import socket
import struct
import sys
import time


def responders(iface, wait=2.0):
    """Link-local addresses that answer an ICMPv6 echo to ff02::1 on iface."""
    idx = socket.if_nametoindex(iface)
    s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM, socket.IPPROTO_ICMPV6)
    s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, idx)
    echo_request = struct.pack("!BBHHH", 128, 0, 0, 0, 1) + b"pi-stage"
    found = []
    for _ in range(2):
        s.sendto(echo_request, ("ff02::1", 0, 0, idx))
        deadline = time.monotonic() + wait / 2
        while time.monotonic() < deadline:
            if select.select([s], [], [], 0.1)[0]:
                _, addr = s.recvfrom(1024)
                host = addr[0].split("%")[0]
                if host not in found:
                    found.append(host)
    s.close()
    return found


def mac_from_link_local(addr):
    """Recover the MAC from an EUI-64 link-local address, or '' if not EUI-64."""
    raw = socket.inet_pton(socket.AF_INET6, addr)
    if raw[11:13] != b"\xff\xfe":
        return ""
    octets = bytes([raw[8] ^ 0x02]) + raw[9:11] + raw[13:16]
    return ":".join(f"{b:02x}" for b in octets)


def telnet_banner(addr, iface, wait=3.0):
    """Text a telnet server shows before login, with option negotiation refused."""
    idx = socket.if_nametoindex(iface)
    s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    s.settimeout(wait)
    try:
        s.connect((addr, 23, 0, idx))
    except OSError:
        return None
    text = b""
    deadline = time.monotonic() + wait
    try:
        while time.monotonic() < deadline and b"login" not in text:
            chunk = s.recv(1024)
            if not chunk:
                break
            i = 0
            while i < len(chunk):
                if chunk[i] == 0xFF and i + 2 < len(chunk):  # IAC <verb> <option>
                    verb, option = chunk[i + 1], chunk[i + 2]
                    if verb == 0xFD:    # DO   -> WONT
                        s.sendall(bytes([0xFF, 0xFC, option]))
                    elif verb == 0xFB:  # WILL -> DONT
                        s.sendall(bytes([0xFF, 0xFE, option]))
                    i += 3
                else:
                    text += chunk[i:i + 1]
                    i += 1
    except OSError:
        pass
    finally:
        s.close()
    return " ".join(text.decode("ascii", "replace").split())


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    iface = sys.argv[1]
    try:
        hosts = responders(iface)
    except PermissionError:
        sys.exit("unprivileged ICMP sockets are disabled (net.ipv4.ping_group_range); "
                 f"try: ping -6 ff02::1%{iface}")
    hits = 0
    for host in hosts:
        banner = telnet_banner(host, iface)
        if banner is None:
            continue  # no telnet server: not a C-884 (this PC also lands here)
        is_c884 = "C884" in banner
        hits += is_c884
        print(f"{host}%{iface}  mac {mac_from_link_local(host) or '?'}  "
              f"telnet: {banner!r}{'  <-- C-884' if is_c884 else ''}")
    print(f"{len(hosts)} IPv6 hosts answered on {iface}, {hits} identified as C-884")


if __name__ == "__main__":
    main()
