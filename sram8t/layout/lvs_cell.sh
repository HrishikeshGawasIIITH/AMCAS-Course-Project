#!/bin/bash
cd ~/AMCAS/sram8t/layout
bash run_magic.sh check_cell.tcl check.log && grep DRC_COUNT check.log
bash run_magic.sh extract_cell.tcl extract.log && head -4 sram8t_cell_lvs.spice
~/tools/netgen_lvs.sh sram8t_cell_lvs.spice sram8t_cell sram8t_cell_schem.spice sram8t_cell ~/AMCAS/pdkroot/sky130A/libs.tech/netgen/sky130A_setup.tcl lvs_cell.out > lvs_cell.log 2>&1
grep -E "Final result|match uniquely|Netlists do not match|Circuits match|Device classes|mismatch" lvs_cell.out lvs_cell.log | head
