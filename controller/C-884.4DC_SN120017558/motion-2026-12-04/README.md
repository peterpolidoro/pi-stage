# Motion recordings, 2026-12-04: second set of stages

One CSV per motion run with `tools/axis_test.py` on the second set of stages
(M-511.DD on axes 1 and 2, M-405.CG on axis 3), read from the controller's
data recorder. What they show is in `docs/diagnosis-2026-12-04.md`. The
columns are those described in `../motion-2026-12-03/README.md`.

`python3 tools/recording_stats.py [--bin WIDTH] FILE.csv...` prints the motor
output each run needed.

## Positions

`ax1`, `ax2`, `ax3` are X, Y, Z. Positions are true only after the axis was
referenced:

| Axis | True from | Earlier files |
|---|---|---|
| X | `ax1_ref3_v1_refvel0.5.csv` (09:18) | Arbitrary, and set to 51 again at the start of `ax1_m3_v0.5`; the reference switch was at about 51.28, then 51.18 |
| Y | `ax2_ref.csv` (09:14) | Arbitrary; the reference switch was at 58.62 |
| Z | `ax3_ref.csv` (09:16) | Arbitrary; the reference switch was at 30.00 |

A reference move ends by renaming its position to the reference value
(53.5 mm on X and Y, 25 mm on Z), which shows as a jump in the last sample.

## File names

A relative move is named by distance and velocity; an absolute move by target
and velocity. Without `_v…` the velocity was the axis default (2 mm/s on X
and Y, 0.4 mm/s on Z).

| Name | Meaning |
|---|---|
| `0.05_v0.05`, `p0.5_v2`, `m0.5_v2`, `m3_v0.5` | Relative move by that distance in mm (`p` plus, `m` minus) at that velocity in mm/s |
| `cycle_p<n>_…` | X: pass n of repeated ±0.5 mm moves over the same ground |
| `ref`, `ref2`, `ref3` | Reference move (`FRF`), first to third attempt |
| `…_refvel0.5` | Parameter `0x50` lowered to 0.5 mm/s for that reference move |
| `move_<position>_v<velocity>` | Absolute move to that position |
| `rep2_`, `rep3_`, `rep4_` | X: the 2 mm/s moves between 48.5 and 58.5 mm repeated at 09:23, 09:33 and straight after |
| `sweep<n>_to<position>` | Long move across the travel, pass n |
| `back_…`, `return_…`, `leave0_…` | Move back towards mid-travel after a sweep or an end test |
| `cap50_…` | Y: maximum motor output (`0x9`) limited to 50 % for an approach to an end of travel |
| `leave_stop_…`, `…try<n>…` | Z: attempts to move away from the stop at 4.0 mm |
| `…maxerr0.03…` | Z: the same with the maximum position error (`0x8`) widened to 0.03 mm |

## Runs that are not what their name suggests

| File | What happened |
|---|---|
| `ax1_ref_v1`, `ax1_ref2_v1` | Found the reference switch, then -1024 on the 10 mm/s back-off |
| `ax1_move_58.5_v5`, `ax1_move_58.5_v10`, `ax1_move_54.5_v10` | -1024 within 0.1 s of starting |
| `ax1_move_48.5_v10` | Only the 0.25 mm left over from the run before it |
| `ax1_sweep1_to5_v1`, `ax1_sweep2_to5_v0.5` | -1024 at 29.3 mm and at 9.0 mm |
| `ax1_sweep1_to97_v1` | -1024 at 76.2 mm |
| `ax2_cap50_to100_v5` | -1024 at once: 50 % output is not enough to start at 5 mm/s |
| `ax3_move_3_v0.2` | -1024 at the stop, 4.01 mm |
| `ax3_move_1_v0.2` | Sent straight after it by mistake; pushed into the stop again |
| `ax3_leave_stop_…` (five files) | -1024 each time; the stage did not come away |
