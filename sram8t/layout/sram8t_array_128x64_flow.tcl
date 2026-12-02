load sram8t_array_128x64
select top cell
expand
drc style drc(full)
drc check
drc catchup
puts "DRC_COUNT [drc list count total]"
foreach {why boxes} [drc listall why] { puts "DRC: $why :: [llength $boxes] :: [lrange $boxes 0 1]" }
extract style ngspice()
extract all
ext2spice lvs
ext2spice -o sram8t_array_128x64_lvs.spice
gds write sram8t_array_128x64.gds
puts "FLOW_DONE"
quit -noprompt
