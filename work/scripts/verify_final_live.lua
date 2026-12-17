-- Live final verification of all 4 Scenario Select plates + Episode 1 RELIABLE FACE title card!
local maincpu = manager.machine.devices[":maincpu"]
local mem     = maincpu.spaces["program"]
local scr     = manager.machine.screens[":megadriv"]
local pad     = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns    = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/final_verify"
os.execute('mkdir "H:\\salesman\\work\\final_verify" 2>NUL')
local frame = 0

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    -- Boot -> Backup RAM YES -> Skip Opening -> Bar Ma no Su Menu -> Scenario Select Map
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1) end

    -- Cycle all 4 silver plates on Scenario Select Map!
    if frame == 3480 then scr:snapshot(out_dir .. "/map_1_reliable.png") end
    if frame >= 3500 and frame <= 3506 then btns["P1 Down"]:set_value(1) end
    if frame == 3540 then scr:snapshot(out_dir .. "/map_2_courage.png") end
    if frame >= 3560 and frame <= 3566 then btns["P1 Down"]:set_value(1) end
    if frame == 3600 then scr:snapshot(out_dir .. "/map_3_disguise.png") end
    if frame >= 3620 and frame <= 3626 then btns["P1 Down"]:set_value(1) end
    if frame == 3660 then scr:snapshot(out_dir .. "/map_4_load.png") end
    -- Go back to Episode 1 (RELIABLE FACE) and launch it!
    if frame >= 3680 and frame <= 3686 then btns["P1 Down"]:set_value(1) end
    if frame >= 3720 and frame <= 3728 then btns["P1 C"]:set_value(1) end

    -- Capture localized Episode 1 RELIABLE FACE title card (~F6810)!
    if frame == 6815 then scr:snapshot(out_dir .. "/ep1_title_card.png") end

    if frame >= 7000 then
        manager.machine:exit()
    end
end)
