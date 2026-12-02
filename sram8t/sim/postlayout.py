"""Post-layout column check: 128 extracted cells (Magic PEX, cthresh 0) on one WBL/WBLB/RBL.

Row 0 is accessed; rows 1..127 store the data pattern that hurts most.
  read0 : row 0 holds Q=0 (QB=1, stack on)  -> RBL discharge time to VDD/2
  read1 : row 0 holds Q=1, all others Q=0    -> RBL droop from 127 leaking stacks (worst case)
  write : row 0 Q=1 -> write 0 through the column (WBL low), with the 127 neighbours on the same bitlines
Usage: python postlayout.py VDD [rows]
"""
import os, re, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "v1", "spice"))
from rawread import read_raw
from cell8t import card, run, HERE

PEX = os.path.join(HERE, "..", "layout", "sram8t_cell_pex.spice")


def pex_subckt():
    out, cards = [], {}
    for l in open(PEX).read().splitlines():
        m = re.match(r"^X(\S+) (\S+) (\S+) (\S+) (\S+) sky130_fd_pr__(n|p)fet_01v8 (.*)$", l)
        if m:
            name, d, g, s, b, t, rest = m.groups()
            W = float(re.search(r"\bw=([\d.]+)", rest).group(1))
            nm, txt, _ = card(t, W)
            cards[nm] = txt
            out.append(f"M{name} {d} {g} {s} {b} {nm} {rest.replace('w=', 'W=').replace(' l=', ' L=')}")
        elif l.startswith(("*",)) or not l.strip():
            continue
        else:
            out.append(l)
    return list(cards.values()), out


def netlist(vdd, rows, case):
    cards, sub = pex_subckt()
    V = vdd
    o = [f"* post-layout column {case} VDD={vdd}", ".option scale=1.0u", *cards, *sub, ".temp 27",
         ".option method=gear reltol=1e-4", f"Vdd vdd 0 {V}"]
    CRBL_EXTRA = 0  # all bitline C comes from the extracted cells
    t0, tr = 1.0, 20.0
    if case.startswith("read"):
        o += [f"Vwbl wbl 0 {V}", f"Vwblb wblb 0 {V}", "Vwwl wwl_off 0 0",
              f"Vrwl rwl0 0 PWL(0 0 {t0}n 0 {t0+0.05}n {V} {t0+tr}n {V})", "Vrwloff rwl_off 0 0",
              f".model swm sw(vt={V/2} vh=0.01 ron=300 roff=1e12)",
              f"Vpre pre 0 PWL(0 {V} {t0-0.1}n {V} {t0-0.05}n 0)", f"Spre rbl vdd pre 0 swm"]
        ics = []
        for r in range(rows):
            o.append(f"X{r} wbl wblb rbl wwl_off {'rwl0' if r == 0 else 'rwl_off'} vdd 0 sram8t_cell")
            q0 = (case == "read0") if r == 0 else True   # neighbours: Q=0 (stack on) = worst leakage
            qv = 0 if q0 else V
            ics.append(f"v(X{r}.Q)={qv} v(X{r}.QB)={V - qv}")
        o += [f".ic v(rbl)={V}"] + [".ic " + s for s in ics]
        o += [f".tran 10p {t0+tr}n uic", ".control", "set filetype=binary", "save v(rbl) v(rwl0) v(X0.Q) v(X0.QB)",
              "run", "write OUTRAW", "quit", ".endc", ".end"]
    else:  # write 0 into row 0 through the column
        o += [f"Vwbl wbl 0 PWL(0 {V} {t0-0.2}n {V} {t0-0.15}n 0)", f"Vwblb wblb 0 {V}",
              f"Vwwl wwl0 0 PWL(0 0 {t0}n 0 {t0+0.05}n {V} {t0+tr}n {V})", "Vwwloff wwl_off 0 0",
              "Vrwl rwl_off 0 0", f"Vrbl rbl 0 {V}"]
        ics = []
        for r in range(rows):
            o.append(f"X{r} wbl wblb rbl {'wwl0' if r == 0 else 'wwl_off'} rwl_off vdd 0 sram8t_cell")
            ics.append(f"v(X{r}.Q)={V} v(X{r}.QB)=0")
        o += [".ic " + s for s in ics]
        o += [f".tran 10p {t0+tr}n uic", ".control", "set filetype=binary", "save v(wbl) v(X0.Q) v(X0.QB) v(X1.Q)",
              "run", "write OUTRAW", "quit", ".endc", ".end"]
    return "\n".join(o)


def main(vdd, rows=128):
    res = dict(vdd=vdd, rows=rows)
    t0 = 1.0
    d0 = read_raw(run(netlist(vdd, rows, "read0"), f"pl_read0_v{vdd:.2f}"))
    t, rbl = d0["time"] * 1e9, d0["v(rbl)"]
    k = np.nonzero((t > t0) & (rbl < vdd / 2))[0]
    res["t_read0_ns"] = float(t[k[0]] - t0) if len(k) else None
    d1 = read_raw(run(netlist(vdd, rows, "read1"), f"pl_read1_v{vdd:.2f}"))
    t1, rbl1 = d1["time"] * 1e9, d1["v(rbl)"]
    if res["t_read0_ns"]:
        res["rbl_read1_at_t0_V"] = float(np.interp(t0 + res["t_read0_ns"], t1, rbl1))
    res["rbl_read1_end_V"] = float(rbl1[-1])
    dw = read_raw(run(netlist(vdd, rows, "write"), f"pl_write_v{vdd:.2f}"))
    tw, q = dw["time"] * 1e9, dw["v(x0.q)"]
    k = np.nonzero((tw > t0) & (q < vdd / 2))[0]
    res["t_write_ns"] = float(tw[k[0]] - t0) if len(k) else None
    res["neighbour_q_min_V"] = float(dw["v(x1.q)"].min())
    return res


if __name__ == "__main__":
    import json
    vs = [float(v) for v in sys.argv[1:]] or [1.8, 1.2, 1.0, 0.9, 0.8]
    rows = [main(v) for v in vs]
    for r in rows:
        print(r)
    tag = "_".join(f"{v:.2f}" for v in vs)
    json.dump(rows, open(os.path.join(HERE, f"postlayout_{tag}.json"), "w"), indent=1)
