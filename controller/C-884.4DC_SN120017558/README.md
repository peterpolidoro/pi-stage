# C-884.4DC, serial 120017558 — configuration backup and recordings

The configuration backup (`ftp/`, `gcs/`) was captured 2026-12-02 with no
stages connected.

## `ftp/parameter/`

Files downloaded unchanged from the controller's anonymous FTP area
(`/C884/parameter/`) with `tools/c884_ftp.py HOST backup`. `/C884/macros/` was
empty.

| File | Content |
|---|---|
| `parameter.ini` | Stored axis parameters, one section per axis (`[0]`–`[3]` are axes 1–4). Keys are decimal GCS parameter IDs. |
| `com_parameter.par` | RS-232 baud rate (115200) and maximum TCP connections (1). |
| `axis_name.par` | Axis identifiers (1–4). |
| `axis_config.joy`, `10x.scl` | Joystick (HID) axis assignment and lookup tables. The four `.scl` files are identical. |
| `macdef.par`, `table_config.joy` | Empty: no startup macro, no custom HID tables. |

## `gcs/`

Raw replies to 49 GCS queries, one file per query, written by
`tools/c884_snapshot.py` over TCP. The ones most worth having:

| File | Query | Content |
|---|---|---|
| `HLP.txt` | `HLP?` | Every command this firmware accepts, with its syntax. |
| `HPA.txt` | `HPA?` | Every parameter the firmware knows, with type and meaning. |
| `SPA.txt` | `SPA?` | Parameter values in volatile memory (in use). |
| `SEP.txt` | `SEP?` | Parameter values in non-volatile memory (power-on defaults). |
| `IFC.txt`, `IFS.txt` | `IFC?`, `IFS?` | Interface settings in use and stored. |
| `IDN.txt`, `VER.txt` | `*IDN?`, `VER?` | Identity and firmware versions. |

`SPA.txt` and `SEP.txt` differ in one line only: parameter `0x95` (notch
filter edge) on the unused axis 4.

`IFC.txt` holds the address the controller had from DHCP at the time, which
can change. `ERR.txt` holds 0 because the pending error had already been read.

The parameter values are the same as in dumps taken over USB earlier that day,
before a power cycle.

## `motion-2026-12-03/`

Recordings of the motion tests made on 2026-12-03 with the three stages
attached, and logic analyzer captures of the motor socket's PWM pins. Its own
`README.md` explains the file names; `docs/diagnosis-2026-12-03.md` says what
they show. About 26 MB.

## `motion-2026-12-04/`

Recordings of the motion tests made on 2026-12-04 with a second set of the
same three stages attached. Its own `README.md` explains the file names;
`docs/diagnosis-2026-12-04.md` says what they show. About 25 MB.
