"""Write Magic .mag files for an R x C array of sram8t_cell plus its schematic netlist.

  sram8t_pair  : row 0 normal + row 1 mirrored about y = H (shares the VDD rail; GND rails shared between pairs)
  <top>        : pair arrayed (C x R/2), plus a left strap column: met2 GND and VDD straps tie every
                 row rail together, and WWL/RWL tracks run out to the left edge for the row drivers.
Units: Magic internal (magscale 1 2) = 0.005 um.
Usage: python gen_array.py ROWS COLS [name]
"""
import os, sys, re

HERE = os.path.dirname(os.path.abspath(__file__))
cell = open(os.path.join(HERE, "sram8t_cell.mag")).read()
W, H = map(int, re.search(r"FIXED_BBOX 0 0 (\d+) (\d+)", cell).groups())
lab = {m.group(2): (int(m.group(1).split()[0]), int(m.group(1).split()[1]))
       for m in re.finditer(r"rlabel \S+ (\d+ \d+) \d+ \d+ \d+ (\S+)", cell)}
Y_WWL, Y_RWL = 173, 99            # track centres in the cell (0.865, 0.495 um)
X_WBL, X_WBLB, X_RBL = lab["WBL"][0], lab["WBLB"][0], lab["RBL"][0]


def pair():
    return "\n".join(["magic", "tech sky130A", "magscale 1 2", "timestamp 0",
                      "use sram8t_cell r0", "timestamp 0", "transform 1 0 0 0 1 0", f"box 0 0 {W} {H}",
                      "use sram8t_cell r1", "timestamp 0", f"transform 1 0 0 0 -1 {2*H}", f"box 0 0 {W} {H}",
                      "<< properties >>", f"string FIXED_BBOX 0 0 {W} {2*H}", "<< end >>", ""])


def top(R, C, name):
    P = R // 2
    m1, m2, v1, labels = [], [], [], []
    XS = -400                                       # strap column x range [-400, 0]
    gx, vx = -290, -150                             # strap centres
    ytop = P * 2 * H
    m2 += [(gx - 30, -48, gx + 30, ytop + 48), (vx - 30, -48, vx + 30, ytop + 48)]
    for p in range(P + 1):                          # GND rails at y = p*2H
        y = p * 2 * H
        m1.append((gx - 50, y - 48, 0, y + 48)); v1.append((gx - 26, y - 26, gx + 26, y + 26))
    for p in range(P):                              # VDD rails at y = p*2H + H
        y = p * 2 * H + H
        m1.append((vx - 50, y - 48, 0, y + 48)); v1.append((vx - 26, y - 26, vx + 26, y + 26))
    rows = []
    for r in range(R):
        p, odd = divmod(r, 2)
        base = p * 2 * H
        yw = base + (2 * H - Y_WWL if odd else Y_WWL)
        yr = base + (2 * H - Y_RWL if odd else Y_RWL)
        m1 += [(XS, yw - 23, 0, yw + 23), (XS, yr - 23, 0, yr + 23)]
        labels += [("metal1", XS + 5, yw, f"WWL_{r}"), ("metal1", XS + 5, yr, f"RWL_{r}")]
    for c in range(C):
        for nm, x in (("WBL", X_WBL), ("WBLB", X_WBLB), ("RBL", X_RBL)):
            labels.append(("metal2", c * W + x, ytop - 5, f"{nm}_{c}"))
    labels += [("metal2", gx, ytop, "GND"), ("metal2", vx, ytop, "VDD")]
    L = ["magic", "tech sky130A", "magscale 1 2", "timestamp 0"]
    for lay, rects in (("metal1", m1), ("metal2", m2), ("via1", v1)):
        L.append(f"<< {lay} >>")
        L += [f"rect {a} {b} {c_} {d}" for a, b, c_, d in rects]
    L += ["use sram8t_pair pair", f"array 0 {C-1} {W} 0 {P-1} {2*H}", "timestamp 0",
          "transform 1 0 0 0 1 0", f"box 0 0 {W} {2*H}", "<< labels >>"]
    for i, (lay, x, y, t) in enumerate(labels, 1):
        L += [f"rlabel {lay} {x} {y} {x} {y} 0 {t}", f"port {i} nsew"]
    L += ["<< properties >>", f"string FIXED_BBOX {XS} 0 {C*W} {ytop}", "<< end >>", ""]
    return "\n".join(L), labels


def schem(R, C, name, labels):
    ports = " ".join(t for *_, t in labels)
    out = [f"* {R} x {C} sram8t array, schematic", f".subckt {name} {ports}"]
    for r in range(R):
        for c in range(C):
            out.append(f"X{r}_{c} WBL_{c} WBLB_{c} RBL_{c} WWL_{r} RWL_{r} VDD GND sram8t_cell")
    out += [".ends", ""]
    return "\n".join(out)


if __name__ == "__main__":
    R, C = int(sys.argv[1]), int(sys.argv[2])
    name = sys.argv[3] if len(sys.argv) > 3 else f"sram8t_array_{R}x{C}"
    open(os.path.join(HERE, "sram8t_pair.mag"), "w").write(pair())
    t, labels = top(R, C, name)
    open(os.path.join(HERE, name + ".mag"), "w").write(t)
    sch = open(os.path.join(HERE, "sram8t_cell_schem.spice")).read() + "\n" + schem(R, C, name, labels)
    open(os.path.join(HERE, name + "_schem.spice"), "w").write(sch)
    print(f"{name}: {R}x{C}, cell {W/200}x{H/200} um, array {C*W/200:.2f} x {R*H/200:.2f} um "
          f"(+2.0 um strap) = {(C*W/200+2.0)*(R*H/200)/1e6:.4f} mm^2, {len(labels)} pins")
