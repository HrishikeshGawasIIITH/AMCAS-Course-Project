#!/usr/bin/env bash
# Run one of the project's batch scripts on a new machine without editing it.
# The script text is read, the original machine paths are replaced by this repo's path in memory,
# and the result runs in bash. The file on disk is not changed.
#
# usage:  bash setup/run_portable.sh v2/ml/run_a.sh      (or v2/ml/run_b.sh, v1/ml/run_all.sh,
#                                                         sram8t/sim/run27.sh, sram8t/sim/run27v2.sh)
#         DRY=1 bash setup/run_portable.sh v2/ml/run_b.sh   print the rewritten script, do not run it
set -eu
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[ $# -ge 1 ] || { sed -n 2,9p "$0"; exit 1; }
f="$1"; shift
[ -f "$f" ] || f="$REPO/$f"
s="$(cat "$f")"
OLD_WIN='/mnt/c/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project'   # always inside quotes in the scripts
QREPO="\"$REPO\""                                                                # for paths that are not quoted
NG='${NGSPICE:-ngspice}'
s="${s//"$OLD_WIN"/$REPO}"
s="${s//"~/claude_sim/amcas"/$QREPO}"
s="${s//"~/AMCAS/sram8t"/\"$REPO/sram8t\"}"
s="${s//'$HOME/claude_sim/opt/bin/ngspice'/$NG}"
if [ "${DRY:-0}" = 1 ]; then printf '%s\n' "$s"; exit 0; fi
exec bash -c "$s" "$f" "$@"
