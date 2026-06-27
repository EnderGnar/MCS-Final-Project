# Task P — PVT corners

**Status:** build · **Depends on:** Task S · **Prereq for:** none (final validation)

> Preload `00-overview.md`. **Generate `sim/corners.inc` and the corner sweep
> from Python** (`gen/gen_tb.py` or a dedicated generator).

## Objective
Re-run the Task S testbenches across process/voltage/temperature corners by
swapping the corner in `models.inc` and sweeping `VDD`/temperature.

## Corners (decision #5: use a SMALL temperature range)
| Corner | Process | VDD | Temp |
|---|---|---|---|
| Typical | TT | nominal | 25 °C |
| Slow/cold | SS | nominal − 10% | small −ΔT (e.g. 0 °C) — confirm with user |
| Fast/hot | FF | nominal + 10% | small +ΔT (e.g. 50 °C) — confirm with user |

> Do **not** use the wide −40/125 °C span; the user asked for a small temperature
> range. Confirm exact VDD spread and temperature points with the user/PDK.

## Method
- `models/models.inc` corner is one swappable token (`TT`/`SS`/`FF`).
- Sweep `VDD` and `.temp` via `.param` / `.alter` blocks so all corners run from
  one deck where practical.
- The **tracking circuit (Task E)** is what should keep reads correct across all
  corners — verify `sae` timing tracks at each corner.

## "Pass" criteria
- All Task S functional + timing checks pass at **every** corner.
- `q_valid_before_edge > 0` at 1 GHz at every corner.
- No failed reads at SS/cold or FF/hot.

## Deliverables
`sim/corners.inc`, the corner-sweep deck/runner, and a results table mapping
corner → pass/fail + key timings (feed into `README.md`).
