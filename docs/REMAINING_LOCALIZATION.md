# Remaining localization work

This note records the verified boundary between the completed dialogue/UI
localization and the original Japanese graphics that remain in the game.

## Still Japanese

1. **Full-screen art:** the `B_GR011` magazine spreads and the `B_GR081` map card.
2. **Small art:** magazine pile and desk nameplate (`B_GR053`), sound effect (`B_GR075`), a few tiny
   neon and alley signs.
3. **Karaoke lyrics:** the five Episode 3 songs (15 `KARA` clips) are captioned `*Karaoke singing*`
   at the start of each song. The lyrics are deliberately left out: at least one song appears to be a
   real commercial hit, and the singing could not be transcribed reliably.

`docs/BACKGROUND_ART_INVENTORY.md` has the file-by-file list, including art that could not
be rendered well enough to rule text out.

## Completed and verified

- `work/translations_all.json` contains all 2,794 catalogued audio entries.
- 2,775 entries contain timed English dialogue/vocal-reaction cues and are
  embedded in the rebuilt Track 1 image.
- The other 19 entries are the 10 continuation parts of the `KARA` songs, short
  silent/non-vocal samples, or the `YUKI0100.PCM` sound-effects bank.
- `work/warau_salesman_en_script.txt` is generated from the validated database.
- `work/scripts/verify_final_deliverable.py` checks artifact hashes and sizes,
  all changed MODE1/2352 sector EDC/ECC values, embedded `SUB!WS93` packets,
  and script/database synchronization.

## Ending staff rolls (done)

All three ending staff rolls are translated and were checked end to end in MAME.
Each builder writes its files to `work/engine/`, and `build_patched_disc.py` copies them onto the disc.

| Episode | Files | How the roll works | Builder |
| :--- | :--- | :--- | :--- |
| 1 | `TN_STAFF.TSK`, `WARASE2.TSK` | Sprites. A 16 px-tall text ribbon (lz77 ring format, decomp offset `0x12000`) is DMA'd to VRAM in chunks. A sequence at `$FF58DA` spawns sprite defs that scroll up 1 px/frame. | `work/scripts/build_ep1_credits.py` |
| 2 | `YS_MOJI.CNS`, `SEQ_YSOP.SEQ` | Sprites placed from a tile atlas by the sequence script. | `work/scripts/build_ep2_credits.py` |
| 3 | `B_GRT01.`, `B_PRG39.` | Scrolling plane. Tiles plus a 40×900 tilemap holding two 450-row rolls. Roll B adds two programmers and is used by one of the four ending variants. | `work/scripts/build_ep3_credits.py` |

How each roll was made to fit:

- **Episode 1:** the English text uses a ring of VRAM tiles `$2A4`–`$47F`, which the roll never touches. That ring is refilled through the sequence's DMA markers.
- **Episode 3:** English needs more unique tiles than the original 776, even with flip de-duplication. The extra tiles go into VRAM `$6120`–`$665F` and `$A9A0`–`$B7FF`, which the roll never writes or shows. B_PRG39's four tile-DMA ops (file `0x405C`–`0x4080`) are rewritten to load them.

To test a roll, use `work/scripts/make_credit_test_disc.py` with `work/scripts/mame_credits_ep2.lua`. VRAM can be dumped through `vdp_shadow.lua`.

## In-game options screen (done)

Start during an episode opens a load / save / cursor-speed screen, one file per episode
(`TN_OPT0`/`1`/`2`). `work/scripts/build_options.py` redraws it and documents the layout.
Checked in MAME with `work/scripts/run_options.sh` + `mame_options.lua` (saving in all three
episodes; loading, an empty slot and cursor speed in Episode 1). The game needs formatted backup
RAM to save; `make_bram.py` makes an image for test runs. Not triggered in a test: the damaged-data,
unable-to-save and write-failure messages, the RAM-cartridge choice, and the four dialect speed sets.

Hidden test menu: on the main menu, Left Left Left B Left Left Left B B Up Down. This is the original
developers' code, not something the patch adds. `SEQ_MENU.SEQ` checks it at 0x3076 (table at 0x3062)
and sets `$FFC008`; the options code (`OPTION_B`/`OPTION_Y`, `WARASE0`/`1`) then shows its five-item menu
with Test: CRT test, input test, scene select. Checked in MAME in all three episodes.

## Choice menus (done)

The in-scene choice menus of all three episodes are in English. A scan of the Episode 1
`TN_SC*` files for other blocks of two-colour text tiles found only the 10 known menus.

## Episode 3 fist fights (done)

`work/scripts/build_ep3_fights.py`. The four fight programs (`B_PRG02`, `36`, `37`, `38`) share one tile block in
`B_GRB00` (decompressed `0x9C00`, tiles 0x00-0x7C) and each holds the same uncompressed table of tile numbers for the
menus and names. The disc builder must patch its subtitle hook on top of the `work/engine` copies of these programs
(see the list in `build_patched_disc.py`). Checked in MAME in all four fights. No other fight with menus is known.

## Background artwork

The signs, posters and story pages found in the first pass have been redrawn in
English, and so have the prominent ones a second pass found
(`work/scripts/build_second_pass_signs.py`, on `scene_patch.py`); `docs/BACKGROUND_ART_INVENTORY.md`
lists both.
The builders edit one screen at a time through `work/scripts/scene_edit.py`:

- Only the file's first compressed stream is decoded; it is re-encoded to exactly
  its original length (`cmdlz_exact.py`, greedy first, optimal parse if needed)
  and the rest of the file is copied unchanged, so later streams keep their offsets.
- Changed cells may only use tile slots that no unchanged map word references, and
  only below the tile count the scene script actually DMAs to VRAM
  (`bgr_scene_info.py` lists those DMA ops for Episode 3 files).
- Some maps are stored rotated (a scrolled plane): `B_GR082` by 16 columns, the
  Episode 3 street panorama by 0/1/30 columns, `TN_SC02` wraps at 40 columns, and
  `BK_SC05` holds two camera positions side by side.

Left from the first pass (priority 3): the `B_GR143` door plaque (not legible), a tiny
awning label, and the カラ part of the Episode 1 karaoke sign hidden behind its "GO" disc.

## Reference capture

The audit used the public World of Longplays recording
`https://youtu.be/A7kOI_iYmBU` (Sega CD Longplay [090] Warau Salesman JP).
Reference frames and derived tile-matching notes are working analysis files,
not required build inputs.
