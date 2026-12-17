import json, sys
from pathlib import Path

prefixes = tuple(sys.argv[1:]) if len(sys.argv) > 1 else ("PROL", "OPEN")
recs = []
for p in sorted(Path(r"H:\salesman\work\transcript_shards").glob("shard_*.jsonl")):
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r["name"].startswith(prefixes):
                recs.append(r)
recs.sort(key=lambda r: r["name"])
print(f"Found {len(recs)} transcripts for {prefixes}:")
for r in recs:
    parts = [f"[{s['start']:.1f}-{s['end']:.1f}]{s['text']}" for s in r["segments"]]
    print(f"{r['name']:14s} ({r['duration']:4.1f}s) {' | '.join(parts)}")
