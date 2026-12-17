-- Auto-boots past the Sega Mega-CD Model 1 Japanese BIOS straight into Warau Salesman,
-- then stops touching inputs completely so the player has full keyboard/gamepad control.
local frame = 0
local maincpu = manager.machine.devices[":maincpu"]
local pad = manager.machine.ioport.ports[":ctrl1:mdpad:PAD"]
local start_btn = pad.fields["P1 Start"]

emu.register_frame_done(function()
    if frame > 510 then return end
    frame = frame + 1
    if frame >= 380 and frame <= 386 then
        start_btn:set_value(1)
    elseif frame == 387 then
        start_btn:clear_value()
    elseif frame == 500 then
        -- Select CD-ROM on Mega-CD Model 1 BIOS control panel
        maincpu.spaces["program"]:write_u8(0xFFFFDF07, 0x40)
    end
end)
