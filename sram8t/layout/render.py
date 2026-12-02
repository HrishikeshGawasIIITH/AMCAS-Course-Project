"""Render the Magic layouts to PNG straight from the .mag rectangles (no KLayout needed).

Outputs (sram8t/layout/fig/):
  cell.png        one 8T cell, all layers, net labels and device names
  array_4x4.png   corner of the array: 4 x 4 cells + strap column
  array_full.png  full 128 x 64 array, coarse layers
"""
import os, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Rectangle, Patch

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "fig"); os.makedirs(FIG, exist_ok=True)
U = 0.005  # um per internal unit
NL = chr(10)

# draw order, face colour, alpha, hatch
STYLE = [
    ("nwell", "#d9c8a0", 0.35, None), ("psubdiff", "#7fb069", 0.55, "xx"), ("nsubdiff", "#c9a227", 0.55, "xx"),
    ("ndiff", "#2e9e4f", 0.75, None), ("pdiff", "#b8732e", 0.75, None),
    ("nmos", "#2e9e4f", 0.75, None), ("pmos", "#b8732e", 0.75, None),
    ("poly", "#d1342f", 0.75, None), ("nmos_g", "#d1342f", 0.75, "////"), ("pmos_g", "#d1342f", 0.75, "////"),
    ("locali", "#8e6cc1", 0.45, None), ("metal1", "#2f6fb5", 0.40, None), ("metal2", "#e2582d", 0.35, None),
    ("ndiffc", "#111111", 0.9, None), ("pdiffc", "#111111", 0.9, None), ("polycont", "#111111", 0.9, None),
    ("psubdiffcont", "#111111", 0.9, None), ("nsubdiffcont", "#111111", 0.9, None),
    ("viali", "#1b3a63", 0.9, "++"), ("via1", "#7a2510", 0.9, "++"),
]
NICE = {"ndiff": "n-diff", "pdiff": "p-diff", "poly": "poly", "locali": "li1", "metal1": "met1", "metal2": "met2",
        "nwell": "n-well", "psubdiff": "p-tap", "nsubdiff": "n-tap", "ndiffc": "contacts", "viali": "mcon",
        "via1": "via1"}


def read_mag(fn):
    rects, labels, uses, layer = {}, [], [], None
    lines = open(fn).read().splitlines()
    i = 0
    while i < len(lines):
        l = lines[i]
        m = re.match(r"<< (\S+) >>", l)
        if m:
            layer = m.group(1)
        elif l.startswith("rect ") and layer:
            rects.setdefault(layer, []).append(tuple(map(int, l.split()[1:5])))
        elif l.startswith("rlabel"):
            p = l.split(); labels.append((p[1], int(p[2]), int(p[3]), p[-1]))
        elif l.startswith("use "):
            u = dict(cell=l.split()[1], array=None, t=None)
            j = i + 1
            while j < len(lines) and not lines[j].startswith(("use ", "<<")):
                if lines[j].startswith("array"):
                    u["array"] = tuple(map(int, lines[j].split()[1:7]))
                if lines[j].startswith("transform"):
                    u["t"] = tuple(map(int, lines[j].split()[1:7]))
                j += 1
            uses.append(u); i = j; continue
        i += 1
    return rects, labels, uses


def flatten(name, keep=None, tf=(1, 0, 0, 0, 1, 0), out=None, depth=0):
    out = out if out is not None else {}
    rects, labels, uses = read_mag(os.path.join(HERE, name + ".mag"))
    a, b, c, d, e, f = tf
    for lay, rs in rects.items():
        if lay == "checkpaint" or (keep and lay not in keep):
            continue
        for x1, y1, x2, y2 in rs:
            X = [a * x + b * y + c for x, y in ((x1, y1), (x2, y2))]
            Y = [d * x + e * y + f for x, y in ((x1, y1), (x2, y2))]
            out.setdefault(lay, []).append((min(X), min(Y), max(X), max(Y)))
    for u in uses:
        ta = u["t"]
        arr = u["array"] or (0, 0, 0, 0, 0, 0)
        for ix in range(arr[0], arr[1] + 1):
            for iy in range(arr[3], arr[4] + 1):
                dx, dy = ix * arr[2], iy * arr[5]
                # child transform then array offset then parent transform
                A, B, C, D, E, F = ta
                C2, F2 = C + dx, F + dy
                comp = (a * A + b * D, a * B + b * E, a * C2 + b * F2 + c,
                        d * A + e * D, d * B + e * E, d * C2 + e * F2 + f)
                flatten(u["cell"], keep, comp, out, depth + 1)
    return out


def draw(ax, R, lw=0.0, outline=True):
    for lay, col, al, hat in STYLE:
        src = lay.replace("_g", "")
        if src not in R:
            continue
        pts = R[src]
        if lay in ("nmos_g", "pmos_g") or lay in ("nmos", "pmos"):
            pass
        patches = [Rectangle((x1 * U, y1 * U), (x2 - x1) * U, (y2 - y1) * U) for x1, y1, x2, y2 in pts]
        pc = PatchCollection(patches, facecolor=col, alpha=al, edgecolor=col if outline else "none",
                             linewidth=lw, hatch=hat)
        ax.add_collection(pc)


def legend(ax, loc="upper right"):
    items = [Patch(facecolor=c, alpha=a, hatch=h, edgecolor=c, label=NICE[l]) for l, c, a, h in STYLE if l in NICE]
    ax.legend(handles=items, loc=loc, fontsize=7, framealpha=0.9, ncol=1)


def cell_png():
    rects, labels, _ = read_mag(os.path.join(HERE, "sram8t_cell.mag"))
    W, H = 756 * U, 710 * U
    fig, ax = plt.subplots(figsize=(8.2, 7.6), dpi=170)
    draw(ax, rects, lw=0.4)
    ax.add_patch(Rectangle((0, 0), W, H, fill=False, ls="--", lw=0.8, ec="k"))
    # device names at gate centres (from nmos/pmos rects)
    names = {}
    for lay in ("nmos", "pmos"):
        for x1, y1, x2, y2 in rects.get(lay, []):
            names[((x1 + x2) / 2 * U, (y1 + y2) / 2 * U)] = lay
    tags = {0.495: "PGL", 0.975: "PDL", 1.435: "PDR", 1.915: "PGR", 2.92: "RPD", 3.28: "RAX"}
    for (x, y), lay in names.items():
        k = min(tags, key=lambda t: abs(t - x))
        t = tags[k] if lay == "nmos" else {0.975: "PUL", 1.435: "PUR"}.get(k, "?")
        ax.text(x, y, t, fontsize=6.5, ha="center", va="center", color="white", weight="bold",
                bbox=dict(boxstyle="round,pad=0.15", fc="#222", ec="none", alpha=0.75))
    for lay, x, y, t in labels:
        ax.annotate(t, (x * U, y * U), fontsize=8, color="#000", weight="bold", ha="center",
                    xytext=(0, 6), textcoords="offset points",
                    bbox=dict(boxstyle="round,pad=0.2", fc="#ffffffd0", ec="#555", lw=0.5))
    ax.set_xlim(-0.35, W + 0.35); ax.set_ylim(-0.45, H + 0.45); ax.set_aspect("equal")
    ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)")
    ax.set_title(f"sram8t_cell: read-decoupled 8T, sky130 logic rules, {W:.2f} x {H:.2f} um = {W*H:.1f} um$^2$\n"
                 "Magic DRC: 0 errors   |   netgen LVS: circuits match uniquely", fontsize=9.5)
    legend(ax, "upper left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "cell.png")); plt.close(fig)


def array_png(name, fn, keep, title, zoom=None, size=(8, 9), lw=0.2, labels=False):
    R = flatten(name, keep)
    fig, ax = plt.subplots(figsize=size, dpi=170)
    draw(ax, R, lw=lw, outline=lw > 0)
    xs = [r[0] for v in R.values() for r in v] + [r[2] for v in R.values() for r in v]
    ys = [r[1] for v in R.values() for r in v] + [r[3] for v in R.values() for r in v]
    ax.set_xlim(min(xs) * U - (3.2 if labels else 1), max(xs) * U + 1)
    ax.set_ylim(min(ys) * U - 1, max(ys) * U + (2.5 if labels else 1))
    if labels:
        for lay, x, y, t in read_mag(os.path.join(HERE, name + ".mag"))[1]:
            row = t.startswith(("WWL", "RWL"))
            ax.text(x * U - (0.15 if row else 0), y * U + (0 if row else 0.3), t, fontsize=6, color="#000",
                    ha="right" if row else "center", va="center" if row else "bottom", rotation=0 if row else 90)
    ax.set_aspect("equal", adjustable="box"); ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)")
    ax.set_title(title, fontsize=9.5)
    legend(ax, "upper right")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, fn)); plt.close(fig)


def floorplan_png():
    """Full 128 x 64 array as a floorplan: cell grid, n-wells, rails, straps, with a zoom inset."""
    import numpy as np
    from mpl_toolkits.axes_grid1.inset_locator import mark_inset
    Wc, Hc, R, C = 756 * U, 710 * U, 128, 64
    rects, _, _ = read_mag(os.path.join(HERE, "sram8t_cell.mag"))
    nw = rects["nwell"][0]
    fig, ax = plt.subplots(figsize=(7.4, 10), dpi=170)
    cells, wells, rd = [], [], []
    for r in range(R):
        odd = r % 2
        y0 = r * Hc
        for c in range(C):
            x0 = c * Wc
            cells.append(Rectangle((x0, y0), Wc, Hc))
            # n-well (clipped to cell) and read stack region (x 2.52..3.60 um)
            ny1, ny2 = nw[1] * U, min(nw[3] * U, Hc)
            if odd:
                ny1, ny2 = Hc - ny2, Hc - ny1
            wells.append(Rectangle((x0 + nw[0] * U, y0 + ny1), (nw[2] - nw[0]) * U, ny2 - ny1))
            ry1, ry2 = (1.14, 1.98) if not odd else (Hc - 1.98, Hc - 1.14)
            rd.append(Rectangle((x0 + 2.52, y0 + ry1), 1.08, ry2 - ry1))
    ax.add_collection(PatchCollection(wells, fc="#d9c8a0", ec="none", alpha=0.8))
    ax.add_collection(PatchCollection(rd, fc="#2e9e4f", ec="none", alpha=0.55))
    ax.add_collection(PatchCollection(cells, fc="none", ec="#555", lw=0.08))
    ax.add_patch(Rectangle((-2.0, 0), 2.0, R * Hc, fc="#e2582d", alpha=0.6))
    ax.set_xlim(-12, C * Wc + 4); ax.set_ylim(-8, R * Hc + 8); ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel("x (um)  ->  64 columns: WBL / WBLB / RBL on met2"); ax.set_ylabel("y (um)  ->  128 rows: WWL / RWL on met1")
    ax.set_title("sram8t_array_128x64: 8192 cells, 241.9 x 454.4 um + 2 um strap = 0.111 mm$^2$" + NL +
                 "Magic DRC: 0 errors   |   netgen LVS: circuits match uniquely", fontsize=9.5)
    ax.text(-3, R * Hc / 2, "GND / VDD met2 straps", rotation=90, ha="right", va="center", fontsize=7, color="#a33")
    leg = [Patch(fc="#d9c8a0", label="n-well (PMOS pull-ups)"), Patch(fc="#2e9e4f", alpha=0.55, label="read stack (RPD + RAX)"),
           Patch(fc="none", ec="#555", label="cell boundary 3.78 x 3.55 um"), Patch(fc="#e2582d", alpha=0.6, label="power straps")]
    ax.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=2, fontsize=7.5)
    # zoom inset: real layers of the bottom-left 4 x 4 corner
    axin = ax.inset_axes([0.52, 0.60, 0.46, 0.36])
    draw(axin, flatten("sram8t_array_4x4"), lw=0.15)
    axin.set_xlim(-2.2, 4 * Wc + 0.3); axin.set_ylim(-0.4, 4 * Hc + 0.4); axin.set_aspect("equal", adjustable="box")
    axin.set_xticks([]); axin.set_yticks([]); axin.set_title("corner, 4 x 4 cells (all layers)", fontsize=7)
    ax.indicate_inset_zoom(axin, edgecolor="#222")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "array_full.png")); plt.close(fig)


if __name__ == "__main__":
    which = os.environ.get("ONLY", "all")
    if which == "all":
        cell_png()
    array_png("sram8t_array_4x4", "array_4x4.png", None,
              "4 x 4 corner: rows mirror about the shared VDD/GND rails; left column = met2 GND/VDD straps" + NL +
              "WWL/RWL run left on met1, WBL/WBLB/RBL run up on met2", size=(9, 9.6), lw=0.25, labels=True)
    floorplan_png()
    print("done", os.listdir(FIG))
