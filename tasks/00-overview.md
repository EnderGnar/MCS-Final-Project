# SRAM 2 kb — Project Overview & Context Preload

> **Read this file first, before starting any task.** It is the context-preload
> for the model. It captures the global rules, the resolved decisions, and the
> task graph. Each individual task file (`task-*.md`) is self-contained but
> assumes everything here is already in scope.

---

## What we are building

A **synchronous 128-word × 16-bit (2 kb) SRAM** in **HSPICE**, at the
transistor/netlist level.

- Logical size: **128 words × 16 bits = 2048 bits = 2 kb**
- Physical array: **64 rows × 32 columns** (64 WLs, 32 bitline pairs)
- Target clock: **≥ 1 GHz** (cycle time ≤ 1 ns); all operations finish in one cycle
- Every primary input passes through **one minimum-size buffer**
- All input stimuli use **50 ps rise/fall**
- Deliverables: hierarchical `.sp` netlists + testbenches with `.measure` proving
  read/write functionality and timing across PVT corners

---

## GLOBAL RULE — generate all HSPICE with Python

**All `.sp` / `.inc` netlists are emitted by Python generator scripts. Do not
hand-write the repetitive netlists.** This is mandatory and applies to every task.

- Put generators under `gen/` (e.g. `gen/gen_array.py`, `gen/gen_column_block.py`).
- A shared module `gen/common.py` holds the global params, device-model name
  mapping, and node-naming helpers (`wl(r)`, `bl(c)`, `blb(c)`, `d(i)`, `q(i)`, …)
  so every generator names nodes identically.
- Generators write into the directory layout below. Output must be
  **deterministic** (stable ordering, no timestamps) and **readable** (comments,
  one logical group per section) so the `.sp` files diff cleanly and can be
  inspected by a human.
- Small/leaf cells (e.g. `inv`, `bitcell_6t`) may be short, but still emit them
  from Python for consistency — the array, column block, row decoder, and
  testbenches (hundreds–thousands of instances) **must** be generated.
- A top-level `gen/build.py` (or `gen/build.sh`) regenerates the whole tree.
- Rule of thumb: if you would copy-paste a `.subckt` instance line more than
  ~4 times, it must come from a Python loop.

---

## RESOLVED DECISIONS (from the brief's open questions — these override defaults)

| # | Question | **Answer (authoritative)** |
|---|---|---|
| 1 | PDK / device models / nominal VDD | **7 nm FinFET.** Confirm exact model `.l`/`.lib` path + nominal VDD with user; do **not** invent `.model` cards. |
| 2 | "Post-sim" definition | **Use Virtuoso** (see project SKILL for the flow). |
| 3 | WEN polarity | **`1 = write`** → **WEN active-HIGH for write.** This **flips** the §5.1 default. Set `WEN_ACTIVE_LOW = 0`. Keep it a single parameter. |
| 4 | `EN` pin | **Expose `EN` at the top level** (it becomes a real top-level pin, in addition to §2). |
| 5 | Exact PVT points | **Use a small temperature range** (don't go -40/125; pick a tight spread, confirm exact values with user). |
| 6 | Optional blocks (Tasks C, D, E) | **Build all the circuits.** Only the **post-layout simulation (Virtuoso post-sim)** of C/D/E is out of scope. A, B get post-sim; C, D, E are schematic/netlist + functional sim only. |

### What "post-sim required vs not" means here (read carefully)
**Every block's circuit is implemented**, including C (row decoder/WL drivers),
D (global control), and E (tracking/replica). The rubric distinction is only
about **post-layout simulation**:

- **A, B** → post-layout sim **required** (Virtuoso flow, parasitic-loaded).
- **C, D, E** → **circuit built and functionally simulated**, but **no post-layout
  sim** needed.

So the SRAM is a complete, self-contained chip: the row decoder generates the
wordlines from `A[6:1]`, and the control block generates the internal timing.

---

## Top-level interface (§2 + resolved decision #4)

| Pin | Width | Dir | Notes |
|---|---|---|---|
| `Clock` | 1 | in | |
| `A[6:0]` | 7 | in | `A[6:1]`→row decoder, `A[0]`→column mux |
| `D[15:0]` | 16 | in | write data |
| `WEN` | 1 | in | **`1`=write, `0`=read** (decision #3) |
| `EN` | 1 | in | **exposed at top level** (decision #4) — array/active enable into control |
| `Q[15:0]` | 16 | out | read data |
| `VDD`, `VSS` | — | — | supplies |

Every input (`Clock`, `A[6:0]`, `D[15:0]`, `WEN`, `EN`) passes through one
`input_buffer` before fanning out (Task 0). All internal timing/decode is
generated on-chip (Tasks C, D, E).

---

## Directory / file structure

```
sram_2kb/
├── README.md
├── gen/                      # ★ Python generators (NEW — see GLOBAL RULE)
│   ├── common.py             # shared params, model-name map, node-naming helpers
│   ├── gen_cells.py          # inv, input_buffer, bitcell_6t, precharge, colmux,
│   │                         #   write_driver, sense_amp, output_latch,
│   │                         #   wl_driver, replica_column
│   ├── gen_array.py          # blocks/array_64x32.sp
│   ├── gen_column_block.py   # blocks/column_block.sp
│   ├── gen_row_block.py      # blocks/row_block.sp (decoder + WL drivers)
│   ├── gen_control.py        # blocks/control.sp (global control + tracking hookup)
│   ├── gen_top.py            # top/sram_2kb_top.sp
│   ├── gen_tb.py             # sim/tb_*.sp
│   └── build.py              # regenerate everything
├── models/  models.inc       # single USER-SUPPLIED .include (7nm FinFET)
├── params/  globals.inc      # global .param (VDD, sizing, C_WL, C_BL, timing)
├── cells/    inv.sp, input_buffer.sp, bitcell_6t.sp, precharge.sp,
│             colmux_2to1.sp, write_driver.sp, sense_amp.sp, output_latch.sp,
│             wl_driver.sp, row_decoder_6to64.sp, replica_column.sp
├── blocks/   array_64x32.sp, column_block.sp, row_block.sp, control.sp
├── top/      sram_2kb_top.sp
└── sim/      tb_write_read.sp, tb_timing.sp, corners.inc, run_all.sh
```

---

## Key parameters (`params/globals.inc`)

```spice
.param VDD       = <7nm nominal>   $ USER to confirm
.param Tcycle    = 1n              $ 1 GHz target
.param Trf       = 50p             $ input rise/fall (spec)
.param WEN_ACTIVE_LOW = 0          $ decision #3: 1 = write
* 6T ratios: pull-down strongest, pass-gate medium, pull-up weakest
.param W_pd = ...  W_pg = ...  W_pu = ...   $ FinFET: size in fin counts, not um
.param C_WL = 30f   C_BL = 50f     $ post-sim loading (refine via extraction)
```

> **FinFET note:** 7 nm devices are quantized in **fins**. Express sizing as fin
> counts / multiplicity (`nfin`/`m`) per the PDK rather than arbitrary widths.
> Confirm the exact device names and `nfin` convention with the user/PDK.

---

## Task graph (build order)

| Task | Title | Circuit | Post-layout sim | File |
|---|---|---|---|---|
| 0 | Environment, params, input buffers | build | n/a | `task-0-environment-and-buffers.md` |
| A | 6T bitcell + 64×32 array | build | **required** | `task-A-bitcell-array.md` |
| B | Column peripherals | build | **required** | `task-B-column-peripherals.md` |
| C | Row decoder + WL drivers | build | not required | `task-C-row-peripherals.md` |
| D | Global control / timing | build | not required | `task-D-global-control.md` |
| E | Tracking / replica | build | not required | `task-E-tracking-replica.md` |
| T | Top-level integration | build | — | `task-T-top-integration.md` |
| S | Testbenches + `.measure` | build | — | `task-S-testbenches.md` |
| P | PVT corners | build | — | `task-P-pvt-corners.md` |

Build bottom-up: **0 → A → B → C → D → E → T → S → P**. Each task is
independently simulatable.

---

## Definition of "pass"

- All read-back data equals written data (every bit, both `A[0]` column groups).
- `q_valid_before_edge > 0` at 1 GHz (Q valid before the next active edge).
- No precharge/WL overlap; sense amp never fires before adequate BL differential.
- Exactly one WL asserts per address, only during the active phase.
- Functional + timing pass at all PVT corners (§P).

---

## Standing reminders for every task

- **7 nm FinFET**; never fabricate `.model` cards — the model `.include` is one
  configurable USER-SUPPLIED line. If the PDK path/VDD is missing, **stop and ask**.
- Everything sizing/timing-related is a `.param` so sweeps are trivial.
- `WEN_ACTIVE_LOW = 0` (1 = write); keep polarity in one place.
- Generate the netlists with Python (GLOBAL RULE above).
- Naming: subckts lowercase; `wl<0..63>`, `bl<0..31>`, `blb<0..31>`,
  buses map to `a6..a0`, `d15..d0`, `q15..q0`.
