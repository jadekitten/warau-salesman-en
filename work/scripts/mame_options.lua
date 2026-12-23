-- Reach the in-game options screen (TN_OPTx) and take snapshots + shadow VDP dumps.
-- WS_EPK: keys on the scenario map before C, e.g. "" (default pick), "Left", "Right,Down"
-- WS_SEQ: comma list frame:button, WS_DUMP: comma list of frames to snapshot+dump, WS_MAXF, WS_OUT
local frame = 0
local mc = manager.machine.devices[":maincpu"]; local sc = manager.machine.devices[":segacd:segacd_68k"]
local mem = mc.spaces["program"]; local smem = sc.spaces["program"]
local screen = manager.machine.screens[":megadriv"]
local btns = {}
for n, f in pairs(manager.machine.ioport.ports[":ctrl1:mdpad:PAD"].fields) do btns[n] = f end
local out = os.getenv("WS_OUT"); os.execute('mkdir "' .. out:gsub("/", "\\") .. '" 2>NUL')
local lf = io.open(out .. "/log.txt", "w")
local function log(s) lf:write(s .. "\n"); lf:flush() end
for n in pairs(btns) do log("button " .. n) end
VDP = dofile("H:/salesman/work/scripts/vdp_shadow.lua"); VDP.install(mem)
TAP = smem:install_read_tap(0x5F3A, 0x5F3B, "ld", function(o, d, m)
  local a0 = sc.state["A0"].value; local s = ""
  for i = 0, 11 do local b = smem:read_u8(a0 + i); if b == 0 then break end; if b >= 32 and b < 127 then s = s .. string.char(b) end end
  if #s >= 3 then log(string.format("F%6d LOAD %s -> $%06X", frame, s, sc.state["A1"].value)) end
  return d end)
local press = {}
local function add(f, b) press[#press + 1] = {f, b} end
add(380, "Start"); add(1580, "Left"); add(1620, "C"); add(2300, "Start"); add(3050, "C")
local f0 = 3520
for k in string.gmatch(os.getenv("WS_EPK") or "", "[^,]+") do add(f0, k); f0 = f0 + 40 end
add(f0 + 40, "C")
for f, b in string.gmatch(os.getenv("WS_SEQ") or "", "(%d+):(%a+)") do add(tonumber(f), b) end
local dumps = {}
for f in string.gmatch(os.getenv("WS_DUMP") or "", "%d+") do dumps[tonumber(f)] = true end
local every = tonumber(os.getenv("WS_SNAP") or "0")
local maxf = tonumber(os.getenv("WS_MAXF") or "8000")
emu.register_frame_done(function()
  frame = frame + 1
  for _, f in pairs(btns) do f:clear_value() end
  if frame == 500 then mem:write_u8(0xFFFFDF07, 0x40) end
  for _, p in ipairs(press) do if frame >= p[1] and frame <= p[1] + 8 then
    for n, f in pairs(btns) do if n == "P1 " .. p[2] or n == "%p " .. p[2] then f:set_value(1) end end end end
  if dumps[frame] or (every > 0 and frame > 3400 and frame % every == 0) then screen:snapshot(string.format("%s/f%06d.png", out, frame)) end
  if dumps[frame] then VDP.dump(string.format("%s/v%06d.bin", out, frame))
    local f = io.open(string.format("%s/ram%06d.bin", out, frame), "wb"); for a = 0xFF0000, 0xFFFFFF do f:write(string.char(mem:read_u8(a))) end; f:close() end
  if frame >= maxf then manager.machine:exit() end
end)
