import sys, re, subprocess
R, C = int(sys.argv[1]), int(sys.argv[2]); vdd = float(sys.argv[3]); out = sys.argv[4]
LIB = "C:/Users/Hrishikesh/Desktop/IIITH/4-1/AMCAS/AMCAS Course Project/pdk/sky130_prebuilt/merged/sky130A/libs.tech/ngspice/sky130.lib.spice"
pat = lambda r, c: (r + c) % 2
TW, TR, T0 = 3.0, 4.0, 3.0 * R          # write slot, read slot (ns), read phase start
L = []
L.append(f'* sky130 6T array {R}x{C} @ vdd={vdd}')
L.append(f'.lib "{LIB}" tt')
L.append(f'Vdd vdd 0 {vdd}')
L.append('.subckt cell6t bl blb wl q qb vdd')
L.append('XPU1 q  qb vdd vdd sky130_fd_pr__pfet_01v8 w=0.42 l=0.15')
L.append('XPD1 q  qb 0   0   sky130_fd_pr__nfet_01v8 w=0.42 l=0.15')
L.append('XPU2 qb q  vdd vdd sky130_fd_pr__pfet_01v8 w=0.42 l=0.15')
L.append('XPD2 qb q  0   0   sky130_fd_pr__nfet_01v8 w=0.42 l=0.15')
L.append('XPG1 bl  wl q  0 sky130_fd_pr__nfet_01v8 w=0.36 l=0.15')
L.append('XPG2 blb wl qb 0 sky130_fd_pr__nfet_01v8 w=0.36 l=0.15')
L.append('.ends')
L.append('.model swm sw(vt={0} vh=0.05 ron=500 roff=1G)'.format(vdd/2))
ic = []
for r in range(R):
    for c in range(C):
        L.append(f'Xc_{r}_{c} bl{c} blb{c} wl{r} q_{r}_{c} qb_{r}_{c} vdd cell6t')
        v = pat(r, c)   # initial state = opposite of pattern so the write is real
        ic.append(f'v(q_{r}_{c})={vdd*(1-v):.3f} v(qb_{r}_{c})={vdd*v:.3f}')
for c in range(C):
    L.append(f'Cbl{c} bl{c} 0 {60}f'); L.append(f'Cblb{c} blb{c} 0 {60}f')
    # data levels per write slot
    pts = lambda inv: ' '.join(f'{r*TW}n {vdd*((pat(r,c) if not inv else 1-pat(r,c))):.3f} {r*TW+2.7}n {vdd*((pat(r,c) if not inv else 1-pat(r,c))):.3f}' for r in range(R))
    L.append(f'Vd{c} d{c} 0 PWL({pts(False)})'); L.append(f'Vdb{c} db{c} 0 PWL({pts(True)})')
    L.append(f'Sw{c}  bl{c}  dr{c}  wen 0 swm'); L.append(f'Rd{c} dr{c} d{c} 1')
    L.append(f'Swb{c} blb{c} drb{c} wen 0 swm'); L.append(f'Rdb{c} drb{c} db{c} 1')
    L.append(f'Sp{c}  bl{c}  vdd pre 0 swm'); L.append(f'Spb{c} blb{c} vdd pre 0 swm')
L.append(f'Vwen wen 0 PULSE(0 {vdd} 0.3n 0.05n 0.05n 2.4n {TW}n {R})')
L.append(f'Vpre pre 0 PULSE(0 {vdd} {T0}n 0.05n 0.05n 0.9n {TR}n {R})')
for r in range(R):
    w0 = r*TW + 0.5; r0 = T0 + r*TR + 1.2
    L.append(f'Vwl{r} wl{r} 0 PWL(0 0 {w0}n 0 {w0+0.05}n {vdd} {w0+1.8}n {vdd} {w0+1.85}n 0 {r0}n 0 {r0+0.05}n {vdd} {r0+1.5}n {vdd} {r0+1.55}n 0)')
L.append('.ic ' + ' '.join(ic))
tend = T0 + R*TR + 1
L.append(f'.tran 10p {tend}n uic')
L.append('.control'); L.append('set noaskquit'); L.append('run')
for r in range(R):
    t = T0 + r*TR + 1.2 + 0.6
    for c in range(C):
        L.append(f'meas tran dv_{r}_{c} param=\'0\' ' if False else f'meas tran a_{r}_{c} find v(bl{c}) at={t}n')
        L.append(f'meas tran b_{r}_{c} find v(blb{c}) at={t}n')
        L.append(f'meas tran s_{r}_{c} find v(q_{r}_{c}) at={tend-0.5}n')
L.append('quit'); L.append('.endc'); L.append('.end')
open(out, 'w').write('\n'.join(L))
