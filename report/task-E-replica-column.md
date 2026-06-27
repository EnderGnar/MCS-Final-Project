# Task E — Tracking / Replica Column

## What it does

The `replica_column` subckt produces a `done` pulse that fires when its internal
bitline has discharged sufficiently, giving the control block a PVT-tracking
trigger for `sae` instead of a fixed delay.

```
wl_rep ──► [ bitcell_6t (stores 0) ] ──► bl_rep ──► [ inv ] ──► done
                                               │
                                          C_BL_REP (15 fF)
```

- **One 6T bitcell** (same `nmos_sram` device as the real array) stores 0, so
  `bl_rep` discharges when `wl_rep` asserts — identical physics to a real read.
- **`C_BL_REP = 15 fF`** (vs `C_BL = 50 fF`) scales the discharge ~3× faster so
  `done` fires within the read window at all corners.
- **Min-size inverter** threshold ≈ VDD/2 = 350 mV; `done = 1` when bl_rep drops below it.
- `done` → `rep_done` in the control block; the OR gate fires `sae` from whichever
  arrives first: `rep_done` or the fixed N_SAE delay chain.

## Key design parameter

| Parameter | Value | File |
|---|---|---|
| `C_BL_REP` | 15 fF | `params/globals.inc` |

Tuning `C_BL_REP` adjusts the trip time; increase it for more BL-differential
margin, decrease it for earlier SAE firing.

## Simulation results (functional sim, no post-layout extraction)

Testbench: `sim/tb_replica.sp` — Part 1 standalone replica, Part 2 control integration.

| Measurement | FF | TT | SS | Pass? |
|---|---|---|---|---|
| `done_rise_dly` (wl_rep → done) | 221 ps | 275 ps | 355 ps | ✓ fires in cycle |
| `bl_at_done` (BL at threshold trip) | 339 mV | 345 mV | 339 mV | ✓ ≈ VDD/2 |
| `sae_dly_c0` (en → sae, read cycle) | 73 ps | 82 ps | 94 ps | ✓ sae fires |
| `wr_en_c2` (write cycle) | VDD | VDD | — | ✓ wr_en HIGH |
| `sae_c2` (write cycle) | ~0 V | ~0 V | — | ✓ sae suppressed |
| `en_c3` (disabled cycle) | ~0 V | ~0 V | — | ✓ en LOW |

### PVT tracking

`done_rise_dly` moves 221 ps → 275 ps → 355 ps (FF→TT→SS), a **61% spread**.
Both the discharge current and the threshold inverter use the same ASAP7 FinFET
process, so `done` timing scales with device speed — exactly what self-timing requires.

### Design note — delay chain vs. replica path

At ASAP7 7 nm TT 0.7 V the N_SAE = 10-pair (20 INV) delay chain runs fast
(~82 ps from `rd`), so the fixed chain currently fires `sae` before `rep_done`
(~275 ps) in the nominal corner.  In a timing-critical design, increase `N_SAE`
(in `gen/gen_control.py`) until `sae_del` ≥ `done_rise_dly`; then the replica
path is the primary trigger and the chain is a slow-corner backup.

## Files

| File | Role |
|---|---|
| `gen/gen_cells.py` — `gen_replica_column()` | Python generator |
| `cells/replica_column.sp` | Generated subckt |
| `gen/gen_tb.py` — `gen_tb_replica()` | Testbench generator |
| `sim/tb_replica.sp` | Generated testbench |
| `params/globals.inc` | `C_BL_REP = 15f` added |
