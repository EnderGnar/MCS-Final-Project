# Task 0 — Environment, params, and input buffers

**Status:** build · **Depends on:** nothing · **Prereq for:** all tasks

> Preload `00-overview.md` first. Global rule applies: **all `.sp`/`.inc` files
> are emitted by Python generators under `gen/`.**

## Objective
Stand up the project skeleton and the mandated input buffering.

## Steps
1. Create the directory structure (see overview) including `gen/`.
2. Author `gen/common.py`: global params, 7 nm FinFET device-model name mapping,
   and node-naming helpers used by every other generator.
3. Generate `models/models.inc` — exactly one configurable, USER-SUPPLIED include:
   ```spice
   * Replace with the actual 7nm FinFET PDK path/corner provided by the user.
   .include 'PATH/TO/7nm_models.l' TT     $ typical; swapped per PVT corner
   ```
   If the PDK path/VDD is not provided, **stop and ask the user** — do not invent models.
4. Generate `params/globals.inc` with all sizing/timing `.param`s (see overview).
   Note `WEN_ACTIVE_LOW = 0` (decision #3). Size FinFETs in fin counts.
5. Generate the minimum inverter and minimum buffer:
   ```spice
   .subckt inv in out vdd vss
   Mp out in vdd vdd <pmodel> W=Wp_min L=Lmin    $ FinFET: use nfin/m per PDK
   Mn out in vss vss <nmodel> W=Wn_min L=Lmin
   .ends

   .subckt input_buffer in out vdd vss          $ the "one smallest buffer"
   Xi1 in  mid vdd vss inv
   Xi2 mid out vdd vss inv
   .ends
   ```
6. Every top-level input (`Clock`, `A[6:0]`, `D[15:0]`, `WEN`, `EN`) must pass
   through exactly **one `input_buffer`** before fanning out. Satisfies the
   "prevent infinite driving ability" requirement.

## Verify
Transient on a single `input_buffer` with `Trf = 50p`; confirm clean rail-to-rail
output and a reasonable delay. The TB netlist is also Python-generated.

## Deliverables
`gen/common.py`, `gen/gen_cells.py` (inv + input_buffer portion),
`models/models.inc`, `params/globals.inc`, `cells/inv.sp`, `cells/input_buffer.sp`.
