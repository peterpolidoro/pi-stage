# Motion recordings, 2026-12-03

One CSV per motion run with `tools/axis_test.py`, read from the controller's
data recorder. What they show is in `docs/diagnosis-2026-12-03.md`.

## Columns

| Column | Content |
|---|---|
| `t_s` | Time since the motion command, seconds |
| `cmd_pos` | Commanded position, mm |
| `pos` | Encoder position, mm |
| `pos_err` | Commanded minus actual, mm |
| `motor_out` | Servo output, -32767 to 32767 |
| `motor_current` | Reads about 16384 whatever the motor does; ignore |
| `status` | Status register; its three switch bits are inverted relative to `SRG?` |

Positions are arbitrary unless the axis had been referenced: an unreferenced
axis was given 51 mm (X, Y) or 25 mm (Z) before the move. Only the Z files
from `after_ax3_ref.csv` onwards hold true positions.

## File names

`ax1`, `ax2`, `ax3` are X, Y, Z. The prefix says when in the day the run was
made:

| Prefix | Condition |
|---|---|
| none | Stages as found, PI supplies |
| `after_` | X and Y moved to mid-travel by hex key, Z freed with its knob |
| `after2_` | X and Y moved further towards the middle |
| `ch4_xstage_` | X stage on controller socket 4, axis 4 configured as an M-511.DD |
| `bench_` | X on a bench supply, no current limit |
| `bench2A_` | X on the bench supply with a 2 A limit |
| `cranked_` | After the first round of running the screws with a cordless driver |
| `cranked2_` | After the second round |

The rest of the name is the test:

| Part | Meaning |
|---|---|
| `step_p0.5`, `step_m0.5` | Relative move of +0.5 or -0.5 mm at the default velocity |
| `slow_…`, `veryslow_…` | Relative move at 0.05 or 0.02 mm/s, and at 0.005 mm/s |
| `<distance>_v<velocity>` | Relative move of that distance (mm) at that velocity (mm/s) |
| `hold_<distance>` | Z: a move small enough to be held, for the static output |
| `ref` | Reference move (`FRF`) |
| `move_<position>` | Absolute move to that position |
| `cycle_p<n>_<distance>` | Pass n of repeated moves over the same 0.1 mm |
| `patch`, `back1`, `back2` | X: through a stiff stretch, and back over it and the stretch before it |
| `supply_unplugged`, `bra0`, `hasbrake1`, `push1`, `push2` | The variants described in the diagnosis |

## `la5032/`

Logic analyzer captures of the controller's motor socket 1 with no stage
attached, in sigrok `.sr` format: CH0 on pin 3 (PWM magnitude), CH1 on pin 4
(+5 V), CH2 on pin 11 (PWM sign), ground on pin 10, 50 MHz.

| Files | Content |
|---|---|
| `ax1_smo_<value>.sr` | Open-loop output set to that value, default 1.4 V threshold |
| `ax1_smo_<value>_th<volts>.sr` | The same at another threshold, to bracket the signal levels |
| `limit_smo_…`, `limit_mvr_…` | Output requested with both limit inputs active and evaluated |

`pwm_probe.py` and `limit_probe.py` made them. They need `sigrok-cli` with the
Kingst firmware installed and the `logic_analyzer_interface` Python package
(set `LAI_SRC` to its `src/` directory if it is not installed).
