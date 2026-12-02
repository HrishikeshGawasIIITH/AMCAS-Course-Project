#!/bin/bash
# Build the open-source SRAM flow on icwibes-ser2 (10.2.20.27) without sudo.
# Prefix: ~/claude_sim/opt. Each stage logs to ~/claude_sim/opt/build/<stage>.log and is skipped if done.
# Stages: numpy (pip --user), Tcl/Tk 8.6.14, ngspice-47, Magic 8.3.698, netgen 1.5 (HEAD).
set -u
P=$HOME/claude_sim/opt
B=$P/build
mkdir -p $B $P/bin
export PATH=$P/bin:$PATH
export LD_LIBRARY_PATH=$P/lib:${LD_LIBRARY_PATH:-}
J=24
cd $B
stage() { echo "=== $1 $(date +%T)"; }
ok() { echo "    ok: $1"; touch $B/.$1.done; }
done_() { [ -f $B/.$1.done ]; }

stage numpy
done_ numpy || { pip3 install --user "numpy<1.20" > numpy.log 2>&1 && python3 -c "import numpy" && ok numpy || echo "    FAIL numpy"; }

stage tcl
done_ tcl || {
  curl -sL -o tcl.tgz https://github.com/tcltk/tcl/archive/refs/tags/core-8-6-14.tar.gz && tar xzf tcl.tgz &&
  cd tcl-core-8-6-14/unix && ./configure --prefix=$P --enable-shared > $B/tcl.log 2>&1 && make -j$J >> $B/tcl.log 2>&1 &&
  make install >> $B/tcl.log 2>&1 && cd $B && ok tcl || { cd $B; echo "    FAIL tcl"; exit 1; }
}

stage tk
done_ tk || {
  curl -sL -o tk.tgz https://github.com/tcltk/tk/archive/refs/tags/core-8-6-14.tar.gz && tar xzf tk.tgz &&
  cd tk-core-8-6-14/unix && ./configure --prefix=$P --with-tcl=$P/lib --enable-shared --disable-xft > $B/tk.log 2>&1 &&
  make -j$J >> $B/tk.log 2>&1 && make install >> $B/tk.log 2>&1 && cd $B && ok tk || { cd $B; echo "    FAIL tk"; exit 1; }
}

stage ngspice
done_ ngspice || {
  rm -rf ngspice && git clone -q --depth 1 -b ngspice-47 https://git.code.sf.net/p/ngspice/ngspice ngspice > ngspice.log 2>&1 &&
  cd ngspice && ./autogen.sh >> $B/ngspice.log 2>&1 && mkdir -p release && cd release &&
  ../configure --prefix=$P --with-x=no --disable-debug --enable-openmp --enable-xspice=no --enable-cider=no \
     CFLAGS="-O2 -std=gnu99" >> $B/ngspice.log 2>&1 &&
  make -j$J >> $B/ngspice.log 2>&1 && make install >> $B/ngspice.log 2>&1 && cd $B && ok ngspice || { cd $B; echo "    FAIL ngspice"; }
}

stage magic
done_ magic || {
  rm -rf magic && git clone -q https://github.com/RTimothyEdwards/magic.git magic > magic.log 2>&1 && cd magic &&
  git checkout -q 8.3.698 >> $B/magic.log 2>&1;
  ./configure --prefix=$P --with-tcl=$P/lib --with-tk=$P/lib --without-cairo --without-opengl >> $B/magic.log 2>&1 &&
  make -j$J >> $B/magic.log 2>&1 && make install >> $B/magic.log 2>&1 && cd $B && ok magic || { cd $B; echo "    FAIL magic"; }
}

stage netgen
done_ netgen || {
  rm -rf netgen && git clone -q --depth 1 https://github.com/RTimothyEdwards/netgen.git netgen > netgen.log 2>&1 && cd netgen &&
  ./configure --prefix=$P --with-tcl=$P/lib --with-tk=$P/lib >> $B/netgen.log 2>&1 &&
  make -j$J >> $B/netgen.log 2>&1 && make install >> $B/netgen.log 2>&1 && cd $B && ok netgen || { cd $B; echo "    FAIL netgen"; }
}

stage versions
$P/bin/ngspice -v 2>&1 | grep -m1 ngspice
echo 'puts [package require Tcl]; exit' | $P/bin/tclsh8.6
$P/bin/magic -dnull -noconsole --version 2>&1 | tail -1
ls $P/bin | tr '\n' ' '; echo
echo "=== ALL DONE $(date +%T)"
