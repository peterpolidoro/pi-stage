# Windows test of a PI C-884 controller — brief for the Windows-side agent

You are helping Peter Polidoro diagnose a motion controller. This brief was
written by the agent working with him on his Linux desktop, which cannot see
your machine. This shared folder is the only channel between us, and Peter is
at the bench with you.

## The problem

A researcher reports that they can no longer connect to a Physik Instrumente
(PI) C-884.4DC motor controller over USB from their Windows PC. Their PC is
not available. Peter has the controller on his bench and a Windows laptop, the
one you are running on, to test with.

## What is already known

From the Linux desktop the controller is healthy over USB: it enumerates,
answers every query, and passed 2000 query round trips without a failure. So
the suspicion is that the fault lies on the Windows side: cable, driver or
software. Your job is to find out what a Windows PC needs in order to talk to
this controller, and where the chain breaks if it does not.

| | |
|---|---|
| USB ID | `VID_1A72&PID_101C` (vendor is Physik Instrumente) |
| USB serial string | `120017558` |
| USB interface | Vendor-specific class, two bulk endpoints. Windows has no built-in driver for it. |
| `*IDN?` reply | `(c)2014 - 2019 Physik Instrumente (PI) GmbH & Co. KG, C-884.4DC, 120017558, 01.017` |
| Protocol | PI General Command Set (GCS) 2.0, ASCII |

On Windows the chain is: application (PIMikroMove, LabVIEW, MATLAB, Python)
→ PI GCS DLL (`PI_GCS2_DLL_x64.dll`) → PI's USB driver → controller. PI's
Python package says its direct-libusb path is not supported on Windows, so the
DLL and driver are required. Both normally come from PI's software installer.

No stages are connected to the controller. Because of that its red ERR light
may be on and `ERR?` may return 216 ("stage has driven into a limit switch").
That is expected on the bench and is not a fault.

`reference/` holds the Linux-side notes and results if you need more.

## Rules

- **Query-only.** Send only GCS commands that end in `?`. Do not send
  anything that moves an axis, changes a parameter or reboots the controller:
  no `MOV`, `MVR`, `SVO`, `FRF`, `GOH`, `SMO`, `STE`, `SPA`, `SEP`, `WPA`,
  `IFC`, `IFS`, `MAC START`, `RBT`. Do not start a firmware update.
- **Ask Peter before changing the laptop.** Installing or removing software
  or drivers, or changing system settings, needs his explicit go-ahead in your
  session. Phase 1 below needs none of that.
- **Do not replace the device's driver** with Zadig, WinUSB, libusbK or
  similar. That would change the thing being tested.
- If a step fails, the failure is the result. Record exactly what happened
  instead of working around it.

## Phase 1 — observe, change nothing

Ask Peter to plug the controller's USB cable straight into the laptop, not
through a hub, with the controller powered.

1. Run the collector from this folder:

   ```
   powershell -ExecutionPolicy Bypass -File .\collect.ps1
   ```

   It writes text files to `from-windows\raw\`. It was written on Linux and
   has not been run on Windows. If a section errors, fix the script here in
   place so the corrected version can be reused on the researcher's PC, and
   note what you changed.

2. Read the output and answer these:
   - Does Windows see `VID_1A72&PID_101C`? What are its status and problem
     code? (Code 28 means no driver is installed.)
   - Is a driver bound to it? Which provider, version and INF?
   - Is any PI software installed? Is there a `GCSTranslator` registry path,
     and does `PI_GCS2_DLL_x64.dll` exist there?
   - Do the setup log or event logs show a driver that failed to install or
     was blocked?

3. Write `from-windows\REPORT.md` (format below), then tell Peter that phase 1
   is done.

## Phase 2 — try to connect

What happens here depends on phase 1.

**If PI's software and driver are already installed**, run the layer-by-layer
connection test. It needs Python 3.12 or newer and PI's package; ask Peter
before installing either.

```
py -m pip install pipython
py pi_connect_test.py > from-windows\raw\20-pi-connect-test.txt 2>&1
```

It names the first layer that fails. It was also written on Linux, against the
PIPython 2.14 sources, and has not been run on Windows; fix it in place if it
has a bug. If PIMikroMove or PITerminal is installed, also try connecting with
it and record what it shows.

**If PI's software is not installed**, that is already a useful result: it
shows a Windows PC cannot use this controller out of the box. Report it and
ask Peter whether to install PI's software. He will need to supply or approve
the installer; it comes on the CD shipped with the controller or from PI's
website. If he agrees:

1. Run `collect.ps1 -OutDir from-windows\raw-before-install` first.
2. Install, noting the exact installer name and version and anything the
   installer says about drivers.
3. Run `collect.ps1 -OutDir from-windows\raw-after-install`.
4. Run `pi_connect_test.py` as above.

**If it connects**, check that the `*IDN?` reply matches the table above and
that the link test reports zero failures. Then ask Peter to unplug and replug
the cable, and to try a different USB port, and run the test again each time.

## What to send back

`from-windows\REPORT.md`, with the conclusion first:

1. A status line: `in progress`, `waiting for Peter`, or `done`.
2. One paragraph: can this laptop talk to the controller, and if not, which
   layer fails.
3. The answers to the phase 1 questions, each with the file in
   `from-windows\raw\` that supports it.
4. What you installed or changed on the laptop, if anything.
5. Anything unexpected.

Keep raw command output in `from-windows\raw\` rather than pasting it into the
report.

If you need something from the Linux side, write it as
`messages\NN-windows.md` (01, 02, ...) and ask Peter to pass on that there is
a message. Replies will appear as `messages\NN-linux.md`.

## Files here

| File | Purpose |
|---|---|
| `README.md` | This brief |
| `collect.ps1` | Read-only collector for phase 1 |
| `pi_connect_test.py` | Layer-by-layer connection test through PI's stack |
| `reference/` | Notes and results from the Linux side |
| `from-windows/` | Your output |
| `messages/` | Questions and answers between the two agents |
