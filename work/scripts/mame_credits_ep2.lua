-- Jump into Episode 2 ending (SEQ_YSOP) by redirecting SEQ_YS00 load, log loads, snapshot.
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local subcpu = manager.machine.devices[":segacd:segacd_68k"]
local mem = maincpu.spaces["program"]
local smem = subcpu.spaces["program"]
local screen = manager.machine.screens[":megadriv"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local btns = {}
for fname, field in pairs(pad.fields) do btns[fname] = field end
local out_dir = os.getenv("WS_OUT") or "H:/salesman/work/credits/ep2"
os.execute('mkdir "' .. out_dir:gsub("/", "\\") .. '" 2>NUL')
local logf = io.open(out_dir .. "/log.txt", "w")
local function log(s) logf:write(s .. "\n"); logf:flush(); print(s) end
local MAXF = tonumber(os.getenv("WS_MAXF") or "20000")
local SNAP = tonumber(os.getenv("WS_SNAP") or "60")
local started = -1
local jumped = false

function split_csv(x) local t = {} for p in string.gmatch(x, "[^,]+") do t[#t + 1] = p end return t end
G_TAP = smem:install_read_tap(0x005F3A, 0x005F3B, "trace_load", function(offset, data, mask)
    local a0 = subcpu.state["A0"].value
    local a1 = subcpu.state["A1"].value
    local s = ""
    for i = 0, 11 do
        local b = smem:read_u8(a0 + i)
        if b == 0 then break end
        if b >= 32 and b < 127 then s = s .. string.char(b) end
    end
    -- WS_REDIR: comma list of FROMNAME=TONAME (8-char names, each one-shot; '*' in FROM = any char)
    REDIR_DONE = REDIR_DONE or {}
    for i, r in ipairs(split_csv(os.getenv("WS_REDIR") or "")) do
        local eq = r:find("=", 1, true)
        local from, to = r:sub(1, eq - 1), r:sub(eq + 1)
        local ok = not REDIR_DONE[i]
        for k = 1, #from do
            local c = from:sub(k, k)
            if c ~= "*" and c ~= s:sub(k, k) then ok = false end
        end
        if ok then
            for k = 1, #to do smem:write_u8(a0 + k - 1, string.byte(to, k)) end
            if #to > 8 then smem:write_u8(a0 + #to, 0) end   -- full file name: terminate it
            log(string.format("F %5d REDIR %s -> %s", frame, s, to))
            s = to; REDIR_DONE[i] = true
            break
        end
    end
    if os.getenv("WS_EP") == "1" and s:sub(1, 8) == "WARASE0." then
        smem:write_u8(a0 + 6, string.byte("2")); s = "WARASE2(redir)"
    end
    if #s >= 3 then
        log(string.format("F%6d LOAD '%s' -> $%06X", frame, s, a1))
        if s == "SEQ_YSOP.SEQ" and started < 0 then started = frame end
    end
    return data
end)

local function rd(a, n) local s = "" for i = 0, n - 1 do s = s .. string.char(mem:read_u8(a + i)) end return s end
VDP = nil
if tonumber(os.getenv("WS_VDUMP_EVERY") or "0") > 0 then
    VDP = dofile("H:/salesman/work/scripts/vdp_shadow.lua"); VDP.install(mem)
end
local function wr(a, s) for i = 1, #s do mem:write_u8(a + i - 1, s:byte(i)) end end

emu.register_frame_done(function()
    frame = frame + 1
    for _, f in pairs(btns) do f:clear_value() end
    if frame >= 380 and frame <= 386 then btns["P1 Start"]:set_value(1) end
    if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
    if frame >= 1580 and frame <= 1590 then btns["P1 Left"]:set_value(1) end
    if frame >= 1620 and frame <= 1630 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame >= 2300 and frame <= 2308 then btns["P1 Start"]:set_value(1) end
    if os.getenv("WS_PROLOGUE") and frame >= 2980 and frame <= 2988 then btns["P1 Down"]:set_value(1) end
    if frame >= 3050 and frame <= 3058 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if os.getenv("WS_EP") ~= "1" and frame >= 3520 and frame <= 3528 then btns["P1 " .. (os.getenv("WS_KEY1") or "Down")]:set_value(1) end
    if os.getenv("WS_EP") == "3" and frame >= 3560 and frame <= 3568 then btns["P1 " .. (os.getenv("WS_KEY2") or "Down")]:set_value(1) end
    local pe = tonumber(os.getenv("WS_PRESS_EVERY") or "0")
    if pe > 0 and frame > 4000 and frame % pe < 6 then btns["P1 C"]:set_value(1) end
    if frame >= tonumber(os.getenv("WS_SELF") or "3620") and frame <= tonumber(os.getenv("WS_SELF") or "3620") + 8 then btns["P1 C"]:set_value(1); btns["%p C"]:set_value(1) end
    if frame % SNAP == 0 and frame > 3600 then
        screen:snapshot(string.format("%s/f%06d.png", out_dir, frame))
    end
    local dumpf = tonumber(os.getenv("WS_DUMPF") or "-1")
    if frame == dumpf then
        local f = io.open(out_dir .. "/mainram.bin", "wb")
        for a = 0xFF0000, 0xFFFFFF do f:write(string.char(mem:read_u8(a))) end
        f:close(); log("dumped main RAM")
    end
    local vev = tonumber(os.getenv("WS_VDUMP_EVERY") or "0")
    local vfrom = tonumber(os.getenv("WS_VDUMP_FROM") or "0")
    if vev > 0 and frame >= vfrom and frame % vev == 0 then
        VDP.dump(string.format("%s/vram%06d.bin", out_dir, frame))
        screen:snapshot(string.format("%s/v%06d.png", out_dir, frame))
    end
    if frame >= MAXF then log("done"); manager.machine:exit() end
end)
