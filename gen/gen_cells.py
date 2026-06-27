"""Generate leaf cells.

Task 0 portion: the minimum inverter (`inv`) and the mandated minimum
`input_buffer` (two cascaded inverters) that sits on every primary input.
Later tasks (A, B, ...) extend this module with bitcell_6t, precharge, etc.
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


def main():
    gen_inv()
    gen_input_buffer()


if __name__ == "__main__":
    main()
