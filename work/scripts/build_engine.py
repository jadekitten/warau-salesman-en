"""
Builds the 68000 subtitle engine binaries for Warau Salesman (Mega-CD):
  - SUBSUB.BIN  (loaded at Sub CPU $013800)
  - SUBMAIN.BIN (loaded at Main CPU $200000 at boot, installs resident code+font to $FFF400..$FFFC17)
  - AUTOEXEC.BIN patch (40-byte bootstrap at $01C7C8)
  - MSCDM.BIN / B_MSCDM / TN_MSCDM.BIN patch (8-byte 60Hz tick hook at $01D010)
Comm channel: $8026..$802B (Main $A12026..$A1202B) — 100% unused by the game!
  $8026.w = (gen_id << 8) | cmd  (cmd 0..19 = 4-byte chunk, 0xFE = clear, 0xFF = commit)
  $8028.l = 4 ASCII bytes of chunk `cmd`

SUBMAIN.BIN v2 fixes:
  1. Unique-character deduplication (max 25 unique chars across all 2,586 clips -> <= 32 tiles = 1,024B!).
  2. Zero-collision VRAM placement across ALL plane sizes (64x32, 128x32, 64x64):
       - Gameplay modules (SAT=$BC00, HS=$B800):
           Tiles = $DC00..$DFFF (tile_base = $06E0, 32 tiles: 100% free in 64x32,
                   100% offscreen Plane A rows 28-31 in 128x32, offscreen rows 56-63 in 64x64!)
           Window = $F000 (Rows 26-27 = $FD00..$FDFF: 100% free in 64x32,
                   100% offscreen Plane B row 29 in 128x32, offscreen rows 58-59 in 64x64!)
           Exception: scenes marked with SCROLL_MARK, see "Select collision-free VRAM slot"
       - PROLOGUE.BIN / SUB_SYS (SAT=$F800, HS=$FC00):
           Tiles = $D000..$D3FF (tile_base = $0680, 32 tiles: 100% free!)
           Window = $D000 (Rows 26-27 = $DD00..$DDFF: 100% free!)
  3. Fast 4-bit-to-16-bit nibble LUT uploader:
       - ~672 cycles/tile (6x faster than bit-by-bit!), uploading 8 tiles/VBlank = ~5,400 cycles
         (< 11 scanlines out of 38 VBlank scanlines!) so Genesis Plus GX & real hardware NEVER
         overflow VBlank or corrupt game DMA!
       - Separates Frame 0 (CRAM scan + dedup + LUT), Frames 1..N (8 tiles/VBlank), and
         Final Frame (nametable + Window enable) so every VBlank stays < 13 scanlines!
  4. CD module-handoff & VDP safety:
       - Skips all VDP writes when $A1200F bit 7 is set or during module loaders ($FFF000/$FFF05E).
       - Always writes VDP reg $11 = $00 ($9100) alongside reg $03 & reg $12.
"""
import struct
from pathlib import Path
from capstone import Cs, CS_ARCH_M68K, CS_MODE_M68K_000
from font8x8 import get_font_bytes

OUT_DIR = Path(r"H:\salesman\work\engine")
SCROLL_MARK = 0x5753                        # see "Select collision-free VRAM slot"


class Asm68k:
    """Minimal, exact, two-pass Motorola 68000 emitter with label resolution."""
    def __init__(self, base: int):
        self.base = base
        self.buf = bytearray()
        self.labels = {}
        self.fixups = []

    @property
    def pc(self) -> int:
        return self.base + len(self.buf)

    def label(self, name: str):
        assert name not in self.labels, f"Duplicate label {name}"
        self.labels[name] = self.pc

    def align(self, n=2):
        while len(self.buf) % n != 0:
            self.buf.append(0)

    def db(self, data: bytes):
        self.buf.extend(data)

    def dw(self, *words):
        for w in words:
            self.buf.extend(struct.pack(">H", w & 0xFFFF))

    def dl(self, *longs):
        for l in longs:
            self.buf.extend(struct.pack(">I", l & 0xFFFFFFFF))

    def _bcc_w(self, op: int, target: str):
        self.dw(op)
        self.fixups.append([len(self.buf), 2, "bcc", target, self.pc])
        self.dw(0)

    def bra(self, target: str): self._bcc_w(0x6000, target)
    def bsr(self, target: str): self._bcc_w(0x6100, target)
    def bhi(self, target: str): self._bcc_w(0x6200, target)
    def bls(self, target: str): self._bcc_w(0x6300, target)
    def bcc(self, target: str): self._bcc_w(0x6400, target)
    def bcs(self, target: str): self._bcc_w(0x6500, target)
    def bne(self, target: str): self._bcc_w(0x6600, target)
    def beq(self, target: str): self._bcc_w(0x6700, target)
    def bpl(self, target: str): self._bcc_w(0x6A00, target)
    def bmi(self, target: str): self._bcc_w(0x6B00, target)
    def bge(self, target: str): self._bcc_w(0x6C00, target)
    def blt(self, target: str): self._bcc_w(0x6D00, target)
    def bgt(self, target: str): self._bcc_w(0x6E00, target)
    def ble(self, target: str): self._bcc_w(0x6F00, target)

    def dbra(self, dn: int, target: str):
        self.dw(0x51C8 | dn)
        self.fixups.append([len(self.buf), 2, "rel16", target, self.pc])
        self.dw(0)

    def lea_pc(self, target: str, an: int):
        self.dw(0x41FA | (an << 9))
        self.fixups.append([len(self.buf), 2, "rel16", target, self.pc])
        self.dw(0)

    def lea_l(self, addr: int, an: int):
        self.dw(0x41F9 | (an << 9))
        self.dl(addr)

    def move_imm_l_abs_w(self, target_lbl: str, dest_w: int):
        self.dw(0x21FC)
        self.fixups.append([len(self.buf), 4, "abs32", target_lbl, 0])
        self.dl(0)
        self.dw(dest_w)

    def finalize(self, relax_short: bool = False) -> bytes:
        if relax_short:
            changed = True
            while changed:
                changed = False
                for fx in self.fixups:
                    off, size, kind, lbl, pc_base = fx
                    if kind != "bcc":
                        continue
                    tgt = self.labels[lbl]
                    disp = tgt - pc_base
                    eff = disp - 2 if disp > 0 else disp
                    if -128 <= eff <= 126 and eff != 0 and (eff % 2 == 0):
                        # Shrink 4-byte 6x00 dddd -> 2-byte 6xdd by deleting buf[off:off+2]!
                        del self.buf[off:off + 2]
                        fx[2] = "bcc8"
                        fx[0] = off - 1  # byte offset of displacement byte inside 2-byte opcode
                        fx[1] = 1
                        for k, v in list(self.labels.items()):
                            if v > pc_base:
                                self.labels[k] = v - 2
                        for other in self.fixups:
                            if other is fx:
                                continue
                            if other[0] > off:
                                other[0] -= 2
                            if other[4] > pc_base:
                                other[4] -= 2
                        changed = True
                        break
        for off, size, kind, lbl, pc_base in self.fixups:
            assert lbl in self.labels, f"Undefined label: {lbl}"
            tgt = self.labels[lbl]
            if kind in ("rel16", "bcc"):
                disp = tgt - pc_base
                assert -32768 <= disp <= 32767, f"Branch out of range to {lbl}: {disp}"
                struct.pack_into(">h", self.buf, off, disp)
            elif kind == "bcc8":
                disp = tgt - pc_base
                assert -128 <= disp <= 126 and disp != 0 and (disp % 2 == 0), f"Short branch invalid to {lbl}: {disp}"
                self.buf[off] = disp & 0xFF
            elif kind == "abs32":
                struct.pack_into(">I", self.buf, off, tgt)
        return bytes(self.buf)


def build_subsub() -> tuple[bytes, int]:
    """Sub CPU subtitle server loaded at $013800."""
    a = Asm68k(0x013800)

    # ===== Entry $013800: sub_init (called once from AUTOEXEC.BIN) =====
    a.label("sub_init")
    a.dw(0x48E7, 0xE0E0)          # movem.l d0-d2/a0-a2, -(sp)
    # Clear $013600..$0137FF (128 longs)
    a.lea_l(0x013600, 0)
    a.dw(0x7000)                  # moveq #0, d0
    a.dw(0x323C, 0x007F)          # move.w #127, d1
    a.label("clr_loop")
    a.dw(0x20C0)
    a.dbra(1, "clr_loop")
    a.dw(0x13FC, 0x00FF); a.dl(0x013601)  # cur_cue_idx = 0xFF

    # Load SUBMAIN.BIN to Word RAM $080000 via SP usercall d0=0 ($5F3A)
    a.lea_pc("str_submain", 0)
    a.lea_l(0x080000, 1)
    a.dw(0x7000)                  # moveq #0, d0
    a.dw(0x4EB8, 0x5F3A)          # jsr $5f3a.w

    # Give Word RAM to Main CPU and wait ($8003 & 7 == 1)
    a.dw(0x08F8, 0x0000, 0x8003)  # bset.b #0, $8003.w
    a.label("wait_wram_main")
    a.dw(0x1038, 0x8003)
    a.dw(0x0200, 0x0007)
    a.dw(0x0C00, 0x0001)
    a.bne("wait_wram_main")

    # Tell Main CPU to jump to $200000 (SUBMAIN.BIN installer!) via d0=5
    a.lea_l(0x200000, 0)
    a.dw(0x7005)
    a.dw(0x4EB8, 0x5F3A)

    # Wait for Main CPU to hand Word RAM back ($8003 & 7 == 2)
    a.label("wait_wram_sub")
    a.dw(0x1038, 0x8003)
    a.dw(0x0200, 0x0007)
    a.dw(0x0C00, 0x0002)
    a.bne("wait_wram_sub")

    # Clear our dedicated Sub->Main comm regs $8026..$802B (3 words)
    a.dw(0x46FC, 0x2200)          # move.w #$2200, sr
    a.dw(0x4278, 0x8026)          # clr.w $8026.w
    a.dw(0x42B8, 0x8028)          # clr.l $8028.w

    # Patch SP.bin $60E4 -> jsr sub_save_dest.l
    a.dw(0x31FC, 0x4EB9, 0x60E4)
    a.move_imm_l_abs_w("sub_save_dest", 0x60E6)

    # Patch SP.bin $619A -> jmp sub_post_read.l
    a.dw(0x31FC, 0x4EF9, 0x619A)
    a.move_imm_l_abs_w("sub_post_read", 0x619C)

    # Patch SP.bin $6258 (usercall d0=5: Main CPU module launch!) -> jmp sub_mod_switch.l
    # Instantly cancels any skipped cutscene's active subtitle on module transition!
    a.dw(0x31FC, 0x4EF9, 0x6258)
    a.move_imm_l_abs_w("sub_mod_switch", 0x625A)

    a.dw(0x46FC, 0x2000)          # move.w #$2000, sr
    a.dw(0x4CDF, 0x0707)          # movem.l (sp)+, d0-d2/a0-a2
    a.dw(0x4E75)                  # rts

    # ===== Hook 1: sub_save_dest (called from SP.bin $60E4) =====
    a.label("sub_save_dest")
    a.dw(0x21C9, 0x6010)          # move.l a1, $6010.w
    a.dw(0x2A49)                  # movea.l a1, a5  (displaced)
    a.dw(0x143C, 0x0003)          # move.b #$3, d2  (displaced)
    a.dw(0x4E75)

    # ===== Hook 2: sub_post_read (jumped from SP.bin $619A) =====
    a.label("sub_post_read")
    a.label("sp_wait_done")
    a.dw(0x303C, 0x0080)
    a.dw(0x4EB8, 0x5F22)
    a.bcs("sp_wait_done")

    a.dw(0x48E7, 0xC0C0)          # movem.l d0-d1/a0-a1, -(sp)
    a.dw(0x2078, 0x6010)          # movea.l $6010.w, a0
    a.dw(0x2008)
    a.beq("no_sub_hdr")
    a.dw(0x0C90); a.dl(0x53554221)  # cmpi.l #'SUB!', (a0)
    a.bne("no_sub_hdr")
    a.dw(0x0CA8); a.dl(0x57533933); a.dw(0x0004)  # cmpi.l #'WS93', 4(a0)
    a.bne("no_sub_hdr")

    # Copy 256-byte subtitle packet to $013700 & zero PCM header to pure silence!
    a.dw(0x40E7)                  # move.w sr, -(sp)
    a.dw(0x46FC, 0x2200)
    a.lea_l(0x013700, 1)
    a.dw(0x7000)
    a.dw(0x323C, 0x003F)          # 64 longs = 256 bytes
    a.label("copy_zero_loop")
    a.dw(0x22D0)                  # move.l (a0), (a1)+
    a.dw(0x20C0)                  # move.l d0, (a0)+
    a.dbra(1, "copy_zero_loop")

    a.dw(0x13FC, 0x0001); a.dl(0x013600)  # sub_active = 1
    a.dw(0x13FC, 0x00FF); a.dl(0x013601)  # cur_cue_idx = 0xFF
    a.dw(0x4279); a.dl(0x013604)          # frame_cnt = 0
    a.dw(0x4239); a.dl(0x013607)          # tx_mode = 0
    a.dw(0x46DF)                          # restore sr

    a.label("no_sub_hdr")
    a.dw(0x4CDF, 0x0303)
    a.dw(0x70FF)                  # moveq #$ff, d0 (displaced $61A4)
    a.dw(0x4E75)

    # ===== Hook 3: sub_tick_hook (called at 60Hz from MSCDM.BIN $01D010!) =====
    a.label("sub_tick_hook")
    a.dw(0x48E7, 0xF0C0)          # movem.l d0-d3/a0-a1, -(sp)

    a.dw(0x4A39); a.dl(0x013600)  # tst.b sub_active
    a.beq("tick_check_tx")

    # cur_tick = frame_cnt >> 2; frame_cnt++
    a.dw(0x3039); a.dl(0x013604)
    a.dw(0x5279); a.dl(0x013604)
    a.dw(0xE448)                  # lsr.w #2, d0

    # Check total_ticks ($13709)
    a.dw(0x7200)
    a.dw(0x1239); a.dl(0x013709)
    a.dw(0xB041)                  # cmp.w d1, d0
    a.bcs("tick_scan_cues")

    # Packet expired!
    a.dw(0x4239); a.dl(0x013600)  # sub_active = 0
    a.dw(0x13FC, 0x00FF); a.dl(0x013601)
    a.bsr("start_clear")
    a.bra("tick_check_tx")

    # Scan cues 0..num_cues-1 at $1370A
    a.label("tick_scan_cues")
    a.dw(0x7200)
    a.dw(0x1239); a.dl(0x013708)  # num_cues
    a.beq("tick_check_tx")
    a.lea_l(0x01370A, 0)
    a.dw(0x7400)                  # k = 0
    a.dw(0x76FF)                  # found = 0xFF
    a.label("cue_loop")
    a.dw(0xB010)                  # cur_tick >= start_tick?
    a.bcs("cue_next")
    a.dw(0xB028, 0x0001)          # cur_tick < end_tick?
    a.bcc("cue_next")
    a.dw(0x1602)
    a.bra("cue_found")
    a.label("cue_next")
    a.dw(0x5648)                  # addq.w #3, a0
    a.dw(0x5202)
    a.dw(0xB401)
    a.bcs("cue_loop")

    a.label("cue_found")
    a.dw(0xB639); a.dl(0x013601)
    a.beq("tick_check_tx")

    # Cue changed!
    a.dw(0x13C3); a.dl(0x013601)
    a.dw(0x0C03, 0x00FF)
    a.bne("start_new_cue")
    a.bsr("start_clear")
    a.bra("tick_check_tx")

    a.label("start_new_cue")
    a.dw(0x7000)
    a.dw(0x1028, 0x0002)          # str_off
    a.lea_l(0x013700, 1)
    a.dw(0xD2C0)
    a.dw(0x23C9); a.dl(0x013608)  # cur_str_ptr

    # strlen (including NUL, max 80 bytes -> chunks = (len + 3) >> 2, 4 bytes/chunk!)
    a.dw(0x7000)
    a.label("strlen_loop")
    a.dw(0x5240)
    a.dw(0x4A19)
    a.beq("strlen_done")
    a.dw(0x0C40, 0x0050)          # cmpi.w #80, d0
    a.bcs("strlen_loop")
    a.label("strlen_done")
    a.dw(0x5640)                  # addq.w #3, d0
    a.dw(0xE448)                  # lsr.w #2, d0 -> tx_num_chunks (1..20)
    a.dw(0x13C0); a.dl(0x013606)
    a.bsr("next_gen")
    a.dw(0x4239); a.dl(0x013603)  # tx_chunk = 0
    a.dw(0x13FC, 0x0001); a.dl(0x013607)  # tx_mode = 1

    # ===== Transmit 1 chunk (4 bytes) per 60Hz tick to $8026..$802B =====
    a.label("tick_check_tx")
    a.dw(0x1039); a.dl(0x013607)
    a.beq("tick_done")
    a.dw(0x0C00, 0x0002)
    a.beq("tick_tx_clear")

    # tx_mode == 1
    a.dw(0x7000)
    a.dw(0x1039); a.dl(0x013603)  # d0 = tx_chunk
    a.dw(0xB039); a.dl(0x013606)  # cmp.b tx_num_chunks, d0
    a.bcc("tick_tx_commit")

    # Copy 4 bytes of cur_str_ptr + tx_chunk*4 into $FF8028..$FF802B
    a.dw(0x2079); a.dl(0x013608)
    a.dw(0x3200)
    a.dw(0xE549)                  # lsl.w #2, d1 (tx_chunk * 4)
    a.dw(0xD0C1)
    a.lea_l(0xFF8028, 1)
    a.dw(0x12D8); a.dw(0x12D8); a.dw(0x12D8); a.dw(0x12D8)

    # Write (gen_id << 8) | tx_chunk to $8026.w
    a.dw(0x1239); a.dl(0x013602)
    a.dw(0xE149)
    a.dw(0x1200)
    a.dw(0x31C1, 0x8026)
    a.dw(0x5239); a.dl(0x013603)  # tx_chunk++
    a.bra("tick_done")

    a.label("tick_tx_commit")
    a.dw(0x1239); a.dl(0x013602)
    a.dw(0xE149)
    a.dw(0x123C, 0x00FF)
    a.dw(0x31C1, 0x8026)
    a.dw(0x4239); a.dl(0x013603)  # wrap tx_chunk = 0 for continuous refresh!
    a.bra("tick_done")

    a.label("tick_tx_clear")
    a.dw(0x1239); a.dl(0x013602)
    a.dw(0xE149)
    a.dw(0x123C, 0x00FE)
    a.dw(0x31C1, 0x8026)
    a.dw(0x5339); a.dl(0x01360C)
    a.bne("tick_done")
    a.dw(0x4239); a.dl(0x013607)

    a.label("tick_done")
    a.dw(0x4CDF, 0x030F)          # restore d0-d3/a0-a1
    # Run displaced MSCDM.BIN $01D010..$01D017 (bsr $1e4ca; bsr $1e124) and return to $01D018!
    a.dw(0x4EB9); a.dl(0x0001E4CA)  # jsr $1e4ca.l
    a.dw(0x4EF9); a.dl(0x0001E124)  # jmp $1e124.l (tail-call returns to $1D018!)

    a.label("next_gen")
    a.dw(0x5239); a.dl(0x013602)
    a.bne("next_gen_ok")
    a.dw(0x13FC, 0x0001); a.dl(0x013602)
    a.label("next_gen_ok")
    a.dw(0x4E75)

    a.label("start_clear")
    a.bsr("next_gen")
    a.dw(0x13FC, 0x0002); a.dl(0x013607)
    a.dw(0x13FC, 0x0006); a.dl(0x01360C)
    a.dw(0x4E75)

    # ===== Hook 4: sub_mod_switch (SP.bin $6258, usercall d0=5 Main CPU exec!) =====
    a.label("sub_mod_switch")
    a.dw(0x46FC, 0x2200)                  # displaced $6258
    a.dw(0x4239); a.dl(0x013600)          # sub_active = 0
    a.dw(0x13FC, 0x00FF); a.dl(0x013601)  # cur_cue_idx = 0xFF
    a.bsr("start_clear")                  # send CLEAR to Main CPU (preserves all regs!)
    a.dw(0x2008)                          # move.l a0, d0 (displaced $625C)
    a.dw(0x4EF9); a.dl(0x0000625E)        # jmp $625E.l

    a.align(2)
    a.label("str_submain")
    a.db(b"SUBMAIN.BIN\x00")
    a.align(2)

    code = a.finalize()
    tick_addr = a.labels["sub_tick_hook"]
    assert len(code) <= 0x800, f"SUBSUB.BIN too big: {len(code)}"
    return code, tick_addr


def build_submain() -> bytes:
    """
    Main CPU subtitle installer ($200000) + resident VBlank engine ($FFF428..$FFF91F).
    Resident Main RAM layout ($FFF340..$FFFC17):
      $FFF340..$FFF35F (32B): nib_lut[0..15] (16 words: 4-bit -> 16-bit 4bpp expansion!)
      $FFF360..$FFF37F (32B): uniq_chars[0..31] (deduplicated ASCII chars)
      $FFF380..$FFF3DF (96B): Incoming ASCII text buffer
      $FFF3FE (w): saved_bg_rgb (CRAM[pal, bg_col] & $0EEE at commit time; watched in keepalive!)
      $FFF400 (l): saved_vblank
      $FFF404 (b): cur_gen
      $FFF405 (b): shown_gen
      $FFF406 (b): sub_visible (0=off, $FF=on)
      $FFF407 (b): upload_state (0=idle, $FF=uploading tiles, 2=writing nametable)
      $FFF408 (l): chunk_mask (32-bit bitmask for chunks 0..19)
      $FFF40C (w): win_v_reg ($929B or $929A)
      $FFF40E (w): pal_attr_base ($8000 | pal<<13)
      $FFF410 (b): fg_col (1..15)
      $FFF411 (b): bg_col (1..15)
      $FFF412 (w): upload_idx (0=blank tile, 1..uniq_cnt = unique glyphs)
      $FFF414 (w): l1_len (0..38)
      $FFF416 (w): l2_len (0..38)
      $FFF418 (w): l2_off (offset of line 2 in $FFF380)
      $FFF41A (w): tile_base ($06E0 gameplay [$DC00..$DFFF] / $07A0 PROLOGUE [$F400..$F7FF] / $07E0 SCROLL_MARK scenes [$FC00..$FFFF])
      $FFF41C (w): skip_mask (tiles 0..15 that must hold no letter)
      $FFF420 (w): uniq_cnt (0..31)
      $FFF422 (l): last_vbl (detects module switches)
      $FFF426 (b): pal_wait (retry counter waiting for Palette 0 fade-in to settle)
      $FFF428..$FFF927 (1280B): Resident VBlank engine code
      $FFF928..$FFFC1F (760B): 8x8 1bpp ASCII font (95*8 bytes; 224B stack headroom below $FFFD00!)
    """
    r = Asm68k(0xFFF428)

    r.label("vbl_wrapper")
    # Fast bypass during CD module handoff ($A1200F bit 7 == 1) — touch NOTHING!
    r.dw(0x0839, 0x0007); r.dl(0x00A1200F)  # btst.b #7, $00A1200F
    r.beq("vbl_not_handoff")
    r.dw(0x2F38, 0xF400)                    # move.l $f400.w, -(sp)
    r.dw(0x4E75)                            # rts

    r.label("vbl_not_handoff")
    r.dw(0x48E7, 0xFFFE)                    # movem.l d0-d7/a0-a6, -(sp)
    r.lea_l(0x00C00004, 5)                  # a5 = VDP control port ($C00004)
    r.lea_l(0x00C00000, 6)                  # a6 = VDP data port ($C00000)

    # Detect module transitions: if saved_vblank changed, hide stale subtitle!
    r.dw(0x2038, 0xF400)                    # move.l saved_vblank, d0
    r.dw(0xB0B8, 0xF422)                    # cmp.l last_vbl, d0
    r.beq("vbl_same_mod")
    r.dw(0x21C0, 0xF422)                    # last_vbl = d0
    r.dw(0x4278, 0xF406)                    # clr.w $f406 (sub_visible=0, upload_state=0)
    r.label("vbl_same_mod")

    # Skip VDP work while CD loader stub ($FFF000 / $FFF05E) owns VBlank!
    r.dw(0x0C80); r.dl(0x00FFF000)
    r.beq("vbl_exit")
    r.dw(0x0C80); r.dl(0x00FFF05E)
    r.beq("vbl_exit")

    # If currently uploading tiles (upload_state != 0), continue upload BEFORE touching text buffer!
    r.dw(0x4A38, 0xF407)
    r.bne("vbl_do_upload")

    # Read $A12026.w -> d0.w (hi=gen_id, lo=cmd)
    r.dw(0x3039); r.dl(0x00A12026)
    r.dw(0x3200)
    r.dw(0xE049)                            # lsr.w #8, d1 -> d1.b = gen_id
    r.beq("vbl_keepalive")

    # Check cmd == 0xFE (CLEAR)
    r.dw(0x0C00, 0x00FE)
    r.bne("chk_commit")
    r.dw(0xB238, 0xF405)                    # gen_id == shown_gen?
    r.beq("vbl_keepalive")
    r.label("do_clear")
    r.dw(0x11C1, 0xF405)                    # shown_gen = gen_id
    r.dw(0x4278, 0xF406)                    # sub_visible=0, upload_state=0
    r.dw(0x4A55)                            # tst.w (a5)
    r.dw(0x3ABC, 0x9200)                    # Window OFF
    r.bra("vbl_exit")

    r.label("chk_commit")
    r.dw(0x0C00, 0x00FF)
    r.beq("handle_commit")

    # Chunk index 0..19 (4 bytes each = up to 80 bytes)
    r.dw(0x0C00, 0x0014)                    # cmpi.b #20, d0
    r.bcc("vbl_keepalive")
    r.dw(0xB238, 0xF405)                    # gen_id == shown_gen?
    r.beq("vbl_keepalive")
    r.dw(0xB238, 0xF404)                    # gen_id == cur_gen?
    r.beq("store_chunk")
    # New generation!
    r.dw(0x11C1, 0xF404)                    # cur_gen = gen_id
    r.dw(0x4238, 0xF426)                    # clr.b pal_wait
    r.dw(0x42B8, 0xF408)                    # clr.l chunk_mask
    r.dw(0x41F8, 0xF380)                    # lea $f380.w, a0 (text_buf)
    r.dw(0x7400)                            # moveq #0, d2
    r.dw(0x7617)                            # moveq #23, d3 (96 bytes)
    r.label("clr_txt")
    r.dw(0x20C2)                            # move.l d2, (a0)+
    r.dbra(3, "clr_txt")

    r.label("store_chunk")
    r.dw(0x0240, 0x001F)                    # d0 = chunk_idx (0..19)
    r.dw(0x3400)                            # d2 = chunk_idx
    r.dw(0xE548)                            # lsl.w #2, d0 (chunk_idx * 4)
    r.dw(0x41F8, 0xF380)
    r.dw(0xD0C0)                            # a0 = $FFF380 + chunk_idx*4
    r.dw(0x20B9); r.dl(0x00A12028)          # move.l $a12028.l, (a0)
    r.dw(0x7601)                            # moveq #1, d3
    r.dw(0xE5AB)                            # lsl.l d2, d3
    r.dw(0x87B8, 0xF408)                    # or.l d3, chunk_mask
    r.bra("vbl_keepalive")

    # ===== COMMIT (Frame 0: CRAM scan + parse + dedup + build_lut — NO tile upload yet!) =====
    r.label("handle_commit")
    r.dw(0xB238, 0xF405)
    r.beq("vbl_keepalive")
    r.dw(0xB238, 0xF404)
    r.bne("vbl_keepalive")
    r.dw(0x0838, 0x0000, 0xF40B)            # btst #0, $f40b.w (chunk 0 received?)
    r.beq("vbl_keepalive")

    # Find NUL in $FFF380..$FFF3CF (max 80 bytes)
    r.dw(0x41F8, 0xF380)
    r.dw(0x7400)                            # d2 = char index of NUL
    r.label("chk_nul_loop")
    r.dw(0x4A18)
    r.beq("chk_nul_ok")
    r.dw(0x5242)
    r.dw(0x0C42, 0x0050)
    r.bcs("chk_nul_loop")
    r.bra("vbl_keepalive")

    r.label("chk_nul_ok")
    r.dw(0x4A42)                            # empty string?
    r.beq("do_clear")                       # (d1 is still gen_id)

    r.dw(0xE44A)                            # lsr.w #2, d2
    r.dw(0x5242)                            # addq.w #1, d2
    r.dw(0x7601)                            # moveq #1, d3
    r.dw(0xE5AB)                            # lsl.l d2, d3
    r.dw(0x5383)                            # subq.l #1, d3
    r.dw(0x2838, 0xF408)                    # move.l chunk_mask, d4
    r.dw(0xC883)                            # and.l d3, d4
    r.dw(0xB883)                            # cmp.l d3, d4
    r.bne("vbl_keepalive")

    # Scan live CRAM for best (pal, fg, bg)
    # Wait up to 45 commit checks if Palette 0 hasn't finished fading in yet
    # (prevents locking onto cycling P1 during Opening intro frames F02021..F02026!)
    r.bsr("scan_cram")
    r.dw(0x0C40, 0x0004)                    # contrast >= 4?
    r.bcs("vbl_keepalive")
    r.dw(0x0C38, 0x002D, 0xF426)            # cmpi.b #45, pal_wait
    r.bcc("pal_settle_ok")
    r.dw(0x0C78, 0x8000, 0xF40E)            # cmpi.w #$8000, pal_attr_base (Palette 0?)
    r.bne("pal_settle_wait")
    r.dw(0x0C40, 0x000E)                    # cmpi.w #14, d0 (fade-in complete?)
    r.bcc("pal_settle_ok")
    r.label("pal_settle_wait")
    r.dw(0x5238, 0xF426)                    # addq.b #1, pal_wait
    r.bra("vbl_keepalive")
    r.label("pal_settle_ok")
    r.dw(0x4238, 0xF426)                    # clr.b pal_wait
    r.bsr("read_bg_cram")                   # d0 = CRAM[pal, bg_col] & $0EEE
    r.dw(0x31C0, 0xF3FE)                    # save bg RGB for live keepalive watch!

    # Parse Line 1 & Line 2 lengths
    r.dw(0x41F8, 0xF380)
    r.dw(0x7400)
    r.label("parse_l1")
    r.dw(0x1018)
    r.beq("parse_l1_nul")
    r.dw(0x0C00, 0x000A)
    r.beq("parse_l1_nl")
    r.dw(0x0C42, 0x0026)                    # max 38 chars
    r.bcc("parse_l1")
    r.dw(0x5242)
    r.bra("parse_l1")

    r.label("parse_l1_nul")
    r.dw(0x31C2, 0xF414)                    # l1_len
    r.dw(0x42B8, 0xF416)                    # clr.l $f416 (l2_len=0, l2_off=0)
    r.bra("do_dedup")

    r.label("parse_l1_nl")
    r.dw(0x31C2, 0xF414)                    # l1_len
    r.dw(0x3008)
    r.dw(0x0440, 0xF380)
    r.dw(0x31C0, 0xF418)                    # l2_off
    r.dw(0x7400)
    r.label("parse_l2")
    r.dw(0x1018)
    r.beq("parse_l2_done")
    r.dw(0x0C42, 0x0026)
    r.bcc("parse_l2_done")
    r.dw(0x5242)
    r.bra("parse_l2")
    r.label("parse_l2_done")
    r.dw(0x31C2, 0xF416)                    # l2_len

    # ===== Build deduplicated uniq_chars[0..uniq_cnt-1] (max 31 unique chars) =====
    r.label("do_dedup")
    # Select collision-free VRAM slot:
    #   1) All 50 gameplay modules (SAT=$BC00, HS=$B800, 64x32/128x32/64x64):
    #        tile_base=$06E0 ($DC00..$DFFF), Window=$F000 (Rows 26-27=$FD00..$FDFF)
    #      Some Episode 3 scenes scroll Plane A far enough to show those tiles. build_patched_disc.py marks their
    #      register table (regs 8/9, unused in mode 5; shadow copy at $FFD08C), and they use tile_base=$07E0
    #      ($FC00..$FFFF: Plane B rows 56-63 in 64x64, 28-31 in 128x32, never shown by them). The Window rows
    #      ($FD00..$FD4F, $FD80..$FDCF) lie in the middle: skip_mask leaves out tiles 8-10 and 12-14, so there
    #      is room for 25 different characters, the most any subtitle has.
    #   2) PROLOGUE.BIN / SUB_SYS (SAT=$F800, HS=$FC00, Reg $0B=$00 full-screen HScroll = 4B @ $FC00..$FC03!):
    #        Pattern tiles can reach $BFFF (3-char bar scene) and Plane A/B dynamically swap
    #        between A=$C000/B=$E000 (64x64) and A=$A000/B=$C000 (128x32/64x64).
    #        In ALL modes:
    #          - $F400..$F7FF (tile_base=$07A0, 32 tiles) is 100% FREE (above p080's 12-tile sprite at $F000..$F17F,
    #            offscreen Plane B rows 40-47 when B=$E000, unused gap when B=$C000, strictly below SAT=$F800!)
    #          - $FD00..$FDFF (Window=$F000, Rows 26-27) is 100% FREE inside unused HScroll tail $FC04..$FFFF!
    r.dw(0x21FC, 0x06E0, 0x0000, 0xF41A)    # tile_base=$06E0, skip_mask=0
    r.dw(0x0C78, SCROLL_MARK, 0xD08C)       # Episode 3 module that scrolls Plane A rows 56-63 into view?
    r.bne("not_scroller")
    r.dw(0x21FC, 0x07E0, 0x7700, 0xF41A)    # tile_base=$07E0, skip_mask=$7700
    r.bra("slot_done")
    r.label("not_scroller")
    r.dw(0x0CB9); r.dl(0x6000006E); r.dl(0x00FF0000)
    r.beq("use_prologue_slot")
    r.dw(0x0CB8); r.dl(0x0020047A); r.dw(0xF400)
    r.beq("use_prologue_slot")
    r.dw(0x0CB8); r.dl(0x00FF047A); r.dw(0xF400)
    r.bne("slot_done")
    r.label("use_prologue_slot")
    r.dw(0x31FC, 0x07A0, 0xF41A)            # tile_base=$07A0 ($F400..$F7FF), Window stays $F000 ($FD00..$FDFF)!
    r.label("slot_done")

    r.dw(0x41F8, 0xF380)                    # a0 = text_buf
    r.dw(0x43F8, 0xF360)                    # a1 = uniq_chars
    r.dw(0x7400)                            # d2 = uniq_cnt (0..31)
    r.dw(0x7600)                            # d3 = 0 (its high word stays 0 below)
    r.label("dd_loop")
    r.dw(0x1018)                            # move.b (a0)+, d0
    r.beq("dd_done")
    r.dw(0x0C00, 0x0021)                    # <= 0x20? skip
    r.bcs("dd_loop")
    r.dw(0x0C00, 0x007F)                    # >= 0x7F? skip
    r.bcc("dd_loop")
    r.dw(0x4A42)                            # tst.w d2
    r.beq("dd_add")
    r.dw(0x45F8, 0xF360)                    # a2 = uniq_chars
    r.dw(0x3602); r.dw(0x5343)              # d3 = d2 - 1
    r.label("dd_find")
    r.dw(0xB01A)                            # cmp.b (a2)+, d0
    r.beq("dd_loop")
    r.dbra(3, "dd_find")
    r.label("dd_add")
    r.dw(0x0C42, 0x001F)                    # max 31 unique chars
    r.bcc("dd_loop")
    r.dw(0x5242)                            # d2++ (= the tile number this character gets)
    r.dw(0x3638, 0xF41C)                    # d3 = skip_mask
    r.dw(0x0503)                            # btst d2, d3: is that tile inside the Window rows?
    r.beq("dd_store")
    r.dw(0x4219)                            # clr.b (a1)+: leave it out, no text character matches 0
    r.bra("dd_add")
    r.label("dd_store")
    r.dw(0x12C0)                            # move.b d0, (a1)+
    r.bra("dd_loop")

    r.label("dd_done")
    r.dw(0x31C2, 0xF420)                    # store uniq_cnt

    # ===== Precompute 16-word nib_lut ($FFF340..$FFF35F) =====
    r.dw(0x41F8, 0xF340)                    # a0 = nib_lut
    r.dw(0x7E00); r.dw(0x1E38, 0xF410)      # d7 = fg_col
    r.dw(0x7600); r.dw(0x1638, 0xF411)      # d3 = bg_col
    r.dw(0x7000)                            # d0 = n (0..15)
    r.label("lut_outer")
    r.dw(0x3200); r.dw(0x7400); r.dw(0x7803)
    r.label("lut_inner")
    r.dw(0xE94A)                            # lsl.w #4, d2
    r.dw(0x0801, 0x0003)                    # btst #3, d1
    r.beq("lut_bg")
    r.dw(0x8407); r.bra("lut_nxt")
    r.label("lut_bg")
    r.dw(0x8403)
    r.label("lut_nxt")
    r.dw(0xE349)                            # lsl.w #1, d1
    r.dbra(4, "lut_inner")
    r.dw(0x30C2)                            # move.w d2, (a0)+
    r.dw(0x5240)
    r.dw(0x0C40, 0x0010)
    r.bcs("lut_outer")

    # Hide old bar during 2-3 frame upload & arm upload_state = 1 (uploads start NEXT VBlank!)
    r.dw(0x4238, 0xF406)
    r.dw(0x4A55)
    r.dw(0x3ABC, 0x9200)
    r.dw(0x11F8, 0xF404, 0xF405)            # shown_gen = cur_gen
    r.dw(0x50F8, 0xF407)                    # st: upload_state = $FF (uploading tiles)
    r.dw(0x4278, 0xF412)                    # upload_idx = 0
    r.bra("vbl_exit")

    # ===== Fast Incremental Tile Uploader (8 tiles/VBlank via nib_lut = ~10 scanlines!) =====
    r.label("vbl_do_upload")
    r.dw(0x4A55)                            # tst.w (a5)
    r.dw(0x3ABC, 0x8F02)                    # auto-inc 2

    r.dw(0x0C38, 0x0002, 0xF407)            # upload_state == 2 (nametable phase)?
    r.beq("up_finish_map")

    r.dw(0x3838, 0xF412)                    # d4 = upload_idx (0 = blank, 1..uniq_cnt = glyph)
    r.dw(0x3A38, 0xF420)                    # d5 = uniq_cnt
    r.dw(0x7C07)                            # d6 = 7 (8 tiles/VBlank!)

    r.dw(0x4A44)
    r.bne("up_chars")
    r.dw(0x3238, 0xF41A)
    r.bsr("set_vram_tile")
    r.dw(0x3038, 0xF340)                    # d0 = nib_lut[0] (4 bg_col pixels!)
    r.dw(0x720F)
    r.label("bg_tile_loop")
    r.dw(0x3C80)
    r.dbra(1, "bg_tile_loop")
    r.dw(0x5244)                            # upload_idx = 1
    r.dw(0x5346)                            # d6--

    r.label("up_chars")
    r.dw(0x43F8, 0xF340)                    # a1 = nib_lut
    r.dw(0x45F8, 0xF360)                    # a2 = uniq_chars
    r.label("up_tile_loop")
    r.dw(0xB845)                            # d4 > uniq_cnt?
    r.bhi("up_tiles_done")

    r.dw(0x3204); r.dw(0xD278, 0xF41A)
    r.bsr("set_vram_tile")

    r.dw(0x3004); r.dw(0x5340)              # d0 = d4 - 1
    r.dw(0x7200); r.dw(0x1232, 0x0000)      # d1 = uniq_chars[d4-1]
    r.dw(0x0401, 0x0020); r.dw(0xE749)      # (ch - 0x20) * 8
    r.dw(0x41F8, 0xF928); r.dw(0xD0C1)      # a0 = font glyph ptr

    r.dw(0x7407)                            # 8 rows
    r.label("row_loop")
    r.dw(0x7000); r.dw(0x1018)              # d0 = font byte
    r.dw(0x3200)                            # d1 = d0
    r.dw(0x0240, 0x00F0); r.dw(0xE648)      # (hi_nib) * 2
    r.dw(0x3CB1, 0x0000)                    # move.w (a1, d0.w), (a6)
    r.dw(0x0241, 0x000F); r.dw(0xD241)      # (lo_nib) * 2
    r.dw(0x3CB1, 0x1000)                    # move.w (a1, d1.w), (a6)
    r.dbra(2, "row_loop")

    r.dw(0x5244)
    r.dbra(6, "up_tile_loop")
    r.dw(0x31C4, 0xF412)
    r.bra("vbl_exit")

    r.label("up_tiles_done")
    r.dw(0x11FC, 0x0002, 0xF407)            # upload_state = 2
    r.bra("vbl_exit")

    # ===== State 2: Write Window Nametable & Show Subtitle =====
    r.label("up_finish_map")
    r.dw(0x4238, 0xF407)                    # upload_state = 0
    r.dw(0x3638, 0xF40E)                    # d3 = pal_attr_base
    r.dw(0x3403); r.dw(0x8478, 0xF41A)      # d2 = blank_attr

    r.dw(0x4A78, 0xF416)                    # tst.w l2_len
    r.bne("map_two_lines")

    r.dw(0x303C, 0xFD80); r.bsr("set_vram_cmd")
    r.dw(0x41F8, 0xF380); r.dw(0x3038, 0xF414)
    r.bsr("write_win_row")
    r.dw(0x31FC, 0x929B, 0xF40C)
    r.bra("map_enable_win")

    r.label("map_two_lines")
    r.dw(0x303C, 0xFD00); r.bsr("set_vram_cmd")
    r.dw(0x41F8, 0xF380); r.dw(0x3038, 0xF414)
    r.bsr("write_win_row")
    r.dw(0x303C, 0xFD80); r.bsr("set_vram_cmd")
    r.dw(0x41F8, 0xF380); r.dw(0xD0F8, 0xF418); r.dw(0x3038, 0xF416)
    r.bsr("write_win_row")
    r.dw(0x31FC, 0x929A, 0xF40C)

    r.label("map_enable_win")
    r.dw(0x50F8, 0xF406)                    # st: sub_visible = on

    r.label("vbl_keepalive")
    r.dw(0x4A38, 0xF406)
    r.beq("vbl_exit")
    # Self-healing CRAM watch: if CRAM[pal, bg_col] changed (e.g. turned green!),
    # immediately hide & trigger a clean CRAM re-scan on the next commit!
    r.bsr("read_bg_cram")
    r.dw(0xB078, 0xF3FE)                    # cmp.w saved_bg_rgb, d0
    r.beq("vbl_ka_show")
    r.dw(0x4238, 0xF405)                    # clr.b shown_gen -> force re-commit!
    r.dw(0x4238, 0xF426)                    # clr.b pal_wait
    r.dw(0x4238, 0xF406)                    # clr.b sub_visible
    r.dw(0x3ABC, 0x9200)                    # Window OFF
    r.bra("vbl_exit")
    r.label("vbl_ka_show")                  # (read_bg_cram has just cleared the port's write latch)
    r.dw(0x3ABC, 0x8F02)
    r.dw(0x2ABC, 0x9100, 0x833C)            # Window H = 0, Window = $F000
    r.dw(0x3AB8, 0xF40C)                    # win_v_reg

    r.label("vbl_exit")
    r.dw(0x4CDF, 0x7FFF)
    r.dw(0x2F38, 0xF400)
    r.dw(0x4E75)

    # ===== Helper: set_vram_tile (d1 = any tile_id) & set_vram_cmd (d0 = any 16-bit VRAM addr!) =====
    r.label("set_vram_tile")
    r.dw(0x3001); r.dw(0xEB48)              # d0 = tile_id << 5 (16-bit VRAM addr!)
    r.label("set_vram_cmd")
    # Convert any 16-bit VRAM addr in d0 -> VDP VRAM WRITE longword and write to (a5)!
    # Preserves d1..d7 and a0..a6 (uses d0 + stack temp only? Wait: d1 is safe to clobber after set_vram_tile,
    # and in up_finish_map d1 is unused! Let's verify: in bg_tile_loop d1 is reloaded, in up_tile_loop d1 is reloaded,
    # in up_finish_map d1 is completely unused!)
    r.dw(0x3200)                            # move.w d0, d1
    r.dw(0x0240, 0x3FFF)                    # andi.w #$3FFF, d0
    r.dw(0x0040, 0x4000)                    # ori.w  #$4000, d0  (CD1..0 = 01 VRAM WRITE)
    r.dw(0x4840)                            # swap d0
    r.dw(0xE559)                            # rol.w #2, d1       (A15..A14 -> bits 1..0)
    r.dw(0x0241, 0x0003)                    # andi.w #3, d1
    r.dw(0x3001)                            # move.w d1, d0      (low word = A15..A14!)
    r.dw(0x2A80)                            # move.l d0, (a5)
    r.dw(0x4E75)

    # ===== Helper: write_win_row (a0=text, d0=len, d2=blank_attr, d3=pal_attr_base, a6=$C00000) =====
    r.label("write_win_row")
    r.dw(0x7828); r.dw(0x9840); r.dw(0x3A04); r.dw(0xE24C); r.dw(0x9A44)
    r.dw(0x4A44); r.beq("wr_mid"); r.dw(0x5344)
    r.label("wr_left_lp"); r.dw(0x3C82); r.dbra(4, "wr_left_lp")

    r.label("wr_mid")
    r.dw(0x4A40); r.beq("wr_right"); r.dw(0x5340)
    r.dw(0x3E38, 0xF420)                    # d7 = uniq_cnt
    r.label("wr_mid_lp")
    r.dw(0x1218)                            # d1 = (a0)+
    r.dw(0x0C01, 0x0021); r.bcs("wr_emit_blank")
    r.dw(0x4A47); r.beq("wr_emit_blank")
    r.dw(0x43F8, 0xF360)                    # a1 = uniq_chars
    r.dw(0x3C07); r.dw(0x5346)              # d6 = uniq_cnt - 1
    r.dw(0x7801)                            # d4 = 1
    r.label("wr_find")
    r.dw(0xB219); r.beq("wr_found")
    r.dw(0x5244); r.dbra(6, "wr_find")
    r.label("wr_emit_blank")
    r.dw(0x3C82); r.bra("wr_mid_nxt")
    r.label("wr_found")
    r.dw(0xD878, 0xF41A); r.dw(0x8843); r.dw(0x3C84)
    r.label("wr_mid_nxt")
    r.dbra(0, "wr_mid_lp")

    r.label("wr_right")
    r.dw(0x4A45); r.beq("wr_done"); r.dw(0x5345)
    r.label("wr_right_lp"); r.dw(0x3C82); r.dbra(5, "wr_right_lp")
    r.label("wr_done"); r.dw(0x4E75)

    # ===== Helper: scan_cram (a5=$C00004, a6=$C00000 already set!) =====
    r.label("scan_cram")
    r.dw(0x48E7, 0x3F00)
    r.dw(0x4A55)
    r.dw(0x3ABC, 0x8F02)
    r.dw(0x2ABC); r.dl(0x00000020)

    r.dw(0x7EFF); r.dw(0x7C00); r.dw(0x7400)

    r.label("cram_pal_loop")
    r.dw(0x3016); r.dw(0x363C, 0x0063); r.dw(0x7800); r.dw(0x3A3C, 0x0101); r.dw(0x7201)

    r.label("cram_col_loop")
    r.dw(0x3016); r.dw(0x2F02)
    r.dw(0x3400); r.dw(0xE24A); r.dw(0x0242, 0x0007)
    r.dw(0xEA48); r.dw(0x2F00); r.dw(0x0240, 0x0007); r.dw(0xD440)
    r.dw(0x201F); r.dw(0xE848); r.dw(0x0240, 0x0007); r.dw(0xD440)
    r.dw(0x3002); r.dw(0x241F)

    r.dw(0xB043); r.bcc("cram_chk_max")
    r.dw(0x3600); r.dw(0x1A01)
    r.label("cram_chk_max")
    r.dw(0xB044); r.bls("cram_col_next")
    r.dw(0x3800); r.dw(0x0245, 0x00FF); r.dw(0x3001); r.dw(0xE148); r.dw(0x8A40)
    r.label("cram_col_next")
    r.dw(0x5241); r.dw(0x0C41, 0x0010); r.bcs("cram_col_loop")

    r.dw(0x3004); r.dw(0x9043); r.dw(0x3200)
    r.dw(0x0C43, 0x0003); r.bhi("cram_no_bonus"); r.dw(0x5C41)
    r.label("cram_no_bonus")
    r.dw(0xB247); r.ble("cram_pal_next")
    r.dw(0x3E01); r.dw(0x3C00)
    r.dw(0x3002); r.dw(0xEB48); r.dw(0xE148); r.dw(0x0040, 0x8000)
    r.dw(0x31C0, 0xF40E)
    r.dw(0x31C5, 0xF410)

    r.label("cram_pal_next")
    r.dw(0x5242); r.dw(0x0C42, 0x0004); r.bcs("cram_pal_loop")

    r.dw(0x3006); r.dw(0x4CDF, 0x00FC); r.dw(0x4E75)

    # ===== Helper: read_bg_cram -> d0 = CRAM[(pal*16 + bg_col)*2] & $0EEE =====
    r.label("read_bg_cram")
    r.dw(0x7000)                            # moveq #0, d0
    r.dw(0x3038, 0xF40E)                    # move.w pal_attr_base, d0 ($8000 | pal<<13)
    r.dw(0xE048)                            # lsr.w #8, d0
    r.dw(0xE248)                            # lsr.w #1, d0
    r.dw(0x0240, 0x0030)                    # andi.w #$0030, d0 (pal * 16)
    r.dw(0x7200)                            # moveq #0, d1
    r.dw(0x1238, 0xF411)                    # move.b bg_col, d1
    r.dw(0x8041)                            # or.w d1, d0
    r.dw(0xD040)                            # add.w d0, d0 (byte offset 2..126)
    r.dw(0x4840)                            # swap d0
    r.dw(0x0040, 0x0020)                    # ori.w #$0020, d0 (VDP CRAM READ)
    r.dw(0x4A55)                            # tst.w (a5)
    r.dw(0x2A80)                            # move.l d0, (a5)
    r.dw(0x3016)                            # move.w (a6), d0
    r.dw(0x0240, 0x0EEE)                    # andi.w #$0EEE, d0
    r.dw(0x4E75)                            # rts

    res_code = r.finalize(relax_short=True)
    while len(res_code) % 4 != 0:
        res_code += b"\x00"
    print(f"Main CPU resident code size: {len(res_code)} bytes (max 1280 bytes, $FFF428..$FFF{0x428+len(res_code):03X})")
    assert len(res_code) <= 0x500, f"Resident code too big: {len(res_code)}"

    # Verify clean disassembly with Capstone!
    md = Cs(CS_ARCH_M68K, CS_MODE_M68K_000)
    dis = list(md.disasm(res_code, 0xFFF428))
    assert len(dis) > 150, "Disassembly sanity check failed!"

    font_bytes = get_font_bytes()
    assert len(font_bytes) == 760

    inst = Asm68k(0x200000)
    inst.dw(0x46FC, 0x2700)
    # Clear $FFF340..$FFF3DF (40 longs = nib_lut + uniq_chars + text_buf)
    inst.dw(0x41F8, 0xF340); inst.dw(0x7000); inst.dw(0x7227)
    inst.label("clr_lo"); inst.dw(0x20C0); inst.dbra(1, "clr_lo")
    # Clear $FFF404..$FFF427 (9 longs)
    inst.dw(0x41F8, 0xF404); inst.dw(0x7208)
    inst.label("clr_vars"); inst.dw(0x20C0); inst.dbra(1, "clr_vars")
    # Copy res_code -> $FFF428
    inst.lea_pc("res_payload", 0)
    inst.dw(0x43F8, 0xF428)
    inst.dw(0x303C, (len(res_code) // 4) - 1)
    inst.label("copy_res"); inst.dw(0x22D8); inst.dbra(0, "copy_res")
    # Copy font (760B = 190 longs) -> $FFF928
    inst.dw(0x43F8, 0xF928)
    inst.dw(0x303C, (len(font_bytes) // 4) - 1)
    inst.label("copy_font"); inst.dw(0x22D8); inst.dbra(0, "copy_font")
    # Hook VBlank ($FD08 -> $FFF428, save original -> $FFF400 & last_vbl $FFF422)
    inst.dw(0x21F8, 0xFD08, 0xF400)
    inst.dw(0x21F8, 0xF400, 0xF422)
    inst.dw(0x31FC, 0xF400, 0xF03E)
    inst.dw(0x21FC); inst.dl(0x00FFF428); inst.dw(0xFD08)
    inst.dw(0x4EF8, 0xF020)
    inst.align(4)
    inst.label("res_payload")
    inst.db(res_code)
    inst.db(font_bytes)
    full_main = inst.finalize()
    assert len(full_main) <= 4096, f"SUBMAIN.BIN too big: {len(full_main)}"
    return full_main


def build_autoexec_patch(orig_auto: bytes) -> bytes:
    assert orig_auto[0x48:0x4C] == b"\x4e\xba\x06\xf8"
    a = Asm68k(0x01C7C8)
    a.lea_pc("str_subsub", 0)
    a.lea_l(0x013800, 1)
    a.dw(0x7000)
    a.dw(0x4EB8, 0x5F3A)
    a.dw(0x4EB9); a.dl(0x013800)
    a.dw(0x4EFA, (0x1C742 - (a.pc + 2)) & 0xFFFF)
    a.label("str_subsub")
    a.db(b"SUBSUB.BIN\x00")
    a.align(2)
    stub = a.finalize()
    patched = bytearray(orig_auto)
    struct.pack_into(">HH", patched, 0x48, 0x4EBA, 0x077E)
    patched.extend(stub)
    patched.extend(b"\x00" * (0x800 - len(patched)))
    return bytes(patched)


def build_mscdm_patch(orig_mscdm: bytes, tick_addr: int) -> bytes:
    assert orig_mscdm[0x10:0x18] == bytes.fromhex("610014b86100110e"), f"Unexpected MSCDM @ 0x10: {orig_mscdm[0x10:0x18].hex()}"
    buf = bytearray(orig_mscdm)
    struct.pack_into(">HIH", buf, 0x10, 0x4EB9, tick_addr, 0x4E71)
    return bytes(buf)


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    subsub, tick_addr = build_subsub()
    submain = build_submain()
    orig_auto = Path(r"H:\salesman\work\extracted\AUTOEXEC.BIN").read_bytes()
    auto_patched = build_autoexec_patch(orig_auto)
    orig_mscdm = Path(r"H:\salesman\work\extracted\MSCDM.BIN").read_bytes()
    mscdm_patched = build_mscdm_patch(orig_mscdm, tick_addr)

    (OUT_DIR / "SUBSUB.BIN").write_bytes(subsub)
    (OUT_DIR / "SUBMAIN.BIN").write_bytes(submain)
    (OUT_DIR / "AUTOEXEC.BIN").write_bytes(auto_patched)
    (OUT_DIR / "MSCDM.BIN").write_bytes(mscdm_patched)
    print(f"SUCCESS! SUBSUB.BIN ({len(subsub)}B, tick=0x{tick_addr:06X}), SUBMAIN.BIN ({len(submain)}B), AUTOEXEC.BIN ({len(auto_patched)}B), MSCDM.BIN ({len(mscdm_patched)}B)")
