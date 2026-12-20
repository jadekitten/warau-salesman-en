local f=io.open("H:/salesman/work/credits/probe.txt","w")
local ok,err=pcall(function()
  local it=manager.machine.items
  f:write("type "..type(it).."\n")
  local n=0
  for k,v in pairs(it) do n=n+1; if tostring(k):lower():find("vram") or tostring(k):find("vdp") then f:write(tostring(k).." = "..tostring(v).."\n") end end
  f:write("total "..n.."\n")
end)
f:write("ok "..tostring(ok).." "..tostring(err).."\n")
f:close(); manager.machine:exit()
