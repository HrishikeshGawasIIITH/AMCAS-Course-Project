"""v2 characterisation of the 8T cell for the post-layout fault model (run on server 27).

Usage:  CORNER=tt TEMP_C=27 python v2char.py {stack|write|hold|leak} [N]
Writes v2/<what>_<corner>_<temp>.npz

stack : read-stack (RPD+RAX) DC currents vs VDD, 4 states per sample, RBL held at VDD:
          on   RWL=VDD, QB=VDD   accessed cell storing Q=0 (discharges RBL)
          self RWL=VDD, QB=0     accessed cell storing Q=1 (should not discharge)
          l0   RWL=0,   QB=VDD   unaccessed neighbour storing Q=0 (leaky stack)
          l1   RWL=0,   QB=0     unaccessed neighbour storing Q=1
write : dynamic write-0 time: WWL step at t0, WBL pulled low by a 2 kOhm driver into C_WBL
hold  : hold VTCs at low VDD (retention mode); per sample: does state 1 / state 0 survive, hold SNM
leak  : per-cell standby leakage (all bitlines at VDD, WWL=RWL=0), storing Q=1
"""
import os, sys, re, json, numpy as np
from concurrent.futures import ThreadPoolExecutor
from cell8t import NGSPICE, SIZE, devices, header, mos, run, mismatch, HERE, CORNER, TEMP, RUNS
from design import IDX, _dev, vtc_net, snm
from rawread import read_raw


def simread(net, tag):
    """Run, read, then delete the .raw (server 27 has a 5 GB home quota)."""
    p = run(net, tag)
    d = read_raw(p)
    os.remove(p)
    return d

WORKERS = int(os.environ.get("MC_WORKERS", "48"))
OUT = os.path.join(HERE, "v2"); os.makedirs(OUT, exist_ok=True)
SZ = SIZE
C_WBL = float(os.environ.get("C_WBL_F", "120e-15"))   # write bitline, 128 cells (PEX wire ~0.6 fF/cell + PG junction)
R_DRV = 2e3
CHUNK = int(os.environ.get("CHUNK", "250"))
TAG = f"{CORNER}_{TEMP}"


def chunks(n, seed):
    k = 0
    for s in range(0, n, CHUNK):
        yield k, mismatch(SZ, min(CHUNK, n - s), np.random.default_rng(seed + 1000 * k))
        k += 1


def pmap(fn, items):
    with ThreadPoolExecutor(WORKERS) as ex:
        return list(ex.map(fn, items))


# ------------------------------------------------------------------ read stack
def stack_net(dvs):
    out = header(SZ, "read stack") + ["Vdd vdd 0 1.8"]
    st = dict(on=("vdd", "vdd"), self=("vdd", "0"), l0=("0", "vdd"), l1=("0", "0"))
    for i, dv in enumerate(dvs):
        for tag, (rwl, qb) in st.items():
            m = lambda n, i=i, tag=tag, rwl=rwl, qb=qb: {"qb": qb, "rwl": rwl, "rbl": f"r{tag}_{i}", "x": f"x{tag}_{i}"}.get(n, n)
            out.append(_dev(SZ, "RPD", dv[IDX["RPD"]], f"{tag}{i}", m))
            out.append(_dev(SZ, "RAX", dv[IDX["RAX"]], f"{tag}{i}", m))
            out.append(f"Vm{tag}_{i} vdd r{tag}_{i} 0")
    out += [".dc Vdd 0.5 1.8 0.05", ".control", "set filetype=binary", "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(out)


def do_stack(n):
    def one(a):
        k, dvs = a
        d = simread(stack_net(dvs), f"v2st_{TAG}_{k}")
        r = {t: np.array([np.abs(d[f"i(vm{t}_{i})"]) for i in range(len(dvs))]) for t in ("on", "self", "l0", "l1")}
        return None, r, dvs
    res = pmap(one, list(chunks(n, 11)))
    V = np.round(np.arange(0.5, 1.8 + 1e-9, 0.05), 2)
    cat = {t: np.concatenate([r[1][t] for r in res]) for t in ("on", "self", "l0", "l1")}
    dv = np.concatenate([r[2] for r in res])
    np.savez(os.path.join(OUT, f"stack_{TAG}.npz"), V=V, dv=dv, **cat)
    for j in range(0, len(V), 4):
        ln = np.log(cat["on"][:, j])
        print(f"V={V[j]:.2f} Ion med {np.exp(np.median(ln))*1e6:8.3f}uA  sd(ln) {ln.std():.3f}  "
              f"Il0 mean {cat['l0'][:, j].mean()*1e12:9.2f}pA  Il1 mean {cat['l1'][:, j].mean()*1e12:8.2f}pA  Iself {cat['self'][:, j].mean()*1e12:8.2f}pA")


# ------------------------------------------------------------------ dynamic write
def t_stop(v):
    return 10.0 if v >= 1.0 else (40.0 if v >= 0.8 else 150.0)


def write_net(vdd, dvs):
    t0, ts = 1.0, t_stop(vdd)
    out = header(SZ, f"dyn write VDD={vdd}") + [f"Vdd vdd 0 {vdd}", f"Vwwl wwl 0 PWL(0 0 {t0}n 0 {t0+0.05}n {vdd})",
                                                 f"Vblb wblb 0 {vdd}", f"Vdrv drv 0 PWL(0 {vdd} {t0-0.3}n {vdd} {t0-0.25}n 0)",
                                                 "Vrwl rwl 0 0", f"Vrbl rbl 0 {vdd}"]
    ics, meas = [], []
    for i, dv in enumerate(dvs):
        m = lambda n, i=i: n if n in ("vdd", "0", "wwl", "wblb", "rwl", "rbl") else f"{n}_{i}"
        for k, d in enumerate(devices(SZ)):
            out.append(mos(f"{d[0]}_{i}", *d[1:6], d[6], SZ, dv[k], m))
        out += [f"Rd_{i} drv wbl_{i} {R_DRV}", f"Cb_{i} wbl_{i} 0 {C_WBL}"]
        ics.append(f".ic v(q_{i})={vdd} v(qb_{i})=0 v(wbl_{i})={vdd}")
        meas.append(f".meas tran tw{i} when v(q_{i})={vdd/2} fall=1")
    out += ics + meas + [f".tran 0.01n {ts}n uic", ".end"]
    return "\n".join(out)


def do_write(n, vdds=(0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 1.0, 1.2, 1.4, 1.8)):
    jobs = [(v, k, dvs) for v in vdds for k, dvs in chunks(n, 23)]

    def one(a):
        v, k, dvs = a
        net = write_net(v, dvs)
        tag = f"v2wr_{TAG}_{v:.2f}_{k}"
        cir = os.path.join(RUNS, tag + ".cir")
        open(cir, "w").write(net)
        import subprocess
        r = subprocess.run([NGSPICE, "-b", cir], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           universal_newlines=True, cwd=RUNS)
        tw = np.full(len(dvs), np.inf)
        for mm in re.finditer(r"^tw(\d+)\s*=\s*([-\d.eE+]+)", r.stdout, re.M):
            tw[int(mm.group(1))] = float(mm.group(2)) - 1e-9
        return v, tw, dvs
    res = pmap(one, jobs)
    out = {}
    for v in vdds:
        tw = np.concatenate([r[1] for r in res if r[0] == v])
        dv = np.concatenate([r[2] for r in res if r[0] == v])
        out[f"tw_{v:.2f}"], out[f"dv_{v:.2f}"] = tw, dv
        f = np.isfinite(tw)
        print(f"V={v:.2f} tw med {np.median(tw[f])*1e9:8.3f} ns  sd(ln) {np.log(tw[f]).std():.3f}  "
              f"max {tw[f].max()*1e9:8.3f} ns  not-flipped {np.sum(~f)}/{len(tw)}")
    np.savez(os.path.join(OUT, f"write_{TAG}.npz"), vdds=np.array(vdds), **out)


# ------------------------------------------------------------------ retention (hold at low VDD)
def vinterp(q, vin, F):
    i = np.clip(np.searchsorted(vin, q) - 1, 0, len(vin) - 2)
    t = (q - vin[i]) / (vin[i + 1] - vin[i])
    r = np.arange(len(q))
    return F[r, i] * (1 - t) + F[r, i + 1] * t


def survives(vin, FA, FB, start):
    """Vectorised over samples: iterate Q <- fA(fB(Q)) from Q=start (fB: QB(Q), fA: Q(QB))."""
    q = np.full(FA.shape[0], float(start))
    for _ in range(150):
        q = vinterp(vinterp(q, vin, FB), vin, FA)
    return q


def do_hold(n, vdds=(0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5, 0.6, 0.7)):
    jobs = [(v, k, dvs) for v in vdds for k, dvs in chunks(n, 37)]

    def one(a):
        v, k, dvs = a
        d = simread(vtc_net(SZ, v, "hold", dvs), f"v2hd_{TAG}_{v:.2f}_{k}")
        vin = d["v(vin)"]
        FA = np.array([d[f"v(qa_{i})"] for i in range(len(dvs))])
        FB = np.array([d[f"v(qb_{i})"] for i in range(len(dvs))])
        s = np.array([snm(vin, FA[i], FB[i]) for i in range(len(dvs))])
        k1 = survives(vin, FA, FB, v) > v / 2
        k0 = survives(vin, FA, FB, 0.0) < v / 2
        return v, s, k1, k0, dvs
    res = pmap(one, jobs)
    out = {}
    for v in vdds:
        rr = [r for r in res if r[0] == v]
        snm_, k1, k0 = (np.concatenate([r[j] for r in rr]) for j in (1, 2, 3))
        out[f"snm_{v:.2f}"], out[f"keep1_{v:.2f}"], out[f"keep0_{v:.2f}"] = snm_, k1, k0
        print(f"V={v:.2f} hold SNM {snm_.mean()*1e3:7.1f}/{snm_.std()*1e3:5.1f} mV  lose1 {np.sum(~k1)}  lose0 {np.sum(~k0)}  of {len(snm_)}")
    np.savez(os.path.join(OUT, f"hold_{TAG}.npz"), vdds=np.array(vdds), **out)


# ------------------------------------------------------------------ standby leakage
def leak_net(dvs):
    out = header(SZ, "leak") + ["Vg vg 0 1.8"]
    for i, dv in enumerate(dvs):
        m = lambda n, i=i: {"vdd": f"s_{i}", "wbl": f"s_{i}", "wblb": f"s_{i}", "rbl": f"s_{i}", "wwl": "0", "rwl": "0"}.get(n, f"{n}_{i}" if n not in ("0",) else n)
        for k, d in enumerate(devices(SZ)):
            out.append(mos(f"{d[0]}_{i}", *d[1:6], d[6], SZ, dv[k], m))
        out.append(f"Vs_{i} s_{i} 0 dc 0")
        out.append(f"Es_{i} s_{i}_ref 0 vg 0 1")
        out.append(f".nodeset v(q_{i})=1.8 v(qb_{i})=0")
    return out


def do_leak(n=200, vdds=(0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.4, 1.8)):
    dvs = mismatch(SZ, n, np.random.default_rng(5))

    def one(v):
        lines = [l.replace("Vs_", "Vs_").replace(" 0 dc 0", f" 0 dc {v}") if l.startswith("Vs_") else l
                 for l in leak_net(dvs) if not l.startswith("Es_")]
        lines = [l.replace("v(q_", "v(q_").replace("=1.8", f"={v}") for l in lines]
        net = "\n".join(lines + [".op", ".control", "set filetype=binary", "run", "write OUTRAW", "quit", ".endc", ".end"])
        d = simread(net, f"v2lk_{TAG}_{v:.2f}")
        return np.array([abs(d[f"i(vs_{i})"][0]) for i in range(n)])
    res = pmap(one, list(vdds))
    np.savez(os.path.join(OUT, f"leak_{TAG}.npz"), vdds=np.array(vdds), leak=np.array(res))
    for v, l in zip(vdds, res):
        print(f"V={v:.2f} leak/cell mean {l.mean()*1e12:9.2f} pA  median {np.median(l)*1e12:9.2f} pA")


if __name__ == "__main__":
    what = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 4000
    {"stack": do_stack, "write": do_write, "hold": do_hold, "leak": do_leak}[what](n)
