cd "/mnt/c/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/v1/ml"
rm -f ../results/*.jsonl; mkdir -p ../results
python3 run_exp.py distilbert 5 ../fault_params.json ../results/distilbert.jsonl > ../results/distilbert.log 2>&1
python3 run_exp.py gpt2 3 ../fault_params.json ../results/gpt2.jsonl > ../results/gpt2.log 2>&1
echo ALL_DONE
