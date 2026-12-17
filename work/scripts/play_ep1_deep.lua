-- Deep playthrough of Episode 1 (Reliable Face / Tanomoshi) through the Bar Scene and beyond!
-- Also verifies 02_menu1.png has ZERO stale subtitles after pressing Start during Opening!
local maincpu = manager.machine.devices[":maincpu"]
local subcpu  = manager.machine.devices[":segacd:segacd_68k"]
local mem     = maincpu.spaces["program"]
local scr     = manager.machine.screens[":megadriv"]
local pad     = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns    = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = "H:/salesman/work/bug_hunt_ep1_deep"
os.execute('mkdir "H:\\salesman\\work\\bug_hunt_ep1_deep" 2>NUL')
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
local max_frames = 36000

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    -- Boot -> Backup RAM YES -> Skip Title -> Scenario -> Episode 1
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if frame == 2900 then scr:snapshot(out_dir .. "/02_menu1_clean.png") end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1) end
    if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1) end

    -- Street scene (~F8150): click Tanomoshi -> coworkers appear -> click Tanomoshi again -> Bar Scene!
    if frame >= 8300 and frame <= 8329 then btns["P1 Right"]:set_value(1) end
    if frame >= 8335 and frame <= 8344 then btns["P1 Down"]:set_value(1) end
    if frame >= 8360 and frame <= 8370 then btns["P1 C"]:set_value(1) end
    if frame >= 10300 and frame <= 10325 then btns["P1 Right"]:set_value(1) end
    if frame >= 10350 and frame <= 10360 then btns["P1 C"]:set_value(1) end
    if frame >= 12500 and frame <= 12545 then btns["P1 Left"]:set_value(1) end
    if frame >= 12560 and frame <= 12570 then btns["P1 C"]:set_value(1) end

    -- Bar scene starts ~F17000! Cursor starts near center (170, 115).
    -- Click hostess (left: x=60, y=130), Tanomoshi (x=125, y=115), blue-suit coworker (x=190, y=125), brown-suit coworker (x=265, y=125), drinks (y=170)!
    -- Action 1 (F17500): Click blue-suit coworker right next to cursor!
    if frame >= 17500 and frame <= 17508 then btns["P1 Right"]:set_value(1) end
    if frame >= 17520 and frame <= 17528 then btns["P1 C"]:set_value(1) end
    -- Action 2 (F19500): Move left to Tanomoshi (x=125, y=115) and click!
    if frame >= 19500 and frame <= 19525 then btns["P1 Left"]:set_value(1) end
    if frame >= 19540 and frame <= 19548 then btns["P1 C"]:set_value(1) end
    -- Action 3 (F21500): Move left to Hostess (x=60, y=125) and click!
    if frame >= 21500 and frame <= 21525 then btns["P1 Left"]:set_value(1) end
    if frame >= 21540 and frame <= 21548 then btns["P1 C"]:set_value(1) end
    -- Action 4 (F24000): Move right to Brown-suit coworker (x=265, y=125) and click!
    if frame >= 24000 and frame <= 24075 then btns["P1 Right"]:set_value(1) end
    if frame >= 24090 and frame <= 24098 then btns["P1 C"]:set_value(1) end
    -- Action 5 (F26500): Move down-left to glasses / drinks / table and click!
    if frame >= 26500 and frame <= 26540 then btns["P1 Left"]:set_value(1) end
    if frame >= 26545 and frame <= 26565 then btns["P1 Down"]:set_value(1) end
    if frame >= 26575 and frame <= 26583 then btns["P1 C"]:set_value(1) end
    -- Action 6 (F29000): Click painting / wall above Tanomoshi or press B/A/C!
    if frame >= 29000 and frame <= 29035 then btns["P1 Up"]:set_value(1) end
    if frame >= 29045 and frame <= 29053 then btns["P1 C"]:set_value(1) end
    -- Action 7 (F31500): Move down to Tanomoshi & click!
    if frame >= 31500 and frame <= 31520 then btns["P1 Down"]:set_value(1) end
    if frame >= 31530 and frame <= 31538 then btns["P1 C"]:set_value(1) end
    -- Also tap C every 450 frames after F18000 to advance any menus/choices
    if frame >= 18000 and (frame % 450 >= 200 and frame % 450 <= 206) then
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
            if frame >= 16800 then
                _G.pending_snap = frame + 4
            end
        end
        if _G.pending_snap and frame >= _G.pending_snap then
            _G.pending_snap = nil
            if frame - last_snap >= 180 then
                last_snap = frame
                snap_idx = snap_idx + 1
                scr:snapshot(string.format("%s/bar_%03d_f%05d.png", out_dir, snap_idx, frame))
            end
        end
        if frame >= 17500 and frame % 2000 == 0 then
            snap_idx = snap_idx + 1
            scr:snapshot(string.format("%s/bar_%03d_f%05d_chk.png", out_dir, snap_idx, frame))
            log(string.format("[F%05d] CHK s%03d vis=%d [%s]", frame, snap_idx, vis, vdp_layout_str))
        end
    end

    if frame >= max_frames then
        log(string.format("[F%05d] DONE (%d snaps)", frame, snap_idx))
        logf:close()
        manager.machine:exit()
    end
end)
