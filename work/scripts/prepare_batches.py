"""
Prepares clean episode-ordered Japanese transcript batches for LLM English translation.
Filters known Whisper non-speech hallucinations (e.g. 'ご視聴ありがとうございました').
"""
import json
import sys
from pathlib import Path

SHARD_DIR = Path(r"H:\salesman\work\transcript_shards")
MERGED = Path(r"H:\salesman\work\transcripts_ja.jsonl")
BATCH_DIR = Path(r"H:\salesman\work\trans_batches")

HALLUCINATIONS = {
    "ご視聴ありがとうございました",
    "ご視聴ありがとうございました。",
    "ご視聴ありがとうございます",
    "ご視聴ありがとうございます。",
    "チャンネル登録お願いします",
    "チャンネル登録お願いします。",
    "チャンネル登録よろしくお願いします",
    "チャンネル登録よろしくお願いします。",
    "お疲れ様でした",
    "お疲れ様でした。",
    "ありがとうございました",
    "ありがとうございました。",
    "字幕は自動生成されています",
    "最後までご視聴ありがとうございました",
    "最後までご視聴ありがとうございました。",
}

def load_all_transcripts() -> dict:
    recs = {}
    if MERGED.exists():
        for line in MERGED.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                recs[r["name"]] = r
    for p in sorted(SHARD_DIR.glob("shard_*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                recs[r["name"]] = r
    return recs

def clean_record(r: dict) -> dict:
    segs = []
    dur = float(r.get("duration", 0.0))
    for s in r.get("segments", []):
        txt = s["text"].strip()
        if not txt or txt in HALLUCINATIONS:
            continue
        # Also filter "ご視聴ありがとう" substring hallucinations
        if "ご視聴ありがとう" in txt or "チャンネル登録" in txt:
            continue
        st = max(0.0, min(dur, float(s["start"])))
        en = max(st + 0.3, min(dur, float(s["end"])))
        segs.append([round(st, 2), round(en, 2), txt])
    return {
        "name": r["name"],
        "duration": round(dur, 2),
        "segments": segs,
    }

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "yuki_tano"
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    recs = load_all_transcripts()
    print(f"Loaded {len(recs)} total transcribed clips.")

    if mode == "yuki_tano":
        yuki = sorted([clean_record(r) for n, r in recs.items() if n.startswith(("YUKI", "YS_"))], key=lambda x: x["name"])
        tano = sorted([clean_record(r) for n, r in recs.items() if n.startswith("TANO")], key=lambda x: x["name"])
        print(f"YUKI: {len(yuki)} clips ({sum(1 for x in yuki if x['segments'])} with speech)")
        print(f"TANO: {len(tano)} clips ({sum(1 for x in tano if x['segments'])} with speech)")
        # Split into 2 batches each (~220-260 clips per batch)
        batches = [
            ("yuki_1", yuki[:len(yuki)//2]),
            ("yuki_2", yuki[len(yuki)//2:]),
            ("tano_1", tano[:len(tano)//2]),
            ("tano_2", tano[len(tano)//2:]),
        ]
    elif mode == "bake":
        bake = sorted([clean_record(r) for n, r in recs.items() if n.startswith(("BAKE", "B_V", "KARA", "B_OPV"))], key=lambda x: x["name"])
        print(f"BAKE+extras: {len(bake)} clips ({sum(1 for x in bake if x['segments'])} with speech)")
        # Split into 6 batches (~290 clips each)
        k = 6
        sz = (len(bake) + k - 1) // k
        batches = [(f"bake_{i+1}", bake[i*sz:(i+1)*sz]) for i in range(k)]
    else:
        raise ValueError(mode)

    for bname, items in batches:
        # Only include items with non-empty segments in the translation prompt file (empty ones automatically get [])
        non_empty = [x for x in items if x["segments"]]
        out_p = BATCH_DIR / f"in_{bname}.json"
        out_p.write_text(json.dumps(non_empty, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"  Wrote {out_p} ({len(non_empty)} spoken clips / {len(items)} total)")

if __name__ == "__main__":
    main()
