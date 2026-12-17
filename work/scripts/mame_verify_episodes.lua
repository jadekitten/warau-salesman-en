-- MAME final verification script for Warau Salesman (English Sub)
-- WS_EPISODE=0 -> Prologue (PROLOGUE.BIN, verifies Slot D = $0680)
-- WS_EPISODE=1 -> Tanomoshi (TANOMOSI.TSK, verifies Slot F = $0781 on girl chin scene!)
-- WS_EPISODE=4 -> Baketa (Down twice on map -> BAKETA / B_PRG*, verifies Slot F = $0781)
local ep = tonumber(os.getenv("WS_EPISODE") or "1")
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local snap_dir = string.format("H:/salesman/work/snaps_final_ep%d", ep)
os.execute('mkdir "' .. snap_dir:gsub("/", "\\") .. '" 2>NUL')

local prev_gen = -1
local prev_vis = -1
local snap_cnt = 0
local pending_snap_frame = -1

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

    -- Boot past Mega-CD BIOS
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end

    -- Select YES at Backup RAM prompt
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end

    -- Title Screen -> Bar Ma no Su menu
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end

    if ep == 0 then
        -- Bar Ma no Su menu -> Prologue (Down once -> C)
        if frame >= 3050 and frame <= 3058 then btns["P1 Down"]:set_value(1) end
        if frame >= 3100 and frame <= 3108 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    else
        -- Bar Ma no Su menu -> Scenario map (Option 1)
        if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if ep == 4 then
            -- Down twice on map to reach Baketa (品の川 / 平和が丘)
            if frame >= 3520 and frame <= 3528 then btns["P1 Down"]:set_value(1) end
            if frame >= 3560 and frame <= 3568 then btns["P1 Down"]:set_value(1) end
        end
        if frame == 3590 then
            screen:snapshot(string.format("%s/map_selected.png", snap_dir))
        end
        if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
        if frame >= 7000 and (frame % 450) >= 0 and (frame % 450) <= 6 then
            btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1)
        end
    end

    if frame > 3700 then
        local mem = maincpu.spaces["program"]
        local smem = subcpu.spaces["program"]
        local vis = mem:read_u8(0xFFFFF406)
        local shown = mem:read_u8(0xFFFFF405)
        local comm26 = mem:read_u16(0xA12026)
        local sub_act = smem:read_u8(0x013600)
        if vis ~= prev_vis or (vis == 1 and shown ~= prev_gen) then
            prev_vis = vis
            prev_gen = shown
            local txt = read_str(mem, 0xFFFFF8C0, 80)
            local pal = mem:read_u16(0xFFFFF40E)
            local fg = mem:read_u8(0xFFFFF410)
            local bg = mem:read_u8(0xFFFFF411)
            local tbase = mem:read_u16(0xFFFFF41A)
            print(string.format("[EP%d F%5d] SUB: vis=%d gen=%d comm=%04X sub_act=%d tb=%04X pal=%04X fg=%d bg=%d txt='%s'",
                ep, frame, vis, shown, comm26, sub_act, tbase, pal, fg, bg, txt))
            if vis == 1 and ((ep == 0 and frame > 4000) or (ep > 0 and frame > 6000)) and snap_cnt < 8 then
                pending_snap_frame = frame + 8
            end
        end
        if frame == pending_snap_frame then
            snap_cnt = snap_cnt + 1
            local fn = string.format("%s/sub_%02d_f%05d.png", snap_dir, snap_cnt, frame)
            screen:snapshot(fn)
            print("  -> saved snapshot " .. fn)
            pending_snap_frame = -1
        end
    end
end)
