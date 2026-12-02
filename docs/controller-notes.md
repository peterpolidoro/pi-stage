# C-884.4DC working notes

What was learned about this controller by probing it, as opposed to what the
datasheet says. Everything here was observed on unit 120017558 on 2026-12-02
unless marked otherwise.

## Identity

| | |
|---|---|
| `*IDN?` | `(c)2014 - 2019 Physik Instrumente (PI) GmbH & Co. KG, C-884.4DC, 120017558, 01.017` |
| Firmware (`VER?`) | ARM V01.017, DSP V0027, FPGA V0117 |
| GCS syntax (`CSV?`) | 2.0 |
| USB | `1a72:101c`, product string `C-884`, serial string `120017558` |
| Ethernet MAC | `80:1F:12:6F:87:41` |

## USB

- Full speed (12 Mbit/s), self powered, one vendor-specific interface with two
  bulk endpoints: `0x01` OUT and `0x81` IN, 64-byte packets.
- GCS ASCII goes straight over those endpoints, with no framing: write the
  command plus LF, read the reply. `tools/gcs_usb.py` does exactly this.
- Because the interface class is vendor specific, no operating system binds a
  driver to it by itself.
  - Linux: libusb is enough once the device node is writable. Install
    `udev/70-physik-instrumente.rules`.
  - Windows: a driver from PI's software has to be installed first. Without
    it, Windows 11 lists the controller as `C-884` with problem code 28 (no
    driver) and nothing can open it. Windows Update does not supply the
    driver. PIPython's libusb path is not supported on Windows either, so
    USB there means PI's driver plus PI's GCS DLL.
- A round trip takes about 1 ms.

## GCS behaviour worth knowing

- Every reply line ends in LF. In a multi-line reply all lines but the last end
  in space + LF, so a bare LF marks the end of the reply.
- Single-byte commands are sent as one raw byte with no terminator:

  | Command | Byte | Reply seen | Meaning |
  |---|---|---|---|
  | `#4` | `0x04` | `0x000700070005` | Status register, 16 bits per axis |
  | `#5` | `0x05` | `0` | Motion status bitmask |
  | `#7` | `0x07` | byte `0xB1` + LF | Controller ready (`0xB0` would be busy) |
  | `#8` | `0x08` | `0` | Macro running? |
  | `#24` | `0x18` | not sent | Stop all axes |

- `ERR?` returns the pending error code and clears it. The red ERR LED was lit
  while a code was pending.
- A query that fails returns nothing at all; the reason is in `ERR?`.
- Axis 4 is configured as `NOSTAGE`. It appears in `SAI? ALL` but not in
  `SAI?`, `POS?` and the like, and addressing it gives error 23.
- `TIM?` (firmware timer, nominally milliseconds) advances at exactly half real
  time: 10.00 s per 20.00 s. Unknown whether that is normal for this firmware.
  Do not use it as a clock.
- Commands that write non-volatile memory (`SEP`, `WPA`, `IFS`) take a
  password argument. None was sent during this work.
- `HPA?` lists every parameter with its meaning; a copy is in
  `controller/C-884.4DC_SN120017558/gcs/HPA.txt`.

Error codes met so far (texts from the controller's on-board PIPython):

| Code | Text | When |
|---|---|---|
| 216 | The connected stage has driven into a limit switch | Pending after every power-on with no stages connected |
| 23 | Illegal axis or channel | After `SRG? 4 1` on the deactivated axis 4 |

## With no stage connected

The limit and reference inputs float and read as active, so the controller
believes every axis is on both limit switches:

- `SRG? <axis> 1` gives `0x7` for axes 1 and 2 and `0x5` for axis 3. Bits 0, 1
  and 2 are taken to be negative limit, reference switch and positive limit;
  that is PI's usual layout and fits what was seen, but it was not checked
  against the manual.
- Error 216 is pending after power-on, so the ERR LED is red.
- Analog inputs read about 0.68 V.

This is a property of the bench setup, not a fault.

## Front-panel LEDs

Seen on the bench about 25 minutes after power-on, with error 216 pending:
PWR green, STA green, ERR red, MAC dark. Interpretation, from PI's general
conventions rather than this controller's manual: PWR is supply power, STA is
firmware running, ERR is an error code waiting to be read, MAC is a macro
running.

## Ethernet

- GCS is served on TCP port 50000, IPv4 only, one connection at a time
  (`IPMAXCONN=1`). It behaves exactly as over USB, at about 1 ms per round
  trip, and needs nothing from PI on the PC: `tools/gcs_tcp.py` uses a plain
  socket, and PIPython's `PISocket` gateway works as well.
- `IPSTART=1`, which in PI's convention means "get the address by DHCP".
- The controller appears to ask for a lease only when it starts. Powered on
  with the Ethernet cable attached it took one at once; on an earlier boot it
  sat for over half an hour with `IPADR=0.0.0.0` on the same network. So
  attach the cable before switching on.
- The stored fallback address and mask (`IFS?`) are blank, so without a DHCP
  server it will probably have no IPv4 address at all.
- PI's search for controllers is a UDP broadcast of the two bytes `PI` to port
  50000. The controller answers from its own port 50000 with
  `C-884.4DC SN 120017558[1] -- listening on port 50000 --`.
  `tools/gcs_tcp.py --search` does this.
- The controller always has an IPv6 link-local address derived from its MAC
  (`fe80::821f:12ff:fe6f:8741`), even with no IPv4 address. `tools/lan_find.py`
  finds it that way.
- Its embedded Linux also runs:

  | Port | Service | Notes |
  |---|---|---|
  | 21 | Pure-FTPd | Anonymous login works; see `tools/c884_ftp.py` for the layout |
  | 22 | OpenSSH 7.3 | Credentials unknown, not tried |
  | 23 | telnet | Prompt `C884 login:`; credentials unknown, not tried |

- There is no real-time clock. The Linux clock starts at 1970-01-01 00:00 on
  every power-on, so file times on the FTP server are "time since boot". The
  FTP greeting shows the current value. `parameter.ini` is stamped
  1970-09-19, meaning it was last saved after 261 days of continuous running.
- The motion firmware starts 32 to 34 s after the Linux boot, and rewrites
  `axis_name.par` and `com_parameter.par` as it does.

## Configuration of this unit

| Axis | Stage | P / I / D | Counts per mm | Travel (mm) | Velocity (mm/s) | Max motor output |
|---|---|---|---|---|---|---|
| 1 | M-511.DD | 100 / 85 / 150 | 10000 | 102 | 2 (max 50) | 24 V |
| 2 | M-511.DD | 75 / 50 / 150 | 10000 | 102 | 2 (max 50) | 24 V |
| 3 | M-405.CG | 150 / 240 / 120 | 7077888 / 25 | 50 | 0.4 (max 0.6) | 15 V |
| 4 | NOSTAGE | — | — | — | — | — |

No macros are stored and there is no startup macro. RS-232 is set to
115200 baud.

## Not yet verified

- Anything involving motion, motor outputs or encoder inputs.
- RS-232.
- Ethernet without a DHCP server, such as a cable straight from a PC.
- USB on Windows with PI's driver installed.
- How soon after power-on the controller answers on USB and on TCP.
