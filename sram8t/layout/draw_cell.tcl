drc off
snap internal
cellname rename (UNNAMED) sram8t_cell
load sram8t_cell -force
select top cell
box 0.135um 1.14um 0.65um 1.56um; paint ndiff
box 0.65um 1.14um 1.76um 1.78um; paint ndiff
box 1.76um 1.14um 2.29um 1.56um; paint ndiff
box 2.56um 1.14um 3.64um 1.98um; paint ndiff
box 0.59um 2.715um 1.82um 3.135um; paint pdiff
box 0.41um 2.535um 2.0um 3.875um; paint nwell
box 0um -0.145um 3.78um 0.145um; paint psubdiff
box 0.59um 3.405um 1.82um 3.695um; paint nsubdiff
box 0.42um 0.73um 0.57um 1.69um; paint poly
box 1.84um 0.73um 1.99um 1.69um; paint poly
box 0.9um 1.01um 1.05um 3.265um; paint poly
box 1.36um 1.01um 1.51um 3.265um; paint poly
box 2.845um 1.01um 2.995um 2.53um; paint poly
box 3.205um 0.36um 3.355um 2.11um; paint poly
box 0.33um 0.73um 0.66um 1.0um; paint poly
box 0.41um 0.78um 0.58um 0.95um; paint pc
box 1.75um 0.73um 2.08um 1.0um; paint poly
box 1.83um 0.78um 2.0um 0.95um; paint pc
box 3.175um 0.36um 3.505um 0.63um; paint poly
box 3.255um 0.41um 3.425um 0.58um; paint pc
box 1.35um 1.92um 1.68um 2.19um; paint poly
box 1.43um 1.97um 1.6um 2.14um; paint pc
box 0.73um 2.26um 1.06um 2.53um; paint poly
box 0.81um 2.31um 0.98um 2.48um; paint pc
box 2.675um 2.26um 3.005um 2.53um; paint poly
box 2.755um 2.31um 2.925um 2.48um; paint pc
box 0.195um 1.205um 0.365um 1.375um; paint ndc
box 0.65um 1.205um 0.82um 1.375um; paint ndc
box 1.12um 1.205um 1.29um 1.375um; paint ndc
box 1.59um 1.205um 1.76um 1.375um; paint ndc
box 2.06um 1.205um 2.23um 1.375um; paint ndc
box 2.62um 1.205um 2.79um 1.375um; paint ndc
box 3.41um 1.205um 3.58um 1.375um; paint ndc
box 0.65um 2.84um 0.82um 3.01um; paint pdc
box 1.12um 2.84um 1.29um 3.01um; paint pdc
box 1.59um 2.84um 1.76um 3.01um; paint pdc
box 1.12um -0.085um 1.29um 0.085um; paint psc
box 2.62um -0.085um 2.79um 0.085um; paint psc
box 1.12um 3.465um 1.29um 3.635um; paint nsc
box 0um -0.085um 3.78um 0.085um; paint locali
box 0.59um 3.465um 1.82um 3.635um; paint locali
box 1.12um -0.085um 1.29um 1.455um; paint locali
box 2.62um -0.085um 2.79um 1.455um; paint locali
box 1.12um 2.76um 1.29um 3.55um; paint locali
box 0.195um 1.125um 0.365um 1.455um; paint locali
box 0.65um 1.125um 0.82um 1.455um; paint locali
box 1.59um 1.125um 1.76um 1.455um; paint locali
box 2.06um 1.125um 2.23um 1.455um; paint locali
box 3.41um 1.125um 3.58um 1.455um; paint locali
box 0.65um 2.76um 0.82um 3.09um; paint locali
box 1.59um 2.76um 1.76um 3.09um; paint locali
box 0.33um 0.78um 0.66um 0.95um; paint locali
box 1.75um 0.78um 2.08um 0.95um; paint locali
box 3.175um 0.41um 3.505um 0.58um; paint locali
box 0.65um 1.97um 1.68um 2.14um; paint locali
box 0.73um 2.31um 3.085um 2.48um; paint locali
box 0um -0.24um 3.78um 0.24um; paint metal1
box 0um 3.31um 3.78um 3.79um; paint metal1
box 0um 0.38um 3.78um 0.61um; paint metal1
box 0um 0.75um 3.78um 0.98um; paint metal1
box 1.12um -0.085um 1.29um 0.085um; paint mcon
box 2.62um -0.085um 2.79um 0.085um; paint mcon
box 1.12um 3.465um 1.29um 3.635um; paint mcon
box 0.41um 0.78um 0.58um 0.95um; paint mcon
box 0.35um 0.75um 0.64um 0.98um; paint metal1
box 1.83um 0.78um 2.0um 0.95um; paint mcon
box 1.77um 0.75um 2.06um 0.98um; paint metal1
box 3.255um 0.41um 3.425um 0.58um; paint mcon
box 3.195um 0.38um 3.485um 0.61um; paint metal1
box 0.65um 1.205um 0.82um 1.375um; paint mcon
box 0.65um 1.97um 0.82um 2.14um; paint mcon
box 0.65um 2.84um 0.82um 3.01um; paint mcon
box 0.62um 1.145um 0.85um 3.07um; paint metal1
box 1.59um 1.205um 1.76um 1.375um; paint mcon
box 1.59um 2.31um 1.76um 2.48um; paint mcon
box 1.59um 2.84um 1.76um 3.01um; paint mcon
box 1.56um 1.145um 1.79um 3.07um; paint metal1
box 0.195um 1.205um 0.365um 1.375um; paint mcon
box 0.12um 1.16um 0.44um 1.42um; paint metal1
box 0.15um 1.16um 0.41um 1.42um; paint via1
box 0.15um -0.0um 0.41um 3.55um; paint metal2
box 2.06um 1.205um 2.23um 1.375um; paint mcon
box 1.985um 1.16um 2.305um 1.42um; paint metal1
box 2.015um 1.16um 2.275um 1.42um; paint via1
box 2.015um -0.0um 2.275um 3.55um; paint metal2
box 3.41um 1.205um 3.58um 1.375um; paint mcon
box 3.335um 1.16um 3.655um 1.42um; paint metal1
box 3.365um 1.16um 3.625um 1.42um; paint via1
box 3.365um -0.0um 3.625um 3.55um; paint metal2
box 0.280um 1.775um 0.280um 1.775um; label WBL c metal2
port make
box 2.145um 1.775um 2.145um 1.775um; label WBLB c metal2
port make
box 3.495um 1.775um 3.495um 1.775um; label RBL c metal2
port make
box 1.890um 0.865um 1.890um 0.865um; label WWL c metal1
port make
box 1.890um 0.495um 1.890um 0.495um; label RWL c metal1
port make
box 1.890um 3.550um 1.890um 3.550um; label VDD c metal1
port make
box 1.890um 0.000um 1.890um 0.000um; label GND c metal1
port make
box 0.735um 2.107um 0.735um 2.107um; label Q c metal1
box 1.675um 2.107um 1.675um 2.107um; label QB c metal1
box 0um 0um 3.78um 3.55um; property FIXED_BBOX "0 0 756 710"
