"""Regenerate the entire HSPICE source tree from the Python generators.

Usage:  python gen/build.py

Deterministic output (stable ordering, no timestamps) so the .sp/.inc files
diff cleanly and can be inspected by a human.
"""

import os
import sys

# make sibling generator modules importable regardless of CWD
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gen_env
import gen_cells
import gen_array
import gen_column_block
import gen_row_block
import gen_control
import gen_tb


def main():
    print("Generating environment (models.inc, globals.inc) ...")
    gen_env.main()
    print("Generating cells (inv, input_buffer, bitcell_6t, column peripherals) ...")
    gen_cells.main()
    print("Generating blocks/array_64x32.sp ...")
    gen_array.main()
    print("Generating blocks/column_block.sp ...")
    gen_column_block.main()
    print("Generating cells/nand3.sp, wl_driver.sp, row_decoder_6to64.sp, blocks/row_block.sp ...")
    gen_row_block.main()
    print("Generating cells/nand2.sp, blocks/control.sp ...")
    gen_control.main()
    print("Generating testbenches ...")
    gen_tb.main()
    print("Done.")


if __name__ == "__main__":
    main()
