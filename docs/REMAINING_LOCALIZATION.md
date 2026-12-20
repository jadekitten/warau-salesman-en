# Remaining localization work

This note records the verified boundary between the completed dialogue/UI
localization and the original Japanese graphics that remain in the game.

## Completed and verified

- `work/translations_all.json` contains all 2,794 catalogued audio entries.
- 2,770 entries contain timed English dialogue/vocal-reaction cues and are
  embedded in the rebuilt Track 1 image.
- The other 24 entries are the 15 `KARA` song/vocal-music fragments, short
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

## Background artwork

Signs, posters and story pages drawn into the backgrounds have been redrawn in
English; `docs/BACKGROUND_ART_INVENTORY.md` lists every item with its status.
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

Still Japanese (priority 3): the `BA_S2120`/`BA_S2132` and `YS_S0205` pillar signs
(map layouts not decoded cleanly), the `B_GR143` door plaque and `B_GR020`
building sign (not legible), a tiny awning label, and the カラ part of the
Episode 1 karaoke sign hidden behind its "GO" disc.

## Reference capture

The audit used the public World of Longplays recording
`https://youtu.be/A7kOI_iYmBU` (Sega CD Longplay [090] Warau Salesman JP).
Reference frames and derived tile-matching notes are working analysis files,
not required build inputs.
