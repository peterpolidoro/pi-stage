# Diagnosis, 2026-12-04: a second set of stages

## Question

A second set of the same three stages turned up. Does it have the problems
found in the first set on 2026-12-03 (`diagnosis-2026-12-03.md`)?

## Bench setup

The same C-884.4DC (serial 120017558), on USB, with the second set attached:
M-511.DD on axes 1 (X) and 2 (Y), M-405.CG on axis 3 (Z). The controller's
parameters match the backup of 2026-12-02. The 24 V supplies of X and Y were
connected as found; they were not identified or measured. Stage serial
numbers have not been read.

Every motion was run with `tools/axis_test.py`. Motor output is given in
percent of full output; `tools/recording_stats.py` computes the figures from
the recordings.

## Conclusion

Partly. This set is in much better condition, and one stage is fine.

| Stage | Set 1 (2026-12-03) | Set 2 (today) |
|---|---|---|
| Y, M-511.DD | Would not follow above 0.02 mm/s | **Works.** Follows up to 40 mm/s over the whole travel |
| X, M-511.DD | Would not follow above 0.02 mm/s | **Stiff.** Follows up to about 5 mm/s at mid-travel on three to five times Y's motor output, stalls further out, and meets something abrupt at 76.2 mm |
| Z, M-405.CG | Found jammed; runs 5–25 mm; stalls at 4.9 mm with no limit signal | Runs 5–45 mm; **stalls at 4.0 mm with no limit signal, and is now jammed there** |

- **Y** is the first M-511.DD seen working on this controller, so it gives
  the figures a working stage produces.
- **X** has the same kind of fault as the first set's X and Y, in a milder
  form: drag that grows with speed and with distance from the part of the
  travel it runs most easily in. Whether its supply contributes has not been
  checked.
- **Z** has the same stop as the first set's Z, about 4 to 5 mm short of the
  end away from the motor, where the limit switch gives no signal. The same
  thing on two stages points to how they are built or mounted, not to a fault
  in one stage. Driving into it can jam the stage. That is how this one was
  jammed during this test, and probably how the first one came to be jammed.

## Findings

### As found

No error was pending. No limit or reference input was active. All three
stages were near the middle of their travel: X at 53.2 mm, Y at 45.9 mm, Z at
20.0 mm (worked back from the reference moves). All three completed their
first small steps.

### Y works

- Reference move completed at the first attempt.
- Motor output while cruising near mid-travel:

  | Velocity (mm/s) | 0.05 | 0.5 | 1 | 2 | 5 | 10 | 20 | 40 |
  |---|---|---|---|---|---|---|---|---|
  | Output (%) | 12 | 8 | 10–13 | 15–26 | 20–30 | 23–36 | 35–44 | 42–50 |

  The 0.05 mm/s figure is from the first minute; the 0.5 and 1 mm/s figures
  are from the end of the session, after the stage had run its full travel
  several times.
- 5 to 97 mm at 5 mm/s, twice: 15 to 34 % everywhere, the same on both passes.
- It reached 0 and 102 mm, the ends of the range the controller allows. No
  limit switch triggered there and nothing obstructed it. Leaving 0 mm took
  full output for an instant.
- 50 mm/s, the configured maximum, was not tried.

### X is stiff

Motor output while cruising near mid-travel, with Y for comparison:

| Velocity (mm/s) | 0.05 | 0.5 | 1 | 2 | 5 | 10 |
|---|---|---|---|---|---|---|
| X (%) | 18 | 35–38 | 43 | 49–63 | 82 one way, -1024 the other | -1024 |
| Y (%) | 12 | 8 | 10–13 | 15–26 | 20–30 | 23–36 |

- The first 0.5 mm move at 2 mm/s saturated and came within 25 µm of the
  0.2 mm error limit. Successive passes over the same ground took 100, 100,
  76 and 71 % in one direction and 85, 74, 68 and 66 % in the other.
- At full output X reached 7 mm/s and fell back to 3.4 mm/s within 30 ms.
- **The drag grows away from mid-travel.** Moving negative at 1 mm/s the
  output rose steadily from 57 % at 48 mm to 100 % at 31 mm, and the servo
  gave up at 29.3 mm with the stage still moving at 0.8 mm/s. A later pass at
  0.5 mm/s needed 22 to 35 % down to 30 mm, then 45 rising to 73 % down to
  10 mm, and ended in -1024 at 9.0 mm, still moving at 0.3 mm/s. Between 51
  and 76 mm it needed 52 to 69 % at 1 mm/s.
- **Something abrupt at 76.2 mm.** Moving positive at 1 mm/s on 50 % output,
  the output went to 100 % within 0.15 mm from 76.0 mm, the speed fell to
  0.12 mm/s within 0.07 mm, and the servo gave up at 76.20 mm. Released, the
  platform sprang back 0.12 mm. This is unlike the gradual stalls on the
  other side. It was not approached again. It could be something in the way
  of the platform or a cable pulled tight, or a fault inside the stage;
  somebody has to look.
- 0 to 9 mm and 76 to 102 mm were not reached.
- **Running it did not free it.** One slow pass out to 9 mm and back needed
  more output on the way back over the same ground (34 to 53 % between 30 and
  52 mm) than on the way out (22 to 35 %).
- **Warm against rested.** The same 10 mm at 2 mm/s took 54–55 % at 09:20,
  62–63 % at 09:23 straight after two and a half minutes of sweeping,
  55–57 % at 09:33 after nine minutes' rest, and 49 % on the next pass. So
  hard running raises the output needed by roughly a tenth to a half, and
  rest brings it back. Motor or amplifier heating would do that; so would a
  supply that sags under load. Neither was measured.

Not excluded: a weak 24 V supply on X. Swapping the X and Y supplies would
settle it. If X carries the other two stages, their weight would not multiply
the cruising drag like this.

#### The reference move on axis 1

X's reference move failed twice with -1024 although X can follow 1 mm/s. The
recordings show why:

- The controller approaches the reference switch at the `VEL` velocity, then
  backs off and approaches again at parameter `0x50`.
- `0x50` is 10 mm/s on axis 1 and 1 mm/s on axis 2. Both are stored values;
  the two axes also differ in their P and I terms.
- X cannot follow 10 mm/s, so the back-off trips the servo.

With `SPA 1 0x50 0.5` (volatile) the reference move completed. `0x50` was set
back to 10 afterwards. A working M-511.DD follows 10 mm/s easily, so the
stored value is not a fault; it only makes a stiff stage fail to reference.

### Z has the same stop, and is jammed at it

- Steps, the reference move and 5 to 45 mm at 0.4 mm/s all ran normally on
  33 to 37 % output, as the first set's Z does (33 %).
- Moving negative at 0.2 mm/s on 20 % output, resistance began at 4.10 mm and
  the output climbed in a straight line to 100 % at 4.02 mm. The motor
  stalled at 4.01 mm with -1024. The negative limit input stayed inactive.
- Five attempts to move away, towards 6 mm, each ended in -1024 after 0.2 to
  1.3 µm. The last had the error limit widened to 0.03 mm, which held full
  output for 0.16 s. Z is at 4.02 mm with the servo off. It needs its knob.

Two things in the test made this worse than it had to be:

- The approach was deliberate, to see whether this stage has the first one's
  stop. The first one had come away under power at the second attempt, so the
  same was expected here.
- The command sequence did not stop at the first -1024 and sent a second move
  into the stop, 40 ms at full output. `axis_test.py` now exits with an error
  status when an axis does not follow, so that a sequence stops.

Side by side:

| | Set 1 Z | Set 2 Z |
|---|---|---|
| Resistance begins | 4.95 mm | 4.10 mm |
| Stall | 4.88 mm | 4.01 mm |
| Builds over | 55 µm | 75 µm |
| Negative limit input | inactive | inactive |
| Leaving under power | failed once, then worked | failed five times |

Positions count from the reference switch, which the controller places at
25 mm. So both stages stop 20 to 21 mm from their reference switch on the
side away from the motor, where the configuration expects 25 mm of travel and
then a limit switch.

What this supports:

- The stop is a property of both stages or of the way both are mounted. A
  fault peculiar to one stage is very unlikely.
- A move below 4 to 5 mm stalls the stage against the stop and can leave it
  jammed. A reference move to the negative limit switch (`FNL`) would run
  into it. The first set's Z was found jammed at this end.

What is not known:

- What the stop is. Candidates that can be checked by looking: a bracket,
  payload or mounting screw that the platform meets; the stage's own end stop
  ahead of a limit switch that is misplaced or not working.
- Whether the positive end is clear. 45 to 50 mm was not tried on either
  stage.

Until that is known, keep Z above 6 mm on both sets. Parameter `0x30` (lowest
commandable position) could enforce that; it has not been changed.

### Controller

Nothing new was found wrong. One correction to yesterday's notes: the
reference move uses parameter `0x50` for its second approach, as described
above. `controller-notes.md` has the details, with the figures for a working
M-511.DD.

## What this changes in the diagnosis of 2026-12-03

- The Z stop at 4.9 mm is not peculiar to that stage.
- Set 1's X and Y can now be compared with a working stage: Y of set 2 runs
  at 2 mm/s on about 20 % output, where they saturated at 0.02 mm/s.
- Yesterday's finding that the drag "returns within minutes" has to be read
  with more caution. Today's X shows that hard running by itself raises the
  output needed, and that rest lowers it again. Some of yesterday's
  stiffening may have been that. The conclusion that those stages need
  service does not depend on it.

## Open items

1. Z of set 2: free it with the knob, then check that it runs again.
2. Both Z stages: find what stops them 4 to 5 mm short of the end away from
   the motor.
3. X of set 2: look at what it meets at 76.2 mm.
4. X of set 2: swap the 24 V supplies of X and Y and repeat one move, to rule
   the supply in or out.
5. Z above 45 mm, on either set.
6. The limit switches. None has yet been seen to trigger under power on any
   of the six stages.
7. Serial numbers of all six stages.
8. Whether PI's maintenance run, repeated slowly over the reachable travel,
   improves X of set 2. One out-and-back pass did not.

## State left on the controller

Nothing was written to non-volatile memory. Changed in volatile memory during
the session and set back: `0x50` on axis 1, `0x9` (maximum motor output) on
axis 2, `0x8` (maximum position error) on axis 3, velocities. All three axes
are referenced. X and Y stand at 53.5 mm and Z at 4.02 mm, servos off.

## Data

`controller/C-884.4DC_SN120017558/motion-2026-12-04/` holds one CSV per
recorded motion; its `README.md` explains the names.
