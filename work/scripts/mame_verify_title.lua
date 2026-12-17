-- Live verification of localized English Title Screen on patched disc
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/title_verify"
os.execute('mkdir "' .. out_dir:gsub("/", "\\") .. '" 2>NUL')

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end

    if frame == 5232 or frame == 5320 or frame == 5500 or frame == 5650 then
        local fn = string.format("%s/live_en_title_f%04d.png", out_dir, frame)
        screen:snapshot(fn)
        print("Saved " .. fn)
    end
end)
