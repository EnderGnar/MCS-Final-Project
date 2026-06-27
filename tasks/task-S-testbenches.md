# Task S — Testbenches & required measurements

**Status:** build · **Depends on:** Task T · **Prereq for:** P

> Preload `00-overview.md`. **Generate all `sim/tb_*.sp` from Python**
> (`gen/gen_tb.py`): the per-cycle stimulus / data vectors come from loops, not
> hand-typed.

Since the decoder (C) and control (D) are on-chip, the testbenches drive **only
the top-level pins** — `Clock`, `A[6:0]`, `D[15:0]`, `WEN`, `EN` — and observe
`Q[15:0]`. No internal wl/control stimulus.

## S.1 Functional testbench (`sim/tb_write_read.sp`)
- Include `models.inc`, `globals.inc`, and all cells/blocks/top.
- All stimuli use `Trf = 50p`, period `Tcycle = 1n`.
- Sequence proving correctness (mirrors brief slides 4–5):
  1. **Write** D0→A0, D1→A1, D2→A2 (`WEN`=1 ⇒ write, decision #3; `EN` asserted).
  2. **Read** A0, A1, A2 back (`WEN`=0); compare `Q` to written data.
  3. Exercise **both `A[0]` column groups** and several rows.
- `.measure` for correctness + timing, e.g.:
  ```spice
  .measure tran t_q_valid TRIG v(clock) VAL='VDD/2' RISE=2
  +                       TARG v(q0)    VAL='VDD/2' CROSS=1
  .measure tran q_valid_before_edge PARAM='Tcycle - t_q_valid'   $ must be > 0
  ```
- Confirm `Q[15:0]` valid **before the next active edge**.

## S.2 Timing testbench (`sim/tb_timing.sp`)
- Sweep `Tcycle` down to find **minimum cycle time**; confirm functional at
  `Tcycle = 1n` (1 GHz) with margin.
- Measure read access time (CLK edge → `Q` valid) and write time.

## "Pass" criteria
- All read-back data == written data (every bit, both column groups).
- `q_valid_before_edge > 0` at 1 GHz.
- No precharge/WL overlap; `sae` never fires before adequate BL differential.
- Exactly one WL asserts per address.

## Deliverables
`gen/gen_tb.py`, `sim/tb_write_read.sp`, `sim/tb_timing.sp`, optional `sim/run_all.sh`.
