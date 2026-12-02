"""v1 figures + summary tables -> v1/figs/*.png, v1/results/summary.md"""
import json, os, collections, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt

H = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.join(H, "figs"), exist_ok=True)
P = {float(k): v for k, v in json.load(open(os.path.join(H, "fault_params.json")))["modes"].items()}
VS = sorted(P)
md = ["# v1 results\n"]

# ---- fault model
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
g = lambda k: np.array([P[v][k] for v in VS])
ax[0].semilogy(VS, np.maximum(g("BER_eff"), 1e-12), "k-o", label="effective BER (random data)")
ax[0].semilogy(VS, np.maximum(0.5 * (g("pw1") + g("pw0")), 1e-12), "--s", label="write failure")
ax[0].semilogy(VS, np.maximum(0.5 * (g("p_sense1") + g("p_sense0")), 1e-12), "--^", label="sense failure")
ax[0].semilogy(VS, np.maximum(0.5 * (g("prd1") + g("prd0")), 1e-12), "--v", label="read disturb")
ax[0].set(xlabel="array VDD (V)", ylabel="probability per bit", title="sky130 dp_cell fault model (1000 MC cells/pt)", ylim=(1e-12, 1))
ax[0].legend(fontsize=7); ax[0].grid(alpha=.3)
ax[1].plot(VS, g("E_read_word_pJ"), "-o", label="read / 32-bit word")
ax[1].plot(VS, g("E_write_word_pJ"), "-s", label="write / 32-bit word")
ax2 = ax[1].twinx(); ax2.semilogy(VS, g("t_sense_ns"), "r:", label="sense time"); ax2.set_ylabel("sense time (ns)", color="r")
ax[1].set(xlabel="array VDD (V)", ylabel="energy (pJ)", title="energy & speed per mode"); ax[1].legend(fontsize=7); ax[1].grid(alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(H, "figs", "fault_model.png"), dpi=130)
md += ["## Fault model (sky130_sram_1kbyte_1rw1r_32x256_8 dp_cell, TT 27 C)\n",
       "| VDD | t_sense ns | T_write ns | dV(t_s) mV | P write fail | P sense fail | P read disturb | BER eff | E read pJ/word |", "|" + "---|" * 9]
for v in VS[::-1]:
    m = P[v]
    md.append(f"| {v:.2f} | {m['t_sense_ns']:.2f} | {m['T_w_ns']:.2f} | {m['mu1']*1e3:.0f} ± {m['s1']*1e3:.1f} | {0.5*(m['pw1']+m['pw0']):.1e} | "
              f"{0.5*(m['p_sense1']+m['p_sense0']):.1e} | {0.5*(m['prd1']+m['prd0']):.1e} | {m['BER_eff']:.1e} | {m['E_read_word_pJ']:.2f} |")

# ---- experiments
for model in ["distilbert", "gpt2"]:
    fn = os.path.join(H, "results", f"{model}.jsonl")
    if not os.path.exists(fn):
        continue
    R = [json.loads(l) for l in open(fn)]
    met = R[0]["metric"]; better_low = met == "ppl"
    agg = collections.defaultdict(list)
    for r in R:
        key = (r["exp"], r["fmt"], r.get("ber"), r.get("bit"), r.get("V"), r.get("policy"))
        agg[key].append(r["value"])
    clean = {r["fmt"]: r["value"] for r in R if r["exp"] == "clean"}
    stat = lambda vals: (np.median(vals) if better_low else np.mean(vals))
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    # uniform
    md += [f"\n## {model} ({met}); clean: " + ", ".join(f"{k} {v:.3f}" for k, v in clean.items()) + "\n",
           "### Uniform random BER (literature-style)\n", "| fmt | BER | " + met + " (mean / median over maps) |", "|---|---|---|"]
    for fmt, c in zip(["fp16", "int8", "int4"], ["C3", "C0", "C2"]):
        ks = sorted(k for k in agg if k[0] == "uniform" and k[1] == fmt)
        if not ks: continue
        x = [k[2] for k in ks]; y = [stat(agg[k]) for k in ks]
        ax[0].semilogx(x, y, "-o", color=c, label=fmt)
        for k in ks: md.append(f"| {fmt} | {k[2]:.0e} | {stat(agg[k]):.3f} |")
    ax[0].set(xlabel="uniform bit error rate", ylabel=met, title=f"{model}: uniform BER"); ax[0].legend()
    if better_low: ax[0].set_yscale("log")
    # bit position
    ks = sorted(k for k in agg if k[0] == "bitpos")
    if ks:
        ax[1].bar([k[3] for k in ks], [stat(agg[k]) for k in ks]); ax[1].set(xlabel="INT8 bit position (0 = LSB)", ylabel=met, title="single-bit-position flips @1e-3")
        if better_low: ax[1].set_yscale("log")
        md += ["\n### INT8 bit-position sensitivity (BER 1e-3 on one bit position)\n", "| bit | " + met + " |", "|---|---|"] + [f"| {k[3]} | {stat(agg[k]):.3f} |" for k in ks]
    # pareto: accuracy vs relative energy (normalised to INT8, all high-power mode)
    sram = [r for r in R if r["exp"] == "sram"]
    tb8 = next((r["total_bits"] for r in sram if r["fmt"] == "int8"), None)
    md += ["\n### SRAM fault model: accuracy vs energy (energy relative to INT8 at 1.8 V)\n", f"| fmt | policy | VDD | BER eff | frac bits in 1.8 V mode | rel. energy | {met} |", "|---|---|---|---|---|---|---|"]
    for fmt, mk in [("int8", "o"), ("int4", "s")]:
        for pol, c in [("allL", "C0"), ("msb1H", "C1"), ("msbH", "C2"), ("embH", "C4")]:
            ks = sorted({(r["V"],) for r in sram if r["fmt"] == fmt and (r["policy"] == pol or (r["policy"] == "allL" and r["V"] > 1.15))})
            pts = []
            for (V,) in ks:
                rows = [r for r in sram if r["fmt"] == fmt and r["V"] == V and (r["policy"] == pol or (V > 1.15 and r["policy"] == "allL"))]
                if not rows: continue
                fH = rows[0]["frac_H"]; tb = rows[0]["total_bits"]
                e = tb * (fH * P[max(P)]["E_read_bit_pJ"] + (1 - fH) * P[V]["E_read_bit_pJ"]) / (tb8 * P[max(P)]["E_read_bit_pJ"])
                val = stat([r["value"] for r in rows]); pts.append((e, val))
                md.append(f"| {fmt} | {pol} | {V:.2f} | {P[V]['BER_eff']:.1e} | {fH:.2f} | {e:.3f} | {val:.3f} |")
            if pts:
                pts.sort(); ax[2].plot(*zip(*pts), marker=mk, color=c, ls="-" if fmt == "int8" else "--", label=f"{fmt} {pol}")
    ax[2].set(xlabel="weight-read energy (rel. to INT8 @1.8 V)", ylabel=met, title=f"{model}: accuracy vs energy")
    if better_low: ax[2].set_yscale("log"); ax[2].set_ylim(top=min(1e4, ax[2].get_ylim()[1]))
    ax[2].legend(fontsize=7); ax[2].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(H, "figs", f"{model}.png"), dpi=130)
open(os.path.join(H, "results", "summary.md"), "w").write("\n".join(md) + "\n")
print("\n".join(md))
