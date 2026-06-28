#!/bin/bash
# Run all SRAM testbench simulations from the project root.
# Usage: bash gen/run_sims.sh

set -e
cd "$(dirname "$0")/.."

for tb in tb_input_buffer tb_array tb_column_block tb_row_block tb_control tb_replica; do
    echo "Running $tb ..."
    hspice sim/${tb}.sp -o sim/${tb}
    echo "$tb done."
done
echo "All simulations complete."
