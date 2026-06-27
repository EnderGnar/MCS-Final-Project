"""Generate global control block.

Task D:
  cells/nand2.sp     -- 2-input NAND gate (leaf cell used by control)
  blocks/control.sp  -- global timing/enable generator

Port list (matches task-D spec):
  Inputs:  clk, en_in, wen, rep_done (from Task E replica column)
  Outputs: en, pcb, wr_en, sae, clk_lat

Timing architecture (single-phase, positive-edge clocked):
  pcb  = buffer(clk)   [2 INV from clk -> asserts BEFORE en on rising edge]
  en   = pcb AND en_in [extra 2 gd vs. pcb -> 2 gd non-overlap on rising edge]
  wr_en = en AND wen
  rd   = en AND NOT(wen)  [read-phase flag]
  sae  = delay_chain(rd, N_SAE pairs) OR rep_done, gated by rd
  clk_lat = pulse after sae: delay(sae, N_LAT pairs) AND NOT(delay(sae, N_LAT+N_PULSE pairs))
            gated by rd

Delay chain constants (structural, not .param since they fix the topology):
  N_SAE   = 10 pairs = 20 INV stages  (~200 ps at ASAP7 TT 0.7 V)
  N_LAT   = 4  pairs = 8  INV stages  (clk_lat delay after sae)
  N_PULSE = 6  pairs = 12 INV stages  (clk_lat pulse width)

Non-overlap note:
  Rising edge of clk: pcb asserts at +2 gd, en asserts at +4 gd -> 2 gd guard ✓
  Falling edge: pcb de-asserts at +2 gd, en de-asserts at +4 gd -> brief 2 gd overlap
    (acceptable for functional sim; WL de-asserts after >> 2 gd through full decode path).
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common as C

# Structural delay constants (fix netlist topology, not sizing)
N_SAE   = 10   # inverter pairs in rd->sae delay chain  (20 INVs)
N_LAT   = 4    # inverter pairs sae->clk_lat_raw        (8 INVs)
N_PULSE = 6    # inverter pairs clk_lat pulse width     (12 INVs)


# ---------------------------------------------------------------------------
# nand2 leaf cell
# ---------------------------------------------------------------------------

def gen_nand2():
    """2-input NAND gate.

    Ports: a b out vdd vss
    PMOS: 2 in parallel (1 fin each, parallel pull-up).
    NMOS: 2 in series / stacked (2 fins each; stack of 2 is milder than NAND3,
          but still boost slightly for control-path speed).
    Rn1: 1 G tie-off on the stacked-NMOS internal node (avoids floating warning).
    """
    mp1 = C.fet("Mp1", "out", "a", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_ND2_P")
    mp2 = C.fet("Mp2", "out", "b", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_ND2_P")
    mn1 = C.fet("Mn1", "out", "a", "n1",  "vss", C.NMOS_LOGIC, "NFIN_ND2_N")
    mn2 = C.fet("Mn2", "n1",  "b", "vss", "vss", C.NMOS_LOGIC, "NFIN_ND2_N")
    txt = """\
* 2-input NAND gate.  Ports: a b out vdd vss
* PMOS parallel (NFIN_ND2_P fins each); NMOS series-stacked (NFIN_ND2_N fins each).
* Rn1: 1 G tie-off on stacked-NMOS internal node (prevents floating-node warning).
.subckt nand2 a b out vdd vss
{mp1}
{mp2}
{mn1}
{mn2}
Rn1 n1 vss 1G
.ends
""".format(mp1=mp1, mp2=mp2, mn1=mn1, mn2=mn2)
    C.write_file(os.path.join(C.CELLS, "nand2.sp"), txt, "gen_control")


# ---------------------------------------------------------------------------
# control block
# ---------------------------------------------------------------------------

def _delay_chain(sig_in, sig_out, prefix, n_pairs, lines):
    """Append 2*n_pairs INV stages (sig_in -> sig_out, polarity preserved).

    Internal node names: {prefix}_i0, {prefix}_i1, ...
    """
    n = 2 * n_pairs
    prev = sig_in
    for i in range(n):
        curr = sig_out if i == n - 1 else "{}_i{}".format(prefix, i)
        lines.append(
            "Xi_{pfx}_{i:02d}  {inp}  {out}  vdd vss  inv".format(
                pfx=prefix, i=i, inp=prev, out=curr
            )
        )
        prev = curr


def gen_control():
    """Global control block.

    Ports: clk en_in wen rep_done en pcb wr_en sae clk_lat vdd vss
    """
    lines = []

    lines.append(".subckt control clk en_in wen")
    lines.append("+ en pcb wr_en sae clk_lat")
    lines.append("+ rep_done")
    lines.append("+ vdd vss")
    lines.append("")

    # ---- input buffers -------------------------------------------------
    lines.append("* --- clock buffer; pcb IS the 2-stage buffered clock ---")
    lines.append("* pcb path:  clk -> 2xINV = 2 gd  (asserts BEFORE en)")
    lines.append("* en  path:  clk -> 2xINV -> NAND2 -> INV = 4 gd  => 2 gd non-overlap OK")
    lines.append("Xi_clk1  clk   clk_n  vdd vss  inv")
    lines.append("Xi_clk2  clk_n pcb    vdd vss  inv   $ pcb driven here (2 gd from clk)")
    lines.append("")

    lines.append("* --- en_in buffer ---")
    lines.append("Xi_ein1  en_in  ein_n   vdd vss  inv")
    lines.append("Xi_ein2  ein_n  en_in_b vdd vss  inv")
    lines.append("")

    lines.append("* --- wen buffer and complement ---")
    lines.append("Xi_wen1  wen   wen_n  vdd vss  inv   $ wen_n = NOT(wen) = read flag")
    lines.append("Xi_wen2  wen_n wen_b  vdd vss  inv   $ wen_b = wen buffered")
    lines.append("")

    # ---- combinational enables -----------------------------------------
    lines.append("* --- en = pcb AND en_in_b  (gated clock) ---")
    lines.append("Xen_nd  pcb  en_in_b  en_nd  vdd vss  nand2")
    lines.append("Xi_en   en_nd  en     vdd vss  inv")
    lines.append("")

    lines.append("* --- wr_en = en AND wen_b  (write path, WEN=1 means write) ---")
    lines.append("Xwe_nd  en  wen_b  we_nd  vdd vss  nand2")
    lines.append("Xi_we   we_nd  wr_en  vdd vss  inv")
    lines.append("")

    lines.append("* --- rd = en AND wen_n  (read-phase flag, WEN=0 means read) ---")
    lines.append("Xrd_nd  en  wen_n  rd_nd  vdd vss  nand2")
    lines.append("Xi_rd   rd_nd  rd     vdd vss  inv")
    lines.append("")

    # ---- sae delay chain + rep_done OR -----------------------------------
    lines.append(
        "* --- SAE delay chain: rd -> {:d} pairs ({:d} INVs) -> sae_del ---".format(
            N_SAE, 2 * N_SAE
        )
    )
    lines.append("* SAE fires ~{:d} ps after rd asserts (tune N_SAE in gen_control.py).".format(
        N_SAE * 2 * 15  # rough estimate: 15 ps per INV at ASAP7 TT
    ))
    _delay_chain("rd", "sae_del", "sdc", N_SAE, lines)
    lines.append("")

    lines.append("* --- rep_done OR sae_del (De Morgan: NAND2 of complements) ---")
    lines.append("* OR(A,B) = NAND2(NOT A, NOT B)")
    lines.append("Xi_rpn   rep_done  rep_n    vdd vss  inv   $ NOT(rep_done)")
    lines.append("Xi_sdn   sae_del   sae_dl_n vdd vss  inv   $ NOT(sae_del)")
    lines.append("Xor_nd   rep_n  sae_dl_n  rep_or_del  vdd vss  nand2")
    lines.append("* rep_or_del = rep_done OR sae_del  (fires whichever comes first)")
    lines.append("")

    lines.append("* --- sae = (rep_done OR sae_del) AND rd ---")
    lines.append("Xsae_nd  rep_or_del  rd  sae_nd  vdd vss  nand2")
    lines.append("Xi_sae   sae_nd  sae  vdd vss  inv")
    lines.append("")

    # ---- clk_lat pulse --------------------------------------------------
    lines.append(
        "* --- clk_lat: pulse after sae ---"
    )
    lines.append(
        "* Delay: {:d} pairs ({:d} INVs) from sae to clk_lat rising.".format(
            N_LAT, 2 * N_LAT
        )
    )
    lines.append(
        "* Pulse width: {:d} pairs ({:d} INVs).".format(N_PULSE, 2 * N_PULSE)
    )
    lines.append("* clk_lat = clk_lat_raw AND NOT(clk_lat_end) AND rd")
    lines.append("*         = NOT(NAND3(clk_lat_raw, cle_n, rd))   [uses nand3 from Task C]")
    _delay_chain("sae", "clk_lat_raw", "ldc", N_LAT, lines)
    _delay_chain("clk_lat_raw", "clk_lat_end", "pdc", N_PULSE, lines)
    lines.append("Xi_cle  clk_lat_end  cle_n  vdd vss  inv   $ NOT(clk_lat_end)")
    lines.append("")
    lines.append("* NAND3(clk_lat_raw, cle_n, rd): pulse AND-ed with rd (read-only)")
    lines.append("Xclat_n3  clk_lat_raw  cle_n  rd  clat_nd  vdd vss  nand3")
    lines.append("Xi_clat   clat_nd  clk_lat  vdd vss  inv")
    lines.append("")

    lines.append(".ends")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.BLOCKS, "control.sp"), txt, "gen_control")


# ---------------------------------------------------------------------------

def main():
    gen_nand2()
    gen_control()


if __name__ == "__main__":
    main()
