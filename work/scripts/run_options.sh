#!/bin/bash
# run_options.sh NAME CUE  (env: WS_EPK WS_SEQ WS_DUMP WS_SNAP WS_MAXF): one MAME run of mame_options.lua
O=/h/salesman/work/ui_audit/opt/$1; rm -rf "$O.nv"; mkdir -p "$O" "$O.nv"
if [ -n "$BRAM" ]; then mkdir -p "$O.nv/megacdj_4"; if [ "$BRAM" = new ]; then python H:/salesman/work/scripts/make_bram.py "H:/salesman/work/ui_audit/opt/$1.nv/megacdj_4/segacd_backupram"; else cp "$BRAM" "$O.nv/megacdj_4/segacd_backupram"; fi; fi
cd /c/mame && WS_OUT="H:/salesman/work/ui_audit/opt/$1" timeout ${T:-110} ./mame.exe megacdj -bios v100p -rompath H:/salesman/work/mame_roms \
 -cdrom "$2" -autoboot_script H:/salesman/work/scripts/mame_options.lua -autoboot_delay 0 -nothrottle -video none -sound none -skip_gameinfo \
 -nvram_directory "H:/salesman/work/ui_audit/opt/$1.nv" -snapshot_directory "H:/salesman/work/ui_audit/opt/$1" >"$O/out.txt" 2>&1
