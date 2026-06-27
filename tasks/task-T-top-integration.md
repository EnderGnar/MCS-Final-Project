# Task T — Top-level integration

**Status:** build · **Depends on:** Task 0, A, B, C, D, E · **Prereq for:** S, P

> Preload `00-overview.md`. **Generate `sram_2kb_top.sp` from Python**
> (`gen/gen_top.py`).

## Objective
Wire everything into the §2 pin interface (plus the exposed `EN`, decision #4).
This is a complete, self-contained chip: the row decoder produces the wordlines
and the control block produces the internal timing — nothing internal is driven
from outside except the official pins.

## Top-level interface (§2 + decision #4: EN exposed)
```spice
.subckt sram_2kb_top clock a[6:0] d[15:0] wen en q[15:0] vdd vss
* 1) input_buffer on clock, a[6:0], d[15:0], wen, en       (Task 0)
* 2) control (Task D): clk, en, wen -> en_int, pcb, wr_en, sae, clk_lat
*    (+ Task E replica_column -> rep_done -> sae timing)
* 3) row_block (Task C): a[6:1], en_int -> wl[0:63]
* 4) array_64x32 (Task A): wl[0:63], bl/blb
* 5) column_block (Task B): bl/blb, d, a0, pcb/wr_en/sae/clk_lat -> q[15:0]
.ends
```

## Verify
This subckt is exercised by the Task S testbenches. Confirm it elaborates with no
unconnected/duplicate nodes and that a full write→read cycle works end-to-end from
the top-level pins only.

## Deliverables
`gen/gen_top.py`, `top/sram_2kb_top.sp`.
