local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local vdp = manager.machine.devices[":gen_vdp"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

G_TAP1 = nil
local hooked = false
local prev_comm = {}
local comm_changed = {}

local function read_cstr8(space, addr)
    local s = ""
    for i = 0, 7 do
        local b = space:read_u8(addr + i)
        if b >= 32 and b < 127 then s = s .. string.char(b) else s = s .. "." end
    end
    return s
end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end

    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end

    local smem = subcpu.spaces["program"]
    if not hooked and frame > 650 and smem:read_u32(0x006000) == 0x4D454741 then
        hooked = true
        local tap_space = subcpu.spaces["opcodes"] or subcpu.spaces["program"]
        local last_f = ""
        local last_fr = -1
        G_TAP1 = tap_space:install_read_tap(0x006202, 0x006203, "sp_lookup", function(offset, data, mem_mask)
            if subcpu.state["PC"].value == 0x006202 then
                local a0 = subcpu.state["A0"].value
                local fname = read_cstr8(smem, a0)
                if fname ~= last_f or (frame - last_fr) > 2 then
                    last_f = fname
                    last_fr = frame
                    print(string.format("  [F%5d] SP_LOOKUP: '%s' (A0=%06X)", frame, fname, a0))
                end
            end
            return data
        end)
    end

    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2200 and frame <= 2208 then btns["P1 Start"]:set_value(1) end
    if frame >= 2900 and frame <= 2908 then btns["P1 Down"]:set_value(1) end
    if frame >= 2950 and frame <= 2958 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end

    -- Track Comm Status changes after F 3300 (during Prologue!)
    if frame >= 3300 then
        local mem = maincpu.spaces["program"]
        for i = 0, 7 do
            local v = mem:read_u16(0xA12020 + i*2)
            if prev_comm[i] ~= nil and prev_comm[i] ~= v then
                comm_changed[i] = (comm_changed[i] or 0) + 1
            end
            prev_comm[i] = v
        end
    end

    if frame == 5800 then
        local mem = maincpu.spaces["program"]
        print("=== SNAPSHOT AT F5800 ===")
        -- Non-zero addresses in $FFF300..$FFFCFF
        local nz_ranges = {}
        for a = 0xFFF300, 0xFFFCFF, 2 do
            if mem:read_u16(a) ~= 0 then
                table.insert(nz_ranges, string.format("%04X", a & 0xFFFF))
            end
        end
        print("  Non-zero in $FFF300..$FFFCFF (" .. #nz_ranges .. "): first=" .. (nz_ranges[1] or "none") .. " last=" .. (nz_ranges[#nz_ranges] or "none"))
        -- Comm changes
        local cc = ""
        for i = 0, 7 do
            cc = cc .. string.format("$A120%02X:%d ", 0x20 + i*2, comm_changed[i] or 0)
        end
        print("  Comm Status change counts (F3300..5800): " .. cc)
        -- VRAM 2KB block non-zero counts!
        local vram = vdp.spaces["videoram"]
        print("  VRAM 2KB block occupancy (out of 2048 bytes):")
        for blk = 0, 31 do
            local base = blk * 0x800
            local cnt = 0
            for off = 0, 0x7FE, 2 do
                if vram:read_u16(base + off) ~= 0 then cnt = cnt + 2 end
            end
            if cnt == 0 or base >= 0x8000 then
                print(string.format("    $%04X..$%04X: %4d/2048 used", base, base + 0x7FF, cnt))
            end
        end
        screen:snapshot("H:/salesman/work/snaps_prol/f05800.png")
    end
end)
