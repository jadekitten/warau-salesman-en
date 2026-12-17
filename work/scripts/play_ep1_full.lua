-- Interactive Episode 1 (Reliable Face / Tanomoshi) v2 verification + deep playthrough in MAME!
local maincpu = manager.machine.devices[":maincpu"]
local subcpu  = manager.machine.devices[":segacd:segacd_68k"]
local mem     = maincpu.spaces["program"]
local smem    = subcpu.spaces["program"]
local scr     = manager.machine.screens[":megadriv"]
local pad     = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns    = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/bug_hunt_ep1_v2"
os.execute('mkdir "H:\\salesman\\work\\bug_hunt_ep1_v2" 2>NUL')
local logf = io.open(out_dir .. "/play.log", "w")
local function log(msg)
    logf:write(msg .. "\n")
    logf:flush()
end

_G.vdp_regs = {}
for i = 0, 23 do _G.vdp_regs[i] = 0 end
local vdp_layout_str = ""
local frame = 0

local function layout_desc()
    local pa  = (_G.vdp_regs[2] & 0x38) << 10
    local win = (_G.vdp_regs[3] & 0x3E) << 10
    local pb  = (_G.vdp_regs[4] & 0x07) << 13
    local sat = (_G.vdp_regs[5] & 0x7F) << 9
    local hs  = (_G.vdp_regs[13] & 0x3F) << 10
    local sz  = _G.vdp_regs[16]
    local ws  = ({[0]=32, [1]=64, [3]=128})[sz & 3] or (sz & 3)
    local hs2 = ({[0]=32, [1]=64, [3]=128})[(sz >> 4) & 3] or ((sz >> 4) & 3)
    return string.format("A=$%04X W=$%04X B=$%04X SAT=$%04X HS=$%04X %dx%d", pa, win, pb, sat, hs, ws, hs2)
end

_G.vdp_tap = mem:install_write_tap(0xC00004, 0xC00007, "vdp_watch", function(offset, data, mask)
    local pc = maincpu.state["PC"].value
    if pc >= 0xFFF428 and pc <= 0xFFF91F then return data end
    local function hw(w)
        if (w & 0xE000) == 0x8000 then
            local r = (w >> 8) & 0x1F
            local v = w & 0xFF
            if r <= 23 then
                _G.vdp_regs[r] = v
                if r == 2 or r == 3 or r == 4 or r == 5 or r == 13 or r == 16 then
                    local s = layout_desc()
                    if s ~= vdp_layout_str then
                        vdp_layout_str = s
                        log(string.format("[F%05d] VDP_LAYOUT %s @PC=$%06X", frame, s, pc))
                    end
                end
            end
        end
    end
    if mask == 0xFFFFFFFF then hw((data >> 16) & 0xFFFF); hw(data & 0xFFFF) else hw(data & 0xFFFF) end
    return data
end)

local function read_str(space, addr, maxlen)
    local s = ""
    for i = 0, maxlen - 1 do
        local b = space:read_u8(addr + i)
        if b == 0 then break end
        if b == 10 then s = s .. " | "
        elseif b >= 32 and b < 127 then s = s .. string.char(b) end
    end
    return s
end

local last_gen = -1
local last_snap = -999
local snap_idx = 0
local max_frames = 22000

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    -- Boot -> Backup RAM YES -> Skip Title -> Scenario -> Episode 1 (Reliable Face / Tanomoshi)
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
    if frame == 1550 then scr:snapshot(out_dir .. "/01_bram.png") end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if frame == 2900 then scr:snapshot(out_dir .. "/02_menu1.png") end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1) end
    if frame == 3590 then scr:snapshot(out_dir .. "/03_map.png") end
    if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1) end

    -- Street scene (~F8150): click Tanomoshi at (155, 94)!
    if frame >= 8300 and frame <= 8329 then btns["P1 Right"]:set_value(1) end
    if frame >= 8335 and frame <= 8344 then btns["P1 Down"]:set_value(1) end
    if frame >= 8360 and frame <= 8370 then btns["P1 C"]:set_value(1) end
    if frame >= 8400 and frame <= 8410 then btns["P1 A"]:set_value(1) end

    -- After coworkers finish (~F10200), move cursor to coworker in blue suit on the right (~x=215, y=110) and click!
    if frame >= 10300 and frame <= 10325 then btns["P1 Right"]:set_value(1) end
    if frame >= 10330 and frame <= 10338 then btns["P1 Down"]:set_value(1) end
    if frame >= 10350 and frame <= 10360 then btns["P1 C"]:set_value(1) end
    if frame >= 10400 and frame <= 10410 then btns["P1 A"]:set_value(1) end
    -- If that didn't trigger next scene, try scrolling right to find Moguro or clicking again!
    if frame >= 11500 and frame <= 11620 then btns["P1 Right"]:set_value(1) end
    if frame >= 11640 and frame <= 11650 then btns["P1 C"]:set_value(1) end
    -- Try clicking Tanomoshi again at F12500 (move left back to center & click)
    if frame >= 12500 and frame <= 12545 then btns["P1 Left"]:set_value(1) end
    if frame >= 12560 and frame <= 12570 then btns["P1 C"]:set_value(1) end

    -- Periodic C tap to advance dialogues
    if frame >= 13000 and (frame % 300 >= 10 and frame % 300 <= 16) then
        btns["P1 C"]:set_value(1)
    end

    if frame >= 1400 then
        local vis   = mem:read_u8(0xFFFFF406)
        local shown = mem:read_u8(0xFFFFF405)
        local up    = mem:read_u8(0xFFFFF407)
        if vis == 1 and up == 0 and shown ~= last_gen then
            last_gen = shown
            local txt = read_str(mem, 0xFFFFF380, 80)
            local pal = mem:read_u16(0xFFFFF40E)
            local fg  = mem:read_u8(0xFFFFF410)
            local bg  = mem:read_u8(0xFFFFF411)
            local tb  = mem:read_u16(0xFFFFF41A)
            local uc  = mem:read_u16(0xFFFFF420)
            log(string.format("[F%05d] SUB gen=%d uniq=%d pal=$%04X fg=%d bg=%d tb=$%04X [%s]: %s",
                frame, shown, uc, pal, fg, bg, tb, vdp_layout_str, txt))
            _G.pending_snap = frame + 4
        end
        if _G.pending_snap and frame >= _G.pending_snap then
            _G.pending_snap = nil
            if frame - last_snap >= 120 then
                last_snap = frame
                snap_idx = snap_idx + 1
                scr:snapshot(string.format("%s/s%03d_f%05d.png", out_dir, snap_idx, frame))
            end
        end
        if frame == 10450 or frame == 11700 or frame == 12650 or (frame >= 14000 and frame % 1500 == 0) then
            snap_idx = snap_idx + 1
            scr:snapshot(string.format("%s/s%03d_f%05d_chk.png", out_dir, snap_idx, frame))
            log(string.format("[F%05d] CHK s%03d vis=%d [%s]", frame, snap_idx, vis, vdp_layout_str))
        end
    end

    if frame >= max_frames then
        log(string.format("[F%05d] DONE (%d snaps)", frame, snap_idx))
        logf:close()
        manager.machine:exit()
    end
end)
