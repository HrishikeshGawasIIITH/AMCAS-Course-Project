load sram8t_cell
select top cell
extract style ngspice()
extract do local
extract all
ext2spice lvs
ext2spice -o sram8t_cell_lvs.spice
ext2spice cthresh 0
ext2spice rthresh 0
ext2spice -o sram8t_cell_pex.spice
gds write sram8t_cell.gds
puts "EXTRACT_DONE"
quit -noprompt
