#!/usr/bin/env bash
# Portable replacement for the ~/tools/netgen_lvs.sh wrapper that the layout scripts call.
# usage: netgen_lvs.sh layout.spice cellA schem.spice cellB setup.tcl out.txt
#
# The original wrapper sourced the Tcl package of netgen-lvs 1.5.133 (Debian package, unpacked without
# sudo by sram8t/layout/setup_netgen.sh). Any netgen >= 1.5 with batch mode gives the same LVS result.
# setup/link_paths.sh copies this file to ~/tools/netgen_lvs.sh.
set -eu
NETGEN="${NETGEN:-$(command -v netgen-lvs || command -v netgen || true)}"
[ -n "$NETGEN" ] || { echo "netgen not found (sudo apt install netgen-lvs, or build it with _tools/build_server27.sh)"; exit 1; }
exec "$NETGEN" -batch lvs "$1 $2" "$3 $4" "$5" "$6"
