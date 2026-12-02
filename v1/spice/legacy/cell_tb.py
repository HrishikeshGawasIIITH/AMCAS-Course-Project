"""Post-layout (Magic PEX) vs schematic dp_cell: write 1, read on port 1, write 0, read on port 1.
Usage: python cell_tb.py [vdd] [cbl_fF]"""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = r"C:\Users\Hrishikesh\Desktop\IIITH\4-1\AMCAS\AMCAS Course Project\pdk"
LIB = PROJ.replace("\\", "/") + "/sky130_prebuilt/merged/sky130A/libs.tech/ngspice/sky130.lib.spice"
vdd = float(sys.argv[1]) if len(sys.argv) > 1 else 1.8
cbl = float(sys.argv[2]) if len(sys.argv) > 2 else 100.0   # fF per bitline ~ 128 rows x 0.8 fF

VARIANTS = {
    "post-layout (Magic PEX, caps)": dict(inc=PROJ + r"\postlayout\dp_cell_pex.spice", sub="sky130_fd_bd_sram__openram_dp_cell",
                                         pins="bl0 br0 bl1 br1 vdd wl0 wl1 gnd", q="a_38_133#", qb="a_16_183#"),
    "schematic (OpenRAM macro .sp)": dict(inc=os.path.join(HERE, "dp_cell_sch.sp"), sub="sky130_fd_bd_sram__openram_dp_cell",
                                         pins="bl0 br0 bl1 br1 wl0 wl1 vdd gnd", q="q", qb="q_bar"),
}

def tb(v):
    return f""".lib "{LIB}" tt
.include "{v['inc'].replace(chr(92), '/')}"
Vdd vdd 0 {vdd}
Xc {v['pins']} {v['sub']}
.model swm sw(vt={vdd/2} vh=0.05 ron=500 roff=1G)
* bitline loads (128-row column)
Cbl0 bl0 0 {cbl}f
Cbr0 br0 0 {cbl}f
Cbl1 bl1 0 {cbl}f
Cbr1 br1 0 {cbl}f
* write driver on port 0: data1 then data0
Vdat0 d0 0 PWL(0 {vdd} 7.9n {vdd} 8.0n 0 15n 0)
Vdat0b d0b 0 PWL(0 0 7.9n 0 8.0n {vdd} 15n {vdd})
Vwen wen 0 PULSE(0 {vdd} 1n 0.05n 0.05n 2n 7n 2)
S0 bl0 d0 wen 0 swm
S0b br0 d0b wen 0 swm
Vwl0 wl0 0 PULSE(0 {vdd} 1.2n 0.05n 0.05n 1.6n 7n 2)
* port 1: precharge, then read
Vpre pre 0 PULSE(0 {vdd} 3.5n 0.05n 0.05n 1n 7n 2)
S1 bl1 vdd pre 0 swm
S1b br1 vdd pre 0 swm
Vwl1 wl1 0 PULSE(0 {vdd} 4.8n 0.05n 0.05n 2n 7n 2)
.ic v(xc.{v['q']})=0 v(xc.{v['qb']})={vdd}
.tran 5p 15n uic
.control
set noaskquit
run
meas tran bl_r1 find v(bl1) at=6.5n
meas tran br_r1 find v(br1) at=6.5n
meas tran bl_r0 find v(bl1) at=13.5n
meas tran br_r0 find v(br1) at=13.5n
meas tran q_after_w1 find v(xc.{v['q']}) at=4n
meas tran q_after_w0 find v(xc.{v['q']}) at=11n
meas tran q_end_rd1 find v(xc.{v['q']}) at=7.5n
meas tran q_end_rd0 find v(xc.{v['q']}) at=14.5n
meas tran t_write1 trig v(wl0) val={vdd/2} rise=1 targ v(xc.{v['q']}) val={vdd/2} rise=1
meas tran t_write0 trig v(wl0) val={vdd/2} rise=2 targ v(xc.{v['q']}) val={vdd/2} fall=1
meas tran qbump max v(xc.{v['qb']}) from=4.8n to=7n
quit
.endc
.end
"""

def run(name, v):
    path = os.path.join(HERE, "cell_tb_" + ("pex" if "layout" in name else "sch") + ".cir")
    open(path, "w").write(tb(v))
    r = subprocess.run([r"C:\ngspice\Spice64\bin\ngspice_con.exe", "-b", path], capture_output=True, text=True, cwd=HERE)
    out = r.stdout + r.stderr
    res = {}
    for k in ("bl_r1", "br_r1", "bl_r0", "br_r0", "q_after_w1", "q_after_w0", "q_end_rd1", "q_end_rd0", "t_write1", "t_write0", "qbump"):
        m = re.search(rf"^{k}\s+=\s+(\S+)", out, re.M)
        res[k] = float(m.group(1)) if m else None
    sub = lambda a, b: None if res[a] is None or res[b] is None else res[a] - res[b]
    res["dv_r1"], res["dv_r0"] = sub("bl_r1", "br_r1"), sub("bl_r0", "br_r0")
    errs = [l for l in out.splitlines() if re.search(r"error|fatal|unknown", l, re.I)][:2]
    return res, errs

print(f"VDD={vdd} V, bitline load={cbl} fF each, 15 ns test: write1 -> read(port1) -> write0 -> read(port1)")
rows = {}
for name, v in VARIANTS.items():
    res, errs = run(name, v)
    rows[name] = res
    print(f"\n[{name}]", "ERRORS: " + str(errs) if errs else "")
    f = lambda x, s=1, u="": "n/a" if x is None else f"{x*s:.3f}{u}"
    print(f"  write 1: Q={f(res['q_after_w1'])} V | t(WL0 50% -> Q 50%) = {f(res['t_write1'],1e12,' ps')}")
    print(f"  read  1: dV(BL1-BR1) = {f(res['dv_r1'])} V at 1.7 ns after WL1 | Q after read = {f(res['q_end_rd1'])} V | QB bump = {f(res['qbump'])} V")
    print(f"  write 0: Q={f(res['q_after_w0'])} V | t(WL0 50% -> Q 50%) = {f(res['t_write0'],1e12,' ps')}")
    print(f"  read  0: dV(BL1-BR1) = {f(res['dv_r0'])} V | Q after read = {f(res['q_end_rd0'])} V")
