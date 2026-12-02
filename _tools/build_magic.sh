#!/bin/bash
set -e
export DEBIAN_FRONTEND=noninteractive
apt-get install -y -qq build-essential git m4 csh tcl-dev tk-dev libx11-dev libcairo2-dev zlib1g-dev libglu1-mesa-dev mesa-common-dev libncurses-dev python3 2>&1 | tail -2
cd /root && rm -rf magic-src && git clone --depth 1 https://github.com/RTimothyEdwards/magic.git magic-src 2>&1 | tail -1
cd magic-src && echo "VERSION: $(cat VERSION)" && git log -1 --format='%h %ad' --date=short
./configure --prefix=/opt/magic > /root/magic_configure.log 2>&1 && echo configured
make -j4 > /root/magic_make.log 2>&1 && echo built
make install > /root/magic_install.log 2>&1 && echo installed
/opt/magic/bin/magic --version
