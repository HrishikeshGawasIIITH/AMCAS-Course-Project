import re, sys
R, C, vdd = int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
d = {}
for m in re.finditer(r'^([abs])_(\d+)_(\d+)\s+=\s+(\S+)', open(sys.argv[1]).read(), re.M):
    d[(m[1], int(m[2]), int(m[3]))] = float(m[4])
werr = rerr = 0; mind = 9
for r in range(R):
    row = []
    for c in range(C):
        exp = (r + c) % 2
        s = d[('s', r, c)] > vdd/2; dv = d[('a', r, c)] - d[('b', r, c)]
        werr += (s != bool(exp)); rerr += ((dv > 0) != bool(exp)); mind = min(mind, abs(dv))
        row.append(f'{int(s)}({dv*1000:+5.0f}mV)')
    print(f'row{r}: ' + '  '.join(row))
print(f'write errors={werr}  read errors={rerr}  min |dBL|={mind*1000:.0f} mV')
