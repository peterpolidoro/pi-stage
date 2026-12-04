# C-884.4DC working notes

What was learned about this controller by probing it, as opposed to what the
datasheet says. Everything here was observed on unit 120017558 on 2026-12-02
unless marked otherwise. The sections from "Motion" onwards are from
2026-12-03, with stages attached. What was added on 2026-12-04, with a second
set of the same stages, is dated.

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
    USB there means PI's driver plus PI's GCS DLL. The researcher reported on
    2026-12-03 that it works on Windows 11 with PI USB driver 3.0.0.7; that
    was not seen on the bench.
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
| 216 | The connected stage has driven into a limit switch | Pending after every power-on with no stages connected; also the reply to a closed-loop move while a limit input is active |
| 23 | Illegal axis or channel | After `SRG? 4 1` on the deactivated axis 4 |
| -1024 | Motion error: position error too large, servo is switched off automatically | The axis did not follow. The controller reports this code with the minus sign |
| 17 | Parameter out of range | `DRR?` on an empty record table |
| 21 | Axis has no brake | `BRA` on an axis whose parameter `0x1A` is 0 |
| 24 | Incorrect number of parameters | `DRL?` with more than four table IDs |
| 79 | Open-loop commands are not allowed when servo is on | `BRA` with the servo on |

## With no stage connected

The limit and reference inputs float and read as active, so the controller
believes every axis is on both limit switches:

- `SRG? <axis> 1` gives `0x7` for axes 1 and 2 and `0x5` for axis 3. Bits 0, 1
  and 2 are negative limit, reference switch and positive limit. The
  reference bit was seen to flip as Z crossed its reference switch; the limit
  bits have only been seen active with nothing connected.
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

Axes 1 and 2 hold the same stage type but differ in three stored values: the
P term, the I term and the reference velocity `0x50`, which is 10 mm/s on
axis 1 and 1 mm/s on axis 2 (0.3 mm/s on axis 3).

No macros are stored and there is no startup macro. RS-232 is set to
115200 baud.

## Motion

- Status register 1 (`SRG? <axis> 1`, and 16 bits per axis in `#4`): bit 12
  servo on, bit 13 moving, bit 14 reference move in progress, bit 15 on
  target. Seen as `0x9000` holding, `0x3000` moving, `0x7000` during `FRF`.
- "On target" only means the commanded trajectory has ended. The settling
  window is 0 counts on axes 1 to 3, so `ONT?` reads 1 with the axis hundreds
  of counts short and the output still at maximum.
- When the position error passes parameter `0x8` (0.2 mm on axes 1 and 2,
  2000 counts or 0.007 mm on axis 3) the servo switches off and `ERR?` gives
  -1024. A move shorter than that limit never trips it; the servo just pushes.
- With reference mode on (`RON 1`, the default) an unreferenced axis will not
  take `MOV` or `MVR`. `RON <axis> 0` then `POS <axis> <value>` allows moves
  without referencing. After that `FRF?` reads 1 and stays 1 when `RON` is
  set back, so the position is arbitrary until a real `FRF` or a power cycle.
- `FRF` picks its direction from the reference signal. It approaches the
  switch at the `VEL` velocity, backs off until the signal changes back,
  approaches again, stops at the edge and sets the position to parameter
  `0x16`. The back-off and the second approach run at parameter `0x50`
  (2026-12-04: 10, 1 and 0.3 mm/s on axes 1, 2 and 3, as stored). A stage
  that cannot follow `0x50` fails there with -1024; `SPA <axis> 0x50 <value>`
  lowers it in volatile memory.
- A failed `FRF` leaves the axis unreferenced (`FRF?` 0).
- The reference signal has hysteresis. On an M-511.DD it changed at 53.50 mm
  going positive and 53.24 mm going negative; on an M-405.CG at 25.00 and
  24.70 mm.
- `MOV` to 0 and to 102 mm was accepted and reached on a working M-511.DD
  without either limit input changing. So the inner limit switches lie
  outside the commandable range, and a closed-loop move cannot test them.
- Parameter `0x9` (maximum motor output, 32767 as stored) can be lowered
  with `SPA` to limit the force of a careful approach. At 16384 an M-511.DD
  cruises normally, but a start at 5 mm/s with the stored acceleration trips
  -1024. Parameter `0x8` can be widened the same way to make the servo push
  for longer before it gives up.
- `BRA?` reads 1 after power-on and 0 once a servo has been on, even with
  "has brake" (`0x1A`) at 0. With `0x1A` set to 1 the state follows the servo:
  0 while on, 1 when off. What pin 1 of the motor socket does was not
  measured.
- With a limit input active, `SMO` is accepted and `SMO?` reads the value
  back, but no PWM comes out. A closed-loop move is refused with error 216.
- An empty socket has both limits active. Setting "has no limit switches"
  (`0x32`) to 1 lets that axis put out PWM for measurement.
- A deactivated axis becomes active when its stage name (`0x3C`) is set to
  something other than `NOSTAGE`. Axis 4 was run as an M-511.DD by copying
  every differing parameter from axis 1 with `SPA`, scale and maxima first
  and the name last. Volatile; gone at power-off.
- `SPA` accepted all of this at command level 0.
- `POS?` reads a few counts, not zero, after power-on.

## Data recorder

- 8 tables of 8192 points. `RTR <n>` records every n-th servo cycle; the
  cycle is 100 µs (parameter `0xE000200`).
- `DRC <table> <axis> <option>` chooses what a table records. Options used:
  1 commanded position, 2 actual position, 3 position error, 73 motor output
  (±32767), 80 status register, 91 motor current. `HDR?` lists them all.
- `DRT 0 2 0` starts recording at the next command, whatever it is, so send
  nothing between it and the motion command.
- `DRL?` takes at most four table IDs (error 24 beyond that); with none it
  lists all eight. `DRR? <start> <count> <tables...>` accepted six. It
  returns a header of `#` lines ending in `# END_HEADER`, then one line per
  sample. Points already recorded can be read while recording continues.
- Option 80 gives the status register with the three switch bits inverted
  relative to `SRG?`.
- Option 91, motor current, read 16384 ± 100 on every axis whatever the motor
  was doing, including Z at stall. It carries no information on this unit.

## Motor socket and PWM

Measured on socket 1 with a logic analyzer, nothing else connected:

- Pin 3 carries the PWM magnitude: 24.414 kHz, duty equal to |output| / 32767
  up to 16384, and 95.2 % at 32767.
- Pin 11 carries the sign: high for positive output, low for negative.
- Pin 4 is +5 V, pin 10 ground. The signals are 5 V logic: intact at a 4.0 V
  threshold, low below 0.4 V.
- The motor power pins 2 and 9 were not measured.

Pin functions are from PI's M-5x1 manual. On an M-511.DD pins 2 and 9 are
"internal; must not be connected".

## Stages on this unit

| | M-511.DD (axes 1, 2) | M-405.CG (axis 3) |
|---|---|---|
| Drive | DC motor direct on a ballscrew, PWM amplifier in the stage | DC gear motor, driven from the controller |
| Screw pitch | 2 mm | 0.5 mm |
| Encoder | Optical linear, 0.1 µm | On the motor, 2048 counts per revolution, 69.12:1 gearhead |
| Power | External 24 V, 2 A maximum, M8 connector | From the controller |
| Limit switches | Inner pair to the controller; outer pair cut drive power inside the stage and are invisible to the controller | One pair, to the controller |
| Positive direction | Not determined | Towards the motor |
| Manual drive | 3 mm hex key through the front-face cap; clockwise moves the platform away from the motor cover | Knob |

The M-405.CG figures agree with the stored scale: 2048 × 69.12 / 0.5 =
283115.52 counts per mm = 7077888 / 25.

Motor output a working M-511.DD needs while cruising near mid-travel, in
percent of full output (Y of the second set, 2026-12-04):

| Velocity (mm/s) | 0.05 | 0.5 | 1 | 2 | 5 | 10 | 20 | 40 |
|---|---|---|---|---|---|---|---|---|
| Output (%) | 12 | 8 | 10–13 | 15–26 | 20–30 | 23–36 | 35–44 | 42–50 |

Starting a move takes 30 to 80 % for a few milliseconds. A stage that needs
several times these figures is dragging. At stall an M-511.DD draws about 3 A
from 24 V (first set). After minutes of running near full output a stiff
stage needed a tenth to a half more output for the same move, and less again
after a rest.

Both M-405.CG stages cruise at 0.4 mm/s on 33 to 37 % output. Both stall
against a stop 20 to 21 mm from the reference switch on the side away from
the motor, at 4.9 mm (first set) and 4.0 mm (second set), with the negative
limit input inactive. The resistance builds over 55 to 75 µm. The stage can
then be stuck: the second one did not come away under power in five
attempts. Keep an M-405.CG above 6 mm. A reference move to the negative
limit (`FNL`) would be expected to run into the stop; it was not tried. What
the stop is has not been established.

## Not yet verified

- An M-511.DD at its 50 mm/s maximum; 40 mm/s was run.
- The limit switches. No limit input has been seen active with a stage
  attached, on any of six stages.
- Z above 45 mm.
- Which way is positive on an M-511.DD.
- The motor power outputs on pins 2 and 9, and the brake output on pin 1.
- The PWM signals with a stage connected.
- RS-232.
- Ethernet without a DHCP server, such as a cable straight from a PC.
- How soon after power-on the controller answers on USB and on TCP. It was
  several times not yet on USB a few seconds after being switched on.
