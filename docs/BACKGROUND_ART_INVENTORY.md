# Background art with Japanese text — inventory

The first pass rendered every scene-graphics file on its own
(`work/scripts/render_all_backgrounds.py`) and missed many layouts. A second pass
(2026-12-22) rebuilds scenes from the scripts that draw them
(`work/scripts/render_scenes_by_script.py`: `SEQ_*` and `B_PRG*`, about 40 s) and turned
up the items under "Found in the second pass".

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
| 1 | 1, 2, 3 | `TN_OPT0`, `TN_OPT1`, `TN_OPT2` | In-game options / save screen, and its BAR 魔の巣 sign | Done (`build_options.py`), including the hidden test menu |
| 2 | Prologue | `HAIKEI3.CNS` | Bar sign: BAR 魔の巣 | Done: MA NO SU |
| 2 | 3 | `B_GR082`, `B_GR144`, `B_GR161` | Bar sign: BAR 魔の巣 (hanging + wall sign) | Done: MA NO SU (B_GR082 columns rotated 16) |
| 2 | 3 | `B_GR100`, `B_GR130` | Stock board: 東証ダウ 終値 | Done: TSE DOW / CLOSE |
| 2 | 3 | `B_GR010` | Station: …駅 STATION, 出口 / 入口 | Done: MARUMARU / STATION / (NORTH EXIT), EXIT / ENTRY |
| 2 | 3 | `BK_SC02`–`BK_SC06`, `B_GR077`, `B_GR131`, `B_GR150`, `B_GR160` | Street signs: すいーと♥はーと, 占い館, テレクラ | Done: SWEET♥HEART, TAROT, TELE CLUB. Tiny awning label and faint vertical plate left (unreadable) |
| 2 | 2 | `YS_S1101.CNS` | Hospital sign: 町中外科 | Done: HO SP IT AL |
| 2 | 1 | `TN_SC02.TSK` | Night-street neon: カラオケ, パレス, みちのく | Done: PALACE, MICHINOKU. カラ (behind the GO disc) and the cut-off リー plate left |
| 2 | 1 | `TN_SC14.TSK` | Office wall poster (vertical slogan) 無駄なコピーは厳禁 | Done: NO WASTEFUL COPYING |
| 3 | 3 | `B_GR143` | Door plaque | Left: 4–5 px kanji, not legible enough to translate |
| 3 | 2 | `YS_S0524.CNS`, `YS_S0901.CNS` | Box label: コピー用紙 | Done: B5 / PAPER |

## Found in the second pass

Redrawn by `build_second_pass_signs.py` where marked done. Text was read from the renders; "…" marks parts not read with confidence.

| Pri | Episode | File(s) | Text | Status |
| :-: | :-- | :-- | :-- | :-- |
| 1 | 3 | `B_GR041` | Moguro's business card, full screen: 喪黒福造 もぐろふくぞう, ココロのスキマ♡お埋めします | Done: same English card as the Prologue |
| 1 | 2 | `YS_S0526` | The same card, stored as two 40x14 halves | Done |
| 1 | 3 | `B_GR011`, `B_GRT02` | Two magazine spreads: 宴会 / ドンチャン騒ぎ ココ!! / 絶好の穴場30選 / 幹事さん必見の見せどころ, and 夜のプレイスポット / お好みしだい / 金髪ギャルも. Also the cover 世紀のトレード | Done: PARTY!, GO WILD HERE!!, 30 SECRET SPOTS, HOSTS, SHOW OFF!; NIGHT SPOTS, TAKE YOUR PICK, BLONDES TOO!, TOP SECRET, WOO-HOO!; newspaper BIG TRADE. The party spread is also in the staff roll (`B_GRT02`). Body-text squiggles left (not real text) |
| 1 | 3 | `B_GR082` (not `B_GR081`) | Hand-drawn map card: スーパー, 公園, ココ, … | Done: MARKET, RICE, PARK, POLICE, HERE! |
| 2 | 3 | `B_GR050` | Bar sign: BAR 魔の巣 | Done: MA NO SU |
| 2 | 3 | `B_GR020`, `BK_OPEN` | Stock board: 東証ダウ 終値 (as already done in `B_GR100`/`B_GR130`). `B_GR020` also has a tower sign | Done, also in `B_GR070`: TSE DOW / CLOSE; tower (also in `B_GRT02`) HASEGAWA KK |
| 2 | 3 | `B_GR041` | Ticket gates: 出口 / 入口 | Done, with the hanging boards: EXIT / IN / ENTRY / OUT |
| 2 | 3 | `B_GR070`, `B_GR076` | Yakitori stall: 焼とり, とり, menu slips モツ / レバ / ハツ / タン, shop curtain | Done: YAKITORI (reversed from inside), TRIPE / LIVER / HEART / TONGUE. Next door in `B_GR070`, キャバレー ジングルベル: CABARET JINGLE BELLS |
| 2 | 3 | `BA_S2120`, `BA_S2132`, `B_GR290`, `B_GR340` | Hotel pillars: ほてる H | Done: HOTEL |
| 2 | 3 | `B_GR080`, `B_GRB00`, `B_GRT02` | Street signs: 占い館, テレクラ | Done: TAROT, TELE CLUB. `B_GR080` alley, ホテル よこ… and しょんべんするな!: HOTEL YOKO…, NO PEEING |
| 2 | 3 | `B_GR120` | Hotel sign: ホテル …, small posters | Done: same alley as `B_GR080` |
| 2 | Prologue | `PRO_C02.CNS` | Hanging plate in the alley: BAR 魔の巣 (a 320x256 zoom picture in 32x32 stamps, not a tile map) | Done: MA NO SU |
| 2 | 2 | `YS_S0701` | Shop board: ビデオテープ。 (third stream, five 16x28 map blocks) | Done: VIDEO TAPES |
| 2 | 2 | `YS_S0205` | Hospital pillar: 町中外科医院 | Done: HOSPITAL |
| 2 | 2 | `YS_S0501`, `YS_S0502` | Apartment sign: 日暮荘 | Done in `YS_S0500`, which holds the art: HIGURESO (reading assumed) |
| 3 | 3 | `B_GR053` | Magazine pile (花よ蝶よ, 女性, クールガイ, 少年, …) and the 係長 desk nameplate | Done on both layers: FLOWER & BUTTERFLY, WOMAN MAGAZINE, DIET, COOL GUY, BOYS, GAMES, LONDON COLLECTION, MIRAGE, ACCESSORIES, HEIRESS, …; nameplate CHIEF. The first letter of MIRAGE is cut off in the original, so that title is a guess |
| 3 | 3 | `B_GR075` | Sound effect: ぎゅうっ | Done: CRUNCH |
| 3 | 3 | `B_GR082` | Name plate on the apartment wall: 北風荘 | Done: KITA KAZE SO |
| 3 | 3 | `B_GR090` | Name plate by the apartment door, two tile sets: 富山宗吉, 田辺潤吉 | Done: TOYAMA, TANABE |
| 3 | 3 | `B_GR052` | Box behind the shopkeeper: おでん | Done: ODEN |
| 3 | 3 | `B_GR150`, `B_GR320`, `B_GR321`, `B_GR340` | Small alley, wall and neon signs | Done: `B_GR340` PAPAYA, SQUALL, SAKE, WAI, (UD)ON, Dee, RYU-CHAN; `B_GR150` HOTEL, YUM!. `B_GR320` is already English (PUYO PUYO); no Japanese found in `B_GR321`. The smallest `B_GR150` shop signs are unreadable and left |
| 3 | 1 | `TN_SC02`, `TN_SC04` | More neon: サウナ, 桜, わい…, …人度 | Left |
| 3 | Prologue | `HAIKEI1` | Street signs: カラーフル, ワシントントン, ローズ…, … | Done: COLORFUL, WASHINGTONTON, ROSE. 郷… poster and the big vertical sign left |
| 3 | 2 | `YS_S1301` | Tiny pole plates | Left |

## Not settled by either pass

- Some maps still render scrambled, because a subroutine loads their tiles and the renderer
  does not follow it. Text there cannot be ruled out: parts of `B_GR140`/`B_GR142`,
  `B_GR150` (64x28), `B_GR160`-`B_GR162`, `B_GR076`, `B_GR077`, `B_GR081`/`B_GR082`,
  `B_GR110`-`B_GR112`, `B_GR350`/`B_GR351` and several `SEQ_*` pieces.
- Used by the game but never rendered cleanly: `B_GRB02`, `B_GRB03`, `B_GRB05`, `B_GR073`,
  `HAIKEI34`, `HAIKEI40`, `HAIKEI41`, `YS_END00`, `YS_END08`, 
  `YS_S0702`, `YS_3DST0`, `3D_DEMO0/1/4`, `TN_OPEN`, `TN_TITLE`, `WSTTL0`, `WARASE0/1`.
- Most `TN_SC*` and `BK_SC*` art was only sampled, by matching tile edges
  (`work/scripts/render_maps_by_edges.py`, noisy). Checking these in an emulator is the reliable way.

Already English in the original art (no change needed): `TN_SC00` (DEIT EAL awning),
`BK_SC020` (Half Moon), `B_GR150`/`B_GR160` (RED MOON), `B_GR010` (Kiyask).
