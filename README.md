# pi-stage

Tools and notes for a Physik Instrumente (PI) C-884.4DC four-axis DC motor
controller and the stages it drives.

## Layout

| Path | Content |
|---|---|
| `tools/` | Python scripts for talking to and finding the controller |
| `udev/` | udev rule giving the `plugdev` group access to PI USB devices |
| `controller/` | Configuration backup of each controller, by serial number |
| `docs/controller-notes.md` | How the controller behaves, as observed |
| `docs/diagnosis-2026-12-02.md` | Investigation of a "cannot connect over USB" report |
| `docs/*.pdf` | PI datasheet |
| `windows/` | Brief and scripts for testing the controller from a Windows PC |
| `manifest.scm` | Guix environment for the tools |

## Setup on Linux

```
sudo cp udev/70-physik-instrumente.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=usb --attr-match=idVendor=1a72
```

The tools need Python 3 and pyusb. With Guix, prefix each command with
`guix shell -m manifest.scm --`.

## Tools

| Command | Purpose |
|---|---|
| `python3 tools/gcs_usb.py` | Run a diagnostic set of GCS queries over USB (Linux) |
| `python3 tools/gcs_tcp.py --search` | Find controllers on the network with PI's UDP search |
| `python3 tools/gcs_tcp.py HOST` | Run the same diagnostic set over Ethernet (any OS, standard library only) |
| `python3 tools/gcs_tcp.py HOST 'POS?' 'SVO?'` | Send specific queries; `gcs_usb.py` takes them the same way |
| `python3 tools/gcs_tcp.py HOST --allow-write 'SVO 1 1'` | Send a command that changes state |
| `python3 tools/link_soak.py [--tcp HOST]` | Soak-test the link with 2000 queries |
| `python3 tools/c884_snapshot.py DIR [--tcp HOST]` | Save the controller's state and parameters to `DIR` |
| `python3 tools/lan_find.py IFACE` | Find the controller on Ethernet when it has no IPv4 address |
| `python3 tools/c884_ftp.py HOST ls` | List the controller's anonymous FTP area |
| `python3 tools/c884_ftp.py HOST backup DIR` | Download its stored parameter and macro files |
| `python3 tools/arp_probe.py IFACE MAC CIDR...` | Look for a device with a static IP on another subnet, without root |

The GCS clients refuse anything that is not a query unless `--allow-write` is
given, so they cannot move an axis by accident. `ERR?` is a query but clears
the error code it reports.

For Ethernet, switch the controller on with the cable already attached: it
asks for its DHCP lease at power-on. It accepts one TCP connection at a time.

## Windows

Windows needs PI's USB driver, which comes only with PI's software. Without
it the controller shows up in Device Manager as `C-884` with a warning mark
(problem code 28). `windows/collect.ps1` gathers, read-only and without
administrator rights, what a Windows PC knows about the controller;
`windows/README.md` explains the scripts and how to read the result. Ethernet
needs no driver on any system.
