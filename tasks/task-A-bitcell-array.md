# Task A — 6T bitcell and the SRAM array

**Status:** build — **post-sim REQUIRED** · **Depends on:** Task 0 · **Prereq for:** T

> Preload `00-overview.md`. **Generate `array_64x32.sp` from Python**
> (`gen/gen_array.py`): 2048 cell instances must come from nested loops, not by hand.

## Objective
The storage core: a **64 × 32** array of 6T cells.

## Bitcell interface
```spice
.subckt bitcell_6t bl blb wl vdd vss
* cross-coupled inverters
Mpl q  qb vdd vdd <pmodel> W=W_pu L=Lmin
Mnl q  qb vss vss <nmodel> W=W_pd L=Lmin
Mpr qb q  vdd vdd <pmodel> W=W_pu L=Lmin
Mnr qb q  vss vss <nmodel> W=W_pd L=Lmin
* access transistors
Mal bl  wl q  vss <nmodel> W=W_pg L=Lmin
Mar blb wl qb vss <nmodel> W=W_pg L=Lmin
.ends
```
(FinFET: realize W via fin count / multiplicity per the 7 nm PDK.)

## Array interface (`blocks/array_64x32.sp`)
```spice
.subckt array_64x32 wl[0:63] bl[0:31] blb[0:31] vdd vss
* instantiate 64*32 = 2048 bitcells; cell(r,c) connects wl[r], bl[c], blb[c]
.ends
```
`gen/gen_array.py` loops `r in 0..63`, `c in 0..31`, emitting one
`X… wl<r> bl<c> blb<c> vdd vss bitcell_6t` per cell.

## Sizing / notes
- Maintain `(W_pd/L)/(W_pg/L) ≳ 1.2` for **read stability (SNM)**, and pass-gate
  stronger than pull-up for **writability**. Verify both.
- For **post-sim-style loading**, attach lumped `C_WL` on each `wl[r]` and `C_BL`
  on each `bl`/`blb` (or use the extracted netlist if a real layout exists).
  Generate these load caps from Python too.

## Verify
Standalone array TB (Python-generated): initialize a few cells' internal nodes
with `.ic` to a known pattern, pulse one WL, observe BL differential develops in
the correct direction. Confirm a **non-selected** row does not disturb BLs.

## Deliverables
`gen/gen_array.py`, `cells/bitcell_6t.sp`, `blocks/array_64x32.sp`, array TB.
