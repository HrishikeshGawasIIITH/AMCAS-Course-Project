"""Build the v2 post-layout fault model of the custom 8T array -> v2/fault_model_v2.json (+ figs).

Inputs (server-27 characterisation, copied to sram8t/sim/v2/):
  stack_<corner>_<T>.npz   read-stack currents (on/self/l0/l1) vs VDD, 4000 MC samples
  write_<corner>_<T>.npz   dynamic write-0 time vs VDD, 2000 MC samples
  hold_<corner>_<T>.npz    retention (hold) SNM and state loss vs VDD, 4000 MC samples
  leak_<corner>_<T>.npz    standby leakage per cell vs VDD
  col_<corner>_<T>_<V>.json  PEX column validation -> C_RBL(V)

Read model (validated against the 128-cell PEX column, <1 % error):
  RBL precharged to VDD; RWL on for t_s = min(T_S, t_nom(V)), t_nom = 2*DV_REF*C/I_nom(V)  (replica timing,
  capped by the clock).  A cell is read as physical 0 iff
      (I_cell + L_col) * t_s / C_RBL  >  DV_REF + o_col
  I_cell = I_on (stored 0, lognormal per cell) or I_self (stored 1); L_col = n0*I_l0 + n1*I_l1 from the
  other 127 cells of the column (data dependent); o_col ~ N(0, SIGMA_SA) per column (shared by 128 cells).
Write: fail if t_write > T_W (fixed WWL pulse); the cell keeps its old value.
Retention (mode R only): a cell whose hold SNM < 0 at V_ret flips to its mismatch-preferred state.
Global terms: die-to-die z_G ~ N(0,1) with ss/ff = -/+3 sigma (all parameters interpolated in z_G);
within-die systematic shift per sub-array (SIGMA_SYS on every Vth, Pang & Nikolic 2009 scale).
"""
import os, glob, json, numpy as np
from math import erfc, sqrt, log, exp

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "sram8t", "sim", "v2")
OUT = os.path.join(ROOT, "v2")

T_S = 4e-9          # max bitline development window (100 MHz clock, rest of the cycle for decode/precharge)
T_W = 4e-9          # WWL pulse width
DV_REF = 0.10       # single-ended SA reference below VDD
SIGMA_SA = 0.018    # SA input offset, per column (Pelgrom estimate from v1; Verma 2008: offsets local, uncorrelated)
SIGMA_SYS = 0.004   # within-die systematic Vth shift per sub-array (V)
CORNER_Z = {"ss": -3.0, "tt": 0.0, "ff": 3.0}
# energy (per 64-bit row read of one 128x64 sub-array)
C_RWL_CELL = 2.35e-15     # PEX RWL wire 1.28 fF + RAX gate ~1.07 fF
E_PERIPH_18 = 8.2e-12     # decoder/driver/control/SA/output at 1.8 V (OpenRAM 1 KB macro .lib 9.59 pJ minus array part)
COLS, ROWS = 64, 128

Phi = lambda x: 0.5 * erfc(-x / sqrt(2))


def cfgs(kind):
    out = {}
    for f in glob.glob(os.path.join(SRC, f"{kind}_*.npz")):
        c, t = os.path.basename(f)[len(kind) + 1:-4].split("_")
        out[(c, int(t))] = np.load(f)
    return out


ZG = np.linspace(-8.0, 4.0, 97)          # standard-normal grid of the read-strength latent z_r


def qtable(ln_mc, I_is, w_is):
    """ln I_on at the quantiles Phi(ZG): MC body (z >= -2.5), mixture-IS tail below, linear extrapolation beyond."""
    from scipy.stats import norm
    p = norm.cdf(ZG)
    q = np.quantile(ln_mc, np.clip(p, 1e-12, 1 - 1e-12))
    li = np.log(I_is); o = np.argsort(li)
    F = np.cumsum(w_is[o]) / len(w_is)
    tail = ZG < -2.5
    cover = p >= F[0] * 3
    use = tail & cover
    q[use] = np.interp(p[use], F, li[o])
    # extrapolate below IS coverage with the slope of the last covered 1-sigma
    miss = tail & ~cover
    if miss.any():
        k = np.nonzero(use)[0]
        k0, k1 = k[0], min(k[0] + 8, len(ZG) - 1)
        sl = (q[k1] - q[k0]) / (ZG[k1] - ZG[k0])
        q[miss] = q[k0] + sl * (ZG[miss] - ZG[k0])
    return np.maximum.accumulate(q)


def c_rbl():
    pts = sorted((json.load(open(f))["vdd"], json.load(open(f))["C_RBL"]) for f in glob.glob(os.path.join(SRC, "col_tt_27_*.json")))
    return [p[0] for p in pts], [p[1] for p in pts]


def build():
    st, wr, hd, lk, isd = cfgs("stack"), cfgs("write"), cfgs("hold"), cfgs("leak"), cfgs("is")
    cv, cc = c_rbl()
    C_of = lambda v: float(np.interp(v, cv, cc))
    model = dict(note=__doc__, T_S=T_S, T_W=T_W, DV_REF=DV_REF, SIGMA_SA=SIGMA_SA, SIGMA_SYS=SIGMA_SYS, CORNER_Z=CORNER_Z,
                 C_RBL_pts=dict(V=cv, C=cc), configs={})
    # nominal (tt, 27 C) current sets the replica timing for every chip (the design is timed at tt)
    Vg = st[("tt", 27)]["V"]
    Inom_tt = np.exp(np.median(np.log(st[("tt", 27)]["on"]), axis=0))
    t_nom = 2 * DV_REF * np.array([C_of(v) for v in Vg]) / Inom_tt
    t_s = np.minimum(T_S, t_nom)
    model["V"] = [float(v) for v in Vg]
    model["ZG"] = ZG.tolist()
    model["t_s"] = [float(x) for x in t_s]
    model["t_nom"] = [float(x) for x in t_nom]
    for key, d in st.items():
        ln = np.log(d["on"])
        mu, sd = ln.mean(0), ln.std(0)
        # sensitivity of ln I_on to a common Vth shift on RPD and RAX (for SIGMA_SYS)
        dv = d["dv"]
        sens = []
        for j in range(len(Vg)):
            A = np.c_[dv[:, 6], dv[:, 7], np.ones(len(dv))]
            b = np.linalg.lstsq(A, ln[:, j], rcond=None)[0]
            sens.append(b[0] + b[1])
        # tail check: empirical vs lognormal fit at the 0.1 % quantile
        q = np.quantile(ln, 1e-3, axis=0)
        skew = (((ln - mu) / sd) ** 3).mean(0)
        Q = [qtable(ln[:, j], isd[key]["I"][:, j], isd[key]["w"]).tolist() for j in range(len(Vg))] if key in isd else None
        cfg = dict(qtab=Q, mu_lnI=mu.tolist(), sd_lnI=sd.tolist(), dlnI_dVth=sens, skew_lnI=skew.tolist(),
                   z_q001=((q - mu) / sd).tolist(),
                   I_self=d["self"].mean(0).tolist(), I_l0=d["l0"].mean(0).tolist(), I_l1=d["l1"].mean(0).tolist())
        if key in wr:
            w = wr[key]
            vv = w["vdds"]
            lt = [np.log(np.where(np.isfinite(w[f"tw_{v:.2f}"]), w[f"tw_{v:.2f}"], 1.0)) for v in vv]
            nf = [float(np.mean(~np.isfinite(w[f"tw_{v:.2f}"]))) for v in vv]
            # Gaussian fit of the upper tail of ln(t_w): mean/sd from the 50..99.5 % quantiles
            mu_w, sd_w = [], []
            for x in lt:
                qs = np.quantile(x, [0.5, 0.9, 0.99])
                mu_w.append(float(qs[0])); sd_w.append(float((qs[2] - qs[0]) / 2.326))
            cfg["write"] = dict(V=vv.tolist(), mu_lnTw=mu_w, sd_lnTw=sd_w, not_flipped=nf)
        if key in hd:
            h = hd[key]; vv = h["vdds"]
            cfg["hold"] = dict(V=vv.tolist(), snm_mu=[float(h[f"snm_{v:.2f}"].mean()) for v in vv],
                               snm_sd=[float(h[f"snm_{v:.2f}"].std()) for v in vv],
                               lose1=[float(1 - h[f"keep1_{v:.2f}"].mean()) for v in vv],
                               lose0=[float(1 - h[f"keep0_{v:.2f}"].mean()) for v in vv])
        if key in lk:
            cfg["leak"] = dict(V=lk[key]["vdds"].tolist(), I_mean=lk[key]["leak"].mean(1).tolist())
        model["configs"][f"{key[0]}_{key[1]}"] = cfg
    # energy per bit read (J), mode at VDD v (tt)
    E = []
    for j, v in enumerate(Vg):
        C = C_of(v)
        swing = min(2 * DV_REF, Inom_tt[j] * t_s[j] / C)
        e_rbl = 0.5 * COLS * C * v * swing                       # half of the columns discharge (random data)
        e_rwl = COLS * C_RWL_CELL * v * v
        e_per = E_PERIPH_18 * (v / 1.8) ** 2
        E.append((e_rbl + e_rwl + e_per) / COLS)
    model["E_read_bit"] = E
    model["E_read_bit_rel"] = [e / E[-1] for e in E]
    return model


def marginal(model, cfg="tt_27", zG=0.0):
    """Per-bit error probabilities for the i.i.d. comparison model: p0 (stored 0 -> 1), p1, pw (write)."""
    gh_x, gh_w = np.polynomial.hermite_e.hermegauss(40)
    gh_w = gh_w / gh_w.sum()
    out = []
    for j, v in enumerate(model["V"]):
        P = params_at(model, cfg, j, zG)
        C, ts = P["C"], P["t_s"]
        L = 63.5 * (P["I_l0"] + P["I_l1"])                       # random data background
        p0 = p1 = 0.0
        for x, w in zip(gh_x, gh_w):
            o = x * SIGMA_SA
            Ith = (DV_REF + o) * C / ts - L
            p1 += w * (1.0 if (P["I_self"] + L) * ts / C > DV_REF + o else 0.0)
            if Ith <= 0:
                continue
            for y, u in zip(gh_x[::4], gh_w[::4] / gh_w[::4].sum()):
                zs = np.interp(np.log(Ith) - P["dlnI"] * SIGMA_SYS * y, P["qz"], model["ZG"], left=-50, right=50)
                p0 += w * u * Phi(zs)
        out.append(dict(V=v, p0=p0, p1=p1, pw=P["pw"], ber=0.5 * (p0 + p1) + 0.5 * P["pw"]))
    return out


def params_at(model, cfg, j, zG=0.0):
    """Interpolate the parameters of config cfg (corner part replaced by zG) at grid index j."""
    temp = cfg.split("_")[1]
    cs = {c: model["configs"].get(f"{c}_{temp}") for c in ("ss", "tt", "ff")}
    have = [c for c in ("ss", "tt", "ff") if cs[c] is not None]
    zs = [CORNER_Z[c] for c in have]
    g = lambda k: float(np.interp(zG, zs, [cs[c][k][j] for c in have]))
    v = model["V"][j]
    P = dict(mu=g("mu_lnI"), sd=g("sd_lnI"), I_self=g("I_self"), I_l0=g("I_l0"), I_l1=g("I_l1"),
             dlnI=g("dlnI_dVth"), C=float(np.interp(v, model["C_RBL_pts"]["V"], model["C_RBL_pts"]["C"])))
    P["sd_tot"] = sqrt(P["sd"] ** 2 + (P["dlnI"] * SIGMA_SYS) ** 2)
    tq = [c for c in have if cs[c].get("qtab")]
    P["qz"] = [float(np.interp(zG, [CORNER_Z[c] for c in tq], [cs[c]["qtab"][j][k] for c in tq])) for k in range(len(model["ZG"]))]
    P["mu"] = float(np.interp(0.0, model["ZG"], P["qz"]))
    # replica timing: a replica column on the same die tracks this chip's corner and temperature, capped by the clock
    P["t_s"] = min(T_S, 2 * DV_REF * P["C"] / exp(P["mu"]))
    # write failure probability (fixed pulse), lognormal tail, interpolated in V
    wcs = [c for c in have if "write" in cs[c]]
    if wcs:
        pw = []
        for c in wcs:
            w = cs[c]["write"]
            mu = np.interp(v, w["V"], w["mu_lnTw"]); sd = np.interp(v, w["V"], w["sd_lnTw"])
            pw.append(Phi((mu - log(T_W)) / sd) if v >= min(w["V"]) else 1.0)
        P["pw"] = float(np.interp(zG, [CORNER_Z[c] for c in wcs], pw))
        P["mu_w"] = float(np.interp(zG, [CORNER_Z[c] for c in wcs], [np.interp(v, cs[c]["write"]["V"], cs[c]["write"]["mu_lnTw"]) for c in wcs]))
        P["sd_w"] = float(np.interp(zG, [CORNER_Z[c] for c in wcs], [np.interp(v, cs[c]["write"]["V"], cs[c]["write"]["sd_lnTw"]) for c in wcs]))
    else:
        P["pw"], P["mu_w"], P["sd_w"] = 0.0, -30.0, 0.1
    return P


if __name__ == "__main__":
    m = build()
    for cfg in m["configs"]:
        m["configs"][cfg]["marginal"] = marginal(m, cfg, CORNER_Z[cfg.split("_")[0]]) if cfg.endswith("_27") or cfg == "tt_85" else None
    json.dump(m, open(os.path.join(OUT, "fault_model_v2.json"), "w"), indent=1)
    print(f"{'V':>5}{'t_s ns':>8}{'E/bit rel':>10}{'p0':>11}{'pw':>11}{'BER tt27':>11}{'BER ss27':>11}{'BER tt85':>11}")
    mt = m["configs"]["tt_27"]["marginal"]
    ms = m["configs"].get("ss_27", {}).get("marginal") or mt
    m8 = m["configs"].get("tt_85", {}).get("marginal") or mt
    for j, v in enumerate(m["V"]):
        print(f"{v:5.2f}{m['t_s'][j]*1e9:8.2f}{m['E_read_bit_rel'][j]:10.3f}{mt[j]['p0']:11.2e}{mt[j]['pw']:11.2e}"
              f"{mt[j]['ber']:11.2e}{ms[j]['ber']:11.2e}{m8[j]['ber']:11.2e}")
