#!/bin/bash
# batch A: premise test + sensitivity profiles (WSL, GPU)
cd "/mnt/c/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/v2/ml"
python3 run_v2.py distilbert premise 3 ../results/distilbert_premise.jsonl > ../results/distilbert_premise.log 2>&1
python3 run_v2.py distilbert profile 1 /dev/null 0.83 > ../results/distilbert_profile.log 2>&1
python3 run_v2.py gpt2 profile 1 /dev/null 0.83 > ../results/gpt2_profile.log 2>&1
echo BATCH_A_DONE
