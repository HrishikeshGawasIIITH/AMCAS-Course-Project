source draw_cell.tcl
select top cell
save sram8t_cell
drc on
drc style drc(full)
drc check
drc catchup
set n [drc list count total]
puts "DRC_COUNT $n"
foreach {why boxes} [drc listall why] { puts "DRC: $why :: [llength $boxes] :: [lrange $boxes 0 1]" }
quit -noprompt
