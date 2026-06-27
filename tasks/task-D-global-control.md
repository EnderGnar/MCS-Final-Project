# Task D — Global control circuits (clocking / timing / enables)

**Status:** build — **circuit required, post-layout sim NOT required** · **Depends on:** Task 0 (and E for `sae` timing) · **Prereq for:** T

> Preload `00-overview.md`. **Generate `control.sp` from Python** (`gen/gen_control.py`).

## Objective
Turn the buffered `Clock` (with `EN` and `WEN`) into the internal timing/enable
signals every block uses.

Generate:
- `en`      — array/active enable (the `EN` of the waveforms). `EN` is **exposed
  at the top level** (decision #4) and fed into control as the array-enable input.
- `pcb`     — precharge enable (active-low): precharge during the inactive phase.
- `wr_en`   — write-path enable = active phase **AND** write (**decision #3:
  `1 = write`**, `WEN_ACTIVE_LOW = 0`).
- `sae`     — sense-amp enable, asserted **after** BL differential is sufficient
  (read phase only). Timing comes from **Task E tracking** (preferred) or a tuned
  delay chain (fallback).
- `clk_lat` — output-latch capture, so `Q` is valid before the next edge.

```spice
.subckt control clk en_in wen
+ en pcb wr_en sae clk_lat
+ rep_done            $ from Task E replica column -> times sae
+ vdd vss
* combinational + delay-chain / replica-driven timing generation
.ends
```

**Sequencing within one cycle**
- **read:** precharge → WL pulse (BL develops) → `sae` (SA resolves) → `clk_lat` (capture Q)
- **write:** precharge → WL pulse + `wr_en` (write driver overpowers cell)

## Verify (functional sim only — no post-layout extraction needed)
Scope all control signals over several cycles; confirm **non-overlap of precharge
vs. WL**, and that `sae` lands **after** adequate BL split.

## Deliverables
`gen/gen_control.py`, `blocks/control.sp`, control-waveform TB.
