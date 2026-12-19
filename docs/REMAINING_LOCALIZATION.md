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

## Ending staff rolls

Three original Japanese atlas resources were identified during the audit:

| Resource | Decompressed form | Evidence |
| :--- | :--- | :--- |
| `YS_MOJI.CNS` | 55,040 B, 1,720 8×8 4-bpp tiles | 256×432 atlas; contains Episode 2 cast/production credits |
| `TN_STAFF.TSK` | 114,689 B | colored tiles followed by a grayscale text-tile region; used in Episode 1 staff roll |
| `TN_STAF0.TSK` | 97,997 B | additional colored art/index stream; used in the Episode 1/3 staff-roll assets |

These are **not full-screen overlay bitmaps**. The ending sequence selects and
repositions groups of tiles from the atlas for each credit slide.

Evidence gathered from a reference Japanese playthrough:

- Around 42–44 minutes (Episode 1 credits), 77–79 minutes (Episode 2), and
  110–111 minutes (Episode 3), white/yellow Japanese role headers and names
  scroll over changing original artwork.
- In the Episode 2 roll, the on-screen `脚本` header at game coordinates
  approximately `(144, 67)` matches the packed atlas region at `(192, 16)`
  exactly. The `演出` header at approximately `(148, 195)` matches the atlas
  region near `(20, 48)`. The raw atlas therefore cannot be painted as a single
  linear credit screen.
- `TN_STAFF.TSK` contains 1,280 grayscale 8×8 tiles after its colored region.
  Binary screen-tile correlation against reference frames confirms that those
  tiles are drawn at scripted screen positions.
- `TN_STAF0.TSK` ends in a big-endian 16-bit index stream beginning at
  decompressed offset `0x1482C`, with values encoding tile IDs below 368 and
  palette/attribute bits.

An initial direct-atlas replacement for `YS_MOJI.CNS` was tested only at the
file/decompression level, then checked against reference frames. Because the
game repositions tiles, the replacement would have rendered in the wrong
places. It was fully reverted: all three credit resources in the rebuilt disc
are byte-for-byte the original game data, and the experimental builder was
removed.

### What is needed to finish the credits

1. Capture MAME save states during each ending credit sequence (or an
   equivalent VRAM/CRAM dump plus mapped tile indices).
2. Recover the per-slide tile placements and scrolling windows used by
   `SEQ_YSOP.SEQ` / the ending overlay code.
3. Render English strings into the same tile slots, or patch the placement
   stream to reference newly added English tiles.
4. Rebuild, reapply EDC/ECC via the patcher, regenerate the xdelta, and verify
   the localized rolls in MAME end to end.

## Incidental Japanese artwork

Small text drawn directly into illustrated backgrounds also remains Japanese,
including for example:

- city billboards and shop signs in Episode 1;
- karaoke flyers, posters, and wall graffiti in Episode 2;
- manga/newspaper pages, station signs, and shop notices in Episode 3.

These are artwork edits rather than menu/dialogue interfaces. Localizing them
needs per-image redraw work and visual review; no general asset-level text
replacement exists.

## Reference capture

The audit used the public World of Longplays recording
`https://youtu.be/A7kOI_iYmBU` (Sega CD Longplay [090] Warau Salesman JP).
Reference frames and derived tile-matching notes are working analysis files,
not required build inputs.
