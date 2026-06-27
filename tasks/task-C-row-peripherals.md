# Task C — Row-based peripherals (row decoder + WL drivers)

**Status:** build — **circuit required, post-layout sim NOT required** · **Depends on:** Task 0 · **Prereq for:** T

> Preload `00-overview.md`. **Generate `row_block.sp` from Python**
> (`gen/gen_row_block.py`): the 64 WLs / decode tree come from loops.

## Objective
Decode `A[6:1]` into one-hot wordlines and drive them.

### C.1 Row decoder 6→64
```spice
.subckt row_decoder_6to64 a1 a2 a3 a4 a5 a6 en wl[0:63] vdd vss
* one-hot decode of {a6..a1}; 'en' gates all WLs (no WL high during precharge)
.ends
```
Implement as predecode (e.g. 2× 3-to-8 predecoders) + final NAND/NOR + WL driver,
or a straightforward AND tree. **Gate every WL with the active-phase enable `en`.**

### C.2 Wordline driver
```spice
.subckt wl_driver in wl vdd vss
* buffer sized to drive C_WL within the WL-pulse window
.ends
```
Size the WL driver against `C_WL` so the WL rises fast enough for a 1 ns cycle.

### Row block wrapper (`blocks/row_block.sp`)
Wraps `row_decoder_6to64` + 64× `wl_driver`, exposing `a1..a6`, `en`, `wl[0:63]`.

## Verify (functional sim only — no post-layout extraction needed)
Sweep all 64 address combinations; confirm **exactly one WL asserts** and **only
during the active phase**. WL rise time meets the 1 ns cycle with `C_WL` loading.

## Deliverables
`gen/gen_row_block.py`, `cells/row_decoder_6to64.sp`, `cells/wl_driver.sp`,
`blocks/row_block.sp`, decode-sweep TB.
