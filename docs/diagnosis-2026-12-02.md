# Diagnosis, 2026-12-02: "cannot connect over USB"

## Report

A researcher can no longer connect to a C-884.4DC (serial 120017558) over USB.
Their computer is assumed to run Windows; what software they use is not known.
Their PC has not been examined.

## Bench setup

Controller on the bench with its 24 V supply and no stages connected. Ethernet
to the bench LAN, which has a DHCP server. A mini-USB cable first to a Linux
desktop, then to a Windows 11 laptop that had never had PI software on it. An
agent on each machine did the testing; the Windows side reported through a
shared folder.

## Conclusion so far

The controller is healthy. It works over USB from Linux and over Ethernet from
both Linux and Windows, and its stored configuration is intact.

A Windows PC cannot use it over USB without PI's driver, and nothing supplies
that driver automatically. On the test laptop the controller enumerates and
then stops at "no driver installed".

So the most likely cause of the researcher's problem is on their PC: PI's USB
driver missing or no longer loading. That is an inference from the bench, not
a finding about their PC. One run of `windows/collect.ps1` there would settle
it.

Ethernet is a working route that needs no driver, provided the controller is
switched on with the Ethernet cable already attached.

## Findings

### USB works from Linux

- Enumerates as `1a72:101c`, product `C-884`, serial `120017558`.
- `*IDN?`, `VER?` and about 60 other queries answer correctly; `#7` reports
  ready.
- Soak test: 2000 query round trips, zero failures, median 1.1 ms, maximum
  1.9 ms. Eight 6 kB replies came back byte-identical. The device never
  re-enumerated.
- This was through a chain of USB hubs, with a cable found on the bench.

### Windows sees the controller but has no driver for it

Reported by the Windows-side agent. Its raw output stays in the shared folder
and is not copied here, because it describes the laptop and the institute's
PC configuration.

- Windows 11, no PI software installed.
- The controller appears as `USB\VID_1A72&PID_101C\120017558`, named `C-884`,
  through a dock two hubs deep. So the cable and the controller's USB side
  work on Windows too.
- Status `Error`, problem code 28 (`CM_PROB_FAILED_INSTALL`), no driver bound.
- Windows looked for a driver and logged that none matched. Windows Update
  offered 52 driver updates for the laptop and none for this device. The
  Microsoft Update Catalog lists nothing for `VID_1A72`.
- PI's Python package stops at the missing GCS DLL, and its direct-libusb path
  is not supported on Windows.
- On this institute's PCs driver updates come from a managed server, so PI's
  driver will not arrive unasked. An endpoint-security filter driver sits on
  every USB device. It did not stop the controller from enumerating; whether it
  could block it once a driver is bound is not known.
- Not done: installing PI's software and connecting through it. Getting the
  installer means asking PI by email, and the laptop account is not an
  administrator.

### Ethernet works once the controller has an address

- After the first power-on of the day the controller had no IPv4 address:
  `IFC?` reported `IPSTART=1` (DHCP) and `IPADR=0.0.0.0:50000`, for over half
  an hour, on a LAN that was handing out leases. It answered only on IPv6.
- After a power cycle with the Ethernet cable attached it took a DHCP lease
  straight away.
- The working explanation is that the firmware asks for a lease only when it
  starts. Whether the cable was attached before the first power-on was not
  recorded, so this rests on one power cycle.
- `IFS?` shows the stored fallback address and mask are blank. Without a DHCP
  server, for example on a cable straight from a PC, the controller would
  probably have no address. Not tested.
- GCS over TCP port 50000 then worked from Windows with nothing from PI
  installed, through a plain socket and through PIPython's TCP gateway: every
  query answered, 2500 round trips without a failure.
- The same from Linux with `tools/gcs_tcp.py`: 2000 round trips, zero
  failures, median 1.3 ms.
- PI's UDP search works: a broadcast of `PI` to UDP port 50000 is answered
  with `C-884.4DC SN 120017558[1] -- listening on port 50000 --`.

### Configuration is intact

- Parameters in volatile memory match non-volatile memory, except one
  notch-filter value on the unused axis 4.
- `parameter.ini` on the controller's flash is well formed and agrees with what
  the firmware reports: axes 1 and 2 are M-511.DD, axis 3 is M-405.CG, axis 4
  is NOSTAGE.
- No macros, no startup macro.
- A full snapshot taken over TCP after the power cycle matches the dumps taken
  over USB before it.

### The red ERR LED is error 216

- The pending code after each power-on was 216, "the connected stage has
  driven into a limit switch". With no stages connected the limit inputs float
  and read as active, so this is expected on the bench.
- Reading it clears it, and it stays at 0. Whether the LED goes dark was not
  confirmed by eye.

### Ruled out

- A slow or late firmware start. The firmware timer suggested the firmware came
  up 17 minutes after boot, but `TIM?` runs at half real time; corrected, the
  firmware started 32 s after the Linux boot.

## Open items

1. The researcher's PC. Run `windows/collect.ps1` on it with the controller
   plugged in; `windows/README.md` says how to read the result. Ask what
   changed before it stopped working (new PC, Windows upgrade, different cable
   or port), which program they connect with, and the exact error text.
2. PI's software on the test laptop, to check the complete USB path on
   Windows 11. Needs the installer from PI and an administrator.
3. Was the Ethernet cable attached before the first power-on of the day? If it
   was, the missing lease needs another explanation.
4. Confirm by eye that the ERR LED goes dark once error 216 has been read.
5. `tools/gcs_usb.py` was restructured after its last run against the
   controller, when the USB cable had already moved to the laptop. The shared
   code is exercised by the TCP client, but the USB path itself should be run
   once more.
6. Not tested at all: motion, motor outputs, encoder inputs, RS-232, Ethernet
   without a DHCP server, and how soon after power-on the controller answers.

## Things to check on the researcher's side

Guesses, in rough order of likelihood:

1. PI's USB driver missing or refused by Windows. Missing would follow a new
   or reinstalled PC. Refused would follow a Windows upgrade that no longer
   loads an old driver. An unofficial driver listing on the web names PI
   drivers for this USB ID dated 2007 and 2017; that was not verified.
2. The mini-USB cable, or a hub or port in the path.
3. Another program already holding the connection.
4. Endpoint-security USB device control blocking the device.
5. A stage sitting on a limit switch would raise error 216 and light the ERR
   LED, but should not prevent connecting.

Until that is sorted out, the researcher can connect over Ethernet: put the
controller on a network with a DHCP server, switch it on with the cable
attached, and connect by TCP/IP to port 50000.
