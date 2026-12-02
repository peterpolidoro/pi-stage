# C-884.4DC, serial 120017558 — configuration backup

Captured 2026-12-02 with no stages connected.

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

Replies to GCS queries over USB:

| File | Query | Content |
|---|---|---|
| `HPA.txt` | `HPA?` | Every parameter the firmware knows, with type and meaning. |
| `SPA.txt` | `SPA?` | Parameter values in volatile memory (in use). |
| `SEP.txt` | `SEP?` | Parameter values in non-volatile memory (power-on defaults). |

`SPA.txt` and `SEP.txt` differ in one line only: parameter `0x95` (notch
filter edge) on the unused axis 4.

These three files were saved during the first diagnostic session and have had
leading and trailing whitespace stripped from each line. Running
`tools/c884_snapshot.py controller/C-884.4DC_SN120017558/gcs` replaces them
with raw replies and adds the rest of the query set (`HLP?`, `IFC?`, ...).
