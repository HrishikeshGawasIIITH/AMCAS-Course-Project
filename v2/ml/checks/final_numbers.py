import json, numpy as np, sys, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0,"ml"); sys.path.insert(0,"model")
from sramfault2 import Model8T
M = Model8T("fault_model_v2.json","tt_27")
def ber(v,z):
    p0,p1,pw = M.marginal(v,z); return 0.5*(p0+p1)+0.5*pw
Vg = np.round(np.arange(0.80,1.10,0.005),3)
def vmin(z, tgt=3.2e-4):
    for v in Vg:
        if ber(v,z) <= tgt: return v
    return 1.1
Eb = lambda v: float(np.interp(v, M.V, M.m["E_read_bit_rel"]))
for z in (0,-1,-1.28,-2,-3,1,3): print("zG",z,"Vmin(BER<=3.2e-4)",vmin(z))
zs = np.random.default_rng(0).normal(size=300); vm = np.array([vmin(z) for z in zs])
print("per-chip trim: mean V %.3f, p99 %.3f, worst(-3sig) %.3f"%(vm.mean(), np.percentile(vm,99), vmin(-3)))
print("energy mean per-chip %.3f vs fixed worst-case %.3f -> saving %.1f%%"%(np.mean([Eb(v) for v in vm]), Eb(vmin(-3)), 100*(1-np.mean([Eb(v) for v in vm])/Eb(vmin(-3)))))
print("share of chips with Vmin<=0.85: %.0f%%"%(100*np.mean(vm<=0.85)))
d=[json.loads(l) for l in open("results/distilbert_d2d.jsonl")]
for v in (1.0,0.95,0.9):
    for p in ("allL","greedy10"):
        a=np.array([r["value"] for r in d if r.get("V")==v and r.get("policy")==p]); z=np.array([r["zG"] for r in d if r.get("V")==v and r.get("policy")==p])
        print(v,p,"min %.1f at zG %.2f"%(a.min()*100, z[a.argmin()]), "n",len(a), "zmin %.2f"%z.min())
for mdl in ("distilbert","gpt2"):
    P=[json.loads(l) for l in open(f"results/{mdl}_pareto.jsonl")]
    for pol in ("allL","allL_ecc","allL_pol"):
        for v in (0.86,0.85,0.84):
            rr=[r for r in P if r.get("policy")==pol and r.get("V")==v and r.get("fmt")=="int8"]
            if rr: print(mdl,pol,v,"ber %.2e"%np.mean([r["ber"] for r in rr]), "frac01 %.2f"%np.mean([r["frac01"] for r in rr]), "val", np.median([r["value"] for r in rr]))
