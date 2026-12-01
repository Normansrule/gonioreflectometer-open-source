<!-- generated from wiki/src/Physics-twin.md by tools/refs_bib.py - edit the source -->

# Physics twin

A simulation of the four axes as rigid bodies driven by stepper motors, run with the MuJoCo physics engine (Todorov et al., 2012). It predicts how the machine moves before it is built; the same quantities are then measured on the built machine and compared.

Status: checked against closed-form physics only. **Not yet compared with the machine.** 7 of its 17 parameters are assumed (table below).

|             |                                                                                              |
|-------------|----------------------------------------------------------------------------------------------|
| Code        | `software/src/opengonio/twin.py`, bodies from `tools/twin_model.py` (`make cad`)             |
| Parameters  | `software/config/twin.yaml` (drives), `software/config/twin_bodies.json` (masses, generated) |
| Install     | `pip install "opengonio[twin]"`                                                              |
| In the app  | Position → Physics twin → “Simulate the move to the target”                                  |
| Derivations | [Derivations](Derivations.md), sections 8–10                                                 |

## What is modelled

| Part          | Model                                                                                                                                    | Source                                 |
|---------------|------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------|
| Bodies        | Mass, centre of mass, inertia tensor of the arm, table, tilt and spin groups; tree world → table → tilt → spin, and world → arm; gravity | CAD assembly, every part in its place  |
| Printed parts | 1.2 mm skin + 25 % infill of ABS, as the print estimate                                                                                  | `tools/cad/printability.py`            |
| Bought parts  | Volume of the dummy model × a density assumed by kind of part                                                                            | **assumed**: weigh them                |
| Motors        | Torque T = T_max sin(50 (θ_cmd − θ)); T_max from the holding torque and the run current (Acarnley, 2002)                                 | parts list, firmware settings          |
| Gearing       | Rotor inertia × G², torque × G, efficiency                                                                                               | `machine.yaml`; efficiency **assumed** |
| Commands      | The controller’s trapezoid in whole microsteps; several axes paced by the tightest one                                                   | `firmware/grblhal/settings.txt`        |
| Losses        | Damping ratio 0.15, joint friction 0.002 N·m                                                                                             | **assumed**: fit from the machine      |

Not modelled: belt stretch and backlash, torque falling with speed, flex of the printed structure, the cables.

## What it reports

| Quantity    | Meaning                                                                                                                  |
|-------------|--------------------------------------------------------------------------------------------------------------------------|
| Move time   | From the motion profile                                                                                                  |
| Peak lag    | Largest gap between commanded and simulated angle during the move                                                        |
| Torque used | Peak rotor error as a fraction of the error at which the motor gives its maximum torque. Near 100 %: about to lose steps |
| Lost cycles | Whole 7.2° rotor cycles the axis fell behind (0 on a healthy move)                                                       |
| Final error | Angle off target at rest: gravity sag and friction                                                                       |
| Settle time | When the axis stays within ± 0.02° of the target                                                                         |

## First predictions (simulation, not measurement)

| Case                         | Result                                                                                                                                                      |
|------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------|
| M4, 20° → 200°               | 18.33 s; lag ≤ 0.008°; 14 % of the motor’s torque; no lost steps                                                                                            |
| In-plane plan, 279 moves     | 4.2 min of motion; peak torque 14 %; no lost steps                                                                                                          |
| Tilt axis at rest            | sags 0.035° under gravity at M2 = 0° (more than the 0.02° settle tolerance) and 0.018° at M2 = 60°; 86 % of that group’s mass is assumed, so weigh it first |
| M4 at 2000× its acceleration | loses steps (the model can fail, as it should)                                                                                                              |

Reading: with the assumed parameters the motors have a wide torque margin at the configured accelerations. Whether that margin is real is what the comparison is for.

## Checks that it is physics

| Test                            | Closed form                               | Agreement     |
|---------------------------------|-------------------------------------------|---------------|
| Motors off, tilt group released | compound pendulum, f = (1/2π)√(m g d / J) | within 2 %    |
| Tilt axis at rest under gravity | sag = gravity torque / stiffness          | within 5 %    |
| Sample mass at the zero point   | on the tilt axis: no extra torque         | sag unchanged |
| Move time                       | d/v + v/a                                 | exact         |
| Rates, accelerations, currents  | equal to the firmware settings            | exact         |

## Comparing with the machine

| Step | Command                                                                                                                               | Gives                                                                                                                                              |
|------|---------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| 1    | `opengonio twin params`                                                                                                               | The assumed parameters to replace first                                                                                                            |
| 2    | Weigh the bought parts on the moving axes; put the grams in `MEASURED_G` in `tools/twin_model.py`; `make cad`                         | Real masses                                                                                                                                        |
| 3    | A capture on the machine (`opengonio capture inplane --out data/x`), then `opengonio twin compare data/x`, or open the run in the app | Predicted move times against the time each move really took (`move_s` in the run’s record); the constant command overhead is estimated and removed |
| 4    | `opengonio slip M3 --n 5` (roadmap M19.2)                                                                                             | Measured drift, to set against the twin’s lost-step prediction                                                                                     |
| 5    | Fit damping and friction to a recorded step response                                                                                  | \[TBD\]: needs a position sensor on one axis; not built                                                                                            |

A mismatch is a result: it says which assumption is wrong.

What the comparison needs is in every run record made from this version on (`manifest.json`):

| Field                    | Meaning                                                                                                        |
|--------------------------|----------------------------------------------------------------------------------------------------------------|
| `shots[].move_s`         | Seconds from sending the move to the controller reporting idle                                                 |
| `shots[].t`              | When the frame was taken (seconds since 1970)                                                                  |
| `shots[].rehomed_before` | Axes sent back to their switch before that move: the move is left out of the comparison                        |
| `simulated`              | `true` for the simulated machine and dry runs: the twin refuses to compare (their timing is not a measurement) |

Older records have no timing: the comparison says so and asks for a new capture. Before this version `twin compare` could not work on a laptop capture at all (no shot carried a time).

## A whole plan, played on the machine model

In the app: Position → Physics twin → **Simulate the whole plan** (the plan chosen under Capture). It runs in the background, with a Stop button, and needs no connection.

| Shows                                                            | Meaning                                                                                                                                                                                           |
|------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Verdict OK / Check / Problem, with reasons                       | Lost steps; torque above the margins; rest error against `machine.repeatability_target_deg`                                                                                                       |
| Moves, motion time, peak torque, largest lag, largest rest error | Over the whole plan; only the axes that are built are judged                                                                                                                                      |
| 3D machine                                                       | The CAD model at the simulated pose. Play (1× to 60×), step move by move, or drag the time slider. Drag or arrow keys turn the view. With reduced motion set, Play is off; step and slider remain |
| Torque strip                                                     | One bar per move: fraction of the torque at which the motor slips, with the margin lines                                                                                                          |

The plan is simulated as a capture runs it: built axes start on their home switches, every pose names every built axis, and an axis that is not built yet stays flat and unspun.

Margins (`software/config/twin.yaml`, `verdict:`): warn at 50 % of the slip torque, fail at 80 %, warn when an axis rests further off target than 50 % of the repeatability target. These three numbers are design choices, not measurements: set them to the margin you want.

From the command line: `opengonio twin plan --plan inplane` prints the same summary and verdict (exit code 1 on a Problem).

## Commands

    opengonio twin params                          # every parameter, its source, ASSUMED or known
    opengonio twin move M4=200 --from M4=20        # one move: time, lag, torque margin, sag
    opengonio twin move M2=60 --csv move.csv       # and the full time series
    opengonio twin plan --plan inplane             # a whole measurement plan
    opengonio twin compare data/my_run             # against a run's recorded timing

## Speed, and why there is no Rust yet

Measured on a desktop processor, 2026-11-29:

| Operation                                              | Time                                                                                                                        |
|--------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|
| Twin: 33 s of machine time (3 moves)                   | 0.66 s (51× real time); was 1.21 s (28×) before the move’s commands were computed in one NumPy pass, with identical results |
| Material fit of one run                                | 0.7 s                                                                                                                       |
| Whole simulated demo (several runs, fits, calibration) | 3.3 s                                                                                                                       |

A real measurement is limited by motion and exposure (minutes), not by computation. Nothing here needs a rewrite in a faster language today. The twin’s stepping loop was the one hot spot, and vectorising it in Python nearly doubled its speed. The next candidate, if parameter fitting ever needs thousands of simulated moves, is the remaining per-step loop around the engine.

## References

Acarnley, P. P. (2002). *Stepping motors: A guide to theory and practice* (4th ed.).

Todorov, E., Erez, T., & Tassa, Y. (2012). MuJoCo: A physics engine for model-based control. *IEEE/RSJ International Conference on Intelligent Robots and Systems (IROS)*, 5026–5033. <https://doi.org/10.1109/IROS.2012.6386109>
