# pi-stage

Tools and notes for a Physik Instrumente (PI) C-884.4DC four-axis DC motor
controller and the stages it drives.

## Layout

| Path | Content |
|---|---|
| `tools/` | Python scripts for talking to and finding the controller |
| `udev/` | udev rule giving the `plugdev` group access to PI USB devices |
| `controller/` | Configuration backup and motion recordings of each controller, by serial number |
| `docs/controller-notes.md` | How the controller and its stages behave, as observed |
| `docs/diagnosis-2026-12-02.md` | Investigation of a "cannot connect over USB" report |
| `docs/diagnosis-2026-12-03.md` | Investigation of "none of the axes move": one stage jammed, two needing service |
| `docs/diagnosis-2026-12-04.md` | The same tests on a second set of stages: one working, one stiff, one with the same end stop |
| `docs/*.pdf` | PI documents: C-884 datasheet, M-5x1 stage manual, M-405 datasheet and technical note, M-403 manual |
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
| `python3 tools/axis_test.py AXIS step DISTANCE` | Move one axis a little and record motor output against encoder position (**moves the stage**; also `ref`, `move`, `pulse`) |
| `python3 tools/recording_stats.py [--bin WIDTH] FILE.csv...` | Summarise recordings saved by `axis_test.py`: motor output needed, and where along the travel |
| `python3 tools/link_soak.py [--tcp HOST]` | Soak-test the link with 2000 queries |
| `python3 tools/c884_snapshot.py DIR [--tcp HOST]` | Save the controller's state and parameters to `DIR` |
| `python3 tools/lan_find.py IFACE` | Find the controller on Ethernet when it has no IPv4 address |
| `python3 tools/c884_ftp.py HOST ls` | List the controller's anonymous FTP area |
| `python3 tools/c884_ftp.py HOST backup DIR` | Download its stored parameter and macro files |
| `python3 tools/arp_probe.py IFACE MAC CIDR...` | Look for a device with a static IP on another subnet, without root |

The GCS clients refuse anything that is not a query unless `--allow-write` is
given, so they cannot move an axis by accident. `ERR?` is a query but clears
the error code it reports.

`axis_test.py` is the exception: it exists to move a stage. Each run makes one
bounded motion, records it on the controller, prints a summary and switches
the servo off again. Examples:

```
python3 tools/axis_test.py 1 step 0.5                  # +0.5 mm, works unreferenced
python3 tools/axis_test.py 1 step -0.05 --velocity 0.005 --csv run.csv
python3 tools/axis_test.py 3 ref                       # reference move
python3 tools/axis_test.py 3 move 25                   # absolute, needs a reference
```

An axis that cannot follow ends with error -1024; the recorded motor output
shows how hard the controller was pushing when it gave up. The exit status is
then non-zero, so join commands with `&&`: a stage that has stalled against
something must not be sent further into it.

Keep the Z stages (M-405.CG) above 6 mm. Both stall against a stop near 4 to
5 mm with no limit signal, and can stay jammed there.

For Ethernet, switch the controller on with the cable already attached: it
asks for its DHCP lease at power-on. It accepts one TCP connection at a time.

## Windows

Windows needs PI's USB driver, which comes only with PI's software. Without
it the controller shows up in Device Manager as `C-884` with a warning mark
(problem code 28). `windows/collect.ps1` gathers, read-only and without
administrator rights, what a Windows PC knows about the controller;
`windows/README.md` explains the scripts and how to read the result. Ethernet
needs no driver on any system.
