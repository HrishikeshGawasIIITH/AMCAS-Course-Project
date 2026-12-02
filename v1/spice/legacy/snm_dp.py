import subprocess, numpy as np, os, sys
LIB="C:/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/pdk/sky130_prebuilt/merged/sky130A/libs.tech/ngspice/sky130.lib.spice"
SP=os.path.dirname(os.path.abspath(__file__))
def cell(tag, q, qb):
    # dp_cell from the sky130_sram_macros netlist, flattened; Q/Q_bar nodes passed in
    return f"""
X0{tag} {q} wl1 bl1 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X4{tag} {qb} wl1 br1 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X3{tag} bl0 wl0 {q} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X7{tag} br0 wl0 {qb} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X1{tag} 0 {qb} {q} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X2{tag} 0 {qb} {q} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X9{tag} {q} {qb} vdd vdd sky130_fd_pr__special_pfet_latch W=0.14 L=0.15
X5{tag} 0 {q} {qb} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X6{tag} 0 {q} {qb} 0 sky130_fd_pr__special_nfet_latch W=0.21 L=0.15
X8{tag} vdd {q} {qb} vdd sky130_fd_pr__special_pfet_latch W=0.14 L=0.15
"""
INC=''
def vtcs(vdd, wl0, wl1, bl):
    n=f'* dp_cell butterfly\n.lib "{LIB}" tt\n'+INC+f'Vdd vdd 0 {vdd}\n'
    n+=f'Vwl0 wl0 0 {wl0*vdd}\nVwl1 wl1 0 {wl1*vdd}\n'
    for b in ("bl0","br0","bl1","br1"): n+=f'V{b} {b} 0 {bl*vdd}\n'
    n+=cell("a","qa","fa")+cell("b","fb","qbb")   # copy A: force Q_bar (fa), read Q ; copy B: force Q (fb), read Q_bar
    n+=f'Vfa fa 0 0\nVfb fb 0 0\n'                 # two forcing sources, swept together
    n+=f'.dc Vfa 0 {vdd} {vdd/180}\n'
    n+=f'.control\nalter Vfb = 0\nrun\nwrdata {SP}/vtc.txt v(qa) v(qbb) v(fa)\nquit\n.endc\n.end\n'
    return n
def snm(vdd, wl0, wl1, bl):
    open(f"{SP}/snm.cir","w").write(vtcs(vdd,wl0,wl1,bl))
    # Vfb must track Vfa: use a behavioural tie instead
    t=open(f"{SP}/snm.cir").read().replace("Vfb fb 0 0","Efb fb 0 fa 0 1").replace("alter Vfb = 0\n","")
    open(f"{SP}/snm.cir","w").write(t)
    r=subprocess.run(["C:/ngspice/Spice64/bin/ngspice_con","-b",f"{SP}/snm.cir"],capture_output=True,text=True,cwd=SP)
    d=np.loadtxt(f"{SP}/vtc.txt"); s=d[:,1]; qa=d[:,1]; qbb=d[:,3]; sweep=d[:,5]
    # plane (x=Q,y=Qb): curve1 x=f(y): (qa, sweep) ; curve2 y=g(x): (sweep, qbb)
    def rot(x,y): return (x-y)/2**.5,(x+y)/2**.5
    u1,v1=rot(qa,sweep); u2,v2=rot(sweep,qbb)
    o1=np.argsort(u1); o2=np.argsort(u2)
    u=np.linspace(max(u1.min(),u2.min()),min(u1.max(),u2.max()),2000)
    dv=np.interp(u,u2[o2],v2[o2])-np.interp(u,u1[o1],v1[o1])
    return min(dv.max(),-dv.min())/2**.5 if dv.max()>0 and dv.min()<0 else 0.0
print("VDD   hold-SNM   read-SNM(port1 only)   read-SNM(both ports)   [mV]")
for vdd in (1.8,1.2,0.9,0.7):
    h=snm(vdd,0,0,1); r1=snm(vdd,0,1,1); r2=snm(vdd,1,1,1)
    print(f"{vdd:3.1f}   {h*1e3:8.0f}   {r1*1e3:18.0f}   {r2*1e3:20.0f}")
