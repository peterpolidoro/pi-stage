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
| `python3 tools/gcs_usb.py` | Run a diagnostic set of GCS queries over USB |
| `python3 tools/gcs_usb.py 'POS?' 'SVO?'` | Send specific queries |
| `python3 tools/gcs_usb.py --allow-write 'SVO 1 1'` | Send a command that changes state |
| `python3 tools/usb_soak.py` | Soak-test the USB link with 2000 queries |
| `python3 tools/c884_snapshot.py DIR` | Save the controller's state and parameters to `DIR` |
| `python3 tools/lan_find.py IFACE` | Find the controller on Ethernet, even with no IPv4 address |
| `python3 tools/c884_ftp.py HOST ls` | List the controller's anonymous FTP area |
| `python3 tools/c884_ftp.py HOST backup DIR` | Download its stored parameter and macro files |
| `python3 tools/arp_probe.py IFACE MAC CIDR...` | Look for a device with a static IP on another subnet, without root |

`gcs_usb.py` refuses anything that is not a query unless `--allow-write` is
given, so it cannot move an axis by accident. `ERR?` is a query but clears the
error code it reports.
