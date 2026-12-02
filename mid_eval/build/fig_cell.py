import schemdraw, schemdraw.elements as elm, schemdraw.logic as logic
schemdraw.config(fontsize=13, lw=1.5, color="#262626", font="Calibri")
d = schemdraw.Drawing(show=False)
QX, QBX, YT, YB = 0.0, 5.0, 1.5, -1.5
iA = d.add(logic.Not().left().anchor("in1").at((QBX - 1.0, 0.6)))
d.add(elm.Line().at(iA.out).tox(QX)); d.add(elm.Line().at(iA.in1).tox(QBX))
iB = d.add(logic.Not().right().anchor("in1").at((QX + 1.0, -0.6)))
d.add(elm.Line().at(iB.out).tox(QBX)); d.add(elm.Line().at(iB.in1).tox(QX))
for x in (QX, QBX):
    d.add(elm.Line().at((x, YB)).to((x, YT)))
    for y in (0.6, -0.6): d.add(elm.Dot().at((x, y)))
d.add(elm.Label().at((QX + 0.3, 0.0)).label("Q", fontsize=14, halign="left"))
d.add(elm.Label().at((QBX - 0.3, 0.0)).label("QB", fontsize=14, halign="right"))
def access(x, y, side, bl, wl, col):
    f = elm.NFet(bulk=False)
    if side < 0: f = f.up() if y > 0 else f.down().flip()
    else:        f = f.up().flip() if y > 0 else f.down()
    e = d.add(f.anchor("source").at((x, y)).color(col))
    t = d.add(elm.Line().at(e.drain).length(0.6).theta(180 if side < 0 else 0).color(col))
    d.add(elm.Dot(open=True).at(t.end).color(col).label(bl, loc="left" if side < 0 else "right", fontsize=13, color=col))
    gy = 0.35 if y > 0 else -0.35
    g = d.add(elm.Line().at(e.gate).to((e.gate[0], e.gate[1] + gy)).color(col))
    d.add(elm.Label().at((g.end[0], g.end[1] + (0.25 if y > 0 else -0.25))).label(wl, fontsize=12, color=col))
access(QX, YT, -1, "BL0", "WL0", "#262626"); access(QBX, YT, +1, "BR0", "WL0", "#262626")
access(QX, YB, -1, "BL1", "WL1", "#E2582D"); access(QBX, YB, +1, "BR1", "WL1", "#E2582D")
d.save("fig/dp_cell.png", dpi=220, transparent=False)
print("ok")
