"""Generate the Magic script for one read-decoupled 8T bitcell, sky130A logic rules.

Floorplan (x right, y up; um). Poly gates vertical, diffusion horizontal.
  n strip   : WBL | PGL(WWL) | Q | PDL(QB) | GND | PDR(Q) | QB | PGR(WWL) | WBLB
  read strip: GND | RPD(QB) | X | RAX(RWL) | RBL
  p strip   : Q | PUL(QB) | VDD | PUR(Q) | QB            (in nwell, above the n strip)
  met1      : GND rail (y = 0, shared by mirror), VDD rail (y = H, shared), RWL and WWL tracks,
              vertical Q / QB jumpers over the gap
  li        : Q track (to PDR/PUR gate), QB track (to PDL/PUL/RPD gate), rail straps
  met2      : WBL, WBLB, RBL (vertical)
Rows mirror about y = 0 and y = H; columns step by W.
"""
import os, sys, math

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "sim"))
from cell8t import SIZE

R = []  # (layer, x1, y1, x2, y2)


def box(layer, x1, y1, x2, y2):
    R.append((layer, round(min(x1, x2), 3), round(min(y1, y2), 3), round(max(x1, x2), 3), round(max(y1, y2), 3)))


def sq(layer, cx, cy, a):  # square of side a centred at (cx, cy)
    box(layer, cx - a / 2, cy - a / 2, cx + a / 2, cy + a / 2)


C = 0.17   # licon / mcon size
PL = 0.15  # gate length
P = 0.46   # contacted poly pitch

# ---------------- x grid ----------------
xc_wbl = 0.28
x1 = xc_wbl + C / 2 + 0.055 + PL / 2          # PGL
PJ = 0.48                                       # PG-PD pitch: room for the W jog (poly.4 + poly.7)
x2, x3, x4 = x1 + PJ, x1 + PJ + P, x1 + 2 * PJ + P   # PDL, PDR, PGR
xq, xg, xqb = (x1 + x2) / 2, (x2 + x3) / 2, (x3 + x4) / 2
xc_wblb = x4 + P / 2
nl_x0, nl_x1 = xc_wbl - C / 2 - 0.06, xc_wblb + C / 2 + 0.06
rd_x0 = nl_x1 + 0.27
xc_rg = rd_x0 + 0.06 + C / 2                   # read GND contact
x5 = xc_rg + C / 2 + 0.055 + PL / 2            # RPD
x6 = x5 + PL + 0.21                            # RAX (uncontacted X node)
xc_rbl = x6 + PL / 2 + 0.055 + C / 2
rd_x1 = xc_rbl + C / 2 + 0.06
W = round(rd_x1 + 0.135, 2)

# ---------------- y grid ----------------
y_rwl, y_wwl = 0.495, 0.865                    # met1 track centres (0.23 tall)
nb = 1.14                                      # n strip bottom
wpg, wpd, wrd, wpu = SIZE["pg"], SIZE["pd"], SIZE["rax"], SIZE["pu"]
yn = nb + 0.065 + C / 2                        # n contact row
y_g1 = nb + wpd + 0.19 + C / 2                 # Q li track / PDR-PUR gate contact
y_g2 = y_g1 + C + 0.17                         # QB li track / PDL-PUL-RPD gate contact
pb = y_g2 + C / 2 + 0.235                      # p strip bottom (licon.9 + psdm.5a)
yp = pb + wpu / 2                              # p contact row
H = math.ceil((pb + wpu + 0.27 + 0.145) * 100 - 1e-6) / 100   # cell height (VDD rail centre)

# ---------------- n strip (diffusion with width jogs inside contact regions) ----------------
jl, jr = x2 - PL / 2 - 0.25, x3 + PL / 2 + 0.25   # jogs 0.25 from the PD gates (poly.7)
box("ndiff", nl_x0, nb, jl, nb + wpg)          # WBL + PGL
box("ndiff", jl, nb, jr, nb + wpd)             # PDL, GND, PDR
box("ndiff", jr, nb, nl_x1, nb + wpg)          # PGR + WBLB
box("ndiff", rd_x0, nb, rd_x1, nb + wrd)       # read stack
# ---------------- p strip ----------------
p_x0, p_x1 = xq - C / 2 - 0.06, xqb + C / 2 + 0.06
box("pdiff", p_x0, pb, p_x1, pb + wpu)
box("nwell", p_x0 - 0.18, pb - 0.18, p_x1 + 0.18, H + 0.145 + 0.18)
# ---------------- taps (shared with mirrored neighbours) ----------------
box("psubdiff", 0, -0.145, W, 0.145)
box("nsubdiff", p_x0, H - 0.145, p_x1, H + 0.145)

# ---------------- poly ----------------
def gate(x, y0, y1):
    box("poly", x - PL / 2, y0, x + PL / 2, y1)

gate(x1, y_wwl - 0.135, nb + wpg + 0.13)                    # PGL, pad below at WWL
gate(x4, y_wwl - 0.135, nb + wpg + 0.13)                    # PGR
gate(x2, nb - 0.13, pb + wpu + 0.13)                        # PDL + PUL
gate(x3, nb - 0.13, pb + wpu + 0.13)                        # PDR + PUR
gate(x5, nb - 0.13, y_g2 + C / 2 + 0.05)                    # RPD, up to QB track
gate(x6, y_rwl - 0.135, nb + wrd + 0.13)                    # RAX, pad below at RWL
# poly contact pads (licon on poly: poly encl 0.05, 0.08 on one axis)
def pc(cx, cy):
    box("poly", cx - C / 2 - 0.08, cy - C / 2 - 0.05, cx + C / 2 + 0.08, cy + C / 2 + 0.05)
    sq("pc", cx, cy, C)

pc(x1, y_wwl); pc(x4, y_wwl)
pc(x6 + 0.135 - PL / 2 + 0.0, y_rwl)                        # pad shifted right, away from RPD
pc(x3 + 0.08, y_g1)                                         # Q gate contact on PDR/PUR poly (nudged right)
pc(x2 - 0.08, y_g2)                                               # QB gate contact on PDL/PUL poly
pc(x5 - 0.08, y_g2)                                                # QB gate contact on RPD poly

# ---------------- diffusion contacts ----------------
for x in (xc_wbl, xq, xg, xqb, xc_wblb):
    sq("ndc", x, yn, C)
sq("ndc", xc_rg, yn, C); sq("ndc", xc_rbl, yn, C)
for x in (xq, xg, xqb):
    sq("pdc", x, yp, C)
for x in (xg, xc_rg):
    sq("psc", x, 0, C)
sq("nsc", xg, H, C)

# ---------------- local interconnect ----------------
li_pad = lambda cx, cy: box("locali", cx - C / 2, cy - C / 2 - 0.08, cx + C / 2, cy + C / 2 + 0.08)
li_padx = lambda cx, cy: box("locali", cx - C / 2 - 0.08, cy - C / 2, cx + C / 2 + 0.08, cy + C / 2)
box("locali", 0, -C / 2 - 0.0, W, C / 2)                    # GND li rail
box("locali", p_x0, H - C / 2, p_x1, H + C / 2)             # VDD li strap over ntap
box("locali", xg - C / 2, -C / 2, xg + C / 2, yn + C / 2 + 0.08)   # GND drop (core)
box("locali", xc_rg - C / 2, -C / 2, xc_rg + C / 2, yn + C / 2 + 0.08)  # GND drop (read)
box("locali", xg - C / 2, yp - C / 2 - 0.08, xg + C / 2, H)        # VDD riser
for x in (xc_wbl, xq, xqb, xc_wblb, xc_rbl):
    li_pad(x, yn)
for x in (xq, xqb):
    li_pad(x, yp)
li_padx(x1, y_wwl); li_padx(x4, y_wwl); li_padx(x6 + 0.135 - PL / 2, y_rwl)
box("locali", xq - C / 2, y_g1 - C / 2, x3 + 0.08 + C / 2 + 0.08, y_g1 + C / 2)          # Q track
box("locali", x2 - 0.08 - C / 2 - 0.08, y_g2 - C / 2, x5 + C / 2 + 0.08, y_g2 + C / 2)  # QB track

# ---------------- mcon + met1 ----------------
def m1pad(cx, cy, horiz=True):
    sq("mcon", cx, cy, C)
    if horiz:
        box("metal1", cx - C / 2 - 0.06, cy - C / 2 - 0.03, cx + C / 2 + 0.06, cy + C / 2 + 0.03)
    else:
        box("metal1", cx - C / 2 - 0.03, cy - C / 2 - 0.06, cx + C / 2 + 0.03, cy + C / 2 + 0.06)

box("metal1", 0, -0.24, W, 0.24)                             # GND rail
box("metal1", 0, H - 0.24, W, H + 0.24)                      # VDD rail
box("metal1", 0, y_rwl - 0.115, W, y_rwl + 0.115)            # RWL
box("metal1", 0, y_wwl - 0.115, W, y_wwl + 0.115)            # WWL
for x in (xg, xc_rg):
    sq("mcon", x, 0, C)
sq("mcon", xg, H, C)
m1pad(x1, y_wwl); m1pad(x4, y_wwl); m1pad(x6 + 0.135 - PL / 2, y_rwl)
# Q / QB vertical jumpers: n contact -> track -> p contact
for x, yt in ((xq, y_g1), (xqb, y_g2)):
    for y in (yn, yt, yp):
        sq("mcon", x, y, C)
    box("metal1", x - C / 2 - 0.03, yn - C / 2 - 0.06, x + C / 2 + 0.03, yp + C / 2 + 0.06)

# ---------------- bitlines: li -> mcon -> met1 -> via1 -> met2 ----------------
for x in (xc_wbl, xc_wblb, xc_rbl):
    sq("mcon", x, yn, C)
    box("metal1", x - 0.16, yn - 0.13, x + 0.16, yn + 0.13)
    sq("via1", x, yn, 0.26)   # magic draws via1 with its enclosure (via.1a + 2*via.4a)
    box("metal2", x - 0.13, -0.0, x + 0.13, H)

LABELS = dict(WBL=(xc_wbl, H / 2, "metal2"), WBLB=(xc_wblb, H / 2, "metal2"), RBL=(xc_rbl, H / 2, "metal2"),
              WWL=(W / 2, y_wwl, "metal1"), RWL=(W / 2, y_rwl, "metal1"), VDD=(W / 2, H, "metal1"),
              GND=(W / 2, 0, "metal1"), Q=(xq, (yn + yp) / 2, "metal1"), QB=(xqb, (yn + yp) / 2, "metal1"))


def tcl(name="sram8t_cell"):
    out = ["drc off", "snap internal", f"cellname rename (UNNAMED) {name}" , f"load {name} -force", "select top cell"]
    for layer, a, b, c, d in R:
        out.append(f"box {a}um {b}um {c}um {d}um; paint {layer}")
    for nm, (x, y, layer) in LABELS.items():
        out.append(f"box {x:.3f}um {y:.3f}um {x:.3f}um {y:.3f}um; label {nm} c {layer}")
        if nm not in ("Q", "QB"):
            out.append("port make")
    out.append(f"box 0um 0um {W}um {H}um; property FIXED_BBOX \"0 0 {int(W*200)} {int(H*200)}\"")
    return "\n".join(out), W, H


if __name__ == "__main__":
    s, w, h = tcl()
    open(os.path.join(HERE, "draw_cell.tcl"), "w").write(s + "\n")
    print(f"cell {w} x {h} um = {w*h:.2f} um^2; {len(R)} shapes")
    print(f"x: pg {x1:.3f} pd {x2:.3f} pdr {x3:.3f} pgr {x4:.3f} rpd {x5:.3f} rax {x6:.3f}; y: yn {yn:.3f} g1 {y_g1:.3f} g2 {y_g2:.3f} pb {pb:.3f} yp {yp:.3f}")
