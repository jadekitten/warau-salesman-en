# Background art with Japanese text — inventory

Found by rendering every scene-graphics file (`work/scripts/render_all_backgrounds.py`,
contact sheets via `work/scripts/bg_sheets.py`). Some files use layouts the renderer
does not decode yet (many `B_GR*`, several `HAIKEI*`/`KOIKE*`/`YS_S*`), so this list
may grow once those are decoded or checked in MAME.

Priority: 1 = full-screen story text the player reads; 2 = large, prominent signs;
3 = small or partly hidden text.

Builders: `build_ep2_papers2.py`, `build_ep3_magazine.py`, `build_bar_signs.py`,
`build_ep2_signs.py`, `build_ep3_signs.py`, `build_ep1_signs.py` (all use `scene_edit.py`).

| Pri | Episode | File(s) | Text | Status |
| :-: | :-- | :-- | :-- | :-- |
| 1 | 2 | `YS_S0401.CNS` (SEQ_YS10) | Newspaper: 暴漢犯捕まる!! / 若いイラストレーター… | Done: THUG ARRESTED!! |
| 1 | 2 | `YS_S0502.CNS` (SEQ_YS20) | Newspaper: タッグマッチの… / 若いイラストレーター… | Done: TAG-TEAM ASSAILANTS!! |
| 1 | 2 | `YS_S1102.CNS` (SEQ_YS50) | Newspaper: ビックリにストライク!! / 大手柄の少年名投手 | Done: STRIKE OUT ON THIEF!! |
| 1 | 3 | `B_GR021` | Magazine: 水田町古狸暗躍 首相退陣 決意か 渡辺対竹下 | Done: PM TO QUIT |
| 2 | Prologue | `HAIKEI3.CNS` | Bar sign: BAR 魔の巣 | Done: MA NO SU |
| 2 | 3 | `B_GR082`, `B_GR144`, `B_GR161` | Bar sign: BAR 魔の巣 (hanging + wall sign) | Done: MA NO SU (B_GR082 columns rotated 16) |
| 2 | 3 | `B_GR100`, `B_GR130` | Stock board: 東証ダウ 終値 | Done: TSE DOW / CLOSE |
| 2 | 3 | `B_GR010` | Station: …駅 STATION, 出口 / 入口 | Done: MARUMARU / STATION / (NORTH EXIT), EXIT / ENTRY |
| 2 | 3 | `BK_SC02`–`BK_SC06`, `B_GR077`, `B_GR131`, `B_GR150`, `B_GR160` | Street signs: すいーと♥はーと, 占い館, テレクラ | Done: SWEET♥HEART, TAROT, TELE CLUB. Tiny awning label and faint vertical plate left (unreadable) |
| 2 | 2 | `YS_S1101.CNS` | Hospital sign: 町中外科 | Done: HO SP IT AL |
| 2 | 1 | `TN_SC02.TSK` | Night-street neon: カラオケ, パレス, みちのく | Done: PALACE, MICHINOKU. カラ (behind the GO disc) and the cut-off リー plate left |
| 2 | 1 | `TN_SC14.TSK` | Office wall poster (vertical slogan) 無駄なコピーは厳禁 | Done: NO WASTEFUL COPYING |
| 3 | 3 | `BA_S2120.CNS`, `BA_S2132.CNS` | Vertical shop signs on storefront (ほてる H) | Left: map layout not decoded cleanly (right pillar renders scrambled) |
| 3 | 3 | `B_GR020` | Vertical building sign | Left: a shop name, cut off by the screen edge and not legible |
| 3 | 3 | `B_GR143` | Door plaque | Left: 4–5 px kanji, not legible enough to translate |
| 3 | 2 | `YS_S0205.CNS` | Vertical signs (pillar, 町…科病院) | Left: map layout not decoded cleanly |
| 3 | 2 | `YS_S0524.CNS`, `YS_S0901.CNS` | Box label: コピー用紙 | Done: B5 / PAPER |

Already English in the original art (no change needed): `TN_SC00` (DEIT EAL awning),
`BK_SC020` (Half Moon), `B_GR150`/`B_GR160` (RED MOON), `B_GR010` (Kiyask).
