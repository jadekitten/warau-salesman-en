local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end

    if frame == 900 or frame == 950 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        print(string.format("F%4d: MPC=%06X SPC=%06X err=%02X errPC=%08X S13600=%08X S138BA=%08X%08X",
            frame, maincpu.state["PC"].value, subcpu.state["PC"].value,
            mem:read_u8(0xA1202F), mem:read_u32(0xA1202A),
            smem:read_u32(0x013600), smem:read_u32(0x0138BA), smem:read_u32(0x0138BE)))
    end
end)
