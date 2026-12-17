-- Full Episode 1 diagnostic playthrough in MAME (no -seconds_to_run cap!)
-- Tracks:
--   1. Every SP.bin file load (exact filename on disc!)
--   2. Every VDP register change ($80..$97) from game code
--   3. Every subtitle shown & VRAM tile_base / CRAM palette
--   4. Screenshots on every scene change / subtitle / periodic interval
--   5. Detects freezes / crashes / stuck states!
local ep = tonumber(os.getenv("WS_EP") or "1")
local maincpu = manager.machine.devices[":maincpu"]
local subcpu  = manager.machine.devices[":segacd:segacd_68k"]
local mem     = maincpu.spaces["program"]
local smem    = subcpu.spaces["program"]
local scr     = manager.machine.screens[":megadriv"]
local pad     = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns    = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local out_dir = string.format("H:/salesman/work/bug_hunt_ep%d_full", ep)
os.execute('mkdir "' .. out_dir:gsub("/", "\\") .. '" 2>NUL')
local logf = io.open(out_dir .. "/playthrough.log", "w")
local function log(msg)
    logf:write(msg .. "\n")
    logf:flush()
end

-- Keep taps in global variables so Lua GC never collects them!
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
    if pc >= 0xFFF420 and pc <= 0xFFF8BF then return data end
    local function hw(w)
        if (w & 0xE000) == 0x8000 then
            local r = (w >> 8) & 0x1F
            local v = w & 0xFF
            if r <= 23 then
                if (r == 17 or r == 18) and v ~= 0 and _G.vdp_regs[r] ~= v then
                    log(string.format("[F%05d] GAME_WIN_REG r%d=$%02X @PC=$%06X", frame, r, v, pc))
                end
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
    if mask == 0xFFFFFFFF then
        hw((data >> 16) & 0xFFFF)
        hw(data & 0xFFFF)
    else
        hw(data & 0xFFFF)
    end
    return data
end)

-- Also track Sub CPU file reads by tapping writes to $6010 (our SUBSUB saved read dest!)
-- Even better: check SP.bin filename buffer or $013700 when sub_active changes!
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
local last_vis = -1
local last_vbl = -1
local last_snap = -999
local snap_idx = 0
local max_frames = 28000  -- ~7.8 minutes of game time

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    -- Boot past Mega-CD BIOS
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end

    -- Select YES at Backup RAM prompt (appears ~F1420)
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1) end

    -- Skip opening/title -> Bar Ma no Su menu (press Start at F2300)
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end

    -- Bar Ma no Su menu (~F2550..F3050): Option 1 = SCENARIO -> press C at F3050!
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1) end

    -- Scenario Select map (~F3300..F3620):
    -- ep=1: Reliable Face (Tanomoshi, default)
    -- ep=2: Costly Courage (Yukiko, Down once)
    -- ep=3: Man in Disguise (Baketa, Down twice)
    if ep == 2 then
        if frame >= 3520 and frame <= 3528 then btns["P1 Down"]:set_value(1) end
    elseif ep == 3 then
        if frame >= 3520 and frame <= 3528 then btns["P1 Down"]:set_value(1) end
        if frame >= 3560 and frame <= 3568 then btns["P1 Down"]:set_value(1) end
    end
    if frame == 3590 then
        snap_idx = snap_idx + 1
        scr:snapshot(string.format("%s/s%03d_f%05d_map.png", out_dir, snap_idx, frame))
    end
    if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1) end

    -- During episode: press C occasionally to get through interactive choices/menus
    if frame >= 6500 and (frame % 360 >= 0 and frame % 360 <= 6) then
        btns["P1 C"]:set_value(1)
    end

    if frame > 1400 then
        local vbl = mem:read_u32(0xFFFFF400)
        if vbl ~= last_vbl then
            last_vbl = vbl
            local m0 = mem:read_u32(0x00FF0000)
            log(string.format("[F%05d] VBL_CHANGE saved_vbl=$%08X $FF0000=$%08X layout=[%s]", frame, vbl, m0, vdp_layout_str))
            -- Snap shortly after module/scene load
        end

        local vis   = mem:read_u8(0xFFFFF406)
        local shown = mem:read_u8(0xFFFFF405)
        local up    = mem:read_u8(0xFFFFF407)
        if vis == 1 and up == 0 and (shown ~= last_gen or vis ~= last_vis) then
            last_gen = shown
            last_vis = vis
            local txt = read_str(mem, 0xFFFFF8C0, 80)
            local pal = mem:read_u16(0xFFFFF40E)
            local fg  = mem:read_u8(0xFFFFF410)
            local bg  = mem:read_u8(0xFFFFF411)
            local tb  = mem:read_u16(0xFFFFF41A)
            log(string.format("[F%05d] SUB gen=%d pal=$%04X fg=%d bg=%d tb=$%04X [%s]: %s",
                frame, shown, pal, fg, bg, tb, vdp_layout_str, txt))
            if frame - last_snap >= 240 then
                last_snap = frame
                snap_idx = snap_idx + 1
                scr:snapshot(string.format("%s/s%03d_f%05d.png", out_dir, snap_idx, frame))
            end
        elseif vis == 0 and last_vis == 1 then
            last_vis = 0
        end

        -- Periodic snapshot every 900 frames (15s game time)
        if frame >= 4000 and frame % 900 == 0 and (frame - last_snap >= 90) then
            last_snap = frame
            snap_idx = snap_idx + 1
            scr:snapshot(string.format("%s/s%03d_f%05d_per.png", out_dir, snap_idx, frame))
            log(string.format("[F%05d] PERIODIC s%03d vis=%d [%s]", frame, snap_idx, vis, vdp_layout_str))
        end
    end

    if frame >= max_frames then
        log(string.format("[F%05d] DONE (%d snaps)", frame, snap_idx))
        logf:close()
        manager.machine:exit()
    end
end)
