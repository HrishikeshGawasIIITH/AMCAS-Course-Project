"""Post-layout column Monte Carlo: validates the analytic RBL model used by the fault sampler.

A column of 128 extracted cells (Magic PEX, cthresh 0), each cell with its own mismatch (delvto per device via
subckt parameters). Row 0 is read; rows 1..127 store Q=0 (leaky read stacks, worst case) or a random pattern.
For the same delvto samples the DC stack currents are simulated (v2char.stack_net), and the analytic model
    V_RBL(t) = VDD - (I_acc + sum_j I_leak,j) * t / C_RBL
is compared with the transient. C_RBL is fitted once per VDD from the nominal column.

Usage: CORNER=tt TEMP_C=27 python v2col.py VDD NCOL
"""
import os, re, sys, json, numpy as np
from concurrent.futures import ThreadPoolExecutor
from cell8t import card, run, HERE, mismatch, SIZE, devices, CORNER, TEMP
import v2char
from rawread import read_raw

PEX = os.path.join(HERE, "..", "layout", "sram8t_cell_pex.spice")
NAMES = [d[0] for d in devices(SIZE)]          # PUL PUR PDL PDR PGL PGR RPD RAX
ROWS = 128


def classify(t, d, g, s):
    ds = {d.upper(), s.upper()}
    g = g.upper()
    if t == "p":
        return "PUL" if g == "QB" else "PUR"
    if g == "WWL":
        return "PGL" if "WBL" in ds else "PGR"
    if g == "RWL":
        return "RAX"
    if g == "QB":
        return "PDL" if "Q" in ds else "RPD"
    return "PDR"


def pex_subckt():
    out, cards = [], {}
    for l in open(PEX).read().splitlines():
        m = re.match(r"^X(\S+) (\S+) (\S+) (\S+) (\S+) sky130_fd_pr__(n|p)fet_01v8 (.*)$", l)
        if m:
            name, d, g, s, b, t, rest = m.groups()
            W = float(re.search(r"\bw=([\d.]+)", rest).group(1))
            nm, txt, _ = card(t, W)
            cards[nm] = txt
            k = NAMES.index(classify(t, d, g, s))
            out.append(f"M{name} {d} {g} {s} {b} {nm} {rest.replace('w=', 'W=').replace(' l=', ' L=')} delvto={{dv{k}}}")
        elif l.startswith(".subckt"):
            out.append(l + " " + " ".join(f"dv{k}=0" for k in range(8)))
        elif l.startswith("*") or not l.strip():
            continue
        else:
            out.append(l)
    assert sum(1 for l in out if l.startswith("M")) == 8, "expected 8 devices in PEX"
    return list(cards.values()), out


def col_net(vdd, dvs, q0, qn, tstop):
    cards, sub = pex_subckt()
    o = [f"* PEX column MC VDD={vdd}", ".option scale=1.0u", *cards, *sub, f".temp {TEMP}",
         ".option method=gear reltol=1e-4", f"Vdd vdd 0 {vdd}", f"Vwbl wbl 0 {vdd}", f"Vwblb wblb 0 {vdd}", "Vwwl wwl 0 0",
         f"Vrwl rwl0 0 PWL(0 0 1n 0 1.02n {vdd})", "Vrwloff rwl_off 0 0",
         f".model swm sw(vt={vdd/2} vh=0.01 ron=100 roff=1e13)", f"Vpre pre 0 PWL(0 {vdd} 0.95n {vdd} 0.97n 0)", "Spre rbl vdd pre 0 swm"]
    ics = [f".ic v(rbl)={vdd}"]
    for r in range(ROWS):
        q = q0 if r == 0 else qn[r]
        o.append(f"X{r} wbl wblb rbl wwl {'rwl0' if r == 0 else 'rwl_off'} vdd 0 sram8t_cell " +
                 " ".join(f"dv{k}={dvs[r][k]:.5f}" for k in range(8)))
        ics.append(f".ic v(X{r}.Q)={q * vdd} v(X{r}.QB)={(1 - q) * vdd}")
    o += ics + [f".tran 5p {tstop}n uic", ".control", "set filetype=binary", "save v(rbl)", "run", "write OUTRAW",
                "quit", ".endc", ".end"]
    return "\n".join(o)


def stack_currents(vdd, dvs):
    """DC currents of the read stacks for these samples at this VDD (interpolated from the 50 mV sweep)."""
    d = v2char.simread(v2char.stack_net(dvs), f"v2colst_{CORNER}_{TEMP}_{vdd:.2f}_{abs(hash(dvs.tobytes())) % 10**8}")
    V = np.round(np.arange(0.5, 1.8 + 1e-9, 0.05), 2)
    j = int(np.argmin(abs(V - vdd)))
    return {t: np.array([abs(d[f"i(vm{t}_{i})"][j]) for i in range(len(dvs))]) for t in ("on", "self", "l0", "l1")}


def main(vdd, ncol):
    rng = np.random.default_rng(2024)
    # nominal column -> transient time scale and C_RBL
    zero = np.zeros((ROWS, 8))
    I0 = stack_currents(vdd, zero[:2])
    # rough C estimate (0.55 fF wire + 0.35 fF junction per cell) to choose tstop: nominal swing of 30 % VDD
    Cg = 128 * 0.9e-15
    tstop = 1.0 + 1e9 * 0.3 * vdd * Cg / I0["on"][0]
    jobs = []
    for c in range(ncol):
        dvs = mismatch(SIZE, ROWS, rng) if c else zero
        qn = (rng.random(ROWS) < 0.5).astype(int) if c % 2 else np.zeros(ROWS, int)    # odd: random data, even: all Q=0
        for q0 in (0, 1):
            jobs.append((c, q0, dvs, qn))

    def one(a):
        c, q0, dvs, qn = a
        d = v2char.simread(col_net(vdd, dvs, q0, qn, tstop), f"v2col_{CORNER}_{TEMP}_{vdd:.2f}_{c}_{q0}")
        I = stack_currents(vdd, dvs)
        acc = I["on"][0] if q0 == 0 else I["self"][0]
        leak = sum(I["l0"][r] if qn[r] == 0 else I["l1"][r] for r in range(1, ROWS))
        return c, q0, d["time"], d["v(rbl)"], acc, leak, int((qn[1:] == 0).sum())
    with ThreadPoolExecutor(int(os.environ.get("MC_WORKERS", "24"))) as ex:
        res = list(ex.map(one, jobs))
    # fit C_RBL on the nominal read-0 column: dV = I t / C over the first 30 % VDD of swing
    t0 = 1.02e-9
    nom = next(r for r in res if r[0] == 0 and r[1] == 0)
    t, v = nom[2], nom[3]
    k = (t > t0) & (v > 0.85 * vdd)
    C = np.polyfit(t[k] - t0, vdd - v[k], 1)[0]
    C = (nom[4] + nom[5]) / C
    rows = []
    ts = t0 + np.array([0.25, 0.5, 1.0]) * (tstop * 1e-9 - t0)
    for c, q0, t, v, acc, leak, n0 in res:
        sim = np.interp(ts, t, v)
        mod = vdd - (acc + leak) * (ts - t0) / C
        rows.append(dict(col=c, q0=q0, n0=n0, acc=acc, leak=leak, dv_sim=list(vdd - sim), dv_mod=list(vdd - mod)))
    out = dict(vdd=vdd, corner=CORNER, temp=TEMP, C_RBL=C, t_s=list(ts - t0), rows=rows)
    json.dump(out, open(os.path.join(HERE, "v2", f"col_{CORNER}_{TEMP}_{vdd:.2f}.json"), "w"), indent=1)
    e = np.array([[(m - s) / max(s, 1e-3) for s, m in zip(r["dv_sim"], r["dv_mod"])] for r in rows if r["q0"] == 0])
    print(f"VDD {vdd} {CORNER}/{TEMP}: C_RBL fit {C*1e15:.1f} fF; read-0 dV model vs PEX rel. err mean {e.mean():+.3f} sd {e.std():.3f}")
    for r in rows:
        if r["q0"] == 1:
            print(f"  read-1 col {r['col']:2d} n0={r['n0']:3d}: dV sim {np.array(r['dv_sim'])*1e3} mV  model {np.array(r['dv_mod'])*1e3} mV")


if __name__ == "__main__":
    main(float(sys.argv[1]), int(sys.argv[2]))
