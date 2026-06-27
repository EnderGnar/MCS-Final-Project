"""Generate leaf cells.

Task 0:  minimum inverter (inv) and input_buffer (two cascaded invs).
Task A:  bitcell_6t -- 6-transistor SRAM bitcell.
Task B:  precharge, colmux_2to1, write_driver, sense_amp, output_latch.

All cells use ASAP7 7 nm FinFET (BSIM-CMG level 72). Sizing is expressed in
fin counts referencing params from globals.inc; see common.py for the
device-model names and the `fet()` helper.
"""

import os
import common as C


def gen_inv():
    """Minimum-size inverter (FinFET, sizing in fin counts)."""
    mp = C.fet("Mp", "out", "in", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_INV_P")
    mn = C.fet("Mn", "out", "in", "vss", "vss", C.NMOS_LOGIC, "NFIN_INV_N")
    txt = f"""\
* Minimum inverter.  Ports: in out vdd vss
.subckt inv in out vdd vss
{mp}
{mn}
.ends
"""
    C.write_file(os.path.join(C.CELLS, "inv.sp"), txt, "gen_cells")


def gen_input_buffer():
    """The 'one smallest buffer' mandated on every top-level input.

    Two cascaded minimum inverters -> non-inverting buffer; isolates the
    primary input from internal fanout (prevents 'infinite driving ability').
    """
    txt = """\
* One minimum-size buffer placed on every primary input (Clock, A, D, WEN, EN).
* Two cascaded inverters -> clean non-inverting restore of the 50 ps edges.
.subckt input_buffer in out vdd vss
Xi1 in  mid vdd vss inv
Xi2 mid out vdd vss inv
.ends
"""
    C.write_file(os.path.join(C.CELLS, "input_buffer.sp"), txt, "gen_cells")


# ---------------------------------------------------------------------------
# Task A: 6T bitcell
# ---------------------------------------------------------------------------

def gen_bitcell_6t():
    """6-transistor SRAM bitcell using ASAP7 sram-flavor devices.

    Port order: bl blb wl vdd vss
    Topology:
      - Cross-coupled CMOS inverters (left: stores q, right: stores qb)
      - Two NMOS access transistors gated by wl
    Sizing ratios from globals.inc:
      Read stability  (cell ratio)  : NFIN_PD / NFIN_PG  >= 1.2  (= 2/1 = 2.0)
      Write margin    (pass ratio)  : NFIN_PG / NFIN_PU  >= 1.0  (= 1/1 = 1.0, NMOS > PMOS)
    """
    # Cross-coupled inverter, left side (stores q)
    mpl = C.fet("Mpl", "q",   "qb",  "vdd", "vdd", C.PMOS_SRAM, "NFIN_PU")
    mnl = C.fet("Mnl", "q",   "qb",  "vss", "vss", C.NMOS_SRAM, "NFIN_PD")
    # Cross-coupled inverter, right side (stores qb)
    mpr = C.fet("Mpr", "qb",  "q",   "vdd", "vdd", C.PMOS_SRAM, "NFIN_PU")
    mnr = C.fet("Mnr", "qb",  "q",   "vss", "vss", C.NMOS_SRAM, "NFIN_PD")
    # Access transistors
    mal = C.fet("Mal", "bl",  "wl",  "q",   "vss", C.NMOS_SRAM, "NFIN_PG")
    mar = C.fet("Mar", "blb", "wl",  "qb",  "vss", C.NMOS_SRAM, "NFIN_PG")
    txt = """\
* 6T SRAM bitcell.  Ports: bl blb wl vdd vss
* ASAP7 sram-flavor devices; sizing in fin counts (globals.inc).
* Read stability : NFIN_PD/NFIN_PG = 2  (cell ratio >= 1.2 required)
* Writability    : NFIN_PG/NFIN_PU = 1  (NMOS pass > PMOS keeper by device asymmetry)
.subckt bitcell_6t bl blb wl vdd vss
* cross-coupled inverters
{mpl}
{mnl}
{mpr}
{mnr}
* access transistors (NMOS pass-gates selected by wordline)
{mal}
{mar}
.ends
""".format(mpl=mpl, mnl=mnl, mpr=mpr, mnr=mnr, mal=mal, mar=mar)
    C.write_file(os.path.join(C.CELLS, "bitcell_6t.sp"), txt, "gen_cells")


# ---------------------------------------------------------------------------
# Task B: column peripherals
# ---------------------------------------------------------------------------

def gen_precharge():
    """Precharge / equalize cell (×32 in the column block).

    Port order: bl blb pcb vdd
    pcb is active-LOW: when pcb=0, Mp1 and Mp2 pull bl and blb to VDD,
    and Meq equalizes them.  All devices are PMOS logic-flavor (pmos_rvt).
    """
    mp1 = C.fet("Mp1", "bl",  "pcb", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_PC")
    mp2 = C.fet("Mp2", "blb", "pcb", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_PC")
    meq = C.fet("Meq", "bl",  "pcb", "blb", "vdd", C.PMOS_LOGIC, "NFIN_PC")
    txt = """\
* Precharge / equalize cell.  Ports: bl blb pcb vdd
* pcb active-LOW: pulls bl, blb to VDD and equalizes when pcb=0.
* All three PMOS are logic-flavor (pmos_rvt); sized by NFIN_PC.
.subckt precharge bl blb pcb vdd
{mp1}
{mp2}
{meq}
.ends
""".format(mp1=mp1, mp2=mp2, meq=meq)
    C.write_file(os.path.join(C.CELLS, "precharge.sp"), txt, "gen_cells")


def gen_colmux_2to1():
    """2:1 column multiplexer (×16 in the column block).

    Port order: bl0 blb0 bl1 blb1 sel selb dbl dblb vdd vss
    sel = A[0] (buffered).  When sel=0: connect col-0 (bl0/blb0) to dbl/dblb.
    When sel=1: connect col-1 (bl1/blb1) to dbl/dblb.
    Bit-interleaved: data bit i uses physical columns 2i (sel=0) and 2i+1 (sel=1).

    Transmission-gate implementation (NMOS + PMOS in parallel) for full-swing
    bidirectional pass; TG_col0 closed when sel=0 (selb=1), TG_col1 when sel=1.
    """
    def tg(pfx, a_port, b_port, gate_n, gate_p):
        n = C.fet("Mn_" + pfx, a_port, gate_n, b_port, "vss", C.NMOS_LOGIC, "NFIN_CM")
        p = C.fet("Mp_" + pfx, a_port, gate_p, b_port, "vdd", C.PMOS_LOGIC, "NFIN_CM")
        return n + "\n" + p

    tg_bl0  = tg("bl0",  "dbl",  "bl0",  "selb", "sel")
    tg_blb0 = tg("blb0", "dblb", "blb0", "selb", "sel")
    tg_bl1  = tg("bl1",  "dbl",  "bl1",  "sel",  "selb")
    tg_blb1 = tg("blb1", "dblb", "blb1", "sel",  "selb")
    txt = """\
* 2:1 column mux (transmission-gate).  Ports: bl0 blb0 bl1 blb1 sel selb dbl dblb vdd vss
* sel=A[0].  sel=0 -> col-0 (bl0/blb0); sel=1 -> col-1 (bl1/blb1).
* Bit-interleaved: data bit i uses physical columns 2i and 2i+1.
.subckt colmux_2to1 bl0 blb0 bl1 blb1 sel selb dbl dblb vdd vss
* TG for column 0 (closed when sel=0, selb=1)
{tg_bl0}
{tg_blb0}
* TG for column 1 (closed when sel=1, selb=0)
{tg_bl1}
{tg_blb1}
.ends
""".format(tg_bl0=tg_bl0, tg_blb0=tg_blb0, tg_bl1=tg_bl1, tg_blb1=tg_blb1)
    C.write_file(os.path.join(C.CELLS, "colmux_2to1.sp"), txt, "gen_cells")


def gen_write_driver():
    """Write driver (×16 in the column block).

    Port order: dbl dblb din wr_en vdd vss
    When wr_en=1: pull dbl or dblb LOW based on din.
      din=0 -> dbl pulled low  (write 0 into cell: bl discharges)
      din=1 -> dblb pulled low (write 1 into cell: blb discharges)
    When wr_en=0: both NMOS stacks are OFF (high-Z on dbl/dblb).

    Stacked-NMOS AND pull-down: two series NMOS form the AND of wr_en and din/din_b.
    An internal inv generates din_b.  NMOS are logic-flavor; NFIN_WD per device in
    the stack (effective net strength ≈ NFIN_WD/2 fins).
    """
    xi = "Xi_dinb din din_b vdd vss inv"
    # Pull dbl low when wr_en=1 AND din_b=1 (i.e. din=0)
    n_dbl_1 = C.fet("Mn_dbl_1", "dbl",    "din_b", "nd_dbl",  "vss", C.NMOS_LOGIC, "NFIN_WD")
    n_dbl_2 = C.fet("Mn_dbl_2", "nd_dbl", "wr_en", "vss",     "vss", C.NMOS_LOGIC, "NFIN_WD")
    # Pull dblb low when wr_en=1 AND din=1
    n_dblb_1 = C.fet("Mn_dblb_1", "dblb",    "din",   "nd_dblb", "vss", C.NMOS_LOGIC, "NFIN_WD")
    n_dblb_2 = C.fet("Mn_dblb_2", "nd_dblb", "wr_en", "vss",     "vss", C.NMOS_LOGIC, "NFIN_WD")
    txt = """\
* Write driver.  Ports: dbl dblb din wr_en vdd vss
* wr_en=1: stacked NMOS pull dbl or dblb low based on din.  wr_en=0: high-Z.
* din=0 -> dbl pulled low; din=1 -> dblb pulled low.
.subckt write_driver dbl dblb din wr_en vdd vss
* Internal: invert din to generate din_b
{xi}
* Pull dbl low when wr_en=1 AND din=0 (din_b=1): series Mn_dbl_1 / Mn_dbl_2
{n_dbl_1}
{n_dbl_2}
* Pull dblb low when wr_en=1 AND din=1: series Mn_dblb_1 / Mn_dblb_2
{n_dblb_1}
{n_dblb_2}
.ends
""".format(xi=xi, n_dbl_1=n_dbl_1, n_dbl_2=n_dbl_2,
           n_dblb_1=n_dblb_1, n_dblb_2=n_dblb_2)
    C.write_file(os.path.join(C.CELLS, "write_driver.sp"), txt, "gen_cells")


def gen_sense_amp():
    """Latch-type (cross-coupled) voltage sense amplifier (×16).

    Port order: dbl dblb sae sout soutb vdd vss
    sae is active-HIGH (fire when sae=1).

    Topology (classic differential voltage-mode SA):
      Precharge  : PMOS with gate=sae, pulls sout/soutb to VDD when sae=0.
      Diff pair  : NMOS gates connected to dbl/dblb; share a tail node.
      Latch load : Cross-coupled PMOS (positive-feedback to resolve).
      Tail enable: NMOS with gate=sae; connects tail to VSS when sae=1.

    ASAP7 sram-flavor devices for diff pair and latch (best matching / Vt control).
    Logic-flavor (rvt) for the precharge PMOS (non-critical path).
    """
    # Precharge PMOS: gate=sae, ON when sae=0 (PMOS turns on when gate=LOW)
    mpc_p = C.fet("Mpcp", "sout",  "sae", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_SA_PC")
    mpc_n = C.fet("Mpcn", "soutb", "sae", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_SA_PC")
    # Cross-coupled PMOS latch load
    mpp = C.fet("Mpp", "sout",  "soutb", "vdd", "vdd", C.PMOS_SRAM, "NFIN_SA_P")
    mpn = C.fet("Mpn", "soutb", "sout",  "vdd", "vdd", C.PMOS_SRAM, "NFIN_SA_P")
    # Differential NMOS input pair.
    # Drain assignment sets output polarity: Mnn(gate=dblb) drives sout, so when
    # dbl < dblb (cell stores 0 -> bl discharges) Mnn pulls sout LOW -> Q=0. Correct.
    mnp = C.fet("Mnp", "soutb", "dbl",  "tail", "vss", C.NMOS_SRAM, "NFIN_SA_N")
    mnn = C.fet("Mnn", "sout",  "dblb", "tail", "vss", C.NMOS_SRAM, "NFIN_SA_N")
    # Tail enable NMOS
    mnen = C.fet("Mnen", "tail", "sae", "vss", "vss", C.NMOS_SRAM, "NFIN_SA_EN")
    txt = """\
* Latch-type voltage sense amplifier.  Ports: dbl dblb sae sout soutb vdd vss
* sae=1 fires the SA; sae=0 precharges sout/soutb to VDD.
* Precharge: pmos_rvt (non-critical). Diff pair + latch: pmos/nmos_sram (matching).
* Resolves: dbl < dblb -> sout=0, soutb=1  (dblb pulls sout branch harder via Mnn)
.subckt sense_amp dbl dblb sae sout soutb vdd vss
* Precharge sout/soutb to VDD when sae=0 (PMOS gate=sae, ON when gate=LOW)
{mpc_p}
{mpc_n}
* Cross-coupled PMOS latch load (positive feedback)
{mpp}
{mpn}
* Differential NMOS input pair (gates driven by dbl/dblb)
{mnp}
{mnn}
* Tail enable NMOS: connects tail to VSS when sae=1
{mnen}
.ends
""".format(mpc_p=mpc_p, mpc_n=mpc_n, mpp=mpp, mpn=mpn,
           mnp=mnp, mnn=mnn, mnen=mnen)
    C.write_file(os.path.join(C.CELLS, "sense_amp.sp"), txt, "gen_cells")


def gen_output_latch():
    """D-latch output register (×16 in the column block).

    Port order: sout soutb clk_lat q vdd vss
    Transparent when clk_lat=1; holds when clk_lat=0.

    Implementation: transmission-gate D-latch.
      Forward TG (clk_lat=1): passes sout to internal q_m.
      Two cascaded inverters: q_m -> q_b -> q (non-inverting output).
      Feedback TG (clk_lat=0): feeds q back to q_m (2 inversions = positive feedback = bistable).
    soutb is an unused input port included for interface completeness; it is
    tied through a 1 G resistor to vss to avoid a floating-node warning.
    """
    xi_clk = "Xi_clk  clk_lat clk_b   vdd vss inv"
    mn_f   = C.fet("Mn_f",  "q_m", "clk_lat", "sout",  "vss", C.NMOS_LOGIC, "NFIN_OL")
    mp_f   = C.fet("Mp_f",  "q_m", "clk_b",   "sout",  "vdd", C.PMOS_LOGIC, "NFIN_OL")
    xi1    = "Xi1     q_m q_b   vdd vss inv"
    xi2    = "Xi2     q_b q     vdd vss inv"
    mn_fb  = C.fet("Mn_fb", "q_m", "clk_b",   "q",     "vss", C.NMOS_LOGIC, "NFIN_OL")
    mp_fb  = C.fet("Mp_fb", "q_m", "clk_lat", "q",     "vdd", C.PMOS_LOGIC, "NFIN_OL")
    txt = """\
* D-latch output register.  Ports: sout soutb clk_lat q vdd vss
* Transparent (follows sout) when clk_lat=1; holds Q when clk_lat=0.
* soutb: included for interface completeness, tied to vss via 1 G (unused).
.subckt output_latch sout soutb clk_lat q vdd vss
* Clock complement
{xi_clk}
* Forward transmission gate: passes sout -> q_m when clk_lat=1
{mn_f}
{mp_f}
* Storage inverters: q_m -> q_b -> q (non-inverting from q_m to q)
{xi1}
{xi2}
* Feedback transmission gate: q->q_m when clk_lat=0 (2-inversion loop = positive feedback)
{mn_fb}
{mp_fb}
* soutb tie-off (prevents floating-node HSPICE warning; 1 G is negligible load)
Rtie soutb vss 1G
.ends
""".format(xi_clk=xi_clk, mn_f=mn_f, mp_f=mp_f,
           xi1=xi1, xi2=xi2, mn_fb=mn_fb, mp_fb=mp_fb)
    C.write_file(os.path.join(C.CELLS, "output_latch.sp"), txt, "gen_cells")


# ---------------------------------------------------------------------------
# Task E: replica column
# ---------------------------------------------------------------------------

def gen_replica_column():
    """Replica column for self-timed SAE generation (Task E).

    Port order: wl_rep bl_rep done vdd vss

    One 6T bitcell (same nfin as the real array) stores 0 so that bl_rep
    discharges when wl_rep asserts -- identical to a real read.  A single
    min-size inverter acts as a threshold comparator: done goes HIGH when
    bl_rep drops below ~VDD/2.

    The replica BL cap (C_BL_REP = 15 fF) is deliberately smaller than the
    real BL cap (C_BL = 50 fF) so the discharge completes in ~200-300 ps at
    TT, firing rep_done before the N_SAE delay chain (~300 ps) in control.sp.
    Because the bitcell device is identical to the real array, the discharge
    rate scales with PVT, so sae timing self-adjusts across all corners.

    blb_rep is tied to VDD through 1 G to prevent a floating-node warning;
    the stored-0 bitcell does not discharge blb_rep (access Txrep.Mar has
    Vgs = 0 on its storage node side when q=0).

    Testbench initialisation required (real precharge is external):
      .ic V(<inst>.Xrep.q)=0 V(<inst>.Xrep.qb)=VDD  $ bitcell stores 0
      .ic V(bl_rep)=VDD                               $ BL starts precharged
    """
    txt = """\
* Replica column for self-timed SAE (Task E).  Ports: wl_rep bl_rep done vdd vss
* One bitcell_6t stores 0: bl_rep discharges when wl_rep asserts (worst-case read).
* Threshold: standard inverter, done=0 while bl_rep=VDD, done=1 when bl_rep<~VDD/2.
* C_BL_REP (15 fF) << C_BL (50 fF): discharge ~3x faster -> fires rep_done before
* the N_SAE fixed delay chain; PVT tracking preserved because bitcell device is
* identical to the real array.
.subckt replica_column wl_rep bl_rep done vdd vss
* Active replica bitcell: stored-0 (init .ic q=0 qb=VDD in testbench / top-level)
Xrep  bl_rep blb_rep wl_rep vdd vss  bitcell_6t
* Replica BL load cap (15 fF; tune C_BL_REP in globals.inc for timing margin)
Cbl_rep  bl_rep   vss  C_BL_REP
* Tie blb_rep to VDD: no driver for blb_rep in stored-0 scenario; 1 G is negligible
Rblb_rep blb_rep vdd 1G
* Threshold detector: done = NOT(bl_rep) trips at ~VDD/2 -> HIGH when BL discharged
Xdet  bl_rep  done  vdd vss  inv
.ends
"""
    C.write_file(os.path.join(C.CELLS, "replica_column.sp"), txt, "gen_cells")


def main():
    gen_inv()
    gen_input_buffer()
    gen_bitcell_6t()
    gen_precharge()
    gen_colmux_2to1()
    gen_write_driver()
    gen_sense_amp()
    gen_output_latch()
    gen_replica_column()


if __name__ == "__main__":
    main()
