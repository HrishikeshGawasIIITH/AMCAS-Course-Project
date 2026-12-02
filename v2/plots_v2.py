"""v2 figures + summary tables -> v2/figs/*.png, v2/results/summary_v2.md"""
import os, json, glob, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
SIM = os.path.join(ROOT, "sram8t", "sim", "v2")
RES = os.path.join(HERE, "results")
FIG = os.path.join(HERE, "figs"); os.makedirs(FIG, exist_ok=True)
S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]     # validated categorical order
TXT, GRID = "#191919", "#e5e5e5"
plt.rcParams.update({"font.family": "Calibri", "font.size": 11, "axes.edgecolor": "#999999", "axes.grid": True,
                     "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False, "axes.spines.right": False,
                     "lines.linewidth": 2, "lines.markersize": 6, "legend.frameon": False, "savefig.dpi": 200})
M = json.load(open(os.path.join(HERE, "fault_model_v2.json")))
md = []


def rows(fn):
    return [json.loads(l) for l in open(fn)] if os.path.exists(fn) else []


def save(f, name):
    f.tight_layout(); f.savefig(os.path.join(FIG, name)); plt.close(f)


CAP = 4.8e8


def agg(x, met):
    return float(np.mean(x)) if met == "acc" else float(np.median(x))


def fv(x, met):
    return f"{x:.2f}" if met == "acc" else ("collapsed" if x >= CAP else f"{x:.4g}")


def ci(x):
    x = np.asarray(x, float)
    return x.mean(), (1.96 * x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else 0.0)


# ---------------------------------------------------------------- F1 fault model: BER vs V per corner, energy vs V
V = np.array(M["V"])
f, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for k, (cfg, lab) in enumerate([("tt_27", "TT, 27 °C"), ("ss_27", "SS, 27 °C"), ("ff_27", "FF, 27 °C"), ("tt_85", "TT, 85 °C")]):
    mg = M["configs"].get(cfg, {}).get("marginal")
    if mg:
        b = np.clip([x["ber"] for x in mg], 1e-12, 1)
        ax[0].semilogy(V, b, "-o", color=S[k], label=lab, ms=4)
ax[0].set(xlabel="Array supply V_L (V)", ylabel="Bit error rate (random data)", xlim=(0.7, 1.4), ylim=(1e-10, 1))
ax[0].legend(); ax[0].set_title("Post-layout 8T fault model, 100 MHz clock", fontsize=11, loc="left")
ax[1].plot(V, M["E_read_bit_rel"], "-", color=S[0])
ax[1].set(xlabel="Array supply V_L (V)", ylabel="Read energy per bit (rel. to 1.8 V)", ylim=(0, 1.05))
ax[1].set_title("Read energy per bit (array + periphery)", fontsize=11, loc="left")
save(f, "v2_fault_model.png")
mt = M["configs"]["tt_27"]["marginal"]
md.append("## Fault model (tt, 27 °C unless noted)\n\n| V_L | t_s (ns) | E/bit rel | BER tt27 | BER ss27 | BER ff27 | BER tt85 |\n|---|---|---|---|---|---|---|")
for j, v in enumerate(M["V"]):
    if 0.75 <= v <= 1.0 or v in (1.2, 1.8):
        g = lambda c: M["configs"].get(c, {}).get("marginal") or [dict(ber=float("nan"))] * len(V)
        md.append(f"| {v:.2f} | {M['t_s'][j]*1e9:.2f} | {M['E_read_bit_rel'][j]:.3f} | {mt[j]['ber']:.1e} | {g('ss_27')[j]['ber']:.1e} | {g('ff_27')[j]['ber']:.1e} | {g('tt_85')[j]['ber']:.1e} |")

# ---------------------------------------------------------------- F2 PEX column validation
f, ax = plt.subplots(figsize=(4.6, 4.2))
allx, ally = [], []
for k, fn in enumerate(sorted(glob.glob(os.path.join(SIM, "col_tt_27_*.json")))):
    c = json.load(open(fn))
    x = [d for r in c["rows"] if r["q0"] == 0 for d in r["dv_sim"]]
    y = [d for r in c["rows"] if r["q0"] == 0 for d in r["dv_mod"]]
    ax.loglog(np.array(x) * 1e3, np.array(y) * 1e3, "o", color=S[k], ms=5, label=f"{c['vdd']:.1f} V, C_RBL {c['C_RBL']*1e15:.0f} fF")
    allx += x; ally += y
lim = [min(allx) * 800, max(allx) * 1200]
ax.plot(lim, lim, "-", color="#999999", lw=1)
ax.set(xlabel="RBL swing, PEX column transient (mV)", ylabel="RBL swing, analytic model (mV)")
ax.legend(fontsize=9); ax.set_title("Model vs 128-cell PEX column", fontsize=11, loc="left")
save(f, "v2_validation.png")
err = np.array(ally) / np.array(allx) - 1
md.append(f"\n## PEX column validation\n\nread-0 swing, model vs PEX: mean error {err.mean()*100:+.1f} %, max |error| {abs(err).max()*100:.1f} % "
          f"({len(err)} points, 4 VDDs, mismatch on all 128 cells). Read-1 droop in PEX: < 1 mV (RWL coupling), model: < 0.01 mV.")

# ---------------------------------------------------------------- F3 lognormal check + F4 retention/leakage
st = np.load(os.path.join(SIM, "stack_tt_27.npz"))
f, ax = plt.subplots(1, 3, figsize=(12, 3.6))
from scipy import stats as ss
for k, v in enumerate([0.8, 0.9, 1.2]):
    j = int(np.argmin(abs(st["V"] - v)))
    ln = np.log(st["on"][:, j]); z = (ln - ln.mean()) / ln.std()
    q = ss.norm.ppf((np.arange(len(z)) + 0.5) / len(z))
    ax[0].plot(q, np.sort(z), "-", color=S[k], label=f"{v} V (σ_ln {ln.std():.3f})")
ax[0].plot([-4, 4], [-4, 4], "-", color="#999999", lw=1)
ax[0].set(xlabel="Normal quantile", ylabel="Standardised ln I_read", title="ln I_read: Gaussian body, heavier low tail")
ax[0].legend(fontsize=9)
for k, c in enumerate(["tt_27", "ss_27", "ff_27", "tt_85", "ff_85"]):
    fn = os.path.join(SIM, f"hold_{c}.npz")
    if os.path.exists(fn):
        h = np.load(fn); vv = h["vdds"]
        lose = [1 - 0.5 * (h[f"keep1_{v:.2f}"].mean() + h[f"keep0_{v:.2f}"].mean()) for v in vv]
        ax[1].semilogy(vv, np.clip(lose, 1e-4, 1), "-o", color=S[k], ms=4, label=c.replace("_", ", ") + " °C")
ax[1].set(xlabel="Retention supply (V)", ylabel="Fraction of states lost", title="Retention (mode R), 4000 MC", ylim=(1e-4, 1.2))
ax[1].axhline(1 / 4000, color="#999999", lw=1, ls=":"); ax[1].legend(fontsize=8)
for k, c in enumerate(["tt_27", "tt_85", "ff_85"]):
    fn = os.path.join(SIM, f"leak_{c}.npz")
    if os.path.exists(fn):
        l = np.load(fn)
        ax[2].semilogy(l["vdds"], l["leak"].mean(1) * l["vdds"] * 1e12, "-o", color=S[k], ms=4, label=c.replace("_", ", ") + " °C")
ax[2].set(xlabel="Cell supply (V)", ylabel="Leakage power per cell (pW)", title="Standby leakage (200 MC)"); ax[2].legend(fontsize=9)
save(f, "v2_cell_stats.png")
lk = np.load(os.path.join(SIM, "leak_tt_27.npz")); lv = list(np.round(lk["vdds"], 2))
P18 = lk["leak"].mean(1)[lv.index(1.8)] * 1.8; P04 = lk["leak"].mean(1)[lv.index(0.4)] * 0.4
lk85 = np.load(os.path.join(SIM, "leak_tt_85.npz"))
P18h = lk85["leak"].mean(1)[lv.index(1.8)] * 1.8; P04h = lk85["leak"].mean(1)[lv.index(0.4)] * 0.4
Ebit = M["E_read_bit"][-1]
md.append(f"\n## Retention mode R (idle cells at 0.4 V, access at 1.8 V)\n\nleakage power per cell: 27 °C {P18*1e12:.1f} pW (1.8 V) -> {P04*1e12:.2f} pW (0.4 V), "
          f"{P18/P04:.1f}x lower; 85 °C {P18h*1e12:.0f} -> {P04h*1e12:.1f} pW, {P18h/P04h:.1f}x. No state lost at 0.4 V in 4000 MC at any corner. "
          f"One bit read at 1.8 V ({Ebit*1e15:.0f} fJ) equals {Ebit/P18*1e3:.1f} ms of 1.8 V cell leakage at 27 °C ({Ebit/P18h*1e3:.2f} ms at 85 °C).")

# ---------------------------------------------------------------- F5 premise test
pr = [r for r in rows(os.path.join(RES, "distilbert_premise.jsonl")) if r.get("exp") == "premise"]
if pr:
    f, ax = plt.subplots(figsize=(6, 3.8))
    labs = dict(int8_w="INT8 weights", fp16_w="FP16 weights", fp16_act="FP16 activations", fp16_ln_bias="FP16 LayerNorm + bias")
    md.append("\n## Premise test (DistilBERT, uniform flips, 3 maps)\n\n| target | " + " | ".join(f"{b:.0e}" for b in sorted({r['ber'] for r in pr})) + " |\n" + "|---" * 7 + "|")
    for k, t in enumerate(labs):
        bs = sorted({r["ber"] for r in pr if r["target"] == t})
        mv = [np.mean([r["value"] for r in pr if r["target"] == t and r["ber"] == b]) * 100 for b in bs]
        ax.semilogx(bs, mv, "-o", color=S[k], label=labs[t])
        md.append(f"| {labs[t]} | " + " | ".join(f"{x:.1f}" for x in mv) + " |")
    ax.set(xlabel="Bit error rate", ylabel="Accuracy (%)", ylim=(0, 100)); ax.legend(fontsize=9)
    ax.set_title("Premise: integer weights tolerate far more errors", fontsize=11, loc="left")
    save(f, "v2_premise.png")

# ---------------------------------------------------------------- F6 correlated vs iid, metric vs V
for mdl, met in [("distilbert", "acc"), ("gpt2", "ppl")]:
    br = [r for r in rows(os.path.join(RES, f"{mdl}_ber.jsonl")) if r.get("exp") == "ber"]
    if not br:
        continue
    f, ax = plt.subplots(1, 2, figsize=(10, 3.8))
    md.append(f"\n## {mdl}: all bits in mode L, correlated vs iid model (accuracy: mean ± 95 % CI over maps; perplexity: median)\n\n| fmt | V_L | BER | corr | iid | energy |\n|---|---|---|---|---|---|")
    for a, fmt in enumerate(["int8", "int4"]):
        for k, kind in enumerate(["corr", "iid"]):
            vs = sorted({r["V"] for r in br if r["fmt"] == fmt and r["kind"] == kind}, reverse=True)
            mu, e = zip(*[(ci(x) if met == "acc" else (agg(x, met), 0.0)) for x in
                          [[r["value"] * (100 if met == "acc" else 1) for r in br if r["fmt"] == fmt and r["kind"] == kind and r["V"] == v] for v in vs]])
            ax[a].errorbar(vs, mu, yerr=e, fmt="-o", color=S[k], capsize=3, label="hierarchical (column, array, data)" if kind == "corr" else "independent cells, same BER")
        for v in sorted({r["V"] for r in br if r["fmt"] == fmt}, reverse=True):
            g = lambda kd: ci([r["value"] * (100 if met == "acc" else 1) for r in br if r["fmt"] == fmt and r["kind"] == kd and r["V"] == v])
            ber = np.mean([r["ber"] for r in br if r["fmt"] == fmt and r["V"] == v and r["kind"] == "corr"])
            en = [r["energy"] for r in br if r["fmt"] == fmt and r["V"] == v][0]
            if met == "acc":
                md.append(f"| {fmt} | {v:.3f} | {ber:.1e} | {g('corr')[0]:.2f} ± {g('corr')[1]:.2f} | {g('iid')[0]:.2f} ± {g('iid')[1]:.2f} | {en:.3f} |")
            else:
                gm = lambda kd: [r["value"] for r in br if r["fmt"] == fmt and r["kind"] == kd and r["V"] == v]
                md.append(f"| {fmt} | {v:.3f} | {ber:.1e} | median {fv(agg(gm('corr'), met), met)} ({sum(x >= CAP for x in gm('corr'))}/{len(gm('corr'))} maps collapsed) | "
                          f"median {fv(agg(gm('iid'), met), met)} ({sum(x >= CAP for x in gm('iid'))}/{len(gm('iid'))}) | {en:.3f} |")
        ax[a].set(xlabel="Array supply V_L (V)", ylabel="Accuracy (%)" if met == "acc" else "Perplexity", title=f"{mdl} {fmt.upper()}")
        if met == "ppl":
            ax[a].set_yscale("log")
        ax[a].invert_xaxis(); ax[a].legend(fontsize=8)
    save(f, f"v2_{mdl}_corr_vs_iid.png")

# ---------------------------------------------------------------- F7 sensitivity profile
for mdl in ["distilbert", "gpt2"]:
    fn = os.path.join(HERE, "ml", f"profile_{mdl}.json")
    if not os.path.exists(fn):
        continue
    P = json.load(open(fn))["slices"]
    layers = sorted({s["layer"] for s in P})
    H = np.full((8, len(layers)), np.nan)
    for s in P:
        i = layers.index(s["layer"])
        H[s["bit"], i] = np.nansum([H[s["bit"], i], s["kl"]])
    f, ax = plt.subplots(figsize=(7, 3.4))
    im = ax.imshow(np.log10(np.clip(H, 1e-7, None)), aspect="auto", origin="lower", cmap="Blues")
    ax.set_xticks(range(len(layers))); ax.set_xticklabels(["emb" if l == -1 else ("head" if l == 99 else str(l)) for l in layers])
    ax.set(xlabel="Layer", ylabel="Bit position (0 = LSB)", title=f"{mdl}: KL per slice at the probe voltage (log10)")
    ax.grid(False); f.colorbar(im, ax=ax)
    save(f, f"v2_{mdl}_profile.png")
    kb = [np.nansum(H[b]) for b in range(8)]
    md.append(f"\n## {mdl} sensitivity profile (KL summed over layers, per bit)\n\n" + ", ".join(f"b{b}: {x:.2e}" for b, x in enumerate(kb))
              + f"\n\nmean KL ratio per bit step (b2..b7): {np.exp(np.mean(np.diff(np.log(np.clip(kb[2:], 1e-12, None))))):.2f}x")

# ---------------------------------------------------------------- F8 Pareto: metric vs energy, best point per policy family
for mdl, met in [("distilbert", "acc"), ("gpt2", "ppl")]:
    pa = [r for r in rows(os.path.join(RES, f"{mdl}_pareto.jsonl")) if r.get("exp") == "pareto"]
    if os.path.exists(os.path.join(RES, f"{mdl}_od.jsonl")):
        pa += [r for r in rows(os.path.join(RES, f"{mdl}_od.jsonl")) if r.get("exp") == "od"]
    cl = {r["fmt"]: r["value"] for r in rows(os.path.join(RES, f"{mdl}_pareto.jsonl")) if r.get("exp") == "clean"}
    if not pa:
        continue
    fam = dict(allL="Uniform scaling", msb="MSB in mode H", layer="Per-layer boost", greedy="Compiler (greedy)", allL_ecc="SEC-DED ECC", allL_pol="Polarity flag", od="Compiler + 4 outlier dims")
    f, ax = plt.subplots(1, 2, figsize=(11, 4))
    md.append(f"\n## {mdl}: accuracy vs energy (mean over maps). Clean: " + ", ".join(f"{k} {v:.4g}" for k, v in cl.items()) +
              "\n\n| fmt | policy | V_L | frac H | energy | value | loss |\n|---|---|---|---|---|---|---|")
    for a, fmt in enumerate(["int8", "int4"]):
        pts, collapsed = {}, []
        for r in pa:
            if r["fmt"] != fmt:
                continue
            pts.setdefault((r["policy"], r["V"]), []).append(r)
        for (pol, v), rr in sorted(pts.items()):
            val = agg([x["value"] for x in rr], met) * (100 if met == "acc" else 1)
            en = rr[0]["energy"]
            loss = (cl[fmt] * 100 - val) if met == "acc" else (val - cl[fmt])
            md.append(f"| {fmt} | {pol} | {v:.3f} | {rr[0].get('frac_H', 0):.3f} | {en:.3f} | {fv(val, met)} | {(f'{loss:+.2f}' if val < CAP else '-')} |")
        for k, (key, lab) in enumerate(fam.items()):
            sel = [(rr[0]["energy"], agg([x["value"] for x in rr], met) * (100 if met == "acc" else 1)) for (pol, v), rr in pts.items()
                   if (pol == key or (key in ("msb", "layer", "greedy") and pol.startswith(key) and "_" not in pol and "+" not in pol)
                       or (key == "od" and pol.endswith("+od")))]
            if not sel:
                continue
            sel.sort()
            # Pareto front of this family
            front, best = [], -1e9 if met == "acc" else 1e18
            for e_, v_ in sel:
                if (met == "acc" and v_ > best) or (met == "ppl" and v_ < best):
                    front.append((e_, v_)); best = v_
            ci_ = min(k, 5)          # 6 validated hues; "od" (GPT-2 only) never co-occurs with a visible polarity series
            if met == "ppl" and min(p[1] for p in sel) > cl[fmt] * 4:
                collapsed.append(lab); continue
            ax[a].plot([p[0] for p in sel], [p[1] for p in sel], "o", color=S[ci_], alpha=0.35, ms=4)
            ax[a].plot([p[0] for p in front], [p[1] for p in front], "-o", color=S[ci_], label=lab, ms=5)
        if met == "acc":
            ax[a].axhline(cl[fmt] * 100 - 1, color="#999999", lw=1, ls="--"); ax[a].set_ylim(cl[fmt] * 100 - 10, cl[fmt] * 100 + 1)
        else:
            ax[a].axhline(cl[fmt] * 1.05, color="#999999", lw=1, ls="--"); ax[a].set_yscale("log"); ax[a].set_ylim(cl[fmt] * 0.95, cl[fmt] * 4)
        ax[a].set(xlabel="Weight-read energy (rel. to INT8 at 1.8 V)", ylabel="Accuracy (%)" if met == "acc" else "Perplexity", title=f"{mdl} {fmt.upper()}")
        if collapsed:
            print(mdl, fmt, 'off scale:', collapsed)
        ax[a].legend(fontsize=8, loc="upper right" if met == "ppl" else "best")
    save(f, f"v2_{mdl}_pareto.png")

# ---------------------------------------------------------------- F9 chip population (die-to-die)
d2 = [r for r in rows(os.path.join(RES, "distilbert_d2d.jsonl")) if r.get("exp") == "d2d"]
if d2:
    f, ax = plt.subplots(figsize=(6, 3.8))
    md.append("\n## DistilBERT INT8 chip population (die-to-die z_G ~ N(0,1), ss/ff = -/+3 sigma)\n\n| V_L | policy | median acc | 10th pct | chips >= clean-1pp |\n|---|---|---|---|---|")
    cl = [r["value"] for r in rows(os.path.join(RES, "distilbert_d2d.jsonl")) if r.get("exp") == "clean"][0]
    k = 0
    for v in sorted({r["V"] for r in d2}, reverse=True):
        for pol in ["allL", "greedy10"]:
            rr = [r for r in d2 if r["V"] == v and r["policy"] == pol]
            if not rr:
                continue
            z = np.array([r["zG"] for r in rr]); a_ = np.array([r["value"] for r in rr]) * 100
            ax.plot(z, a_, "o", color=S[k % 6], label=f"{v:.2f} V, {pol}", ms=5); k += 1
            md.append(f"| {v:.2f} | {pol} | {np.median(a_):.1f} | {np.percentile(a_, 10):.1f} | {np.mean(a_ >= cl*100-1)*100:.0f} % |")
    ax.set(xlabel="Die-to-die shift z_G (σ; negative = slow)", ylabel="Accuracy (%)", title="Chip-to-chip spread")
    ax.legend(fontsize=8)
    save(f, "v2_d2d.png")

open(os.path.join(RES, "summary_v2.md"), "w", encoding="utf-8").write("# v2 results summary\n\n" + "\n".join(md) + "\n")
print("\n".join(md))
