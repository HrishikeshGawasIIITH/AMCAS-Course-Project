drc off
gds warning default
gds read sky130_sram_1kbyte_1rw1r_32x256_8.gds
load sky130_fd_bd_sram__openram_dp_cell
port makeall
select top cell
puts "BBOX: [box values]"
extract style ngspice()
extract all
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice format ngspice
ext2spice scale off
ext2spice subcircuit top on
ext2spice -o dp_cell_pex.spice
puts "EXTRACT_DONE"
quit -noprompt
