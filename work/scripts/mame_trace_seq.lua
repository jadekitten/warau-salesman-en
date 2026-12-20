local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local mem = maincpu.spaces["program"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end
local out = "H:/salesman/work/credits/trace"
os.execute('mkdir "' .. out:gsub("/", "\\") .. '" 2>NUL')
local logf = io.open(out .. "/trace.txt", "w")
local seen = {}
local n = 0
local dumped = false
G_TAP = mem:install_read_tap(0xFF5410, 0xFF5481, "seqread", function(offset, data, mask)
    if frame > 3700 and n < 400 then
        local pc = maincpu.state["PC"].value
        logf:write(string.format("F%d off=%04X pc=%06X data=%04X\n", frame, offset - 0xFF5400, pc, data))
        n = n + 1
        if not dumped then
            dumped = true
            local f = io.open(out .. "/mainram.bin", "wb")
            for a = 0xFF0000, 0xFFFFFF do f:write(string.char(mem:read_u8(a))) end
            f:close()
            local g = io.open(out .. "/regs.txt", "w")
            for _, r in ipairs({"PC","A0","A1","A2","A3","A4","A5","A6","SP","D0","D1","D2"}) do g:write(r .. "=" .. string.format("%08X", maincpu.state[r].value) .. "\n") end
            g:close()
        end
    end
    return data
end)
emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 3520 and frame <= 3528 then btns["P1 Down"]:set_value(1) end
    if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame == 4300 then
        local f = io.open(out .. "/mainram_4300.bin", "wb")
        for a = 0xFF0000, 0xFFFFFF do f:write(string.char(mem:read_u8(a))) end
        f:close()
        logf:close(); manager.machine:exit()
    end
end)
