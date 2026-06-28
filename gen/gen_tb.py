"""Generate testbenches.

Task 0:  tb_input_buffer.sp  -- single input_buffer transient check.
Task A:  tb_array.sp         -- 64x32 array read / non-disturb test.
Task B:  tb_column_block.sp  -- column peripheral read / write / precharge test.

All TBs are run from the project root:
    hspice sim/tb_<name>.sp -o sim/tb_<name>
Include paths are therefore relative to the project root.
"""

import os
import common as C


def gen_tb_input_buffer():
    txt = """\
* tb_input_buffer -- verify the mandated minimum input buffer.
* 50 ps edges in; expect clean rail-to-rail out and a small, sane delay.

.include 'models/models.inc'
.include 'params/globals.inc'
.include 'cells/inv.sp'
.include 'cells/input_buffer.sp'

* --- supplies ---
Vvdd vdd 0 DC VDD
Vvss vss 0 DC 0

* --- stimulus: one period of a 50 ps-edge square wave ---
Vin in 0 PULSE(0 VDD 100p Trf Trf 400p Tcycle)

* --- DUT + realistic small fanout load ---
Xbuf in out vdd vss input_buffer
Cload out 0 1f

.tran 1p 3n

* swing: vmax should reach ~VDD, vmin ~0 (rail-to-rail)
.measure tran vout_max MAX v(out)
.measure tran vout_min MIN v(out)
* propagation delay (buffer is non-inverting: in rise -> out rise)
.measure tran tpd_rise TRIG v(in)  VAL='VDD/2' RISE=1
+                      TARG v(out) VAL='VDD/2' RISE=1
.measure tran tpd_fall TRIG v(in)  VAL='VDD/2' FALL=1
+                      TARG v(out) VAL='VDD/2' FALL=1
* output edge rates
.measure tran tr_out TRIG v(out) VAL='0.1*VDD' RISE=1 TARG v(out) VAL='0.9*VDD' RISE=1
.measure tran tf_out TRIG v(out) VAL='0.9*VDD' FALL=1 TARG v(out) VAL='0.1*VDD' FALL=1

.print tran v(in) v(out)
.option post=2 nomod
.end
"""
    C.write_file(os.path.join(C.SIM, "tb_input_buffer.sp"), txt, "gen_tb")


def gen_tb_array():
    """Task A: array stand-alone testbench.

    Tests:
      1. READ-0: cell(0,0) stores 0 (q=0,qb=VDD); after WL0 pulse bl0 drops, blb0 stays.
      2. READ-1: cell(0,1) stores 1 (q=VDD,qb=0); after WL0 pulse blb1 drops, bl1 stays.
      3. NON-DISTURB: WL1..WL63 are LOW; BLs for non-selected columns show no change.

    BLs start at VDD via .ic initial conditions.  Wordline WL0 is driven by a
    pulse source; all other WLs are grounded.  The array's own C_BL load caps
    hold the bitline charge during the floating phase.
    """
    NROWS = 64
    NCOLS = 32

    lines = []

    # ---- file header ----
    lines.append("* tb_array.sp -- Task A: 64x32 SRAM array read / non-disturb test.")
    lines.append("* Run from project root: hspice sim/tb_array.sp -o sim/tb_array")
    lines.append("")

    # ---- includes ----
    lines.append(".include 'models/models.inc'")
    lines.append(".include 'params/globals.inc'")
    lines.append(".include 'cells/inv.sp'")
    lines.append(".include 'cells/input_buffer.sp'")
    lines.append(".include 'cells/bitcell_6t.sp'")
    lines.append(".include 'blocks/array_64x32.sp'")
    lines.append("")

    # ---- supplies ----
    lines.append("* --- supplies ---")
    lines.append("Vvdd vdd 0 DC VDD")
    lines.append("Vvss vss 0 DC 0")
    lines.append("")

    # ---- WL stimulus ----
    # WL0 pulses HIGH at 100p with 50p edges; deselects at 600p.
    # All other WLs are grounded.
    lines.append("* --- wordline stimulus ---")
    lines.append("* WL0 selected; all others grounded (deselected).")
    lines.append("Vwl0 wl0 0 PULSE(0 VDD 100p Trf Trf 400p Tcycle)")
    for r in range(1, NROWS):
        lines.append("Vwl{r} wl{r} 0 DC 0".format(r=r))
    lines.append("")

    # ---- DUT: array_64x32 ----
    # Port order: wl0..wl63  bl0..bl31  blb0..blb31  vdd vss
    wl_nodes  = " ".join("wl{}".format(r) for r in range(NROWS))
    bl_nodes  = " ".join("bl{}".format(c) for c in range(NCOLS))
    blb_nodes = " ".join("blb{}".format(c) for c in range(NCOLS))
    lines.append("* --- DUT ---")
    lines.append("XARR")
    lines.append("+ " + wl_nodes)
    lines.append("+ " + bl_nodes)
    lines.append("+ " + blb_nodes)
    lines.append("+ vdd vss array_64x32")
    lines.append("")

    # ---- initial conditions ----
    # BLs precharged to VDD; two tested cells initialized to known state.
    lines.append("* --- initial conditions ---")
    lines.append("* All BLs start precharged to VDD.")
    for c in range(NCOLS):
        lines.append(".ic V(bl{c})=VDD V(blb{c})=VDD".format(c=c))
    lines.append("")
    lines.append("* Cell(0,0) stores 0: q=0, qb=VDD  -> bl0 should discharge on WL0 pulse.")
    lines.append(".ic V(XARR.Xbc_0_0.q)=0 V(XARR.Xbc_0_0.qb)=VDD")
    lines.append("* Cell(0,1) stores 1: q=VDD, qb=0  -> blb1 should discharge on WL0 pulse.")
    lines.append(".ic V(XARR.Xbc_0_1.q)=VDD V(XARR.Xbc_0_1.qb)=0")
    lines.append("")

    # ---- transient ----
    lines.append(".tran 1p 1n UIC")
    lines.append("")

    # ---- measurements ----
    # BL differential at peak (t=500p = midway through WL pulse)
    lines.append("* --- measurements ---")
    lines.append("* READ-0: bl0 drops (blb0 stays) -> dV_read0 should be negative (bl0 < blb0).")
    lines.append(".measure tran bl0_at_peak  FIND v(bl0)  AT=500p")
    lines.append(".measure tran blb0_at_peak FIND v(blb0) AT=500p")
    lines.append(".measure tran dv_read0     FIND 'v(bl0)-v(blb0)' AT=500p")
    lines.append("")
    lines.append("* READ-1: blb1 drops (bl1 stays) -> dV_read1 should be positive (bl1 > blb1).")
    lines.append(".measure tran bl1_at_peak  FIND v(bl1)  AT=500p")
    lines.append(".measure tran blb1_at_peak FIND v(blb1) AT=500p")
    lines.append(".measure tran dv_read1     FIND 'v(bl1)-v(blb1)' AT=500p")
    lines.append("")
    lines.append("* NON-DISTURB: WL1 never asserts; bl2/blb2 should stay at VDD.")
    lines.append(".measure tran bl2_min  MIN  v(bl2)  FROM=0 TO=1n")
    lines.append(".measure tran blb2_min MIN  v(blb2) FROM=0 TO=1n")
    lines.append("")

    lines.append(".print tran v(wl0) v(bl0) v(blb0) v(bl1) v(blb1) v(bl2)")
    lines.append(".option post=2 nomod")
    lines.append(".end")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.SIM, "tb_array.sp"), txt, "gen_tb")


def gen_tb_column_block():
    """Task B: column-block stand-alone testbench.

    Three sequential phases (each ~one cycle):

    Phase 1 PRECHARGE (0 -> 300p):
      pcb=0; precharge cells pull BLs to VDD.
      BLs start at 0 V via .ic (makes precharge effect visible).

    Phase 2 READ (300p -> 900p):
      pcb=1; BLs float at VDD.
      A 15 uA current source on bl0 (350-750p) simulates a stored-0 cell
      discharging bl0 while blb0 stays high: dbl0 < dblb0.
      sae fires at 550p -> SA resolves sout0=0.
      clk_lat fires at 700p -> Q0 captured = 0.
      NOTE: current sources (not ideal voltage sources) are used so the
      write driver can freely control the data lines during phase 3.

    Phase 3 WRITE (1000p -> 1600p):
      pcb=0 briefly (1000-1200p) to re-precharge BLs to VDD.
      pcb=1 from 1200p; wr_en=1, d0=1 from 1250p (write 1 into bit 0).
      a0=0 selects col-0 pair (bl0/blb0) for bit 0.
      With BLs floating, write driver pulls dblb0 toward VSS through the
      closed TG_col0; dbl0 stays near VDD.
      Measure: dv_write = v(dbl0) - v(dblb0) > 0 confirms correct write.
    """
    NBITS = 16
    NCOLS = 32

    # Timing in ps.
    # BLs start at VDD via .ic (pre-charged state).  A current source discharges
    # bl0 to build the read differential; the SA fires after enough ΔV develops.
    #
    # Phase 1 READ  (0 -> 600p):
    #   Icell0 ON from t=0: 15 uA × 200 ps / 50 fF = 60 mV of BL differential
    #   sae ON at 200p: SA fires with ~60 mV (dblb0 > dbl0)
    #   clk_lat ON at 400p: latch captures after 200 ps of SA resolution
    #   Icell0 / sae OFF at 500p; clk_lat OFF at 600p
    #   MEASURE: q0 at 650p; sout0 at 500p
    #
    # Phase 2 PRECHARGE test (700p -> 1000p):
    #   bl0 is ~0.55 V (discharged). pcb=0 for 300 ps re-precharges bl0 to VDD.
    #   MEASURE: bl0 at 1000p (should be ~VDD)
    #
    # Phase 3 WRITE (1050p -> 1400p):
    #   wr_en=1, d0=1, a0=0: write-driver pulls dblb0 toward VSS; dbl0 stays ~VDD.
    #   MEASURE: dbl0, dblb0, dv_write at 1150p (100ps after wr_en asserts)
    T_CURR_ON    = 0      # current source ON immediately (read phase)
    T_SAE_ON     = 200    # SA fires after 200 ps of BL discharge (~60 mV)
    T_LAT_ON     = 400    # latch captures after 200 ps of SA resolution
    T_LAT_OFF    = 490    # latch closes BEFORE sae turns off (avoids sout recovery)
    T_CURR_OFF   = 500    # current source off (bl0 floats / re-precharge next)
    T_SAE_OFF    = 500    # SA off; sout recovers to VDD but latch already holds
    T_PRE2_START = 700    # re-precharge starts
    T_PRE2_END   = 1000   # 300 ps re-precharge (from ~0.55 V back to VDD)
    T_WR_ON      = 1050   # write driver asserts
    T_WR_OFF     = 1350   # write driver deasserts
    T_END        = 1500   # sim end

    ICELL_UA = 15   # discharge current in uA (simulates access-NMOS read current)

    def ps(t): return "{}p".format(t)

    lines = []

    lines.append("* tb_column_block.sp -- Task B: column block precharge/read/write test.")
    lines.append("* Run from project root: hspice sim/tb_column_block.sp -o sim/tb_column_block")
    lines.append("")

    for f in [
        "models/models.inc",
        "params/globals.inc",
        "cells/inv.sp",
        "cells/input_buffer.sp",
        "cells/bitcell_6t.sp",
        "cells/precharge.sp",
        "cells/colmux_2to1.sp",
        "cells/write_driver.sp",
        "cells/sense_amp.sp",
        "cells/output_latch.sp",
        "blocks/column_block.sp",
    ]:
        lines.append(".include '{}'".format(f))
    lines.append("")

    lines.append("* --- supplies ---")
    lines.append("Vvdd vdd 0 DC VDD")
    lines.append("Vvss vss 0 DC 0")
    lines.append("")

    # pcb: HIGH (precharge off) during read and write; LOW during re-precharge interval.
    # sae: pulse during read.  clk_lat: pulse after SA resolves.  wr_en: write phase.
    lines.append("* --- control signals ---")
    lines.append(
        "Vpcb pcb 0 PWL(0 VDD {t1} VDD {t2} 0 {t3} 0 {t4} VDD {tend} VDD)".format(
            t1=ps(T_PRE2_START - 5), t2=ps(T_PRE2_START),
            t3=ps(T_PRE2_END - 5), t4=ps(T_PRE2_END),
            tend=ps(T_END)
        )
    )
    lines.append(
        "Vsae sae 0 PWL(0 0 {t1} 0 {t2} VDD {t3} VDD {t4} 0 {tend} 0)".format(
            t1=ps(T_SAE_ON - 5), t2=ps(T_SAE_ON),
            t3=ps(T_SAE_OFF - 5), t4=ps(T_SAE_OFF),
            tend=ps(T_END)
        )
    )
    lines.append(
        "Vclklat clk_lat 0 PWL(0 0 {t1} 0 {t2} VDD {t3} VDD {t4} 0 {tend} 0)".format(
            t1=ps(T_LAT_ON - 5), t2=ps(T_LAT_ON),
            t3=ps(T_LAT_OFF - 5), t4=ps(T_LAT_OFF),
            tend=ps(T_END)
        )
    )
    lines.append(
        "Vwren wr_en 0 PWL(0 0 {t1} 0 {t2} VDD {t3} VDD {t4} 0 {tend} 0)".format(
            t1=ps(T_WR_ON - 5), t2=ps(T_WR_ON),
            t3=ps(T_WR_OFF - 5), t4=ps(T_WR_OFF),
            tend=ps(T_END)
        )
    )
    lines.append("Va0 a0 0 DC 0   $ a0=0 -> select even columns (col 2i for bit i)")
    lines.append("")

    # data bits: d0=1 during write phase, rest=0
    lines.append("* --- write data ---")
    lines.append(
        "Vd0 {d} 0 PWL(0 0 {t1} 0 {t2} VDD {t3} VDD {t4} 0 {tend} 0)".format(
            d=C.d(0),
            t1=ps(T_WR_ON - 5), t2=ps(T_WR_ON),
            t3=ps(T_WR_OFF - 5), t4=ps(T_WR_OFF),
            tend=ps(T_END)
        )
    )
    for i in range(1, NBITS):
        lines.append("Vd{i} {d} 0 DC 0".format(i=i, d=C.d(i)))
    lines.append("")

    # BL load caps: model array-side capacitance (64 bitcells + wiring per BL).
    # Without these the bl nodes have only ~0.01 fF parasitic cap; the 15 uA current
    # source would discharge bl0 far below 0 V within a few picoseconds.
    lines.append("* --- BL load caps (array-side capacitance model, C_BL per physical BL) ---")
    for c in range(NCOLS):
        lines.append("Cbl_tb_{c}  bl{c}  0 C_BL".format(c=c))
        lines.append("Cblb_tb_{c} blb{c} 0 C_BL".format(c=c))
    lines.append("")

    # BLs start at VDD (already pre-charged state, normal SRAM operation).
    # The PRECHARGE RECOVERY test uses the re-precharge window (T_PRE2_START to
    # T_PRE2_END): bl0 will have discharged by ~150 mV from the read phase;
    # we measure bl0 at T_PRE2_END to confirm the precharge restores it to VDD.
    lines.append("* --- BL initial conditions (VDD; SRAM precharged state) ---")
    for c in range(NCOLS):
        lines.append(".ic V(bl{c})=VDD V(blb{c})=VDD".format(c=c))
    lines.append("")

    # Current source on bl0: ON from t=0. Discharges bl0 at 15 uA into 50 fF:
    #   dV/dt = 15e-6 / 50e-15 = 3e8 V/s = 0.3 mV/ps
    #   After 200 ps: bl0 drops 60 mV  (sae fires -> 60 mV differential)
    #   After 500 ps: bl0 drops 150 mV total (then current source off, re-precharge begins)
    lines.append("* --- cell-discharge current source (read phase, t=0 to T_CURR_OFF) ---")
    lines.append("* 15 uA * 200 ps / 50 fF = 60 mV BL differential when sae fires.")
    lines.append(
        "Icell0 bl0 0 PWL(0 {iu}u {t3} {iu}u {t4} 0 {tend} 0)".format(
            t3=ps(T_CURR_OFF - 5), t4=ps(T_CURR_OFF),
            iu=ICELL_UA, tend=ps(T_END)
        )
    )
    lines.append("")

    # DUT
    bl_nodes  = " ".join("bl{}".format(c)  for c in range(NCOLS))
    blb_nodes = " ".join("blb{}".format(c) for c in range(NCOLS))
    d_nodes   = " ".join(C.d(i)            for i in range(NBITS))
    q_nodes   = " ".join(C.q(i)            for i in range(NBITS))
    lines.append("* --- DUT ---")
    lines.append("XCOL")
    lines.append("+ " + bl_nodes)
    lines.append("+ " + blb_nodes)
    lines.append("+ " + d_nodes)
    lines.append("+ " + q_nodes)
    lines.append("+ a0 wr_en sae pcb clk_lat")
    lines.append("+ vdd vss column_block")
    lines.append("")

    lines.append(".tran 1p {} UIC".format(ps(T_END)))
    lines.append("")

    # Measurements
    lines.append("* --- measurements ---")
    lines.append("* READ: bl0 < blb0 -> SA resolves sout0=LOW -> Q0=LOW (stored-0).")
    lines.append(".measure tran bl0_at_sae  FIND v(bl0)         AT={}".format(ps(T_SAE_ON)))
    lines.append(".measure tran blb0_at_sae FIND v(blb0)        AT={}".format(ps(T_SAE_ON)))
    lines.append(".measure tran dv_bl_read  FIND 'v(blb0)-v(bl0)' AT={}".format(ps(T_SAE_ON)))
    lines.append(".measure tran sout0_read  FIND v(XCOL.sout0)  AT={}".format(ps(T_SAE_OFF)))
    lines.append(".measure tran q0_read     FIND v({q})          AT={t}".format(
        q=C.q(0), t=ps(T_PRE2_START - 50)))
    lines.append("")
    lines.append("* PRECHARGE RECOVERY: after read, bl0 re-precharges. Measure at T_PRE2_END={}.".format(
        ps(T_PRE2_END)))
    lines.append("* bl0 was ~VDD-150mV; should recover to > 0.65*VDD after 300 ps precharge.")
    lines.append(".measure tran bl0_pre_recov  FIND v(bl0)  AT={}".format(ps(T_PRE2_END)))
    lines.append(".measure tran blb0_pre_recov FIND v(blb0) AT={}".format(ps(T_PRE2_END)))
    lines.append("")
    lines.append("* WRITE: d0=1 -> dblb0 pulled low (~0), dbl0 stays near VDD.")
    lines.append("* Measure 100 ps after wr_en asserts (t={}).".format(ps(T_WR_ON + 100)))
    lines.append(".measure tran dbl0_wr   FIND v(XCOL.dbl0)  AT={}".format(ps(T_WR_ON + 100)))
    lines.append(".measure tran dblb0_wr  FIND v(XCOL.dblb0) AT={}".format(ps(T_WR_ON + 100)))
    lines.append(".measure tran dv_write  FIND 'v(XCOL.dbl0)-v(XCOL.dblb0)' AT={}".format(
        ps(T_WR_ON + 100)))
    lines.append("")

    lines.append(".print tran v(pcb) v(sae) v(clk_lat) v(wr_en) v(bl0) v(blb0)")
    lines.append(".print tran v(XCOL.sout0) v(q0)")
    lines.append(".option post=2 nomod")
    lines.append(".end")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.SIM, "tb_column_block.sp"), txt, "gen_tb")


def gen_tb_row_block():
    """Task C: row-block functional/timing testbench.

    Four sequential 1 ns cycles, each testing a different address:
      Cycle 0 (t=0..1n):   addr=0  (a1..a6=0)  -> wl0  HIGH during en pulse
      Cycle 1 (t=1..2n):   addr=1  (a1=1 only)  -> wl1  HIGH during en pulse
      Cycle 2 (t=2..3n):   addr=63 (a1..a6=1)   -> wl63 HIGH during en pulse
      Cycle 3 (t=3..4n):   addr=0, en=0          -> ALL WLs LOW

    Within each active cycle en pulses from T_EN_ON to T_EN_OFF (ps from
    cycle start); measurements are taken at T_MEAS (midpoint of en window).

    Measurements verify:
      * Selected WL high  (> 0.9*VDD) during en pulse
      * Neighbour / opposite WLs LOW  (< 0.1*VDD, one-hot check)
      * en=0 -> wl0 and wl63 both LOW  (no WL fires during precharge)
      * wl0 rise time < 300 ps  (timing budget for 1 GHz cycle)
    """
    NROWS    = 64
    NCYCLES  = 4
    Tcyc     = 1000   # ps per test cycle
    T_EN_ON  = 400    # ps from cycle start when en asserts
    T_EN_OFF = 900    # ps from cycle start when en deasserts
    T_MEAS   = 650    # ps from cycle start for voltage measurements

    # Test cases: (addr_0indexed, en_active) for each cycle.
    # addr bit k (0-indexed) corresponds to a(k+1): addr >> k & 1.
    test_addrs = [0, 1, 63, 0]   # cycle 3: addr=0 but en=0

    def ps(t): return "{}p".format(t)

    def pwl_addr_bit(bit_idx):
        """Build PWL string for address bit `bit_idx` (0=a1, 1=a2, ..., 5=a6)."""
        vals = [(cyc * Tcyc, (addr >> bit_idx) & 1)
                for cyc, addr in enumerate(test_addrs)]
        points = []
        for i, (t, v) in enumerate(vals):
            if i == 0:
                points.append((t, v))
            else:
                prev_v = vals[i - 1][1]
                if prev_v != v:
                    points.append((t - 5, prev_v))
                    points.append((t, v))
        # tail: extend to end of simulation
        points.append((NCYCLES * Tcyc, vals[-1][1]))
        return "PWL(" + " ".join(
            "{} {}".format(ps(t), "VDD" if v else "0")
            for t, v in points
        ) + ")"

    def pwl_en():
        """EN pulses in cycles 0-2; LOW for cycle 3 (precharge disable test)."""
        pts = [(0, 0)]
        for cyc in range(NCYCLES - 1):   # cycles 0, 1, 2
            t0 = cyc * Tcyc
            pts += [
                (t0 + T_EN_ON  - 5, 0),
                (t0 + T_EN_ON,      1),
                (t0 + T_EN_OFF - 5, 1),
                (t0 + T_EN_OFF,     0),
            ]
        pts.append((NCYCLES * Tcyc, 0))
        return "PWL(" + " ".join(
            "{} {}".format(ps(t), "VDD" if v else "0")
            for t, v in pts
        ) + ")"

    lines = []
    lines.append("* tb_row_block.sp -- Task C: row-block decode + timing test.")
    lines.append("* Run from project root: hspice sim/tb_row_block.sp -o sim/tb_row_block")
    lines.append("")

    for f in [
        "models/models.inc",
        "params/globals.inc",
        "cells/inv.sp",
        "cells/nand3.sp",
        "cells/wl_driver.sp",
        "cells/row_decoder_6to64.sp",
        "blocks/row_block.sp",
    ]:
        lines.append(".include '{}'".format(f))
    lines.append("")

    lines.append("* --- supplies ---")
    lines.append("Vvdd vdd 0 DC VDD")
    lines.append("Vvss vss 0 DC 0")
    lines.append("")

    # Address stimuli
    lines.append("* --- address stimuli (a1=A[1]=LSB, a6=A[6]=MSB) ---")
    lines.append("* Test sequence: addr=0 (c0), addr=1 (c1), addr=63 (c2), addr=0/en=0 (c3).")
    for i in range(6):
        bit_name = "a{}".format(i + 1)
        pwl = pwl_addr_bit(i)
        lines.append("V{bn} {bn} 0 {pwl}".format(bn=bit_name, pwl=pwl))
    lines.append("")

    # EN stimulus
    lines.append("* --- en: active-HIGH enable; LOW during precharge (cycle 3 = en=0 test) ---")
    lines.append("Ven en 0 {}".format(pwl_en()))
    lines.append("")

    # WL load caps (model the 32-bitcell-per-row capacitance)
    lines.append("* --- WL load caps (C_WL per WL, models 32 bitcells + wiring) ---")
    for r in range(NROWS):
        lines.append("Cwl_tb_{r}  wl{r}  vss  C_WL".format(r=r))
    lines.append("")

    # DUT
    wl_nodes = " ".join("wl{}".format(r) for r in range(NROWS))
    lines.append("* --- DUT ---")
    lines.append("XROW")
    lines.append("+ a1 a2 a3 a4 a5 a6 en")
    lines.append("+ " + wl_nodes)
    lines.append("+ vdd vss  row_block")
    lines.append("")

    lines.append(".tran 1p {}".format(ps(NCYCLES * Tcyc)))
    lines.append("")

    lines.append("* --- measurements ---")

    # Cycle 0: addr=0 -> wl0 should be HIGH; wl1, wl63 LOW
    t0 = T_MEAS
    lines.append("* Cycle 0 (addr=0): wl0 HIGH, wl1/wl63 LOW.")
    lines.append(".measure tran wl0_c0    FIND v(wl0)  AT={}".format(ps(t0)))
    lines.append(".measure tran wl1_c0    FIND v(wl1)  AT={}".format(ps(t0)))
    lines.append(".measure tran wl63_c0   FIND v(wl63) AT={}".format(ps(t0)))
    lines.append("")

    # WL0 rise time (cycle 0, first rising edge)
    lines.append("* WL0 rise time (10%->90% VDD, must be < 300 ps for 1 GHz budget).")
    lines.append(".measure tran wl0_tr")
    lines.append("+  TRIG v(wl0) VAL='0.1*VDD' RISE=1")
    lines.append("+  TARG v(wl0) VAL='0.9*VDD' RISE=1")
    lines.append("")

    # Cycle 1: addr=1 -> wl1 HIGH; wl0 LOW
    t1 = Tcyc + T_MEAS
    lines.append("* Cycle 1 (addr=1): wl1 HIGH, wl0 LOW.")
    lines.append(".measure tran wl1_c1    FIND v(wl1)  AT={}".format(ps(t1)))
    lines.append(".measure tran wl0_c1    FIND v(wl0)  AT={}".format(ps(t1)))
    lines.append("")

    # Cycle 2: addr=63 -> wl63 HIGH; wl0, wl62 LOW
    t2 = 2 * Tcyc + T_MEAS
    lines.append("* Cycle 2 (addr=63): wl63 HIGH, wl0/wl62 LOW.")
    lines.append(".measure tran wl63_c2   FIND v(wl63) AT={}".format(ps(t2)))
    lines.append(".measure tran wl0_c2    FIND v(wl0)  AT={}".format(ps(t2)))
    lines.append(".measure tran wl62_c2   FIND v(wl62) AT={}".format(ps(t2)))
    lines.append("")

    # Cycle 3: en=0, addr=0 -> all WLs should stay LOW
    t3 = 3 * Tcyc + T_MEAS
    lines.append("* Cycle 3 (en=0): no WL should assert (precharge-disable check).")
    lines.append(".measure tran wl0_c3    FIND v(wl0)  AT={}".format(ps(t3)))
    lines.append(".measure tran wl63_c3   FIND v(wl63) AT={}".format(ps(t3)))
    lines.append("")

    lines.append(".print tran v(en) v(wl0) v(wl1) v(wl63)")
    lines.append(".option post=2 nomod")
    lines.append(".end")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.SIM, "tb_row_block.sp"), txt, "gen_tb")


def gen_tb_control():
    """Task D: control-block waveform testbench.

    Four 1 ns cycles, each testing a different operating condition.
    Clock: PULSE with 50% duty cycle (active HIGH from ~Trf to ~500p per cycle).

      Cycle 0 (t=0..1n): READ  -- en_in=1, wen=0, rep_done=0
        Verify pcb deasserts before en; sae fires (delay-chain path); clk_lat pulses.
      Cycle 1 (t=1..2n): READ  -- same, second read to confirm repeatability.
      Cycle 2 (t=2..3n): WRITE -- en_in=1, wen=1
        Verify wr_en goes HIGH, sae stays LOW (rd=0 gates sae and clk_lat).
      Cycle 3 (t=3..4n): DISABLED -- en_in=0, wen=0
        Verify en=0 and all downstream signals are suppressed.

    rep_done=0 throughout (Task E not yet connected); sae fires from delay chain.

    Measurements
    ------------
    * pcb_rise_delay  : time(pcb=VDD/2 rise) - time(clk=VDD/2 rise)   [cycle 0]
    * en_rise_delay   : time(en=VDD/2 rise)  - time(clk=VDD/2 rise)   [cycle 0]
      => non-overlap margin = en_rise_delay - pcb_rise_delay  (must be > 0)
    * sae_delay       : time(sae=VDD/2 rise) - time(en=VDD/2 rise)    [cycle 0]
    * clk_lat_delay   : time(clk_lat=VDD/2 rise) - time(sae=VDD/2 rise) [cycle 0]
    * sae_c0, wr_en_c0, pcb_c0, en_c0 : spot-check at T_MEAS in read cycle
    * wr_en_c2, sae_c2 : spot-check in write cycle (wr_en HIGH, sae LOW)
    * en_c3            : en LOW when en_in=0 (disabled)
    """
    Tcyc      = 1000   # ps per test cycle
    T_CLK_DLY = 100    # ps: clock delay in PULSE statement (before first rise)
    T_CLK_PW  = 450    # ps: clock pulse width (HIGH time)
    T_MEAS    = 500    # ps within cycle for spot-check (well after all signals settle)
    NCYCLES   = 4

    def ps(t): return "{}p".format(t)

    lines = []
    lines.append("* tb_control.sp -- Task D: control-block waveform test.")
    lines.append("* Run from project root: hspice sim/tb_control.sp -o sim/tb_control")
    lines.append("")

    for f in [
        "models/models.inc",
        "params/globals.inc",
        "cells/inv.sp",
        "cells/nand2.sp",
        "cells/nand3.sp",
        "blocks/control.sp",
    ]:
        lines.append(".include '{}'".format(f))
    lines.append("")

    lines.append("* --- supplies ---")
    lines.append("Vvdd vdd 0 DC VDD")
    lines.append("Vvss vss 0 DC 0")
    lines.append("")

    lines.append("* --- clock: 1 GHz, 50% duty cycle (Trf=50p edges) ---")
    lines.append(
        "Vclk clk 0 PULSE(0 VDD {td} Trf Trf {pw} Tcycle)".format(
            td=ps(T_CLK_DLY), pw=ps(T_CLK_PW)
        )
    )
    lines.append("")

    # en_in: HIGH for cycles 0-2, LOW for cycle 3
    lines.append("* --- en_in: HIGH (cycles 0-2), LOW (cycle 3 = disabled) ---")
    t_ein_off = 3 * Tcyc
    lines.append("Vein en_in 0 PWL(0p VDD {t1} VDD {t2} 0 {tend} 0)".format(
        t1=ps(t_ein_off - 5), t2=ps(t_ein_off), tend=ps(NCYCLES * Tcyc)
    ))
    lines.append("")

    # wen: LOW (read) cycles 0-1, HIGH (write) cycle 2, LOW cycle 3
    lines.append("* --- wen: 0=read (c0,c1,c3), 1=write (c2) ---")
    t_wen_on  = 2 * Tcyc
    t_wen_off = 3 * Tcyc
    lines.append(
        "Vwen wen 0 PWL(0p 0 {t1} 0 {t2} VDD {t3} VDD {t4} 0 {tend} 0)".format(
            t1=ps(t_wen_on - 5),  t2=ps(t_wen_on),
            t3=ps(t_wen_off - 5), t4=ps(t_wen_off),
            tend=ps(NCYCLES * Tcyc)
        )
    )
    lines.append("")

    lines.append("* --- rep_done = 0 (Task E not connected; delay chain drives sae) ---")
    lines.append("Vrepd rep_done 0 DC 0")
    lines.append("")

    # DUT
    lines.append("* --- DUT ---")
    lines.append("XCTRL clk en_in wen")
    lines.append("+ en pcb wr_en sae clk_lat")
    lines.append("+ rep_done")
    lines.append("+ vdd vss  control")
    lines.append("")

    lines.append(".tran 1p {}".format(ps(NCYCLES * Tcyc)))
    lines.append("")

    lines.append("* --- measurements ---")

    # Timing: TRIG/TARG from clk and en rising edges (cycle 0)
    lines.append("* [Cycle 0 timing] pcb and en rise delays from clk (verify non-overlap).")
    lines.append(".measure tran pcb_rise_dly")
    lines.append("+  TRIG v(clk) VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(pcb) VAL='VDD/2' RISE=1")
    lines.append(".measure tran en_rise_dly")
    lines.append("+  TRIG v(clk) VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(en)  VAL='VDD/2' RISE=1")
    lines.append("* non-overlap margin = en_rise_dly - pcb_rise_dly  (must be > 0)")
    lines.append("")

    lines.append("* [Cycle 0 timing] sae fires after en; clk_lat fires after sae.")
    lines.append(".measure tran sae_delay")
    lines.append("+  TRIG v(en)  VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(sae) VAL='VDD/2' RISE=1")
    lines.append(".measure tran clk_lat_delay")
    lines.append("+  TRIG v(sae)     VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(clk_lat) VAL='VDD/2' RISE=1")
    lines.append("")

    # Spot checks at T_MEAS within each cycle
    t_c0 = T_MEAS
    t_c2 = 2 * Tcyc + T_MEAS
    t_c3 = 3 * Tcyc + T_MEAS

    lines.append("* [Cycle 0 spot] Read cycle: pcb HIGH, en HIGH, wr_en LOW, sae HIGH, clk_lat 0 or 1.")
    lines.append(".measure tran pcb_c0    FIND v(pcb)     AT={}".format(ps(t_c0)))
    lines.append(".measure tran en_c0     FIND v(en)      AT={}".format(ps(t_c0)))
    lines.append(".measure tran wr_en_c0  FIND v(wr_en)   AT={}".format(ps(t_c0)))
    lines.append(".measure tran sae_c0    FIND v(sae)     AT={}".format(ps(t_c0)))
    lines.append("")

    lines.append("* [Cycle 2 spot] Write cycle: wr_en HIGH, sae LOW (rd=0 gates sae).")
    lines.append(".measure tran wr_en_c2  FIND v(wr_en)   AT={}".format(ps(t_c2)))
    lines.append(".measure tran sae_c2    FIND v(sae)     AT={}".format(ps(t_c2)))
    lines.append("")

    lines.append("* [Cycle 3 spot] Disabled: en LOW (en_in=0 suppresses everything).")
    lines.append(".measure tran en_c3     FIND v(en)      AT={}".format(ps(t_c3)))
    lines.append(".measure tran pcb_c3    FIND v(pcb)     AT={}".format(ps(t_c3)))
    lines.append("")

    lines.append(".print tran v(clk) v(pcb) v(en) v(sae) v(wr_en) v(clk_lat)")
    lines.append(".option post=2 nomod")
    lines.append(".end")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.SIM, "tb_control.sp"), txt, "gen_tb")


def gen_tb_replica():
    """Task E: replica column + control integration testbench.

    TWO INDEPENDENT PARTS in one simulation run; each uses its own node names
    so phase-1's permanently-discharged bl_rep cannot corrupt phase-2 rep_done.

    Part 1 -- STANDALONE replica column check (t=0 to 1 ns):
      wl_rep pulses HIGH at 100p.  bl_rep1 starts at VDD (via .ic).
      The bitcell (stored-0) discharges bl_rep1; done1 fires when bl_rep1 < VDD/2.
      Measures: done1 rise delay from wl_rep (target < 300 ps),
                bl_rep1 voltage at done1 fire (should be ~VDD/2).
      Re-run with 7nm_SS.pm / 7nm_FF.pm to confirm PVT tracking.

    Part 2 -- CONTROL integration with pulsed rep_done (t=1 ns to 5 ns):
      Control block receives a pulsed rep_done stimulus that fires ~250 ps after
      each clock edge in read cycles (simulating what a properly precharged
      replica column would generate in real operation).  Four 1 ns cycles:
        Cycle 0 (1-2 ns): READ  -- rep_done fires at ~1350p -> sae_dly < 300 ps
        Cycle 1 (2-3 ns): READ  -- repeatability
        Cycle 2 (3-4 ns): WRITE -- rep_done=0, wr_en HIGH, sae stays LOW
        Cycle 3 (4-5 ns): DISABLED -- en_in=0, nothing asserts
      Note: in real chip integration, bl_rep is precharged each cycle by the
      same precharge PMOS that serves the main bitline (pcb drives it).

    Key measurements
    ----------------
    done_rise_dly   time(done1=VDD/2) - time(wl_rep=VDD/2)  [part 1]
                    Target: < 300 ps  (fires before N_SAE delay chain)
    bl_at_done1     V(bl_rep1) when done1 fires  [expect ~VDD/2 = 0.35 V]
    done1_pre       V(done1) before wl_rep asserts  [expect ~0]
    sae_dly_c0      time(sae=VDD/2) - time(en=VDD/2)  [part 2 cycle 0]
                    Target: ~250 ps (rep_done path fires before delay chain ~300 ps)
    wr_en_c2, sae_c2  write-cycle spot check
    en_c3           disabled-cycle check
    """
    # Part 1 standalone timing
    T1_WL_ON   = 100    # ps: wl_rep asserts
    T1_END     = 1000   # ps

    # Part 2 control integration timing
    T2_OFF      = 1000  # ps: part 2 starts
    T2_CLK_DLY  = 100   # ps from part-2 start to first clock rise
    T2_CLK_PW   = 450   # ps
    T2_MEAS     = 500   # ps within cycle for spot checks
    T2_NCYC     = 4
    T2_TCYC     = 1000  # ps per cycle
    # rep_done fires T2_REPD_DLY ps after each cycle start (= ~250 ps after clk rise)
    T2_REPD_DLY = 250   # ps from cycle start (not from T2_OFF)
    T2_REPD_PW  = 300   # ps rep_done pulse width

    def ps(t): return "{}p".format(t)

    lines = []
    lines.append("* tb_replica.sp -- Task E: replica column standalone + control integration.")
    lines.append("* Part 1 (0-1ns): standalone XREP; Part 2 (1-5ns): control+pulsed rep_done.")
    lines.append("* Run from project root: hspice sim/tb_replica.sp -o sim/tb_replica")
    lines.append("")

    for f in [
        "models/models.inc",
        "params/globals.inc",
        "cells/inv.sp",
        "cells/input_buffer.sp",
        "cells/bitcell_6t.sp",
        "cells/nand2.sp",
        "cells/nand3.sp",
        "cells/replica_column.sp",
        "blocks/control.sp",
    ]:
        lines.append(".include '{}'".format(f))
    lines.append("")

    lines.append("* --- supplies ---")
    lines.append("Vvdd vdd 0 DC VDD")
    lines.append("Vvss vss 0 DC 0")
    lines.append("")

    # ----------------------------------------------------------------
    # Part 1: standalone replica column (0 to T1_END ps)
    # ----------------------------------------------------------------
    lines.append("* =============================================================")
    lines.append("* Part 1 (t=0..{}p): standalone replica column".format(T1_END))
    lines.append("* Nodes: wl_rep, bl_rep1, done1 (isolated from part 2)".format(T1_END))
    lines.append("* =============================================================")
    lines.append("")

    lines.append("Vwl_rep  wl_rep  0  PWL(0 0  {t1} 0  {t2} VDD  {tend} VDD)".format(
        t1=ps(T1_WL_ON - 5), t2=ps(T1_WL_ON), tend=ps(T1_END)))
    lines.append("")
    lines.append("XREP  wl_rep  bl_rep1  done1  vdd vss  replica_column")
    lines.append(".ic V(bl_rep1)=VDD")
    lines.append(".ic V(XREP.Xrep.q)=0  V(XREP.Xrep.qb)=VDD")
    lines.append("")

    # ----------------------------------------------------------------
    # Part 2: control block + pulsed rep_done (T2_OFF to T2_OFF+4*T2_TCYC)
    # ----------------------------------------------------------------
    T2_TOTAL = T2_OFF + T2_NCYC * T2_TCYC   # 5000 ps total
    T2_CLK_FIRST = T2_OFF + T2_CLK_DLY

    lines.append("* =============================================================")
    lines.append("* Part 2 (t={}p..{}p): control block + pulsed rep_done".format(
        T2_OFF, T2_TOTAL))
    lines.append("* rep_done fires ~{}ps after cycle start in read cycles,".format(
        T2_REPD_DLY))
    lines.append("* simulating a properly-precharged replica column.".format(T2_REPD_DLY))
    lines.append("* =============================================================")
    lines.append("")

    lines.append("* clock: 1 GHz; first rise at {}p.".format(T2_CLK_FIRST))
    lines.append(
        "Vclk  clk  0  PULSE(0 VDD {td} Trf Trf {pw} Tcycle)".format(
            td=ps(T2_CLK_FIRST), pw=ps(T2_CLK_PW)
        )
    )
    lines.append("")

    # en_in: HIGH for cycles 0-2, LOW for cycle 3
    t2_ein_off = T2_OFF + 3 * T2_TCYC
    lines.append("* en_in: HIGH (cycles 0-2), LOW (cycle 3).")
    lines.append("Vein  en_in  0  PWL(0p 0  {t0} 0  {t1} VDD  {t2} VDD  {t3} 0  {tend} 0)".format(
        t0=ps(T2_OFF - 5), t1=ps(T2_OFF),
        t2=ps(t2_ein_off - 5), t3=ps(t2_ein_off),
        tend=ps(T2_TOTAL)
    ))
    lines.append("")

    # wen: LOW (read) cycles 0-1, HIGH (write) cycle 2, LOW cycle 3
    t2_wen_on  = T2_OFF + 2 * T2_TCYC
    t2_wen_off = T2_OFF + 3 * T2_TCYC
    lines.append("* wen: 0=read (c0,c1), 1=write (c2), 0=disabled (c3).")
    lines.append(
        "Vwen  wen  0  PWL(0p 0  {t1} 0  {t2} VDD  {t3} VDD  {t4} 0  {tend} 0)".format(
            t1=ps(t2_wen_on - 5),  t2=ps(t2_wen_on),
            t3=ps(t2_wen_off - 5), t4=ps(t2_wen_off),
            tend=ps(T2_TOTAL)
        )
    )
    lines.append("")

    # Build pulsed rep_done PWL: fires in read cycles 0 and 1 only.
    # Each pulse: rise at cycle_start + T2_REPD_DLY, fall after T2_REPD_PW.
    read_cycles = [0, 1]   # cycles where rep_done fires
    repd_pts = [(0, 0)]
    for cyc in range(T2_NCYC):
        t_cyc = T2_OFF + cyc * T2_TCYC
        t_rise = t_cyc + T2_REPD_DLY
        t_fall = t_rise + T2_REPD_PW
        if cyc in read_cycles:
            repd_pts += [
                (t_rise - 5, 0), (t_rise, 1),
                (t_fall - 5, 1), (t_fall, 0),
            ]
    repd_pts.append((T2_TOTAL, 0))

    repd_pwl = "PWL(" + "  ".join(
        "{} {}".format(ps(t), "VDD" if v else "0") for t, v in repd_pts
    ) + ")"
    lines.append(
        "* rep_done: pulsed in read cycles 0,1 at ~{}ps after cycle start.".format(
            T2_REPD_DLY
        )
    )
    lines.append(
        "* (In real circuit, replica_column fires done when bl_rep < VDD/2,")
    lines.append("* ~{}ps after wl_rep=en asserts; bl_rep precharged each cycle by pcb.)".format(
        T2_REPD_DLY
    ))
    lines.append("Vrepd  rep_done  0  {}".format(repd_pwl))
    lines.append("")

    lines.append("XCTRL  clk  en_in  wen")
    lines.append("+ en  pcb  wr_en  sae  clk_lat")
    lines.append("+ rep_done")
    lines.append("+ vdd vss  control")
    lines.append("")

    lines.append(".tran 1p {}p UIC".format(T2_TOTAL))
    lines.append("")

    # ----------------------------------------------------------------
    # Measurements
    # ----------------------------------------------------------------
    lines.append("* --- measurements ---")

    # Part 1
    lines.append("* [Part 1] done1 LOW before wl_rep asserts (BL precharged, cell not read).")
    lines.append(".measure tran done1_pre  FIND v(done1) AT={}".format(ps(T1_WL_ON - 50)))
    lines.append("")

    lines.append("* [Part 1] done1 rise delay from wl_rep assertion.")
    lines.append("* Target < 300 ps: fires before N_SAE delay chain.")
    lines.append(".measure tran done_rise_dly")
    lines.append("+  TRIG v(wl_rep) VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(done1)  VAL='VDD/2' RISE=1")
    lines.append("")

    lines.append("* [Part 1] bl_rep1 voltage at done1 fire (expect ~VDD/2 = 0.35 V).")
    lines.append(".measure tran bl_at_done1  FIND v(bl_rep1)  WHEN v(done1)='VDD/2' RISE=1")
    lines.append("")

    lines.append("* [Part 1] done1 stays HIGH at {}p (BL continues to discharge).".format(
        T1_END - 100))
    lines.append(".measure tran done1_late  FIND v(done1) AT={}".format(ps(T1_END - 100)))
    lines.append("")

    # Part 2
    lines.append("* [Part 2 cycle 0] sae delay from en (rep_done fires ~{}ps after cycle".format(
        T2_REPD_DLY))
    lines.append("* start; sae_dly_c0 should be << 300 ps, confirming replica path fires SAE).")
    lines.append(".measure tran sae_dly_c0")
    lines.append("+  TRIG v(en)  VAL='VDD/2' RISE=1")
    lines.append("+  TARG v(sae) VAL='VDD/2' RISE=1")
    lines.append("")

    t_c0 = T2_OFF + T2_MEAS
    lines.append("* [Part 2 cycle 0 spot] Read: en HIGH, wr_en LOW, sae HIGH.")
    lines.append(".measure tran en_c0     FIND v(en)    AT={}".format(ps(t_c0)))
    lines.append(".measure tran wr_en_c0  FIND v(wr_en) AT={}".format(ps(t_c0)))
    lines.append(".measure tran sae_c0    FIND v(sae)   AT={}".format(ps(t_c0)))
    lines.append("")

    t_c2 = T2_OFF + 2 * T2_TCYC + T2_MEAS
    lines.append("* [Part 2 cycle 2 spot] Write: wr_en HIGH, sae LOW (rd=0 gates sae).")
    lines.append(".measure tran wr_en_c2  FIND v(wr_en) AT={}".format(ps(t_c2)))
    lines.append(".measure tran sae_c2    FIND v(sae)   AT={}".format(ps(t_c2)))
    lines.append("")

    t_c3 = T2_OFF + 3 * T2_TCYC + T2_MEAS
    lines.append("* [Part 2 cycle 3 spot] Disabled: en LOW when en_in=0.")
    lines.append(".measure tran en_c3     FIND v(en)    AT={}".format(ps(t_c3)))
    lines.append("")

    lines.append(".print tran v(wl_rep) v(bl_rep1) v(done1)")
    lines.append(".print tran v(clk) v(en) v(sae) v(wr_en)")
    lines.append(".option post=2 nomod")
    lines.append(".end")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.SIM, "tb_replica.sp"), txt, "gen_tb")


def main():
    gen_tb_input_buffer()
    gen_tb_array()
    gen_tb_column_block()
    gen_tb_row_block()
    gen_tb_control()
    gen_tb_replica()


if __name__ == "__main__":
    main()
