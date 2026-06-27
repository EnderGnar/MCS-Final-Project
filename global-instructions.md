# 2 kb SRAM (128 × 16) — HSPICE Implementation Specification

> **Purpose of this document.** This is a build specification for an AI coding agent (claude-code) to implement a 2 kb SRAM in **HSPICE** at the transistor/netlist level. It is derived from the course "Memory Circuits & Systems" Final Project brief. Read the whole document once before writing any netlist. Every module's `.subckt` port list is given explicitly so the blocks connect without guessing.

---

## 0. TL;DR for the agent

You are building a **synchronous 128-word × 16-bit (2 kb) SRAM** in HSPICE.

- Logical size: **128 words × 16 bits = 2048 bits = 2 kb**.
- Physical array: **64 rows × 32 columns** (see §3 for the decode math).
- Target clock: **≥ 1 GHz** (≤ 1 ns cycle). All operations finish inside one cycle.
- All primary inputs pass through **one minimum-size buffer** before driving anything.
- All input stimuli have **50 ps rise/fall time**.
- Deliver a **hierarchical set of `.sp` netlists** + **testbenches with `.measure`** that prove read and write functionality and timing across PVT corners.

Build the blocks bottom-up in the order of the tasks in §7. Do not skip the explicit clarifications in §5 — they resolve real ambiguities in the source brief.

---

## 1. Hard specifications (from the brief)

|Item|Value|
|---|---|
|Capacity|2 kb (2048 bits)|
|Organization|128 words × 16 bits|
|Minimum operating frequency|1 GHz (cycle time ≤ 1 ns)|
|Input rise time / fall time|50 ps each|
|Input drive|every primary input goes through **one smallest (minimum-size) buffer**|
|Clock duty cycle|free to choose (designer's discretion)|
|Read latency requirement|`Q[15:0]` must be valid **before the next active clock edge**|

---

## 2. Pin / port list (top level)

This is the official I/O of the top-level SRAM block.

|Pin|Width|Dir|Description|
|---|---|---|---|
|`Clock`|1|in|Clock input|
|`A[6:0]`|7|in|Word address|
|`D[15:0]`|16|in|Write data input|
|`WEN`|1|in|Write enable (see §5.1 for polarity)|
|`Q[15:0]`|16|out|Read data output|

Plus the implicit supply rails: `VDD`, `VSS` (`GND`).

---

## 3. Memory organization & address decode (do this math exactly)

The brief states (slide 5): **`A[6:1]` drive the row decoder, `A[0]` drives the column decoder.**

- `A[6:1]` = 6 bits → **row decoder selects 1 of 64 word lines (WL)**.
- `A[0]` = 1 bit → **column decoder selects 1 of 2 column groups (2:1 column mux)**.

Therefore the **physical array is 64 rows × 32 columns** (64 WLs, 32 bitline pairs).

```
64 word lines  × 32 bitline columns = 2048 cells = 2 kb   ✔
32 columns / (2:1 column mux)        = 16 bits I/O          ✔  (matches D/Q width)
```

**Column muxing:** use **bit-interleaved 2:1 muxing** — for each of the 16 output bits there is a 2:1 mux choosing between two physically adjacent bitline pairs, selected by `A[0]`. (Interleaving columns belonging to the same word reduces the chance two physically adjacent failing cells corrupt the same bit; either interleaved or block muxing is acceptable, but be consistent and document it.)

ASCII view:

```
                 A[6:1] ──► Row decoder (6→64) ──► 64 WL drivers
                                                      │
        ┌─────────────────────────────────────────────┴──────────────┐
        │                64 rows × 32 cols  6T bitcell array            │
        └───────────────┬───────────────────────────────┬─────────────┘
                        │ 32 bitline pairs (BL/BLB)      │
                Precharge (×32)                          │
                        │                                │
                Column mux 2:1 (×16) ◄── A[0]            │
                        │                                │
         ┌──────────────┴──────────────┐                │
   Write drivers (×16) ◄── D[15:0],WEN  │  Sense amps (×16) ──► Q[15:0]
```

---

## 4. Required block list (maps to the grading rubric)

The brief grades the project by these blocks. Post-sim status is taken from the brief. ONLY IMPLEMENT THE REQUIREMENTS.

| #   | Block                                                                                   | Post-layout sim  |
| --- | --------------------------------------------------------------------------------------- | ---------------- |
| A   | SRAM bitcell array                                                                      | **required**     |
| B   | Column-based peripherals (precharge, column mux, write driver, sense amp, output latch) | **required**     |
| C   | Row-based peripherals (row decoder + WL drivers)                                        | do not implement |
| D   | Global control circuits (clocking / timing / enables)                                   | do not implement |
| E   | Tracking circuits under PVT (replica/self-timing)                                       | do not implement |

> **"Post-sim" meaning — **

Use Virtuoso as described in the SKILL to create this.

## 5. Clarifications resolving ambiguities in the source (read carefully)

### 5.1 WEN polarity — there is a conflict in the brief

- The **I/O table** (slide 3) says: `WEN` = _"1 for write, 0 for read."_
- The **waveform notes** (slides 4 & 5, stated twice) say: _"WEN is set to **low** and **high** for write and read operations, respectively"_ → **low = write, high = read.**

These contradict each other. **Default to the waveform notes (active-low write: `WEN = 0` → write, `WEN = 1` → read)** because the name "WEN" conventionally means active-low write-enable and that statement appears twice. **Make the polarity a single parameter (`WEN_ACTIVE_LOW = 1`) so it can be flipped in one place.** Flag this in the final report.

### 5.2 An `EN` signal appears in the waveforms but not in the pin table

Both waveforms show a row labeled **`EN`** (high during the active window of each cycle) that is **not** in the official I/O table. Treat `EN` as an **internally generated clock/array enable**, derived inside the **global control block** from `Clock` — it gates the wordline / precharge / sense-amp timing. **Do not expose `EN` as a top-level pin** unless the user says otherwise; the top-level pins are exactly those in §2.

### 5.3 Cycle structure

A free duty cycle is allowed. Use a simple, robust scheme:

- **Precharge phase** when `Clock` is low (or the inactive half-cycle): bitlines precharged to `VDD`.
- **Active phase** when `Clock` is high (`EN` asserted): WL pulse, then either write-driver fires (write) or sense-amp fires (read).
- `Q[15:0]` is latched at the output so it is **valid before the next active edge**.

### 5.4 Technology / model file is NOT specified in the brief

The brief does not name a PDK or process node. The agent **must not invent device models**. See §6.2 — make the model `.include` a single configurable line and ask the user for the PDK if it is not provided.

---

## 6. Project conventions

### 6.1 Directory / file structure

Create this layout (one `.subckt` per file where practical):

```
sram_2kb/
├── README.md
├── models/
│   └── models.inc            # .include of the PDK / corner libs (USER-SUPPLIED)
├── params/
│   └── globals.inc           # global .param: VDD, sizing, C_WL, C_BL, timing
├── cells/
│   ├── inv.sp                # min inverter / buffer
│   ├── bitcell_6t.sp         # 6T SRAM cell
│   ├── precharge.sp
│   ├── colmux_2to1.sp
│   ├── write_driver.sp
│   ├── sense_amp.sp
│   ├── output_latch.sp
│   ├── wl_driver.sp
│   ├── row_decoder_6to64.sp
│   ├── input_buffer.sp       # the "one smallest buffer" on each input
│   └── replica_column.sp     # tracking / self-timing
├── blocks/
│   ├── array_64x32.sp        # bitcell array (Task A)
│   ├── column_block.sp       # all 16-bit column periphery (Task B)
│   ├── row_block.sp          # decoder + WL drivers (Task C)
│   └── control.sp            # global control + tracking (Tasks D, E)
├── top/
│   └── sram_2kb_top.sp       # full chip subckt (pins of §2)
└── sim/
    ├── tb_write_read.sp      # functional testbench
    ├── tb_timing.sp          # timing / Tcycle measurement
    ├── corners.inc           # PVT corner definitions
    └── run_all.sh            # convenience runner (optional)
```

### 6.2 The single model include (USER-SUPPLIED)

`models/models.inc` should contain exactly one configurable include, e.g.:

```spice
* Replace with the actual PDK path/corner provided by the user.
.include 'PATH/TO/your_pdk_models.l' TT     $ typical corner; swapped for PVT runs
```

If no PDK is provided, **stop and ask the user** (see §11). Do not fabricate `.model` cards.

### 6.3 Global parameters (`params/globals.inc`)

Define everything sizing/timing-related as `.param` so sweeps are trivial:

```spice
.param VDD       = 1.0        $ adjust to the PDK's nominal; USER to confirm
.param Tcycle    = 1n         $ 1 GHz target
.param Trf       = 50p        $ input rise/fall time (spec)
.param WEN_ACTIVE_LOW = 1     $ see §5.1

* device sizing (scale to PDK; these are starting points, expressed in lambda/min units)
.param Wn_min    = '1*Wmin'   $ min NMOS width
.param Wp_min    = '2*Wmin'   $ min PMOS width (ratio to balance inverter)
.param Lmin      = '<PDK Lmin>'

* 6T cell ratios (typical: PD strong, PG medium, PU weak)
.param W_pd = '2*Wn_min'      $ pull-down (driver)  — strongest
.param W_pg = '1.5*Wn_min'    $ pass-gate (access)
.param W_pu = '1*Wp_min'      $ pull-up (load)       — weakest
* Maintain cell ratio (W_pd/L)/(W_pg/L) ≥ ~1.2 for read stability
* and pass-gate stronger than pull-up for writability.

* estimated parasitics for "post-sim"-style loading (see §4)
.param C_WL = 30f             $ per-wordline cap (USER/extraction to refine)
.param C_BL = 50f             $ per-bitline cap  (USER/extraction to refine)
```

### 6.4 Naming

- Subckt names lowercase; signals descriptive (`wl<0..63>`, `bl<0..31>`, `blb<0..31>`).
- Use HSPICE bus/iteration where helpful, but keep generated arrays readable.
- Buses: `A[6:0]`, `D[15:0]`, `Q[15:0]` map to nodes `a6..a0`, `d15..d0`, `q15..q0`.

---

## 7. Step-by-step build tasks

Each task lists: **objective → `.subckt` interface → behavior → sizing/notes → unit verification**. Build in this order; each task is independently simulatable.

---

### Task 0 — Environment, params, and input buffers

**Objective.** Stand up the project skeleton and the mandated input buffering.

1. Create the directory structure (§6.1), `models/models.inc`, `params/globals.inc`.
2. Build a minimum inverter and a minimum buffer:

```spice
.subckt inv in out vdd vss
Mp out in vdd vdd <pmodel> W=Wp_min L=Lmin
Mn out in vss vss <nmodel> W=Wn_min L=Lmin
.ends

* "one smallest buffer" mandated on every primary input
.subckt input_buffer in out vdd vss
Xi1 in   mid vdd vss inv
Xi2 mid  out vdd vss inv
.ends
```

3. Every top-level input (`Clock`, `A[6:0]`, `D[15:0]`, `WEN`) must pass through exactly **one `input_buffer`** before it fans out internally. This satisfies the "prevent infinite driving ability" requirement.

**Verify.** Transient on a single `input_buffer` with `Trf = 50p`; confirm clean rail-to-rail output and reasonable delay.

---

### Task A — 6T bitcell and the SRAM array (post-sim **required**)

**Objective.** The storage core: 64 × 32 array of 6T cells.

**Bitcell interface:**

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

**Array interface (`array_64x32.sp`):**

```spice
.subckt array_64x32 wl[0:63] bl[0:31] blb[0:31] vdd vss
* instantiate 64*32 = 2048 bitcells; cell(r,c) connects wl[r], bl[c], blb[c]
.ends
```

**Notes.**

- Verify cell **read stability** (SNM) and **writability** by sizing per §6.3.
- For **post-sim-style loading**, attach lumped `C_WL` on each `wl[r]` and `C_BL` on each `bl`/`blb` (or use the extracted netlist if a real layout exists).

**Verify.** A standalone array TB: hold a known data pattern in a few cells (initialize internal nodes with `.ic`), pulse one WL, observe BL differential develops in the correct direction. Confirm a non-selected row does not disturb BLs.

---

### Task B — Column-based peripherals (post-sim **required**)

This is the most graded block. It contains five sub-blocks, replicated to serve **16 output bits over 32 physical columns (2:1 mux)**.

#### B.1 Precharge / equalize (per bitline pair, ×32)

```spice
.subckt precharge bl blb pcb vdd
* pcb active-low precharge enable; pulls bl, blb to VDD and equalizes
Mp1 bl  pcb vdd vdd <pmodel> W=... L=Lmin
Mp2 blb pcb vdd vdd <pmodel> W=... L=Lmin
Meq bl  pcb blb     <pmodel> W=... L=Lmin   $ equalizer
.ends
```

Precharge to `VDD` during the inactive phase (controlled by global control).

#### B.2 Column mux 2:1 (per output bit, ×16)

```spice
.subckt colmux_2to1 bl0 blb0 bl1 blb1 sel selb dbl dblb vdd vss
* sel = A[0]; connects one of the two bitline pairs to the data lines dbl/dblb
.ends
```

Use NMOS or transmission-gate pass devices. `sel`/`selb` from `A[0]` (buffered).

#### B.3 Write driver (per output bit, ×16)

```spice
.subckt write_driver dbl dblb din wr_en vdd vss
* when wr_en asserted (write), drive dbl/dblb to din / ~din strongly
* when not writing, high-Z onto dbl/dblb
.ends
```

`wr_en` derived from `WEN` (per §5.1 polarity) AND the active phase.

#### B.4 Sense amplifier (per output bit, ×16)

```spice
.subckt sense_amp dbl dblb sae sout soutb vdd vss
* latch-type voltage sense amp; fires on sae (sense-amp enable)
.ends
```

Recommended: **latch-type (StrongARM or cross-coupled) voltage SA**, enabled by `sae` after sufficient BL differential develops (timed by global control / tracking).

#### B.5 Output latch (per output bit, ×16)

```spice
.subckt output_latch sout soutb clk_lat q vdd vss
* captures SA result, holds Q stable until next read; ensures Q valid early
.ends
```

**Column block wrapper (`column_block.sp`):**

```spice
.subckt column_block
+ bl[0:31] blb[0:31]            $ to array
+ d[15:0] q[15:0]              $ data in/out
+ a0 wr_en sae pcb clk_lat     $ controls
+ vdd vss
* instantiate ×32 precharge, ×16 colmux, ×16 write_driver, ×16 sense_amp, ×16 output_latch
.ends
```

**Verify.** Drive synthetic BL differentials and check: SA resolves correctly for small ΔV, write driver flips a target cell, precharge restores rails within the inactive phase. Confirm with `C_BL` loading (post-sim style).

---

### Task C — Row-based peripherals (post-sim optional)

**Objective.** Decode `A[6:1]` to one-hot WLs and drive them.

#### C.1 Row decoder 6→64

```spice
.subckt row_decoder_6to64 a1 a2 a3 a4 a5 a6 en wl[0:63] vdd vss
* one-hot decode of {a6..a1}; 'en' gates all WLs (no WL high during precharge)
.ends
```

Implement as predecode (e.g., 2× 3-to-8 predecoders) + final NAND/NOR + WL driver, or a straightforward AND tree. Gate every WL with the active-phase enable `en`.

#### C.2 Wordline driver

```spice
.subckt wl_driver in wl vdd vss
* buffer sized to drive C_WL within the WL-pulse window
.ends
```

Size the WL driver against `C_WL` so the WL rises fast enough for a 1 ns cycle.

**Verify.** Sweep all 64 address combinations; confirm exactly one WL asserts and only during the active phase.

---

### Task D — Global control circuits (post-sim optional)

**Objective.** Turn `Clock` into the internal timing/enable signals everyone uses.

Generate, from the buffered `Clock` (and `WEN`):

- `en` — array/active enable (the `EN` of the waveforms, §5.2).
- `pcb` — precharge enable (active-low): precharge during inactive phase.
- `wr_en` — write path enable (write phase AND `WEN` per §5.1).
- `sae` — sense-amp enable, asserted **after** BL differential is sufficient (read phase only). Timing comes from **Task E tracking** (preferred) or a tuned delay chain (fallback).
- `clk_lat` — output-latch capture, so `Q` is valid before the next edge.

```spice
.subckt control clk wen
+ en pcb wr_en sae clk_lat
+ vdd vss
* combinational + delay-chain / replica-driven timing generation
.ends
```

**Sequencing within one cycle (read):** `precharge` → WL pulse (BL develops) → `sae` (SA resolves) → `clk_lat` (capture Q). **(write):** `precharge` → WL pulse + `wr_en` (write driver overpowers cell).

**Verify.** Scope all control signals over several cycles; confirm non-overlap of precharge vs. WL, and that `sae` lands after adequate BL split.

---

### Task E — Tracking / replica circuits under PVT (optional)

**Objective.** Make `sae` (and pulse widths) **self-timed** so the SRAM tracks process/voltage/temperature instead of using a fixed delay.

```spice
.subckt replica_column wl_rep bl_rep done vdd vss
* a dummy bitline / replica cell column that discharges at the same rate as a
* real read; 'done' asserts when the replica BL crosses a threshold, which the
* control block uses to fire 'sae' at the right moment across PVT.
.ends
```

Size the replica so its discharge ≈ the worst-case real-column discharge with margin; route `done` into Task D to generate `sae`.

**Verify.** Run across the corners of §9 and confirm `sae` timing tracks the array (no failed reads at SS/cold or FF/hot).

---

### Task T — Top-level integration

**Objective.** Wire everything into the §2 pin interface.

```spice
.subckt sram_2kb_top clock a[6:0] d[15:0] wen q[15:0] vdd vss
* 1) input_buffer on clock, a[6:0], d[15:0], wen   (Task 0)
* 2) control (Task D) -> en, pcb, wr_en, sae, clk_lat   (+ Task E tracking)
* 3) row_block (Task C): a[6:1],en -> wl[0:63]
* 4) array_64x32 (Task A)
* 5) column_block (Task B): bl/blb,d,a0,controls -> q[15:0]
.ends
```

**Verify.** This subckt is exercised by the §8 testbenches.

---

## 8. Testbenches & required measurements

### 8.1 Functional testbench (`sim/tb_write_read.sp`)

- Include `models.inc`, `globals.inc`, all cells/blocks/top.
- Sources: all stimuli use `Trf = 50p`, period `Tcycle = 1n`.
- Sequence to prove correctness (mirrors slides 4–5):
    1. **Write** D0 to address A0, D1 to A1, D2 to A2 (`WEN` = write per §5.1).
    2. **Read** A0, A1, A2 back (`WEN` = read); compare `Q` to the written data.
    3. Exercise both `A[0]` column groups and several rows.
- Add `.measure` for read-data correctness and timing, e.g.:

```spice
.measure tran t_q_valid TRIG v(clock) VAL='VDD/2' RISE=2
+                       TARG v(q0)    VAL='VDD/2' CROSS=1
.measure tran q_valid_before_edge PARAM='Tcycle - t_q_valid'   $ must be > 0
```

- Confirm `Q[15:0]` is valid **before the next active edge** (the brief's key timing rule).

### 8.2 Timing testbench (`sim/tb_timing.sp`)

- Sweep `Tcycle` down to find the **minimum cycle time**; confirm functionality at `Tcycle = 1n` (1 GHz) with margin.
- Measure read access time (CLK edge → `Q` valid) and write time.

### 8.3 What "pass" looks like

- All read-back data equals written data (every bit, both column groups).
- `q_valid_before_edge > 0` at 1 GHz.
- No precharge/WL overlap; SA never fires before adequate BL differential.

---

## 9. PVT corners (`sim/corners.inc`)

Re-run §8 at minimum these corners by swapping the corner in `models.inc` and sweeping `VDD`/temperature:

|Corner|Process|VDD|Temp|
|---|---|---|---|
|Typical|TT|nominal|25 °C|
|Slow/cold|SS|nominal − 10%|-40 °C (or course value)|
|Fast/hot|FF|nominal + 10%|125 °C|

(Confirm exact VDD/temperature points with the user/PDK.) The **tracking circuit (Task E)** is what should keep reads correct across all corners.

---

## 10. Deliverables → rubric mapping

|Deliverable|Covers rubric block|
|---|---|
|`array_64x32.sp` + array TB w/ parasitic loading|A (post-sim required)|
|`column_block.sp` + column TB w/ parasitic loading|B (post-sim required)|
|`row_block.sp` + decode sweep|C|
|`control.sp` waveforms|D|
|`replica_column.sp` + corner results|E|
|`sram_2kb_top.sp` + `tb_write_read.sp` + `tb_timing.sp` + corner runs|full-chip functionality & 1 GHz timing|
|`README.md` documenting choices (incl. WEN polarity decision, EN handling, post-sim approach)|report support|

---

## 11. Open questions to confirm with the user before/while building

1. **PDK / device models** — which process node and model file (`.l`/`.lib`) and what nominal `VDD`? (Required; do not invent models — §5.4, §6.2.) ANSWER: 7nm finfet.
2. **"Post-sim" definition** — Answer: Use virtuoso
3. **WEN polarity** — confirm active-low write (the default chosen in §5.1) vs. the table's "1 = write.": Yes 1 = write.
4. **`EN` pin** — keep internal (default, §5.2) or expose at top level?; Answer: expose
5. **Exact PVT points** (VDD spread, temperature range) for §9. Answer: use small temperature range.
6. **Sense-amp style** preference (latch-type assumed) and whether the optional tracking block (Task E) is in scope for this submission. Answer: Nothing that is optional should be done.

---

_End of specification. Build bottom-up: Task 0 → A → B → C → D → E → Top → Testbenches → PVT._
