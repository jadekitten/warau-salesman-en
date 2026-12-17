local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local snap_dir = "H:/salesman/work/snaps_sub_test"
os.execute('mkdir "' .. snap_dir:gsub("/", "\\") .. '" 2>NUL')

local prev_gen = -1
local prev_vis = -1
local snap_cnt = 0

local function read_str(space, addr, maxlen)
    local s = ""
    for i = 0, maxlen - 1 do
        local b = space:read_u8(addr + i)
        if b == 0 then break end
        if b == 10 then s = s .. " / "
        elseif b >= 32 and b < 127 then s = s .. string.char(b) end
    end
    return s
end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    -- Boot past BIOS
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end

    -- Select YES at Backup RAM prompt
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    -- Let title screen (OPEN2000) play a bit until ~2500, then press Start to enter Bar Mamon menu!
    if frame >= 2500 and frame <= 2508 then btns["P1 Start"]:set_value(1) end
    -- At Bar Mamon menu (~3100): Down to プロローグ, then C!
    if frame >= 3200 and frame <= 3208 then btns["P1 Down"]:set_value(1) end
    if frame >= 3250 and frame <= 3258 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end

    if frame == 1050 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        print(string.format("[F%5d] BOOT CHECK: Main VBL=%06X saved=%06X | Sub INT2=%06X saved=%06X SP_60E4=%04X",
            frame, mem:read_u32(0xFFFFFD08), mem:read_u32(0xFFFFF400),
            smem:read_u32(0x005F78), smem:read_u32(0x006014), smem:read_u16(0x0060E4)))
    end

    if frame > 1050 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        local vis = mem:read_u8(0xFFFFF406)
        local shown = mem:read_u8(0xFFFFF405)
        local comm26 = mem:read_u16(0xA12026)
        local sub_act = smem:read_u8(0x013600)
        if vis ~= prev_vis or (vis == 1 and shown ~= prev_gen) then
            prev_vis = vis
            prev_gen = shown
            local txt = read_str(mem, 0xFFFFF840, 80)
            local pal = mem:read_u16(0xFFFFF40E)
            local fg = mem:read_u8(0xFFFFF410)
            local bg = mem:read_u8(0xFFFFF411)
            print(string.format("[F%5d] SUB STATE: vis=%d gen=%d comm=%04X sub_act=%d pal=%04X fg=%d bg=%d txt='%s'",
                frame, vis, shown, comm26, sub_act, pal, fg, bg, txt))
            if vis == 1 and snap_cnt < 16 then
                snap_cnt = snap_cnt + 1
                local fn = string.format("%s/sub_%02d_f%05d.png", snap_dir, snap_cnt, frame)
                screen:snapshot(fn)
                print("  -> saved snapshot " .. fn)
            end
        end
    end

    -- Also take a snapshot 10 frames after each visible cue so Window is definitely rendered!
    if frame == 2050 or frame == 2250 or frame == 4850 or frame == 5050 or frame == 5350 or frame == 5750 or frame == 6150 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        local fn = string.format("%s/chk_f%05d.png", snap_dir, frame)
        screen:snapshot(fn)
        print(string.format("[F%5d] CHK: VBL=%06X vis=%d up=%d gen=%d/%d comm=%04X sub_act=%d cue=%02X fr=%d",
            frame, mem:read_u32(0xFFFFFD08), mem:read_u8(0xFFFFF406), mem:read_u8(0xFFFFF407),
            mem:read_u8(0xFFFFF404), mem:read_u8(0xFFFFF405), mem:read_u16(0xA12026),
            smem:read_u8(0x013600), smem:read_u8(0x013601), smem:read_u16(0x013604)))
    end
end)
