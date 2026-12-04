# Diagnosis, 2026-12-03: "none of the axes move"

> **Follow-up, 2026-12-04.** A second set of the same stages was tested; see
> `diagnosis-2026-12-04.md`. Its Z stage has the same stop, at 4.0 mm, so the
> stop described below is not peculiar to this stage. Its Y stage works and
> gives the figures for a healthy M-511.DD. Its X stage shows that hard
> running alone raises the motor output needed, so the drag "returning within
> minutes" below may be partly that.

## Report

After the USB connection was restored (Windows 11, PI USB driver 3.0.0.7), the
researcher reported that the controller answered queries but none of the three
axes would move. Test runs failed on all three, with error -1024 on axes 2
and 3.

## Bench setup

C-884.4DC (serial 120017558) on USB to a Linux desktop, Ethernet attached.
Three stages, labelled as the controller is configured:

| Axis | Stage | Drive | Stage power |
|---|---|---|---|
| 1 (X) | M-511.DD | DC motor on a 2 mm ballscrew, amplifier inside the stage, linear encoder | PI C-662.PS, 24 V, 2 A |
| 2 (Y) | M-511.DD | same | PI C-662.PS, 24 V, 2 A |
| 3 (Z) | M-405.CG | DC gear motor on a 0.5 mm leadscrew, driven by the controller, motor encoder | none |

Later in the day X ran from a bench supply with a current readout, and a
Kingst LA5032 logic analyzer was put on the controller's motor socket 1.

Every motion was run with `tools/axis_test.py`, which records commanded
position, encoder position and motor output on the controller during the move.

## Conclusion

The controller is healthy. The faults are mechanical and in the stages.

- **Z works again.** It was jammed against a stop near its negative end. Freed
  with its manual knob, it references and runs normally between 5 and 25 mm.
  It meets a stop at 4.9 mm where its limit switch does not trigger, and the
  upper half of its travel was not tested.
- **X and Y need service.** Their motors, amplifiers and encoders work, but
  the mechanics drag so hard that the motor needs most of its force to crawl.
  X drew almost 3 A at 24 V and moved at 0.02 mm/s; the stage is rated for
  50 mm/s. The drag falls where the screw has just been exercised and returns
  within minutes. That points to degraded lubricant. It is an inference from
  the measurements; nobody has looked inside a stage.
- **PI's 2 A supplies are the specified ones.** They only looked inadequate
  because the stages were asking for stall current.

Error -1024 is the controller's "position error too large, servo switched off
automatically". It is what any axis reports when it cannot follow.

## Findings

### The controller is healthy

- Configuration unchanged: volatile and stored parameters match the backup of
  2026-12-02.
- On every axis the servo loop drove the output to its limit when the stage
  did not follow, and the encoder counted in the commanded direction.
- Limit and reference inputs change from "all active" with nothing connected
  to "inactive" with a stage attached.
- PWM on socket 1, measured with the logic analyzer and the socket otherwise
  empty: 24.4 kHz on pin 3 with duty proportional to the commanded output
  (3.1 %, 25.0 %, 50.0 % and 95.2 % for 1000, 8192, 16384 and 32767), pin 11
  high for positive and low for negative. Pulses intact at a 4.0 V threshold,
  lows below 0.4 V. This says nothing about the signals under load.
- With both limit inputs active the controller puts out no PWM in open loop
  and refuses a closed-loop move with error 216.
- The X stage behaved the same on socket 4, configured as an M-511.DD in
  volatile memory, as on socket 1.

### Z was jammed and now works

As found, the Z motor turned about one motor revolution either way (+1982 and
-2180 counts of 2048 per revolution), stalled at full output and sprang back
when released. Holding a static deflection took 5 % of full output at 0.28
revolutions and 89 % at 0.83. That is a gearhead winding up against a
leadscrew that does not turn.

The knob on the stage was stuck at first and then turned. After that:

- ±0.05 mm steps completed with at most 45 % output.
- The reference move travelled 17.7 mm and found the reference switch.
- Travel between 5 and 25 mm is smooth at a steady 33 % output at 0.4 mm/s.
- Moving negative, resistance starts at 4.95 mm and the motor stalls at
  4.88 mm with error -1024. The negative limit switch does not trigger. The
  resistance builds over about 55 µm, so the stop is somewhat compliant.
- Leaving that spot failed on the first attempt (-1024) and worked on the
  second.

PI's technical note M406T0001 says positive motion on an M-405 is towards the
motor, so this stop is at the end away from the motor. Nominal travel runs to
0 mm. Either something external is in the way or the stage's own end stop is
ahead of its limit switch. This is very likely where it was jammed.

### X and Y: the motors work, the mechanics drag

As found, with PI's supplies:

| Test | Result |
|---|---|
| X, 0.5 mm step, positive | 2 counts (0.2 µm), -1024 after 0.1 s at full output |
| X, 0.5 mm step, negative | 116 counts, -1024 |
| Y, 0.5 mm step, positive | 97 counts, -1024 |
| X, same step, stage supply unplugged | 0 counts |
| X, 0.1 mm at 0.05 mm/s | full output throughout, crept at 0.07 falling to 0.015 mm/s |
| Y, three identical positive steps | 98, 74, 55 counts |
| Y, one negative step after those | back 207 counts in 15 ms, stopping where it started |

X could not be pushed by hand with its supply unplugged. Both platforms
appeared to be at or near an end of travel. They were moved towards mid-travel with a 3 mm
hex key through the drive-screw access, as PI's manual describes. Nothing
changed: at mid-travel two seconds of full output moved X by 36 counts and Y
by 15.

With X on a bench supply:

- A 0.18 mm move at 0.02 mm/s ran at 55 to 100 % output and fell behind. The
  supply showed almost 3 A.
- At 0.005 mm/s X followed cleanly at about 50 % output.
- Four passes over the same 0.1 mm at 0.01 mm/s (2 A limit): the first
  positive pass into fresh ground saturated; the next three took 64, 59 and
  56 %. Negative passes took 57, 56, 54 and 51 %.

After the screws were run back and forth with a cordless impact driver, twice:

| X, output needed | Before | After first round | After second round |
|---|---|---|---|
| 0.005 mm/s | 46–56 % | 38–43 % | 25–28 % |
| 0.05 mm/s | saturated (already at 0.02 mm/s) | 48–54 % | 35–44 % |
| 0.2 mm/s | not possible | 56–61 % | 35–37 % |
| 1 mm/s | not possible | saturates, -1024 one way | 53–66 % |

Y improved from about 0.001 mm/s at full output to following 0.005 mm/s at
36–50 %, and still saturated at about 0.02 mm/s. Y was presumably on its PI
supply throughout; that was not confirmed.

The improvement did not last. Times are from the recordings:

| Time | X |
|---|---|
| 10:59–11:01 | Tests at rising speed over one 2 mm stretch, ending with 1 mm/s at 53–66 % |
| 11:02:06 | Reference move at 2 mm/s: 45–70 % across that same 2 mm, then 100 % and -1024 just beyond it |
| 11:02:31 | Again at 0.5 mm/s: -1024 after 0.5 mm |
| 11:03:15 | 0.05 mm/s through the same ground: 70–100 %, 0.03 mm/s at full output, -1024 after 1.3 mm |
| 11:04:06 | Back on the stretch that ran at 2 mm/s two minutes earlier: saturates at 0.2 mm/s, creeps at 0.02 mm/s |

So the easy stretch was the one the tests themselves had just exercised, the
ground beyond it was stiff although the driver had been over it minutes
before, and the easy stretch stiffened again within about two minutes.

What this supports:

- The amplifier and motor deliver force: 3 A at 24 V is this motor near stall.
- The resistance is in the mechanics, rises with speed, and depends on how
  recently that part of the screw was worked.
- Degraded lubricant fits all of it, including the early tests: small creep
  that diminishes with each push and partly springs back.

What is not settled:

- Nobody has inspected the lubricant or felt the screw's resistance and
  reported it.
- The last measurement (11:04:06) followed about a minute of near-stall
  running, so reduced output from a hot amplifier cannot be excluded for that
  one point. A run from cold would settle it; the controller had been
  switched off before one could be made. The stiffness itself was
  established with everything cold earlier in the day.
- Y was never tried on the bench supply.

### PI's stage supplies

Both read 24 V unloaded. PI's manual specifies "24 V DC with a maximum of 2.0
ampere" for these stages, which is what the C-662.PS provides. X moved about
ten times further per second on the bench supply than on its PI supply. That
fits a 2 A supply unable to hold 24 V at the stall current the stage was
demanding, but the PI supply's voltage under load was not measured, and the
screw had been turned by hand between the two runs. With a stage in good
order the supply would not see that load.

### What PI's manuals say

Copies are in `docs/`.

M-5x1 manual (MP113E, 2023, written for the current M-5x1.DD1/.DD2):

- Two limit switches at each end. The inner ones go to the controller. The
  outer ones, about 5.3 mm further out, have "no connection to the
  controller"; triggering one "interrupts the power supply to the drive via a
  relay", and the platform "cannot be moved away from the limit switch by
  command but must be moved manually".
- Moving the platform by hand (section 8.3): stage disconnected from supply
  and controller, remove the drive-screw access cap on the front face, 3 mm
  hex key. Clockwise moves the platform away from the motor cover. The screw
  pitch is 2 mm.
- No transport lock is described.
- A "maintenance run" over the full travel redistributes lubricant after 500
  operating hours or a year. For relubrication: contact PI service. The
  lubricant is not named.
- Do not open the stage: the linear encoder contains a laser, and "removing
  caps and screws could lead to contamination and failure".
- Pins 3 and 11 of the 15-pin connector carry PWM magnitude and sign; the M8
  power connector has ground on pins 1 and 2 and 24 V on pins 3 and 4.

M-405: no manual was found. The datasheet gives a 2048-count encoder, a
69.12:1 gearhead, a 0.5 mm leadscrew and a manual knob. The manual of the
related M-403 says a stage that has run into its hard stop can be cranked out
by hand.

### Ruled out, in the order tried

| Idea | Test | Result |
|---|---|---|
| Wrong parameters | Compared with the 2026-12-02 backup; labels read | Unchanged; stages match |
| Stage supplies absent | Unplugged X's supply and repeated the step | Motion went from 116 counts to 0, so the supply was contributing |
| Brake not released | `BRA` is refused (error 21, axis has no brake); set "has brake" in volatile memory and repeated | No change; plain M-511.DD has no brake |
| Platforms held at the outer limit switches | Moved both to mid-travel by hand | No change. Whether they had been in the outer zone cannot be told afterwards |
| A bad controller channel | X on socket 4 | Same failure |
| Bad PWM from the controller | Logic analyzer on socket 1 | Signals correct |
| Dead amplifier in the stage | Bench supply with current readout | Almost 3 A drawn; the motor pushes |
| Undersized supplies | PI's manual | 2 A is the specified rating |

## Open items

1. Z: what it meets at 4.9 mm, and why the negative limit switch does not
   trigger there. Until that is known, keep Z above about 6 mm.
2. Z: travel from 25 to 50 mm and both limit switches are untested.
3. X and Y: no reference move has completed, and their limit switches have
   not been exercised.
4. X: one run from cold, to confirm the stiffness with a cool amplifier.
5. Y on the bench supply.
6. How all three stages came to be at their ends. The controller enforces its
   limit inputs, and no limit read active on any axis as found.
7. From 2026-12-02 and still open: the researcher's PC was never examined;
   Ethernet without a DHCP server; RS-232.

## For PI service

- Two M-511.DD stages, serial numbers to be read from the labels, with a
  C-884.4DC, serial 120017558, firmware 01.017.
- Error -1024 at any normal speed on both.
- About 3 A drawn from 24 V while crawling at 0.02 mm/s.
- Resistance rises with speed, falls where the screw has just been run, and
  returns within minutes.
- Both stages and an M-405.CG were found at or near an end of travel, the
  M-405.CG jammed.
- The drive screws have been turned by hand and with a cordless impact
  driver.
- Questions: can the stages be cleaned and relubricated, and which lubricant
  is used.

## State left on the controller

Nothing was written to non-volatile memory. Everything changed during the day
was volatile and is gone at power-off: reference mode and positions, "has
brake", "has no limit switches", velocities, the temporary configuration of
axis 4 and the data recorder settings. The controller was off when this was
written.

## Data

`controller/C-884.4DC_SN120017558/motion-2026-12-03/` holds one CSV per
recorded motion and the logic analyzer captures; its `README.md` explains the
names.
