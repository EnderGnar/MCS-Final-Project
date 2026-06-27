"""Generate row-block cells and the row_block wrapper.

Task C:
  cells/nand3.sp             -- 3-input NAND gate (leaf cell used by decoder)
  cells/wl_driver.sp         -- 2-stage WL driver (buffer sized to drive C_WL)
  cells/row_decoder_6to64.sp -- 6-to-64 predecoded row decoder with EN gating
  blocks/row_block.sp        -- wrapper: row_decoder_6to64 + 64x wl_driver

Architecture (row_decoder_6to64):
  Two-level predecode + final NAND3/INV:
    1. Complement address bits a1b..a6b  (6 INVs)
    2. Lower predecode (a1,a2,a3) -> pd_lo[0:7]  (8 NAND3 + 8 INV)
       pd_lo[k] HIGH when {a3,a2,a1} == k
    3. Upper predecode (a4,a5,a6) -> pd_hi[0:7]  (8 NAND3 + 8 INV)
       pd_hi[k] HIGH when {a6,a5,a4} == k
    4. Final decode: NAND3(pd_lo[lo_idx], pd_hi[hi_idx], en) + INV -> dec[row]
       row = hi_idx*8 + lo_idx  (lo_idx = row&7, hi_idx = row>>3)
       en=0 -> all NAND3 inputs deasserted (NAND3 output HIGH -> INV -> dec=0).

Row index convention: row = a1 + 2*a2 + 4*a3 + 8*a4 + 16*a5 + 32*a6
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common as C

NROWS = 64


# ---------------------------------------------------------------------------
# nand3 leaf cell
# ---------------------------------------------------------------------------

def gen_nand3():
    """3-input NAND gate.

    Ports: a b c out vdd vss
    PMOS: 3 in parallel (1 fin each; parallel pull-up, 1 fin is fine).
    NMOS: 3 in series / stacked (2 fins each to compensate series resistance).
    Internal nodes n1, n2 (NMOS stack) get 1 G tie-off to prevent floating.
    """
    mp1 = C.fet("Mp1", "out", "a", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_ND3_P")
    mp2 = C.fet("Mp2", "out", "b", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_ND3_P")
    mp3 = C.fet("Mp3", "out", "c", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_ND3_P")
    mn1 = C.fet("Mn1", "out", "a", "n1",  "vss", C.NMOS_LOGIC, "NFIN_ND3_N")
    mn2 = C.fet("Mn2", "n1",  "b", "n2",  "vss", C.NMOS_LOGIC, "NFIN_ND3_N")
    mn3 = C.fet("Mn3", "n2",  "c", "vss", "vss", C.NMOS_LOGIC, "NFIN_ND3_N")
    txt = """\
* 3-input NAND gate.  Ports: a b c out vdd vss
* PMOS parallel (NFIN_ND3_P fins each); NMOS series-stacked (NFIN_ND3_N fins each).
* Rn1/Rn2: 1 G tie-offs on stacked-NMOS internal nodes (prevents floating-node warnings).
.subckt nand3 a b c out vdd vss
{mp1}
{mp2}
{mp3}
{mn1}
{mn2}
{mn3}
Rn1 n1 vss 1G
Rn2 n2 vss 1G
.ends
""".format(mp1=mp1, mp2=mp2, mp3=mp3, mn1=mn1, mn2=mn2, mn3=mn3)
    C.write_file(os.path.join(C.CELLS, "nand3.sp"), txt, "gen_row_block")


# ---------------------------------------------------------------------------
# wl_driver leaf cell
# ---------------------------------------------------------------------------

def gen_wl_driver():
    """2-stage wordline driver.

    Ports: in wl vdd vss
    Stage 1: minimum-size inverter (Xi1, reuses inv subckt).
    Stage 2: output inverter sized with NFIN_WLD_P/N to drive C_WL = 30 fF
             within the WL-pulse window of a 1 ns cycle.
    Non-inverting: wl follows 'in' (two inversion stages cancel).
    """
    mp2 = C.fet("Mp2", "wl", "mid", "vdd", "vdd", C.PMOS_LOGIC, "NFIN_WLD_P")
    mn2 = C.fet("Mn2", "wl", "mid", "vss", "vss", C.NMOS_LOGIC, "NFIN_WLD_N")
    txt = """\
* 2-stage wordline driver.  Ports: in wl vdd vss
* Stage 1: minimum-size inverter.
* Stage 2: NFIN_WLD_P/N output inverter sized to drive C_WL = 30 fF in < 200 ps.
* Non-inverting: wl follows 'in' (two inversions cancel).
.subckt wl_driver in wl vdd vss
Xi1  in  mid vdd vss inv
{mp2}
{mn2}
.ends
""".format(mp2=mp2, mn2=mn2)
    C.write_file(os.path.join(C.CELLS, "wl_driver.sp"), txt, "gen_row_block")


# ---------------------------------------------------------------------------
# row_decoder_6to64 cell
# ---------------------------------------------------------------------------

def gen_row_decoder_6to64():
    """6-to-64 row decoder with active-HIGH EN gating.

    Ports: a1 a2 a3 a4 a5 a6 en dec0 .. dec63 vdd vss
    dec[r] goes HIGH only when the decoded address equals r AND en=1.
    When en=0 all dec outputs are LOW (no WL asserts during precharge).

    Row index: r = a1 + 2*a2 + 4*a3 + 8*a4 + 16*a5 + 32*a6
    """
    lines = []

    dec_ports = " ".join("dec{}".format(r) for r in range(NROWS))

    lines.append(".subckt row_decoder_6to64")
    lines.append("+ a1 a2 a3 a4 a5 a6 en")
    lines.append("+ " + dec_ports)
    lines.append("+ vdd vss")
    lines.append("")

    # ---- complement address bits ----------------------------------------
    lines.append("* --- address complements (a1b..a6b) ---")
    for i in range(1, 7):
        lines.append("Xi_a{i}b  a{i}  a{i}b  vdd vss  inv".format(i=i))
    lines.append("")

    def addr_sel(base, k, bit_pos):
        """Return 'a<base>' if bit bit_pos of k is 1, else 'a<base>b'."""
        return "a{}".format(base) if ((k >> bit_pos) & 1) else "a{}b".format(base)

    # ---- lower predecode (a1, a2, a3) -> pd_lo[0:7] --------------------
    lines.append("* --- lower predecode: {a3,a2,a1} -> pd_lo[0:7] ---")
    lines.append("* pd_lo[k] HIGH when {a3,a2,a1} == k  (bit0=a1, bit1=a2, bit2=a3)")
    for k in range(8):
        a1s = addr_sel(1, k, 0)
        a2s = addr_sel(2, k, 1)
        a3s = addr_sel(3, k, 2)
        lines.append(
            "Xnd3_lo_{k}  {a1} {a2} {a3}  pd_lo_n{k}  vdd vss  nand3".format(
                k=k, a1=a1s, a2=a2s, a3=a3s
            )
        )
        lines.append("Xi_lo_{k}  pd_lo_n{k}  pd_lo{k}  vdd vss  inv".format(k=k))
    lines.append("")

    # ---- upper predecode (a4, a5, a6) -> pd_hi[0:7] --------------------
    lines.append("* --- upper predecode: {a6,a5,a4} -> pd_hi[0:7] ---")
    lines.append("* pd_hi[k] HIGH when {a6,a5,a4} == k  (bit0=a4, bit1=a5, bit2=a6)")
    for k in range(8):
        a4s = addr_sel(4, k, 0)
        a5s = addr_sel(5, k, 1)
        a6s = addr_sel(6, k, 2)
        lines.append(
            "Xnd3_hi_{k}  {a4} {a5} {a6}  pd_hi_n{k}  vdd vss  nand3".format(
                k=k, a4=a4s, a5=a5s, a6=a6s
            )
        )
        lines.append("Xi_hi_{k}  pd_hi_n{k}  pd_hi{k}  vdd vss  inv".format(k=k))
    lines.append("")

    # ---- final decode: 64 rows ------------------------------------------
    lines.append("* --- final decode: NAND3(pd_lo[j], pd_hi[k], en) + INV -> dec[8k+j] ---")
    lines.append("* en=0 -> NAND3 inputs not all HIGH -> NAND3 out=1 -> INV -> dec=0.")
    lines.append("* en=1 AND row selected -> pd_lo[j]=1 AND pd_hi[k]=1 -> dec=1.")
    for hi in range(8):
        lines.append("")
        lines.append("* hi_idx = {} (a4={} a5={} a6={})".format(
            hi,
            (hi >> 0) & 1, (hi >> 1) & 1, (hi >> 2) & 1
        ))
        for lo in range(8):
            row = hi * 8 + lo
            lines.append(
                "Xnd3_f_{row}  pd_lo{lo}  pd_hi{hi}  en  dec_n{row}  vdd vss  nand3".format(
                    row=row, lo=lo, hi=hi
                )
            )
            lines.append(
                "Xi_f_{row}  dec_n{row}  dec{row}  vdd vss  inv".format(row=row)
            )

    lines.append("")
    lines.append(".ends")

    txt = "\n".join(lines) + "\n"
    C.write_file(
        os.path.join(C.CELLS, "row_decoder_6to64.sp"), txt, "gen_row_block"
    )


# ---------------------------------------------------------------------------
# row_block wrapper
# ---------------------------------------------------------------------------

def gen_row_block():
    """Row block wrapper: row_decoder_6to64 + 64x wl_driver.

    Ports: a1 a2 a3 a4 a5 a6 en wl0 .. wl63 vdd vss
    Internal signal dec<r> carries the decoder output before the WL driver.
    The wl_driver is a non-inverting 2-stage buffer:  dec<r>=1 -> wl<r>=1.
    """
    lines = []

    wl_ports  = " ".join("wl{}".format(r)  for r in range(NROWS))
    dec_nodes = " ".join("dec{}".format(r) for r in range(NROWS))

    lines.append(".subckt row_block")
    lines.append("+ a1 a2 a3 a4 a5 a6 en")
    lines.append("+ " + wl_ports)
    lines.append("+ vdd vss")
    lines.append("")

    # ---- row decoder ----
    lines.append("* --- row decoder 6->64 ---")
    lines.append("Xdec")
    lines.append("+ a1 a2 a3 a4 a5 a6 en")
    lines.append("+ " + dec_nodes)
    lines.append("+ vdd vss  row_decoder_6to64")
    lines.append("")

    # ---- 64 WL drivers ----
    lines.append("* --- WL drivers (x64): dec<r> -> wl<r>, sized for C_WL load ---")
    for r in range(NROWS):
        lines.append(
            "Xwld_{r}  dec{r}  wl{r}  vdd vss  wl_driver".format(r=r)
        )
    lines.append("")
    lines.append(".ends")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.BLOCKS, "row_block.sp"), txt, "gen_row_block")


# ---------------------------------------------------------------------------

def main():
    gen_nand3()
    gen_wl_driver()
    gen_row_decoder_6to64()
    gen_row_block()


if __name__ == "__main__":
    main()
