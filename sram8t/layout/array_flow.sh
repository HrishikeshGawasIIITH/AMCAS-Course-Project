#!/bin/bash
# usage: array_flow.sh NAME
cd ~/AMCAS/sram8t/layout
sed "s/NAME/$1/g" array_flow.tcl.in > $1_flow.tcl
/usr/bin/time -f "magic %e s %M kB" bash run_magic.sh $1_flow.tcl $1_flow.log
grep -E "DRC|FLOW_DONE|rror" $1_flow.log | head -20
/usr/bin/time -f "netgen %e s" ~/tools/netgen_lvs.sh $1_lvs.spice $1 $1_schem.spice $1 ~/AMCAS/pdkroot/sky130A/libs.tech/netgen/sky130A_setup.tcl $1_lvs.out > $1_lvs.log 2>&1
grep -E "Result|match uniquely|do not match|Device classes .* equivalent" $1_lvs.log | tail -4
