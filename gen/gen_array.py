"""Generate blocks/array_64x32.sp.

Task A: 64 rows x 32 columns = 2048 bitcell instances.
Each cell (r, c) connects wl<r>, bl<c>, blb<c>, vdd, vss.
Lumped load caps C_WL / C_BL are added on every wordline / bitline
(post-sim-style loading; values from globals.inc).
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common as C

NROWS = 64
NCOLS = 32


def gen_array():
    lines = []

    # ---- subckt header with continuation lines ----
    wl_ports  = " ".join(C.wl(r)  for r in range(NROWS))
    bl_ports  = " ".join(C.bl(c)  for c in range(NCOLS))
    blb_ports = " ".join(C.blb(c) for c in range(NCOLS))

    lines.append(".subckt array_64x32")
    lines.append("+ " + wl_ports)
    lines.append("+ " + bl_ports)
    lines.append("+ " + blb_ports)
    lines.append("+ vdd vss")
    lines.append("")

    # ---- 2048 bitcell instances ----
    lines.append("* --- bitcell array: 64 rows x 32 columns = 2048 cells ---")
    lines.append("* Instance format: Xbc_<row>_<col> bl<c> blb<c> wl<r> vdd vss bitcell_6t")
    for r in range(NROWS):
        lines.append("")
        lines.append("* row {}".format(r))
        for c in range(NCOLS):
            lines.append(
                "Xbc_{r}_{c} {bl} {blb} {wl} vdd vss bitcell_6t".format(
                    r=r, c=c, bl=C.bl(c), blb=C.blb(c), wl=C.wl(r)
                )
            )

    # ---- wordline load caps ----
    lines.append("")
    lines.append("* --- wordline load caps (one per WL, post-sim-style) ---")
    for r in range(NROWS):
        lines.append("Cwl_{r}  {wl}  vss C_WL".format(r=r, wl=C.wl(r)))

    # ---- bitline load caps ----
    lines.append("")
    lines.append("* --- bitline load caps (one per BL and BLB, post-sim-style) ---")
    for c in range(NCOLS):
        lines.append("Cbl_{c}   {bl}   vss C_BL".format(c=c, bl=C.bl(c)))
        lines.append("Cblb_{c}  {blb}  vss C_BL".format(c=c, blb=C.blb(c)))

    lines.append("")
    lines.append(".ends")

    txt = "\n".join(lines) + "\n"
    C.write_file(os.path.join(C.BLOCKS, "array_64x32.sp"), txt, "gen_array")


def main():
    gen_array()


if __name__ == "__main__":
    main()
