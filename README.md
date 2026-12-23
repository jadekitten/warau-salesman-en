# Warau Salesman (The Laughing Salesman) — Mega-CD English Localization

English localization and custom 68000 dual-CPU subtitle engine for the 1993 Sega Mega-CD interactive anime adventure **Warau Salesman (Japan)** (Compile / Sega).

> **Note:** This repository contains **only** original localization scripts, 68000 assembly builders, English translation data, and documentation. **No copyrighted Sega Mega-CD disc images, BIOS files, or game assets are included.** You must supply your own legal dump of `Warau Salesman (Japan)`.

---

## Screenshots

| Title Screen | Bar Ma no Su Main Menu |
| :---: | :---: |
| ![Title Screen](docs/screenshots/01_title_screen.png) | ![Main Menu](docs/screenshots/03_main_menu.png) |

| Scenario Select Map | Backup RAM Prompt |
| :---: | :---: |
| ![Scenario Map](docs/screenshots/04_scenario_map.png) | ![Backup RAM](docs/screenshots/02_backup_ram.png) |

| Episode 1 Title Card | In-Game Subtitles (`128×32` & `64×32`) |
| :---: | :---: |
| ![Episode 1 Title Card](docs/screenshots/05_ep1_title_card.png) | ![In-Game Subtitles](docs/screenshots/06_ep1_street_sub.png) |

---

## What Is Translated

- **All 2,775 Dialogue and Vocal-Reaction Clips** — Full timed English subtitles (including every spoken dialogue line, audible vocal reaction, Episode 3 opening monologue `B_OPV06.`, `OPEN0023.`, and Episode 3 karaoke singing lines) embedded directly into sector 0 of each voice PCM file (`SUB!WS93` packet format) and rendered live on the Mega Drive VDP Window Plane. All 2,794 catalogued clips have database entries; the remaining 24 are karaoke/ending-song recordings, silent or inaudible samples, or non-dialogue sound banks.
- **Title Screen** (`WSTTL1.TSK` + `WSTITLE.TSK` HScroll patch) — Redrawn `FUJIKO FUJIO Ⓐ'S / THE LAUGHING SALESMAN` logo aligned cleanly with the original animated dropping grinning mouth.
- **Backup RAM Screens** (`SKYDIVER.DAT`) — Both unformatted Backup RAM and insufficient-space screens translated with original Moguro portrait & `YES`/`NO` highlight stamps preserved.
- **Bar Ma no Su Main Menu** (`WS_MENU1.CNS`) — `SCENARIO`, `PROLOGUE`, `BONUS`, `COPY DATA`, `SWAP DATA`.
- **Scenario Select Map & Plates** (`WS_MENU2.CNS`) — `SELECT A SCENARIO`, station labels (`FURUJUKU`, `SADOBASHI`, `SHINAGAWA`, `HEIWAGAOKA`), and all four silver plates (`RELIABLE FACE`, `COSTLY COURAGE`, `MAN IN DISGUISE`, `LOAD GAME`).
- **Save / Load / Copy / Swap Data UI & Moguro Commercial** (`DCOPY0.TSK`, `DLOAD0.TSK`, `DCOPY.TSK`, `DLOAD.TSK`) — Metallic headers (`INTERNAL RAM` / `RAM CARTRIDGE`), all 9 save slots, slot stamps, `YES`/`NO` popup, all prompt/confirm/status/error dialogs, and Moguro's 6-page Backup RAM Cartridge commercial speech bubbles.
- **All 3 Episode Title Cards & Character Intro Cards** (`TN_OPEN0.TSK`, `YS_OP_02.CNS`, `B_GR000.`) — Redrawn glowing English title cards (`RELIABLE FACE`, `COSTLY COURAGE`, `MAN IN DISGUISE`) and character bio overlays (`Yusuke Tanomo (41) / Department Chief`, `Isamu Kumai (24) / Illustrator`, `Kin'ichi Isobe (36) / Salaryman`).
- **Episode 2 Story Choices & All 4 Newspapers** (`YS_FONT0.DAT`, `YS_FONT1.DAT`, `FONT.DAT`, `KIJI_1.CNS`, `YS_KIJI4.CNS`, `YS_KIJI7.CNS`, `YS_KIJI8.CNS`) — All 16 interactive story choices and every newspaper article & hero-clipping collage headline.
- **In-Game Options Screen** (`TN_OPT0.TSK`, `TN_OPT1.TSK`, `TN_OPT2.TSK`) — The load / save / cursor-speed screen opened with Start in all three episodes: every plaque, prompt and error message, plus the *Ma no Su* bar sign behind them.
- **Hidden Test Menu** — The developers left a button code in the game. On the main menu, press **Left, Left, Left, B, Left, Left, Left, B, B, Up, Down**; from then on the Start-button options screen has an extra **Test** entry with a CRT test, an input test and a scene select. Its text is in English too.
- **Episode 1 Story Choices** (choice-menu text blocks in 10 `TN_SC*.TSK` scene files) — All 10 in-scene choice menus (34 options) re-rendered in English inside the original menu sprites.
- **Episode 3 Story Choices** (choice-menu glyph blocks in 26 `B_GR*` scene files) — All 42 in-scene choice menus (98 options) re-rendered in English inside the original menu sprites.
- **Episode 3 Fist Fights** (`B_GRB00`, `B_PRG02`/`36`/`37`/`38`) — The menus (`What now?` Punch / Kick / Special, `Aim where?` and `Guard where?` Head / Gut / Legs) and the fighters' names in all four fights.
- **All 3 Ending Staff Rolls** (`TN_STAFF.TSK` + `WARASE2.TSK`, `YS_MOJI.CNS` + `SEQ_YSOP.SEQ`, `B_GRT01.` + `B_PRG39.`) — Every role and name re-typeset in English (yellow headers, white names, full voice cast), with the original timing, scrolling and artwork; both Episode 3 roll variants included.
- **Prologue Business Card & Ending Title Logo** (`HAIKEI12.CNS`, `HAIKEI19.CNS`, `WS_TITLE.CNS`) — Redrawn Moguro business card (`FUKUZO MOGURO — Filling the Emptiness in Your Heart ♡`) held in Moguro's hand (Prologue, and again in Episodes 2 and 3: `YS_S0526.CNS`, `B_GR041`) and resting on the bar counter, plus the end-of-Prologue `FUJIKO FUJIO Ⓐ'S / THE LAUGHING SALESMAN` logo card and copyright line with the animated grinning mouth preserved.

- **Background Signs, Posters & Story Pages** — Redrawn in the original art style: the three Episode 2 scene newspapers (`YS_S0401`, `YS_S0502`, `YS_S1102`) and the Episode 3 magazines (`B_GR021`, both spreads of `B_GR011`, the pile in `B_GR053`), map card (`B_GR082`), `CHIEF` desk plate, apartment name plates (`KITA KAZE SO`, `TOYAMA` / `TANABE`) and `CRUNCH` sound effect; the `BAR MA NO SU` signboard in the Prologue and every Episode 3 camera angle; the Episode 3 stock board (`TSE DOW / CLOSE`), station sign (`MARUMARU STATION`, `EXIT` / `ENTRY`) and street signs (`SWEET♥HEART`, `TAROT`, `TELE CLUB`) by day and by night; the Episode 2 `HOSPITAL` sign and `B5 PAPER` box; the Episode 1 night-city neon (`PALACE`, `MICHINOKU`) and office poster (`NO WASTEFUL COPYING`); the Episode 3 yakitori stall and `CABARET JINGLE BELLS` front, `HOTEL` pillars and neon, `HASEGAWA KK` tower and ticket gates; the Episode 2 `HIGURESO` apartment and `VIDEO TAPES` shop signs; and the Prologue's shop signs (`COLORFUL`, `WASHINGTONTON`, `ROSE`).

### Original Japanese graphics remaining

- **Karaoke lyrics** — the five Episode 3 songs are captioned `*Karaoke singing*`; the lyrics are not translated.
- **Small incidental artwork** — Tiny or partly hidden background details remain as drawn, and some layouts could not be rendered well enough to rule text out. See [`docs/BACKGROUND_ART_INVENTORY.md`](docs/BACKGROUND_ART_INVENTORY.md).

See [`docs/REMAINING_LOCALIZATION.md`](docs/REMAINING_LOCALIZATION.md) for the staff-roll formats and the remaining artwork.

---

## Subtitle Engine Architecture

- **Sub CPU (`SUBSUB.BIN` @ `$013800`)**:
  - Bootstrapped once from `AUTOEXEC.BIN`; hooks `SP.bin` CD file reads (`$60E4`, `$619A`) to intercept `SUB!WS93` packets and zero the 256-byte header to pure RF5C164 silence before playback.
  - Hooks `MSCDM.BIN` / `B_MSCDM.` / `TN_MSCDM.BIN` at 60 Hz (`$01D010`) to stream active subtitle cues over unused Sub→Main comm registers `$8026..$802B` (4 bytes/frame).
  - Hooks `SP.bin` usercall `d0=5` (`$6258`, Main CPU module launch) to cancel skipped-cutscene subtitles cleanly on module transitions.
- **Main CPU (`SUBMAIN.BIN` → resident `$FFF340..$FFFC1F`)**:
  - Redirects VBlank vector installs (`$FFFD08 → $FFF400`) across all 51 Main CPU modules.
  - Deduplicates unique characters per cue (max 25 across the entire disc → 26 tiles) and renders them into VRAM the picture doesn't use: `$DC00..$DFFF` in most gameplay modules, `$F400..$F7FF` in `PROLOGUE.BIN` (prologue and Episode 2). Scenes that show those tiles themselves use another place, listed in `work/tile_slots.json`: per Episode 3 program (written into VDP register 8 of its register tables, which does nothing) or per voice clip (an extra byte in the text).
  - Shows them in the Window at rows 26–27 (`$FD00..$FDCF`), and puts back what was in those rows when the line ends, because some pictures and choice menus use that VRAM too.
  - Keeps the game's sprites off the subtitle lines, so figures in front of the scene don't cover the text: while a subtitle is up, two invisible sprites (table slots 78 and 79, which the game never uses) mask every other sprite on those lines. The code runs right after the game's own VBlank handler, which sends the sprite table.
  - Uses a precomputed 16-word 4-bit-to-16-bit nibble lookup table (~672 cycles/tile, ≤ 13 scanlines per VBlank) so cycle-accurate emulators (**Genesis Plus GX / RetroArch**) and real Mega-CD hardware never overflow VBlank.
  - Dynamically scans live CRAM for the highest-contrast foreground/background color pair per scene.
- **Bit-Exact MODE1/2352 Disc Patcher (`iso_patcher.py`, `build_patched_disc.py`)**:
  - Recomputes full ISO9660/ECMA-130 EDC and Reed-Solomon P/Q ECC on every modified sector while preserving the exact track layout (`353,251,584` bytes, Tracks 2 & 3 untouched).

---

## Quick Patching (Recommended)

A pre-built **xdelta3** binary patch (~3 MB) is included in [`patch/`](patch/):

- **`patch/Warau Salesman (English Sub) (Track 1).xdelta`** — binary delta for Track 1
- **`patch/Warau Salesman (English Sub).cue`** — matching `.cue` sheet (references patched Track 1 + untouched original Tracks 2 & 3)

### How to Apply
1. Obtain your legal Redump dump of **Warau Salesman (Japan)** (`Track 1.bin`, `Track 2.bin`, `Track 3.bin`).
2. Apply `patch/Warau Salesman (English Sub) (Track 1).xdelta` to `Warau Salesman (Japan) (Track 1).bin` using **Delta Patcher**, **RomPatcher.js**, or the `xdelta3` CLI:
   ```bash
   xdelta3 -d -s "Warau Salesman (Japan) (Track 1).bin" \
     "patch/Warau Salesman (English Sub) (Track 1).xdelta" \
     "Warau Salesman (English Sub) (Track 1).bin"
   ```
3. Place `patch/Warau Salesman (English Sub).cue`, your newly created `Warau Salesman (English Sub) (Track 1).bin`, and your original `Warau Salesman (Japan) (Track 2).bin` and `Track 3.bin` in the same folder.
4. Load **`Warau Salesman (English Sub).cue`** in **RetroArch (Genesis Plus GX)**, **MAME**, **MiSTer**, **MegaSD**, or real Sega Mega-CD hardware.

### Checksums (Redump Track 1 Verification)

| File | Size | SHA-256 | MD5 |
| :--- | :---: | :--- | :--- |
| `Warau Salesman (Japan) (Track 1).bin` *(source)* | 353,251,584 B | `15A701219C1096B21BF6934414A55AF2F8ADDC17F354D360631722779553450E` | `A849844819BDA782314CADE7469408E8` |
| `Warau Salesman (English Sub) (Track 1).bin` *(output)* | 353,251,584 B | `85C6DB60E2525F60385374778BB35ADCDE8776167488839C55A2AD50AEC60DEE` | `E002BF06717FE5A749F71B41895C7313` |
| `Warau Salesman (English Sub) (Track 1).xdelta` *(patch)* | 3,138,828 B | `A94CE1B94D95CB94771D771E22F3972CB2ACF3AC40AC345278579F23AEB019AF` | `0F6B0EBB49C2174DE3BD1108EB3CB464` |

---

## How to Build From Source

### Prerequisites
- Python 3.10+ with `Pillow` and `capstone`:
  ```bash
  pip install pillow capstone
  ```
- Your own Redump-format Japanese disc dump in the repository root:
  - `Warau Salesman (Japan) (Track 1).bin`
  - `Warau Salesman (Japan) (Track 2).bin`
  - `Warau Salesman (Japan) (Track 3).bin`
  - `Warau Salesman (Japan).cue`

### Build Steps
```bash
# 1. Extract files and build manifest from Track 1
python work/scripts/extract_disc.py

# 2. Assemble the 68000 subtitle engine (SUBSUB.BIN, SUBMAIN.BIN, AUTOEXEC.BIN, MSCDM.BIN)
python work/scripts/build_engine.py

# 3. Build all localized English graphics & UI assets
python work/scripts/build_title_screen.py
python work/scripts/build_bram_screen.py
python work/scripts/build_ws_menu1.py
python work/scripts/build_ws_menu2.py
python work/scripts/build_dcopy_dload.py
python work/scripts/build_dcopy_bubbles.py
python work/scripts/build_episode_intros.py
python work/scripts/build_ep1_choices.py
python work/scripts/build_ep2_newspapers.py
python work/scripts/build_prologue_cards.py
python work/scripts/build_prologue_logo.py
# Card, shop, street and station signs (rebuilds the choice menus of the three files it shares)
python work/scripts/build_second_pass_signs.py --save
# Episode 3 fist-fight menus and names (after the signs: both edit B_GRB00)
python work/scripts/build_ep3_fights.py --save
# Episode 3 choice menus: run after any Episode 3 sign/poster builder (it edits the same B_GR files in work/engine)
python work/scripts/build_ep3_choices.py
python work/scripts/build_tn_choices.py

# 4. Validate subtitles and regenerate the human-readable script archive
python work/scripts/export_english_script.py

# 5. Patch Track 1 BIN and generate the English .cue sheet
python work/scripts/build_patched_disc.py work/translations_all.json

# 6. Verify hashes, sector EDC/ECC, embedded packets, and script archive
python work/scripts/verify_final_deliverable.py
```

This produces `Warau Salesman (English Sub).cue` and `Warau Salesman (English Sub) (Track 1).bin`, playable in **RetroArch (Genesis Plus GX)**, **MAME**, **MiSTer**, **MegaSD**, or real Sega Mega-CD hardware.

---

## Key Files

- `work/translations_all.json` — All 2,794 catalogued voice entries (2,775 subtitled dialogue/vocal clips) with timed English subtitle cues
- `work/warau_salesman_en_script.txt` — Complete human-readable English script archive, regenerated from the validated database
- `work/scripts/export_english_script.py` — Subtitle/packet validator and authoritative script-archive exporter
- `work/scripts/verify_final_deliverable.py` — End-to-end verifier for artifact hashes, MODE1/2352 sectors, subtitle packets, and script synchronization
- `work/scripts/build_engine.py` — 68000 assembler & dual-CPU subtitle engine builder
- `work/scripts/build_patched_disc.py` — Full MODE1/2352 disc patcher
- `work/scripts/iso_patcher.py` — Bit-exact EDC + Reed-Solomon ECC sector encoder
- `work/scripts/build_*.py` — Compile LZ77 graphics & UI localization builders
