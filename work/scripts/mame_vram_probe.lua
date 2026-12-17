-- Check which VRAM tile indices (0..2047) are actually referenced by Plane A, Plane B, and SAT
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end

local function read_vram_range(mem, start_addr, num_words)
    mem:write_u16(0xC00004, 0x8F02)
    local cmd = ((start_addr & 0x3FFF) << 16) | ((start_addr >> 14) & 3)
    mem:write_u32(0xC00004, cmd)
    local t = {}
    for i = 1, num_words do t[i] = mem:read_u16(0xC00000) end
    return t
end

local function analyze_scene(tag)
    local mem = maincpu.spaces["program"]
    local pa = read_vram_range(mem, 0xC000, 2048) -- 4KB (64x32)
    local pb = read_vram_range(mem, 0xE000, 2048) -- 4KB (64x32)
    local sat = read_vram_range(mem, 0xBC00, 320) -- 80 sprites * 4 words
    local used = {}
    for _, w in ipairs(pa) do local t = w & 0x7FF; if t > 0 then used[t] = (used[t] or 0) + 1 end end
    for _, w in ipairs(pb) do local t = w & 0x7FF; if t > 0 then used[t] = (used[t] or 0) + 1 end end
    for i = 1, 320, 4 do
        local sz = sat[i+1]
        local attr = sat[i+2]
        local t = attr & 0x7FF
        if t > 0 then
            local w = ((sz >> 10) & 3) + 1
            local h = ((sz >> 8) & 3) + 1
            for k = 0, w * h - 1 do
                used[t + k] = (used[t + k] or 0) + 1
            end
        end
    end
    -- Report contiguous free runs >= 40 tiles in [0x001..0x7FF]
    local runs = {}
    local rstart = nil
    for t = 1, 0x7FF do
        -- Exclude nametable / SAT / HS ranges: B800..CFFF (5C0..67F), E000..EFFF (700..77F)
        local reserved = (t >= 0x5C0 and t <= 0x67F) or (t >= 0x700 and t <= 0x77F)
        if (not used[t]) and (not reserved) then
            if not rstart then rstart = t end
        else
            if rstart then
                if t - rstart >= 32 then
                    runs[#runs+1] = string.format("%03X-%03X(%d)", rstart, t-1, t-rstart)
                end
                rstart = nil
            end
        end
    end
    if rstart and (0x800 - rstart >= 32) then
        runs[#runs+1] = string.format("%03X-%03X(%d)", rstart, 0x7FF, 0x800-rstart)
    end
    -- Also show used counts in 0x680..0x6FF ($D000) and 0x780..0x7FF ($F000)
    local u_d, u_f = 0, 0
    for t = 0x680, 0x6FF do if used[t] then u_d = u_d + 1 end end
    for t = 0x780, 0x7FF do if used[t] then u_f = u_f + 1 end end
    -- Peek first 8 words at $F000 and $D000
    local f0 = read_vram_range(mem, 0xF000, 8)
    print(string.format("[%s F%d] used_in_$D000=%d/128  used_in_$F000=%d/128  F000=%04X %04X %04X %04X",
        tag, frame, u_d, u_f, f0[1], f0[2], f0[3], f0[4]))
    print("  FREE TILE RUNS (>=32): " .. table.concat(runs, ", "))
end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 3620 and frame <= 3628 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame == 4820 then analyze_scene("SUNSET") end
    if frame == 5070 then analyze_scene("SHINJUKU") end
    if frame == 5560 then analyze_scene("STREET") end
    if frame == 7435 then analyze_scene("GIRL") end
end)
