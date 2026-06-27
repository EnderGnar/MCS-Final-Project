# Task E — Tracking / replica circuits under PVT

**Status:** build — **circuit required, post-layout sim NOT required** · **Depends on:** Task 0, A · **Prereq for:** D (feeds `sae` timing), P

> Preload `00-overview.md`. **Generate `replica_column.sp` from Python**
> (`gen/gen_cells.py`).

## Objective
Make `sae` (and pulse widths) **self-timed** so the SRAM tracks process/voltage/
temperature instead of using a fixed delay.

```spice
.subckt replica_column wl_rep bl_rep done vdd vss
* a dummy bitline / replica cell column that discharges at the same rate as a
* real read; 'done' asserts when the replica BL crosses a threshold, which the
* control block (Task D) uses to fire 'sae' at the right moment across PVT.
.ends
```

Size the replica so its discharge ≈ the worst-case real-column discharge with
margin; route `done` into Task D (`rep_done`) to generate `sae`.

## Verify (functional sim only — no post-layout extraction needed)
Run across the corners of Task P and confirm `sae` timing tracks the array
(no failed reads at the slow/cold or fast/hot corner).

## Deliverables
`cells/replica_column.sp` (+ generator hook in `gen/gen_cells.py`), corner results
showing `sae` tracking. Integrated via Task D.
