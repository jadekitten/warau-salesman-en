-- Shadow Mega Drive VDP state from main-CPU port writes (VRAM/CRAM/VSRAM, regs, DMA).
local M = {}
local mem
local vram, cram, vsram, regs = {}, {}, {}, {}
for i = 0, 0xFFFF do vram[i] = 0 end
for i = 0, 127 do cram[i] = 0; vsram[i] = 0 end
for i = 0, 31 do regs[i] = 0 end
local pending, first, code, addr, fillpend = false, 0, 0, 0, false

local function wword(w)
  local t = code & 0xF
  if t == 1 then
    local a = addr & 0xFFFE
    if addr & 1 == 1 then w = ((w & 0xFF) << 8) | (w >> 8) end
    vram[a] = w >> 8; vram[a + 1] = w & 0xFF
  elseif t == 3 then cram[(addr >> 1) & 63] = w
  elseif t == 5 then vsram[(addr >> 1) & 63] = w end
  addr = (addr + regs[15]) & 0xFFFF
end

local function dolen() local l = regs[19] | (regs[20] << 8); if l == 0 then l = 0x10000 end; return l end

local function ctrl(w)
  if not pending then
    if (w & 0xC000) == 0x8000 then regs[(w >> 8) & 0x1F] = w & 0xFF; return end
    first = w; pending = true
    code = (code & 0x3C) | (w >> 14); addr = (addr & 0xC000) | (w & 0x3FFF)
    return
  end
  pending = false
  code = ((first >> 14) & 3) | ((w >> 2) & 0x3C)
  addr = (first & 0x3FFF) | ((w & 3) << 14)
  if (code & 0x20) ~= 0 and (regs[1] & 0x10) ~= 0 then
    local mode = regs[23] >> 6
    if mode < 2 then
      local src = ((regs[21] | (regs[22] << 8) | ((regs[23] & 0x7F) << 16)) << 1)
      local len = dolen()
      local wram = (src >= 0x200000 and src < 0x240000)
      if wram then src = src - 2 end
      for i = 1, len do wword(mem:read_u16(src)); src = (src + 2) & 0xFFFFFF end
    elseif mode == 2 then fillpend = true
    else
      local src = regs[21] | (regs[22] << 8)
      for i = 1, dolen() do vram[addr] = vram[src]; src = (src + 1) & 0xFFFF; addr = (addr + regs[15]) & 0xFFFF end
    end
  end
end

local function data(w)
  pending = false
  if fillpend then
    fillpend = false
    wword(w)
    for i = 1, dolen() do vram[addr ~ 1] = w >> 8; addr = (addr + regs[15]) & 0xFFFF end
    return
  end
  wword(w)
end

function M.install(space)
  mem = space
  M.tap = space:install_write_tap(0xC00000, 0xC00007, "vdpshadow", function(offset, d, mask)
    local o = offset & 7
    if mask == 0xFFFFFFFF then
      -- 32-bit view (unlikely on 68000); split
      if o < 4 then data(d >> 16); data(d & 0xFFFF) else ctrl(d >> 16); ctrl(d & 0xFFFF) end
      return
    end
    if o < 4 then data(d & 0xFFFF) else ctrl(d & 0xFFFF) end
  end)
end

function M.dump(path)
  local f = io.open(path, "wb")
  local t = {}
  for i = 0, 0xFFFF do t[#t + 1] = string.char(vram[i]) end
  for i = 0, 63 do t[#t + 1] = string.char(cram[i] >> 8, cram[i] & 0xFF) end
  for i = 0, 63 do t[#t + 1] = string.char(vsram[i] >> 8, vsram[i] & 0xFF) end
  for i = 0, 31 do t[#t + 1] = string.char(regs[i]) end
  f:write(table.concat(t)); f:close()
end
return M
