"""8T cell sign-off testbenches (Lecture 9 recipe): nominal sizing sweep, then Monte Carlo vs VDD.

Metrics per sample
  hold_snm : butterfly SNM, WWL = 0                       (Seevinck rotated axes)
  hs_snm   : butterfly SNM, WWL = VDD, WBL = WBLB = VDD   (write half-select = pseudo-read through write port)
  wtv      : write trip voltage, WBL ramped VDD -> 0 with WWL = VDD; higher = easier write
  i_read   : RBL current, RWL = VDD, QB = VDD, RBL = VDD
  i_leak   : RBL leakage of one unselected cell, RWL = 0, QB = VDD (worst case)
The read port never touches Q/QB, so read SNM = hold SNM; that is the point of the 8T cell.

Usage: python design.py sweep | mc [N]
"""
import os, sys, json, numpy as np
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "v1", "spice"))
from rawread import read_raw
from cell8t import SIZE, devices, header, mos, run, mismatch, HERE

IDX = {d[0]: k for k, d in enumerate(devices(SIZE))}


def _dev(sz, name, dv, i, nmap):
    d = next(x for x in devices(sz) if x[0] == name)
    return mos(f"{name}_{i}", *d[1:6], d[6], sz, dv, nmap)


def vtc_net(sz, vdd, mode, dvs):
    """Both half-cells of every sample driven by the swept source vin."""
    wwl = 0 if mode == "hold" else vdd
    out = header(sz, f"VTC {mode} VDD={vdd}") + [f"Vdd vdd 0 {vdd}", f"Vwwl wwl 0 {wwl}", f"Vbl wbl 0 {vdd}",
                                                    f"Vblb wblb 0 {vdd}", "Vin vin 0 0"]
    for i, dv in enumerate(dvs):
        # half A: input QB = vin, output Q = qa_i  (PUL, PDL, PGL)
        mA = {"q": f"qa_{i}", "qb": "vin"}
        # half B: input Q = vin, output QB = qb_i  (PUR, PDR, PGR)
        mB = {"q": "vin", "qb": f"qb_{i}"}
        for nm in ("PUL", "PDL", "PGL"):
            out.append(_dev(sz, nm, dv[IDX[nm]], i, lambda n: mA.get(n, n)))
        for nm in ("PUR", "PDR", "PGR"):
            out.append(_dev(sz, nm, dv[IDX[nm]], i, lambda n: mB.get(n, n)))
    saves = " ".join(f"v(qa_{i}) v(qb_{i})" for i in range(len(dvs)))
    out += [f".dc Vin 0 {vdd} {vdd/300:.5f}", ".control", "set filetype=binary", f"save v(vin) {saves}",
            "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(out)


def snm(vin, qa, qb):
    """Seevinck SNM. Curve 1: (Q=vin, QB=qb). Curve 2: (Q=qa, QB=vin)."""
    r2 = np.sqrt(2)
    u1, v1 = (vin - qb) / r2, (vin + qb) / r2
    u2, v2 = (qa - vin) / r2, (qa + vin) / r2
    o1, o2 = np.argsort(u1), np.argsort(u2)
    u = np.linspace(max(u1.min(), u2.min()), min(u1.max(), u2.max()), 600)
    d = np.interp(u, u1[o1], v1[o1]) - np.interp(u, u2[o2], v2[o2])
    return min(d.max(), (-d).max()) / r2


def write_net(sz, vdd, dvs, tr=200.0):
    out = header(sz, f"write trip VDD={vdd}") + [f"Vdd vdd 0 {vdd}", f"Vwwl wwl 0 {vdd}", f"Vblb wblb 0 {vdd}",
                                                  f"Vbl wbl 0 PWL(0 {vdd} 1n {vdd} {tr+1}n 0)", "Vrwl rwl 0 0", f"Vrbl rbl 0 {vdd}"]
    ics = []
    for i, dv in enumerate(dvs):
        m = lambda n: n if n in ("vdd", "0", "wwl", "wbl", "wblb", "rwl", "rbl") else f"{n}_{i}"
        for k, d in enumerate(devices(sz)):
            out.append(mos(f"{d[0]}_{i}", *d[1:6], d[6], sz, dv[k], m))
        ics.append(f".ic v(q_{i})={vdd} v(qb_{i})=0")
    saves = " ".join(f"v(q_{i})" for i in range(len(dvs)))
    out += ics + [f".tran 0.2n {tr+2}n uic", ".control", "set filetype=binary", f"save v(wbl) {saves}",
                  "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(out)


def read_net(sz, vdd, dvs):
    """DC: per sample, one selected stack (rwl=vdd) and one unselected stack (rwl=0), QB=vdd."""
    out = header(sz, f"read VDD={vdd}") + [f"Vdd vdd 0 {vdd}"]
    for i, dv in enumerate(dvs):
        for tag, rwl in (("on", "vdd"), ("off", "0")):
            m = lambda n, i=i, tag=tag, rwl=rwl: {"qb": "vdd", "rwl": rwl, "rbl": f"rbl{tag}_{i}", "x": f"x{tag}_{i}"}.get(n, n)
            out.append(_dev(sz, "RPD", dv[IDX["RPD"]], f"{tag}{i}", m))
            out.append(_dev(sz, "RAX", dv[IDX["RAX"]], f"{tag}{i}", m))
            out.append(f"V{tag}_{i} rbl{tag}_{i} 0 {vdd}")
    out += [".op", ".control", "set filetype=binary", "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(out)


def evaluate(sz, vdd, dvs, tag):
    n = len(dvs)
    res = {}
    for mode in ("hold", "hs"):
        d = read_raw(run(vtc_net(sz, vdd, mode, dvs), f"{tag}_{mode}"))
        vin = d["v(vin)"]
        res[f"{mode}_snm"] = np.array([snm(vin, d[f"v(qa_{i})"], d[f"v(qb_{i})"]) for i in range(n)])
    d = read_raw(run(write_net(sz, vdd, dvs), f"{tag}_wr"))
    wbl = d["v(wbl)"]
    wtv = np.full(n, np.nan)
    for i in range(n):
        q = d[f"v(q_{i})"]
        k = np.nonzero(q < vdd / 2)[0]
        if len(k):
            wtv[i] = wbl[k[0]]
    res["wtv"] = np.nan_to_num(wtv, nan=-vdd)  # never flipped -> strongly negative margin
    d = read_raw(run(read_net(sz, vdd, dvs), f"{tag}_rd"))
    res["i_read"] = np.array([-d[f"i(von_{i})"][0] for i in range(n)])
    res["i_leak"] = np.array([-d[f"i(voff_{i})"][0] for i in range(n)])
    return res


def stats(x):
    mu, s = float(np.mean(x)), float(np.std(x))
    return dict(mu=mu, sigma=s, mu_over_sigma=mu / s if s > 0 else None, min=float(np.min(x)), fails=int((x <= 0).sum()))


def sweep():
    """Nominal ratio sweep: PD and PG widths at PU = 0.42, at 1.8 V and 0.9 V."""
    jobs = []
    for pg in (0.42, 0.52):
        for pd in (0.42, 0.52, 0.64, 0.84):
            for vdd in (1.8, 0.9):
                sz = dict(SIZE, pg=pg, pd=pd)
                jobs.append((sz, vdd, f"sw_pg{int(pg*100)}_pd{int(pd*100)}_v{vdd:.2f}"))
    def one(j):
        sz, vdd, tag = j
        r = evaluate(sz, vdd, mismatch(sz, 1, None), tag)
        return dict(pg=sz["pg"], pd=sz["pd"], pu=sz["pu"], vdd=vdd, **{k: float(v[0]) for k, v in r.items()})
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, jobs))
    json.dump(rows, open(os.path.join(HERE, "sweep.json"), "w"), indent=1)
    print(f"{'pg':>5}{'pd':>5}{'vdd':>5}{'hold':>8}{'hs':>8}{'wtv':>8}{'Iread uA':>10}{'Ileak nA':>10}")
    for r in rows:
        print(f"{r['pg']:5.2f}{r['pd']:5.2f}{r['vdd']:5.1f}{r['hold_snm']*1e3:8.0f}{r['hs_snm']*1e3:8.0f}{r['wtv']*1e3:8.0f}"
              f"{r['i_read']*1e6:10.2f}{r['i_leak']*1e9:10.3f}")


def mc(n=1000, sz=SIZE, vdds=(1.8, 1.4, 1.2, 1.0, 0.9, 0.8, 0.7), name="mc", chunk=250, workers=None):
    """Samples are split into chunks of `chunk` cells, one ngspice job set per chunk, run in parallel."""
    workers = workers or int(os.environ.get("MC_WORKERS", "8"))
    jobs = []
    for vdd in vdds:
        dvs = mismatch(sz, n, np.random.default_rng(int(vdd * 1000)))
        for k in range(0, n, chunk):
            jobs.append((vdd, k, dvs[k:k + chunk]))
    def one(j):
        vdd, k, d = j
        return vdd, k, evaluate(sz, vdd, d, f"{name}_v{vdd:.2f}_c{k}")
    with ThreadPoolExecutor(workers) as ex:
        parts = list(ex.map(one, jobs))
    rows = []
    for vdd in vdds:
        ps = sorted((k, r) for v, k, r in parts if v == vdd)
        r = {key: np.concatenate([p[1][key] for p in ps]) for key in ps[0][1]}
        np.savez(os.path.join(HERE, "runs", f"{name}_v{vdd:.2f}.npz"), **r)
        rows.append(dict(vdd=vdd, n=n, **{key: stats(v) for key, v in r.items()}))
    json.dump(dict(size=sz, rows=rows), open(os.path.join(HERE, f"{name}.json"), "w"), indent=1)
    print(name, sz)
    print(f"{'vdd':>5}{'hold mu/s':>14}{'hs mu/s':>14}{'wtv mu/s':>14}{'Iread uA':>10}{'Ileak nA':>10}{'fails h/hs/w':>14}")
    for r in rows:
        f = lambda k: f"{r[k]['mu']*1e3:6.0f}/{r[k]['sigma']*1e3:4.1f}mV"
        print(f"{r['vdd']:5.2f}{f('hold_snm'):>14}{f('hs_snm'):>14}{f('wtv'):>14}{r['i_read']['mu']*1e6:10.2f}"
              f"{r['i_leak']['mu']*1e9:10.3f}{r['hold_snm']['fails']:>6}/{r['hs_snm']['fails']}/{r['wtv']['fails']}")


if __name__ == "__main__":
    if sys.argv[1] == "sweep":
        sweep()
    else:
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
        sz = dict(SIZE, pg=float(sys.argv[3]), pd=float(sys.argv[4])) if len(sys.argv) > 4 else SIZE
        mc(n, sz, name=f"mc_pg{int(sz['pg']*100)}_pd{int(sz['pd']*100)}")
