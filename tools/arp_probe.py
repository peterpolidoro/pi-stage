#!/usr/bin/env python3
"""Unprivileged off-subnet ARP sweep.

A UDP socket bound to an interface with SO_DONTROUTE makes the kernel treat any
destination as on-link, so it ARPs for it directly. Replies land in the
neighbour table, which we read back with `ip neigh`.

Each datagram waiting on ARP is charged to its socket's send buffer, so a
blocking sendto naturally throttles us to what the kernel can resolve
(~220 addresses per 3 s per socket). Several sockets raise the throughput.

usage: arp_probe.py IFACE TARGET_MAC CIDR [CIDR ...]
"""
import ipaddress
import socket
import subprocess
import sys
import time

IFACE, TARGET_MAC = sys.argv[1], sys.argv[2].lower()
CIDRS = sys.argv[3:]
NSOCK = 3
IP = "/usr/bin/ip"


def mksock():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, IFACE.encode())
    s.setsockopt(socket.SOL_SOCKET, socket.SO_DONTROUTE, 1)
    return s


socks = [mksock() for _ in range(NSOCK)]
hits = {}


def check():
    out = subprocess.run([IP, "-4", "neigh", "show", "dev", IFACE],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if "lladdr" not in parts:
            continue
        ip, mac = parts[0], parts[parts.index("lladdr") + 1].lower()
        if ip not in hits and not ip.startswith("192.168.10."):
            hits[ip] = mac
            tag = "  <-- TARGET" if mac == TARGET_MAC else ""
            print(f"FOUND {ip} at {mac}{tag}", flush=True)
    return any(m == TARGET_MAC for m in hits.values())


done = False
n = 0
for cidr in CIDRS:
    net = ipaddress.ip_network(cidr, strict=False)
    hosts = net.hosts() if net.num_addresses > 2 else net
    count = errs = 0
    t0 = time.time()
    for h in hosts:
        s = socks[n % NSOCK]
        n += 1
        count += 1
        for _ in range(20):
            try:
                s.sendto(b"", (str(h), 9))
                break
            except OSError:
                time.sleep(0.05)  # pending ARP-failure error or table full; retry
        else:
            errs += 1
        if count % 200 == 0 and check():
            done = True
            break
    print(f"swept {cidr}: {count} addrs, {errs} unsent, {time.time() - t0:.0f}s", flush=True)
    if done:
        break

if not done:
    time.sleep(3.5)
    check()
if not hits:
    print("no off-subnet ARP replies")
