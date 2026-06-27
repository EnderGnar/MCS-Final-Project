# Task B — Column-based peripherals

**Status:** build — **post-sim REQUIRED (most graded block)** · **Depends on:** Task 0, A · **Prereq for:** T

> Preload `00-overview.md`. **Generate `column_block.sp` from Python**
> (`gen/gen_column_block.py`): the ×32 / ×16 replication must come from loops.

## Objective
Column periphery serving **16 output bits over 32 physical columns (2:1 mux)**.
Five sub-blocks, replicated.

### B.1 Precharge / equalize (per bitline pair, ×32)
```spice
.subckt precharge bl blb pcb vdd
* pcb active-low; pulls bl, blb to VDD and equalizes
Mp1 bl  pcb vdd vdd <pmodel> W=... L=Lmin
Mp2 blb pcb vdd vdd <pmodel> W=... L=Lmin
Meq bl  pcb blb     <pmodel> W=... L=Lmin   $ equalizer
.ends
```
Precharge to `VDD` during the inactive phase.

### B.2 Column mux 2:1 (per output bit, ×16)
```spice
.subckt colmux_2to1 bl0 blb0 bl1 blb1 sel selb dbl dblb vdd vss
* sel = A[0]; connects one of two bitline pairs to data lines dbl/dblb
.ends
```
NMOS or transmission-gate pass devices. `sel`/`selb` from buffered `A[0]`.
Use **bit-interleaved** muxing (document the choice).

### B.3 Write driver (per output bit, ×16)
```spice
.subckt write_driver dbl dblb din wr_en vdd vss
* wr_en asserted (write): drive dbl/dblb to din/~din strongly; else high-Z
.ends
```
`wr_en` derived (in the control block, Task D) from `WEN` (**decision #3:
1 = write**, `WEN_ACTIVE_LOW = 0`) AND the active phase.

### B.4 Sense amplifier (per output bit, ×16)
```spice
.subckt sense_amp dbl dblb sae sout soutb vdd vss
* latch-type (StrongARM / cross-coupled) voltage SA; fires on sae
.ends
```
`sae` asserted after sufficient BL differential develops.

### B.5 Output latch (per output bit, ×16)
```spice
.subckt output_latch sout soutb clk_lat q vdd vss
* captures SA result, holds Q stable; ensures Q valid early
.ends
```

## Column block wrapper (`blocks/column_block.sp`)
```spice
.subckt column_block
+ bl[0:31] blb[0:31]            $ to array
+ d[15:0] q[15:0]              $ data in/out
+ a0 wr_en sae pcb clk_lat     $ controls (driven as stimulus)
+ vdd vss
* instantiate ×32 precharge, ×16 colmux, ×16 write_driver, ×16 sense_amp, ×16 output_latch
.ends
```

## Verify
Drive synthetic BL differentials (Python-generated TB) and check: SA resolves
correctly for small ΔV; write driver flips a target cell; precharge restores rails
within the inactive phase. Confirm with `C_BL` loading (post-sim style).

## Deliverables
`gen/gen_column_block.py`, `cells/{precharge,colmux_2to1,write_driver,sense_amp,output_latch}.sp`,
`blocks/column_block.sp`, column TB.
