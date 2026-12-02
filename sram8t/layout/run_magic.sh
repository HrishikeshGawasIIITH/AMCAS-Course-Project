#!/bin/bash
# usage: run_magic.sh script.tcl log   (run from WSL inside sram8t/layout)
export PDK_ROOT=$HOME/AMCAS/pdkroot
timeout 1800 /opt/magic/bin/magic -dnull -noconsole -rcfile "$PDK_ROOT/sky130A/libs.tech/magic/sky130A.magicrc" < "$1" > "$2" 2>&1
