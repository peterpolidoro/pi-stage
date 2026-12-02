# Diagnosis, 2026-12-02: "cannot connect over USB"

## Report

A researcher can no longer connect to a C-884.4DC (serial 120017558) over USB.
Their computer is assumed to run Windows; what software they use is not known.

## Bench setup

Controller on the bench with its 24 V supply, no stages connected, Ethernet to
the bench LAN (which has a DHCP server), and later a mini-USB cable to a Linux
desktop.

## Conclusion so far

Over USB the controller works. From Linux it enumerates, answers every GCS
query and holds a sane configuration. The cause of the researcher's problem is
therefore more likely on their side (cable, Windows driver, software) than in
the controller. That has not been tested yet; a Windows laptop test is next.

One real fault was found, on Ethernet: the controller does not get an IPv4
address, so it cannot be reached over TCP/IP.

## Findings

### USB works

- Enumerates as `1a72:101c`, product `C-884`, serial `120017558`.
- `*IDN?`, `VER?` and about 60 other queries answer correctly; `#7` reports
  ready.
- Soak test: 2000 query round trips, zero failures, median 1.1 ms, maximum
  1.9 ms. Eight 6 kB replies came back byte-identical. The device never
  re-enumerated.
- This was through a chain of USB hubs, with the cable found on the bench.

### Configuration is intact

- Parameters in volatile memory match non-volatile memory, except one
  notch-filter value on the unused axis 4.
- `parameter.ini` on the controller's flash is well formed and agrees with what
  the firmware reports: axes 1 and 2 are M-511.DD, axis 3 is M-405.CG, axis 4
  is NOSTAGE.
- No macros, no startup macro.

### The red ERR LED was error 216

- The pending code was 216, "the connected stage has driven into a limit
  switch". With no stages connected the limit inputs float and read as active,
  so this is expected on the bench.
- Reading it cleared it, and it stayed at 0. Whether the LED went dark was not
  confirmed by eye.

### Ethernet: no IPv4 address

- `IFC?` reports `IPSTART=1` (DHCP) and `IPADR=0.0.0.0:50000`.
- `IFS?` shows the stored fallback address and mask are blank.
- The controller was up for over half an hour with a working link (it answers
  on IPv6) on a LAN whose DHCP server was handing out leases, and never took
  one.
- It did not answer ARP anywhere in 192.168.0.0/16 or 169.254.0.0/16.
- Cause unknown. Either the cable was plugged in after power-on and the
  firmware only tries DHCP at startup, or its DHCP client is failing.

### Ruled out

- A slow or late firmware start. The firmware timer suggested the firmware came
  up 17 minutes after boot, but `TIM?` runs at half real time; corrected, the
  firmware started 32 s after the Linux boot.

## Open items

1. Windows laptop test: does Windows see the controller, is a driver bound, and
   can PI's software stack connect? The brief and scripts are in `windows/`.
   A copy, with these notes as reference, is in `pi-c884-handoff/` on the
   file share that the desktop and the laptop both mount; results come back in
   its `from-windows/` folder.
2. DHCP: reboot the controller (`RBT`, or power cycle) with the Ethernet cable
   already attached, then read `IFC?`. If it takes a lease, GCS over TCP and
   PI's UDP search can be checked too.
3. Confirm the ERR LED is dark now that error 216 has been read.
4. Run `tools/c884_snapshot.py` for a complete raw snapshot. The cable was
   moved before that could happen. `tools/gcs_usb.py`, `tools/usb_soak.py` and
   `tools/c884_snapshot.py` were tidied after their last run against the
   controller and have only been compiled and unit-checked since.
5. Not tested at all: motion, motor outputs, encoder inputs, RS-232, and how
   soon after power-on USB starts answering.

## Things to check on the researcher's side

Guesses, in rough order of likelihood:

1. The mini-USB cable, or a hub or port in the path.
2. PI's USB driver missing or no longer loading on their PC, for example after
   a Windows update or a move to a new computer. The controller is a
   vendor-specific USB device and Windows has no built-in driver for it.
3. Another program already holding the connection.
4. A stage sitting on a limit switch would raise error 216 and light the ERR
   LED, but should not prevent connecting.
