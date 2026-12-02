import subprocess, sys, itertools, time
from concurrent.futures import ThreadPoolExecutor
VS = [1.8, 1.6, 1.4, 1.3, 1.2, 1.1, 1.0, 0.9]
jobs = [(v, s) for v in VS for s in range(4)] + [(v, 99) for v in VS]   # seed 99 = nominal
def run(j):
    v, s = j
    args = [sys.executable, "mc_cell.py", str(v), "1" if s == 99 else "250", str(1000 + s), f"v{v:.2f}_s{s}"] + (["nominal"] if s == 99 else [])
    t = time.time(); r = subprocess.run(args, capture_output=True, text=True)
    return f"{r.stdout.strip()} {time.time()-t:.0f}s"
with ThreadPoolExecutor(16) as ex:
    for o in ex.map(run, jobs): print(o, flush=True)
print("ALL_DONE")
