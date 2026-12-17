local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local snap_dir = "H:/salesman/work/snaps_run"
os.execute('mkdir "' .. snap_dir:gsub("/", "\\") .. '" 2>NUL')

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then
        local mem = maincpu.spaces["program"]
        mem:write_u8(0xFFFFDF07, 0x40)
    end
    if frame % 120 == 0 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        local fn = string.format("%s/f%05d.png", snap_dir, frame)
        screen:snapshot(fn)
        print(string.format("F%4d: MPC=%06X SPC=%06X VBL=%06X M=%02X S=%02X SP6000=%08X",
            frame, maincpu.state["PC"].value, subcpu.state["PC"].value, mem:read_u32(0xFFFFFD08),
            mem:read_u8(0xA1200E), mem:read_u8(0xA1200F), smem:read_u32(0x006000)))
    end
end)
