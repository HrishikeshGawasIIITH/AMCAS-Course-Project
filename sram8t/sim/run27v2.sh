#!/bin/bash
# v2 characterisation on server 27 (nice'd). Log: logs/v2.log
source ~/claude_sim/opt/env.sh
cd ~/claude_sim/amcas/sram8t/sim; mkdir -p logs
export RUNS_DIR=/tmp/claude_v2runs; mkdir -p $RUNS_DIR
export OMP_NUM_THREADS=1 MC_WORKERS=${MC_WORKERS:-48}
CFG="tt:27 ss:27 ff:27 tt:85 ff:85"
for w in ${STEPS:-stack hold leak}; do for c in $CFG; do
  echo "=== $w $c $(date +%T)"; CORNER=${c%:*} TEMP_C=${c#*:} nice -n 10 python3 v2char.py $w $([ $w = leak ] && echo 200 || echo 4000)
done; done
for c in tt:27 ss:27 ff:27 tt:85; do
  echo "=== write $c $(date +%T)"; CORNER=${c%:*} TEMP_C=${c#*:} nice -n 10 python3 v2char.py write 2000
done
echo "V2_DONE $(date +%T)"
