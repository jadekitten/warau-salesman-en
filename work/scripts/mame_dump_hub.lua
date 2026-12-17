-- Capture Bar Ma no Su Main Menu, Scenario Map, Omake, Data Copy, Data Swap, and Load screens + VRAM/CRAM!
local mode = os.getenv("WS_UI_MODE") or "menu_map"
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/ui_audit"
os.execute('mkdir "' .. out_dir:gsub("/", "\\") .. '" 2>NUL')

G_TAP = subcpu.spaces["program"]:install_read_tap(0x005F3A, 0x005F3B, "trace_load", function(offset, data, mem_mask)
    if frame > 2200 then
        local a0 = subcpu.state["A0"].value
        local a1 = subcpu.state["A1"].value
        local s = ""
        for i = 0, 11 do
            local b = subcpu.spaces["program"]:read_u8(a0 + i)
            if b == 0 then break end
            if b >= 32 and b < 127 then s = s .. string.char(b) end
        end
        if #s >= 3 then
            print(string.format("[%s F%4d] LOAD '%s' -> dest=$%06X", mode, frame, s, a1))
        end
    end
    return data
end)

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
    -- Boot past BIOS -> Backup RAM YES -> Start to Bar Ma no Su menu (~2900)
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end

    if mode == "menu_map" then
        if frame == 3040 then dump_vdp("hub_menu") end
        -- Enter Scenario Map (Option 1: C)
        if frame >= 3060 and frame <= 3068 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if frame == 3450 then dump_vdp("hub_map_tano") end
        -- Cycle through all 4 map locations: Down (Yuki), Down (Load), Down (Bake)
        if frame >= 3480 and frame <= 3488 then btns["P1 Down"]:set_value(1) end
        if frame == 3530 then screen:snapshot(out_dir .. "/hub_map_2.png") end
        if frame >= 3550 and frame <= 3558 then btns["P1 Down"]:set_value(1) end
        if frame == 3600 then screen:snapshot(out_dir .. "/hub_map_3.png") end
        if frame >= 3620 and frame <= 3628 then btns["P1 Down"]:set_value(1) end
        if frame == 3670 then screen:snapshot(out_dir .. "/hub_map_4.png") end
        -- Press C on Load (from map_3 -> go Up once then C!)
        if frame >= 3700 and frame <= 3708 then btns["P1 Up"]:set_value(1) end
        if frame >= 3750 and frame <= 3758 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if frame == 4300 then dump_vdp("hub_dload") end
    elseif mode == "omake_copy" then
        -- Option 3 (Omake): Down, Down, C
        if frame >= 3060 and frame <= 3068 then btns["P1 Down"]:set_value(1) end
        if frame >= 3100 and frame <= 3108 then btns["P1 Down"]:set_value(1) end
        if frame >= 3140 and frame <= 3148 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if frame == 3500 then dump_vdp("hub_omake") end
        -- Press B to go back to menu, then Down to Option 4 (Data Copy), C
        if frame >= 3540 and frame <= 3548 then btns["P1 B"]:set_value(1); btns["%p B"]:set_value(1) end
        if frame >= 3700 and frame <= 3708 then btns["P1 Down"]:set_value(1) end
        if frame >= 3740 and frame <= 3748 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if frame == 4350 then dump_vdp("hub_dcopy") end
    end
end)
