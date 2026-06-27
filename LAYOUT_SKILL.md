# 2 kb SRAM — Parametric Layout in Cadence Virtuoso (SKILL)

> **Purpose.** Companion to `SRAM_2kb_HSPICE_Spec.md`. This document tells an AI
> agent (claude-code) how to **generate the SRAM physical layout in Cadence
> Virtuoso using SKILL** — parametric leaf cells where useful, and scripted
> tiling/assembly for the regular array and periphery. The end goal is a
> DRC/LVS-clean GDS plus an **extracted netlist for post-layout HSPICE
> simulation** (closing the "post-sim required" loop of the main spec).

---

## 0. Mental model — what to automate vs. what to hand-design

A full-custom SRAM is **not** 100% "code → layout." The honest division of labor:

| Part | Best approach | Why |
|------|---------------|-----|
| 6T bitcell, sense amp, write driver, precharge | **Hand-draw once** (or parametric PCell) | Density-critical; must be DRC-clean and pitch-matched. SKILL *can* draw them, but it's tedious and 100% PDK-rule-dependent. |
| 64 × 32 bitcell **array** | **SKILL tiling** (mosaic/abutment) | Perfectly regular → automation wins decisively. |
| Peripheral rows/columns (precharge row, col-mux, SA, write-driver, WL drivers, decoder) | **SKILL tiling + abutment** | Pitch-matched repetition. |
| Power straps, BL/WL stitching, top-level pins | **SKILL routing** | Deterministic given the floorplan. |
| DRC / LVS / GDS export / extraction | **SKILL hooks** | One-command, repeatable. |

**Recommendation for this project:** design the leaf cells carefully (Step A),
then let SKILL build everything above the cell level (Steps B–G). Optionally make
leaf cells parametric via `pcDefinePCell` (Step A2) if you want sizing sweeps.

---

## 1. Prerequisites the agent MUST obtain first

SKILL layout code is meaningless without the PDK's specifics. Before writing
geometry, get these from the **technology library / tech file** and record them in
a config section at the top of every script:

1. **Technology library name** (the PDK techlib your design library is attached to).
2. **Layer–purpose pairs (LPPs)** actually used, e.g. `list("M1" "drawing")`,
   `list("poly" "drawing")`, `list("nwell" "drawing")`, `list("contact" "drawing")`,
   `list("via1" "drawing")`. **Names differ by PDK — never assume.**
3. **Design-rule numbers** needed for pitch: min width/space per layer, contact/via
   size & enclosure, well/implant rules.
4. **Standard via definitions** (names for `dbCreateVia` / via-param structures).
5. **Manufacturing grid** (snap all coordinates to it).
6. **User units** (usually microns) — all coordinates below are in user units.

> If any of these are unknown, **stop and ask the user / read the PDK docs**. Do not
> invent layer names or rule values.

---

## 2. How to run SKILL in Virtuoso

- **Interactive:** type commands in the **CIW** (Command Interpreter Window), or
  `load("script.il")` / `loadi("script.il")` to run a file.
- **Auto-load helpers:** put reusable functions in `~/.cdsinit` or a project
  `cdsinit` so they're available on startup.
- **Batch (headless):** `virtuoso -nograph -restore script.il` or pipe via
  `-replay`. Useful for regenerating the whole layout non-interactively (ideal for
  an agent-driven flow).
- SKILL files use the `.il` extension by convention. Comments start with `;` (or
  `/* ... */`).

---

## 3. SKILL layout primitives — cheat sheet

Core database (`db*`) functions you will use constantly:

```lisp
; Create / open a layout cellview for writing
cv = dbOpenCellViewByType("MY_SRAM_LIB" "bitcell_6t" "layout" "maskLayout" "w")

; Rectangle:  dbCreateRect(cv  lpp  bBox)   bBox = list(x1:y1  x2:y2)
dbCreateRect(cv list("M1" "drawing") list(0.0:0.0  0.2:1.0))

; Path (wire):  dbCreatePath(cv lpp points width)
dbCreatePath(cv list("M2" "drawing") list(0.0:0.0  5.0:0.0) 0.1)

; Polygon:  dbCreatePolygon(cv lpp points)
; Label (text):  dbCreateLabel(cv lpp origin text justify orient font height)
dbCreateLabel(cv list("M1" "label") 0.1:0.5 "BL" "centerCenter" "R0" "roman" 0.1)

; Place an instance of another cell (master):
m  = dbOpenCellViewByType("MY_SRAM_LIB" "bitcell_6t" "layout")
dbCreateInst(cv m "I0" 0.0:0.0 "R0")          ; orient: R0 R90 R180 R270 MX MY MXR90 MYR90

; Parametric (PCell) instance with overrides:
dbCreateParamInst(cv m "I1" 0.0:0.0 "R0" 1
   list( list("width" "float" 0.4) list("length" "float" 0.18) ))

; Regular array in ONE call (great for the bitcell array):
;   dbCreateSimpleMosaic(cv master name origin orient rows cols deltaY deltaX)
dbCreateSimpleMosaic(cv m "ARR" 0.0:0.0 "R0" 64 32 cellH cellW)

; Vias / standard vias (names are PDK-specific):
dbCreateVia(cv viaDefId 0.0:0.0 "R0")

; Pins (shape -> pin):
shp = dbCreateRect(cv list("M1" "pin") list(0.0:0.0 0.1:0.1))
dbCreatePin(cv shp "BL")

; Query bounding box (for pitch math):  cv~>bBox  -> list(ll  ur) = list(x1:y1 x2:y2)
; Save & close:
dbSave(cv)
dbClose(cv)
```

Handy accessors: `cv~>bBox`, `inst~>bBox`, `cv~>cellName`, `dbGetq`/`~>` for props.
Geometry math: build helpers like `width(bBox)` and `height(bBox)`:
```lisp
procedure( bbWidth(bb)  caddr(car(bb)) - xCoord(car(bb)) )   ; or:
procedure( bbW(bb) xCoord(cadr(bb)) - xCoord(car(bb)) )
procedure( bbH(bb) yCoord(cadr(bb)) - yCoord(car(bb)) )
```

---

## 4. Recommended library / file structure

```
MY_SRAM_LIB                 (Virtuoso library, attached to the PDK techlib)
├── bitcell_6t      layout  (Step A — hand-drawn or PCell)
├── bitcell_2x2     layout  (mirrored super-cell for clean abutment, Step B)
├── precharge       layout
├── sense_amp       layout
├── write_driver    layout
├── colmux_2to1     layout
├── wl_driver       layout
├── row_decoder     layout  (built from NAND/NOR/INV leaf cells)
├── array_64x32     layout  (Step C — generated)
├── column_block    layout  (Step D — generated)
├── row_block       layout  (Step D — generated)
└── sram_2kb_top    layout  (Step E — generated)

skill/
├── 00_config.il        ; PDK layers, rules, pitches, lib name (Section 1 values)
├── 01_helpers.il       ; bbW/bbH, place(), strap(), connect() utilities
├── 10_leaf_pcells.il   ; optional pcDefinePCell definitions (Step A2)
├── 20_build_array.il   ; Step C
├── 30_build_periph.il  ; Step D
├── 40_build_top.il     ; Step E
├── 50_verify.il        ; Step F  (DRC/LVS)
└── 60_export.il        ; Step F/G (GDS stream + extraction)
run_all.il              ; loads the above in order
```

---

## 5. Step A — Leaf cells

### A1. Hand-drawn leaf cells (recommended for density)
Draw the 6T bitcell, sense amp, write driver, precharge, and standard logic cells
(INV/NAND/NOR for the decoder) once in the Virtuoso Layout Editor, DRC-clean and
**pitch-matched** (see Step B). SKILL will only *instantiate* these. This keeps the
density that matters and avoids fighting DRC in code.

The agent's job here is mostly to **verify** each leaf cell exists and to record its
bounding box / pin locations for the tiling math.

### A2. Parametric leaf cell via `pcDefinePCell` (optional, for sizing sweeps)
If a cell should be parametric (e.g., transistor widths), define a PCell. Skeleton:

```lisp
pcDefinePCell(
    list( ddGetObj("MY_SRAM_LIB") "nmos_param" "layout" )   ; lib cell view
    ;; ---- parameters: (name default) ; type inferred, or use (name "float" default)
    ( (w 0.4) (l 0.18) (fingers 1) )
    ;; ---- body: pcCellView is the implicit cellview being built ----
    let( (pitch x)
        pitch = w + 0.2                              ; example derived dim
        for( i 0 fingers-1
            x = i * pitch
            ;; active / poly / contacts — REPLACE layer names with PDK LPPs
            dbCreateRect(pcCellView list("active" "drawing") list(x:0.0  x+w:l))
            dbCreateRect(pcCellView list("poly"   "drawing") list(x+w/2-0.05:-0.1 x+w/2+0.05:l+0.1))
        )
        ;; create terminals/pins for G/D/S as needed for LVS
    )
)
```

Notes:
- Inside the body, **`pcCellView`** is the cellview you draw into (do not call
  `dbOpenCellViewByType` yourself).
- Parameters become editable on every placed instance and overridable via
  `dbCreateParamInst` (Section 3).
- Build derived geometry from parameters so one definition covers all sizes.
- Add proper pins/terminals so LVS can match against the SPICE `.subckt`.

---

## 6. Step B — Pitch-matching & abutment (the rule that makes SRAM tiling work)

SRAM layout works by **abutment**: adjacent cells *share* their boundary geometry so
bitlines/wordlines/power connect automatically when cells touch.

Rules the agent must enforce:
1. **Equal pitch.** Every cell that shares a column must have the same width; every
   cell that shares a row must have the same height. The bitcell sets the master
   pitch — all column peripherals (precharge, col-mux, SA, write driver) must be
   drawn to the **bitcell column pitch**; all row peripherals (WL drivers, decoder
   output stage) to the **bitcell row pitch**.
2. **Edge geometry on the boundary.** BL/BLB metal, WL metal, and VDD/VSS rails must
   land exactly on the cell boundary so neighbors connect by touching.
3. **Mirroring to share contacts.** Classic 6T cells share bitline/supply contacts
   with their neighbors by **mirroring every other cell**. Two clean ways:
   - **(Preferred) Build a `bitcell_2x2` super-cell** that already contains the
     four mirror orientations (R0, MY, MX, MXR90/R180) drawn so the 2×2 block
     tiles by simple translation. Then mosaic the *super-cell* 32×16 to fill 64×32.
   - **Or** loop and alternate orientation per cell (more code, more error-prone).

> The super-cell approach turns the whole array into one `dbCreateSimpleMosaic`
> call with no per-cell mirroring logic — strongly preferred.

---

## 7. Step C — Generate the 64 × 32 bitcell array (`20_build_array.il`)

Using the preferred 2×2 super-cell (each super-cell = 2 rows × 2 cols of bitcells):

```lisp
;; assumes config loaded: MY_SRAM_LIB, and bitcell_2x2 already drawn & DRC-clean
procedure( buildArray()
    let( (cv sc scW scH rowsSC colsSC)
        cv = dbOpenCellViewByType("MY_SRAM_LIB" "array_64x32" "layout" "maskLayout" "w")
        sc = dbOpenCellViewByType("MY_SRAM_LIB" "bitcell_2x2" "layout")
        scW = bbW(sc~>bBox)        ; super-cell width  (= 2 bitcell column pitches)
        scH = bbH(sc~>bBox)        ; super-cell height (= 2 bitcell row pitches)
        rowsSC = 64/2              ; 32 super-cell rows
        colsSC = 32/2             ; 16 super-cell cols
        ;; dbCreateSimpleMosaic(cv master name origin orient rows cols deltaY deltaX)
        dbCreateSimpleMosaic(cv sc "BITARR" 0.0:0.0 "R0" rowsSC colsSC scH scW)
        ;; promote WL (left edge) and BL/BLB (top/bottom edge) to array pins
        dbSave(cv)
        dbClose(cv)
        printf("array_64x32 built: %dx%d bitcells\n" 64 32)
    )
)
```

If you must tile single bitcells with alternating mirror instead:

```lisp
for( r 0 63
  for( c 0 31
     orient = cond(
        ( (and (evenp r) (evenp c)) "R0"  )
        ( (and (evenp r) (oddp  c)) "MY"  )
        ( (and (oddp  r) (evenp c)) "MX"  )
        ( t                         "R180")
     )
     dbCreateInst(cv bit (sprintf(nil "B_%d_%d" r c)) (c*cellW):(r*cellH) orient)
  )
)
```

---

## 8. Step D — Assemble peripherals by abutment (`30_build_periph.il`)

Each peripheral block is a **row or column of pitch-matched cells** abutted to the
array. Build a generic placer helper, then call it per block.

```lisp
;; place N copies of `master` in a row, abutting left-to-right starting at x0:y0
procedure( placeRow(cv master n x0 y0 orient)
    let( (m w x)
        m = master   w = bbW(m~>bBox)   x = x0
        for( i 0 n-1
            dbCreateInst(cv m (sprintf(nil "%s_%d" m~>cellName i)) x:y0 orient)
            x = x + w
        )
    )
)
```

Then, for the **column block** (16-bit periphery, pitched to the 32 columns):
- `precharge`  ×32 abutted across the top of the array (one per BL pair).
- `colmux_2to1` ×16 below precharge (selects 1 of 2 → 16 bits), gated by `A[0]`.
- `write_driver` ×16 and `sense_amp` ×16 below that, pitched to the 16 data bits.
- `output_latch` ×16 at the bottom.

For the **row block** (left of the array):
- `wl_driver` ×64 pitched to the bitcell rows, output abutting each WL.
- `row_decoder` (built by tiling INV/NAND/NOR leaf cells) feeding the WL drivers.

Stack the column block above/below the array and the row block to its left by
computing offsets from `array~>bBox`. Because everything is pitch-matched, the
BL/WL/supply geometry connects on abutment.

---

## 9. Step E — Top-level assembly, routing & pins (`40_build_top.il`)

```lisp
procedure( buildTop()
  let( (cv arr col row a0 c0 r0)
    cv  = dbOpenCellViewByType("MY_SRAM_LIB" "sram_2kb_top" "layout" "maskLayout" "w")
    arr = dbOpenCellViewByType("MY_SRAM_LIB" "array_64x32"  "layout")
    col = dbOpenCellViewByType("MY_SRAM_LIB" "column_block" "layout")
    row = dbOpenCellViewByType("MY_SRAM_LIB" "row_block"    "layout")
    ;; place array at origin; column block abutted on top; row block on left
    dbCreateInst(cv arr "I_ARR" 0.0:0.0 "R0")
    dbCreateInst(cv col "I_COL" 0.0:bbH(arr~>bBox) "R0")
    dbCreateInst(cv row "I_ROW" (-1*bbW(row~>bBox)):0.0 "R0")
    ;; --- power straps: wide M-top rails over the whole block, stitched with vias ---
    ;; --- top-level pins per Section 2 of the main spec ---
    dbSave(cv)  dbClose(cv)
  )
)
```

Routing/pins to add:
- **Power grid:** wide VDD/VSS straps on a top metal, dropped to the cell rails with
  vias (`dbCreateVia` arrays). Build a `strap()` helper.
- **Top-level pins** matching the HSPICE port list: `Clock`, `A[6:0]`, `D[15:0]`,
  `WEN`, `Q[15:0]`, plus `VDD`/`VSS`. Create a rect on the pin layer + label +
  `dbCreatePin`, with a terminal so LVS matches the netlist.
- Keep pin **names identical** to the SPICE `.subckt` ports so LVS lines up.

---

## 10. Step F — DRC, LVS, and GDS export (`50_verify.il`, `60_export.il`)

Invoke the verification tools your PDK supports (Assura, PVS, or Calibre) from
SKILL, or trigger them via the GUI menus the first time and script afterward.

```lisp
;; ---- GDS stream out (works regardless of DRC tool) ----
procedure( streamOut(lib cell file)
    let( (techId)
        techId = techGetTechFile(ddGetObj(lib))
        sstreamOutKeys = list(
            nil 'library     lib
            'topCell        cell
            'view           "layout"
            'outFile        file
            'techLib        techId~>libName     ; or the PDK techlib name
            'units          "micron"
            'convertPcellToGeometry t )
        leSstrmOutCellView(... )   ; or: ABISStreamOut / pipe to `strmout`
    )
)
```

Practical path most PDKs support:
- **GDS out:** `File → Export → Stream` (GUI) or the `strmout` command / SKILL
  `leSstreamOut`-family functions. Set the **layer map** and units to match the PDK.
- **DRC:** run the PDK DRC deck; fix violations (most will be pitch/enclosure issues
  in the *hand-drawn leaf cells*, not the tiling).
- **LVS:** compare the layout against the HSPICE `.subckt` netlist from the main
  spec. Pin names must match (Section 9).

---

## 11. Step G — Extraction → post-layout netlist for HSPICE (closes the loop)

This is what satisfies the "post-sim required" requirement in the main spec:
1. Run **parasitic extraction (PEX)** on the DRC/LVS-clean layout (QRC / PVS-PEX /
   Calibre xRC, per PDK).
2. Export the extracted netlist (with RC parasitics) in a **SPICE/HSPICE-compatible
   format** (often a `.spf`/`.sp` with the parasitic `.subckt`).
3. Swap this extracted netlist in for the schematic `.subckt` in the testbenches
   (`tb_write_read.sp`, `tb_timing.sp`) and re-run at 1 GHz across PVT corners.
4. The post-layout results are what you report for blocks A (array) and B (column
   periphery).

If full PEX is unavailable, fall back to the lumped `C_WL`/`C_BL` annotation
described in the main spec — but note it is an approximation, not true post-sim.

---

## 12. Execution order (`run_all.il`)

```lisp
load("skill/00_config.il")      ; PDK layers, lib name, pitches, rules
load("skill/01_helpers.il")     ; bbW/bbH, placeRow, strap, connect
load("skill/10_leaf_pcells.il") ; optional: define parametric leaf cells
;; (ensure hand-drawn leaf cells + bitcell_2x2 exist & are DRC-clean)
load("skill/20_build_array.il")  buildArray()
load("skill/30_build_periph.il") buildColumnBlock()  buildRowBlock()
load("skill/40_build_top.il")    buildTop()
load("skill/50_verify.il")       ; run DRC + LVS
load("skill/60_export.il")       streamOut("MY_SRAM_LIB" "sram_2kb_top" "sram_2kb.gds")
```

---

## 13. Gotchas / checklist for the agent

- **Snap to grid.** Round every computed coordinate to the manufacturing grid, or
  DRC will flagged off-grid geometry.
- **Layer names are PDK-specific.** Everything in `list("M1" "drawing")` style above
  is a placeholder — replace from the tech file (Section 1).
- **Pitch first, geometry second.** Establish the bitcell row/column pitch before
  drawing any peripheral; everything keys off it.
- **Use the 2×2 super-cell** to avoid per-cell mirroring logic in the array.
- **Pin names must equal SPICE port names** or LVS fails.
- **DRC the leaf cells before tiling** — a single bad leaf cell multiplies into 2048
  violations once arrayed.
- **Regenerate, don't hand-edit.** Keep the layout fully reproducible from the `.il`
  scripts so sizing changes re-run cleanly.
- **Verify orientations** (`R0/MX/MY/R180`) visually on a 2×2 corner before
  committing to the full 64×32 mosaic.

---

## 14. Values the user/PDK must supply before running

1. PDK name + tech library, and the design library attached to it.
2. Exact LPPs for: active/diffusion, poly, nwell/pwell, implants (n+/p+),
   contact, M1, via1, M2, (M3+ if used), pin/label layers.
3. Manufacturing grid + user units.
4. Min width/space and enclosure rules for the layers above (for pitch math).
5. Standard via definition names.
6. DRC/LVS/PEX tool available (Assura / PVS / Calibre) and the rule decks.
7. Confirmation of bitcell row pitch and column pitch (drives all tiling).

---

*End of Virtuoso/SKILL layout instructions. Pair with `SRAM_2kb_HSPICE_Spec.md`:
that defines the circuits and ports; this defines how to lay them out and get the
extracted netlist back for post-layout HSPICE simulation.*
