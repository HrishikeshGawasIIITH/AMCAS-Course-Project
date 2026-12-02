#!/bin/bash
# batch B (needs fault_model_v2.json with write data + profiles from batch A)
cd "/mnt/c/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/v2/ml"
R=../results
python3 run_v2.py distilbert ber 10 $R/distilbert_ber.jsonl 0.9,0.875,0.86,0.85,0.84,0.83,0.82,0.81 > $R/distilbert_ber.log 2>&1
python3 run_v2.py distilbert pareto 4 $R/distilbert_pareto.jsonl 0.86,0.85,0.84,0.83,0.82 > $R/distilbert_pareto.log 2>&1
python3 run_v2.py distilbert d2d 30 $R/distilbert_d2d.jsonl 1.0,0.95,0.9 > $R/distilbert_d2d.log 2>&1
python3 run_v2.py gpt2 ber 4 $R/gpt2_ber.jsonl 0.9,0.875,0.86,0.85,0.84,0.83 > $R/gpt2_ber.log 2>&1
python3 run_v2.py gpt2 pareto 2 $R/gpt2_pareto.jsonl 0.86,0.85,0.84,0.83 > $R/gpt2_pareto.log 2>&1
echo BATCH_B_DONE
