"""Find which tensor's faults send GPT-2 INT8 to the ppl cap at 0.9 V (map 1, corr)."""
import sys, os, runpy, torch
sys.path.insert(0, os.getcwd())
sys.argv = ["run_v2.py", "gpt2", "none", "1", "/dev/null"]
g = runpy.run_path("run_v2.py")
img, load, metric, inject = g["build"]("int8"), g["load"], g["metric"], g["inject_codes"]
clean = [e["codes"] for e in img]
st = {}
out = [inject(e["codes"], e["w"], [0.9] * 8, g["MODEL"], 1234 + 1, ti, "corr", 0.0, False, False, st) for ti, e in enumerate(img)]
load(img, out); full = metric(); print("faulty ppl", full, "flips", st["err"], flush=True)
for ti, e in enumerate(img):
    nflip = int((out[ti] != clean[ti]).sum())
    if nflip == 0: continue
    trial = list(out); trial[ti] = clean[ti]; load(img, trial); v = metric()
    if v < full / 10:
        d = (out[ti] - clean[ti]); i = d.abs().argmax()
        print(f"RESTORE {e['n']} -> ppl {v:.1f}  (flips {nflip}, biggest code jump {int(d[i])} at idx {int(i)}, row {int(i)//e['Q']['shape'][1]//e['Q']['shape'][2] if False else ''})", flush=True)
        r = int(i) // (e["Q"]["shape"][1] * e["Q"]["shape"][2])
        print("   row scale", float(e["Q"]["scale"].reshape(-1)[r]), "median row scale", float(e["Q"]["scale"].median()), "tr", e["tr"])
# --- mechanism: logit shift of each faulty wte element = delta_w[t,d] * mean_pos h_final[d]
model = g["model"]; win = g["win"]
load(img, clean)
with torch.no_grad():
    h = model.transformer(win[:4]).last_hidden_state.float()          # after ln_f
mh = h.reshape(-1, h.shape[-1]).mean(0); top = mh.abs().topk(5)
print("largest |mean h_final| dims", top.indices.tolist(), [round(x, 1) for x in mh[top.indices].tolist()])
ti = [e["n"] for e in img].index("transformer.wte.weight"); e = img[ti]
W0 = g["dequant"](e["Q"], clean[ti].to(torch.uint8)); W1 = g["dequant"](e["Q"], out[ti].to(torch.uint8))
D = (W1 - W0); idx = D.nonzero()
shift = D[idx[:, 0], idx[:, 1]] * mh[idx[:, 1]]
o = shift.argsort(descending=True)
for k in o[:5].tolist():
    t, d = idx[k].tolist(); print(f"  token {t!r:>6} {g['tok'].decode([t])!r:>12} dim {d:3d}  dw {float(D[t,d]):+.3f}  mean logit shift {float(shift[k]):+.1f}")
fix = out[ti].clone().view(W0.shape[0], -1)
for k in o[:5].tolist():
    t, d = idx[k].tolist(); fix[t, d] = clean[ti].view(W0.shape[0], -1)[t, d]
trial = list(out); trial[ti] = fix.reshape(-1); load(img, trial); print("restore only the top-5 logit-raising wte flips -> ppl %.1f" % metric())
