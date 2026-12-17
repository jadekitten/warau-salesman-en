-- Capture live Data Copy (DCOPY.TSK) screen (Down x3 -> C from Bar Ma no Su menu!)
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/ui_audit/save_ui"
os.execute('mkdir "' .. out_dir:gsub("/", "\\") .. '" 2>NUL')

local function dump_vdp(tag)
    local mem = maincpu.spaces["program"]
    mem:write_u16(0xC00004, 0x8F02)
    mem:write_u32(0xC00004, 0x00000000)
    local f = io.open(out_dir .. "/" .. tag .. "_vram.bin", "wb")
    for i = 1, 32768 do
        local w = mem:read_u16(0xC00000)
        f:write(string.char((w >> 8) & 0xFF, w & 0xFF))
    end
    f:close()
    mem:write_u16(0xC00004, 0x8F02)
    mem:write_u32(0xC00004, 0x00000020)
    local fc = io.open(out_dir .. "/" .. tag .. "_cram.bin", "wb")
    for i = 1, 64 do
        local w = mem:read_u16(0xC00000)
        fc:write(string.char((w >> 8) & 0xFF, w & 0xFF))
    end
    fc:close()
    screen:snapshot(out_dir .. "/" .. tag .. ".png")
    print("Dumped " .. tag .. " at F" .. frame)
end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end

    -- Bar Ma no Su menu (~3040): Down x3 -> Option 4 (COPY DATA), then C!
    if frame >= 3060 and frame <= 3066 then btns["P1 Down"]:set_value(1) end
    if frame >= 3090 and frame <= 3096 then btns["P1 Down"]:set_value(1) end
    if frame >= 3120 and frame <= 3126 then btns["P1 Down"]:set_value(1) end
    if frame >= 3160 and frame <= 3168 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end

    if frame == 3600 or frame == 3800 then
        dump_vdp(string.format("live_dcopy_f%04d", frame))
    end
end)
