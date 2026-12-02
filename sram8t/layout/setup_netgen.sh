#!/bin/bash
R=$HOME/tools/netgen_deb/root/usr/lib/netgen
sed -i "s#^load .*tclnetgen.so#load $R/tcl/tclnetgen.so#" $R/tcl/netgen.tcl
cat > $HOME/tools/netgen_lvs.sh <<EOS
#!/bin/bash
# usage: netgen_lvs.sh layout.spice cellA schem.spice cellB setup.tcl out.txt
echo "source $R/tcl/netgen.tcl; lvs {\$1 \$2} {\$3 \$4} \$5 \$6; quit" | tclsh8.6
EOS
chmod +x $HOME/tools/netgen_lvs.sh
echo "source $R/tcl/netgen.tcl; puts LVSCMD=[info commands lvs]; quit" | tclsh8.6 2>&1 | tail -3
