"""Turn MC waveforms into per-mode fault-model parameters -> ../fault_params.json

Mode timing (v1 assumption, "low power = low speed"): at each VDD
  sense time t_s  = time for the NOMINAL cell to develop dV_T = 120 mV on port-1 bitlines
  write pulse T_w = 3 x nominal write time
Margins from 1000 MC cells per VDD; tails extrapolated with Gaussian fits:
  write:   ln(t_write) ~ N  -> P(t_write > T_w), plus cells that never flipped
  read:    dV(t_s) ~ N(mu, s) per polarity (passed to sampler with SA offset)
  disturb: peak low-node bump / VDD ~ N -> P(bump > VDD/2), plus observed flips
SA offset sigma: Pelgrom from SA devices (nfet 0.65/0.15: 10.7 mV, pfet 1.26/0.15: 13.5 mV) -> 18 mV (v1 estimate).
Energy (per 32-bit access, macro): 64 columns x C_BL-based column energy + periphery
  periphery = OpenRAM .lib access energy at 1.8 V (9.59 pJ) minus array part, scaled (V/1.8)^2.
"""
import glob, json, os, re, numpy as np
from scipy.stats import norm
from rawread import read_raw

HERE = os.path.dirname(os.path.abspath(__file__))
T = dict(w1=1.0, tw=10.0, r1=15.0, tr=20.0, w0=40.0, r0=55.0)
DVT, KW, SIG_SA, CBL, E_LIB = 0.120, 3.0, 0.018, 100e-15, 9.59e-12


def cross(t, y, thr, t0, t1, rising):
    m = (t >= t0) & (t <= t1)
    tt, yy = t[m], y[m]
    idx = np.where((yy[:-1] < thr) & (yy[1:] >= thr))[0] if rising else np.where((yy[:-1] > thr) & (yy[1:] <= thr))[0]
    if not len(idx):
        return np.nan
    j = idx[0]
    return tt[j] + (thr - yy[j]) * (tt[j + 1] - tt[j]) / (yy[j + 1] - yy[j])


def cells(fn, V):
    d = read_raw(fn); t = d["time"] * 1e9
    n = len([k for k in d if k.startswith("v(q_")])
    R = []
    for i in range(n):
        q, qb, bl, br = (d[f"v({x}_{i})"] for x in ("q", "qb", "bl1", "br1"))
        R.append(dict(
            tw1=cross(t, q, V / 2, T["w1"], T["w1"] + T["tw"] + 0.3, True) - T["w1"],
            tw0=cross(t, q, V / 2, T["w0"], T["w0"] + T["tw"] + 0.3, False) - T["w0"],
            dv1=lambda ts, bl=bl, br=br: np.interp(T["r1"] + ts, t, bl - br),
            dv0=lambda ts, bl=bl, br=br: np.interp(T["r0"] + ts, t, br - bl),
            bump1=qb[(t > T["r1"]) & (t < T["r1"] + T["tr"])].max() / V,
            bump0=q[(t > T["r0"]) & (t < T["r0"] + T["tr"])].max() / V,
            ok1=np.interp(T["r1"] + T["tr"] + 2, t, q) > V / 2,
            ok0=np.interp(T["r0"] + T["tr"] + 2, t, q) < V / 2))
    return R


def tail_gt(x, thr):          # P(X > thr) with X ~ N fitted to finite samples
    x = x[np.isfinite(x)]
    return float(norm.sf(thr, x.mean(), x.std(ddof=1)))


modes = {}
for V in sorted({float(re.search(r"v([\d.]+)_s", f).group(1)) for f in glob.glob(os.path.join(HERE, "runs", "v*_s*.raw"))}, reverse=True):
    nomf = os.path.join(HERE, "runs", f"v{V:.2f}_s99.raw")
    mcf = [f for f in glob.glob(os.path.join(HERE, "runs", f"v{V:.2f}_s[0-3].raw"))]
    if not os.path.exists(nomf) or not mcf:
        continue
    nom = cells(nomf, V)[0]
    ts_grid = np.linspace(0.005, T["tr"] - 0.5, 4000)
    dvn = nom["dv1"](ts_grid)
    if dvn.max() < DVT:
        print(f"V={V}: nominal cell never reaches {DVT*1e3:.0f} mV, skipped"); continue
    ts = ts_grid[np.argmax(dvn >= DVT)]
    tw_nom = np.nanmax([nom["tw1"], nom["tw0"]])
    Tw = KW * tw_nom
    R = sum((cells(f, V) for f in mcf), [])
    N = len(R)
    a = lambda k: np.array([r[k] for r in R], dtype=float)
    tw1, tw0 = a("tw1"), a("tw0")
    def pwrite(tw):
        never = np.mean(~np.isfinite(tw))
        return float(1 - (1 - never) * (1 - tail_gt(np.log(tw[np.isfinite(tw)]), np.log(Tw))))
    dv1 = np.array([r["dv1"](ts) for r in R]); dv0 = np.array([r["dv0"](ts) for r in R])
    b1, b0 = a("bump1"), a("bump0")
    flips1, flips0 = np.mean(~a("ok1").astype(bool)), np.mean(~a("ok0").astype(bool))
    prd1 = float(1 - (1 - flips1) * (1 - tail_gt(b1, 0.5)))
    prd0 = float(1 - (1 - flips0) * (1 - tail_gt(b0, 0.5)))
    # energy
    e_rd_col = CBL * V * DVT * 2 * 1.0          # discharging BL swing ~dV_T (+ precharge restore), 1 port pair
    e_wr_col = CBL * V * V                       # one bitline full swing
    per18 = E_LIB - 64 * CBL * 1.8 * DVT * 2
    e_per = per18 * (V / 1.8) ** 2
    m = dict(V=V, N=N, t_sense_ns=float(ts), t_write_nom_ns=float(tw_nom), T_w_ns=float(Tw),
             mu1=float(dv1.mean()), s1=float(dv1.std(ddof=1)), mu0=float(dv0.mean()), s0=float(dv0.std(ddof=1)),
             pw1=pwrite(tw1), pw0=pwrite(tw0), prd1=prd1, prd0=prd0, sigma_sa=SIG_SA,
             flips_obs=[float(flips1), float(flips0)], never_written=[float(np.mean(~np.isfinite(tw1))), float(np.mean(~np.isfinite(tw0)))],
             bump_mean=[float(np.nanmean(b1)), float(np.nanmean(b0))],
             E_read_word_pJ=(64 * e_rd_col + e_per) * 1e12, E_write_word_pJ=(64 * e_wr_col + e_per) * 1e12)
    sd = np.sqrt(m["s1"] ** 2 + SIG_SA ** 2)
    m["p_sense1"] = float(norm.cdf(-m["mu1"] / sd)); m["p_sense0"] = float(norm.cdf(-m["mu0"] / np.sqrt(m["s0"] ** 2 + SIG_SA ** 2)))
    m["BER_eff"] = 0.5 * (1 - (1 - m["p_sense1"]) * (1 - m["pw1"]) * (1 - m["prd1"])) + 0.5 * (1 - (1 - m["p_sense0"]) * (1 - m["pw0"]) * (1 - m["prd0"]))
    m["E_read_bit_pJ"] = m["E_read_word_pJ"] / 32
    modes[V] = m
    print(f"V={V:.2f} N={N} ts={ts:.3f}ns Tw={Tw*1e3:.0f}ps dV1={m['mu1']*1e3:.0f}±{m['s1']*1e3:.1f}mV "
          f"pw={m['pw1']:.1e}/{m['pw0']:.1e} prd={prd1:.1e}/{prd0:.1e} psense={m['p_sense1']:.1e} BER={m['BER_eff']:.2e} "
          f"Erd={m['E_read_word_pJ']:.2f}pJ bump={m['bump_mean'][0]:.3f}")
json.dump(dict(macro="sky130_sram_1kbyte_1rw1r_32x256_8", note=__doc__, modes={str(k): v for k, v in modes.items()}),
          open(os.path.join(HERE, "..", "fault_params.json"), "w"), indent=1)
