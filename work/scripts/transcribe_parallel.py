import json
import multiprocessing as mp
import time
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly

EXT = Path(r"H:\salesman\work\extracted")
INV_PATH = Path(r"H:\salesman\work\voice_inventory.json")
OUT_MERGED = Path(r"H:\salesman\work\transcripts_ja.jsonl")
SHARD_DIR = Path(r"H:\salesman\work\transcript_shards")

SRC_RATE = 22935  # RF5C164 FD=$05A3 at 12.5MHz/384

def decode_pcm_16k(raw: bytes) -> np.ndarray:
    arr = np.frombuffer(raw, dtype=np.uint8)
    mag = (arr & 0x7F).astype(np.float32)
    sign = np.where((arr & 0x80) != 0, 1.0, -1.0).astype(np.float32)
    audio = (sign * mag) / 127.0
    return resample_poly(audio, 320, 459).astype(np.float32)

def worker(worker_id: int, items: list):
    from faster_whisper import WhisperModel
    out_path = SHARD_DIR / f"shard_{worker_id}.jsonl"
    done = set()
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    done.add(json.loads(line)["name"])
                except Exception:
                    pass
    todo = [x for x in items if x["name"] not in done]
    print(f"[W{worker_id}] starting: {len(todo)}/{len(items)} clips", flush=True)
    if not todo:
        return
    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    t0 = time.time()
    with open(out_path, "a", encoding="utf-8") as fout:
        for idx, item in enumerate(todo, 1):
            raw = (EXT / item["local_name"]).read_bytes()
            dur = len(raw) / float(SRC_RATE)
            audio = decode_pcm_16k(raw)
            segs_iter, _ = model.transcribe(
                audio,
                language="ja",
                beam_size=3,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 150},
                condition_on_previous_text=False,
                no_speech_threshold=0.75,
            )
            segs = []
            for s in segs_iter:
                txt = s.text.strip()
                if txt:
                    segs.append({
                        "start": round(s.start, 2),
                        "end": round(s.end, 2),
                        "text": txt,
                    })
            rec = {
                "name": item["name"],
                "sp_key": item["sp_key"],
                "duration": round(dur, 2),
                "segments": segs,
                "text": " ".join(s["text"] for s in segs),
            }
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if idx % 50 == 0 or idx == len(todo):
                fout.flush()
                el = time.time() - t0
                rate = idx / max(el, 0.01)
                eta = (len(todo) - idx) / max(rate, 0.01)
                print(f"[W{worker_id}] {idx:4d}/{len(todo)} ({rate:.1f}/s, ETA {eta:.0f}s) {item['name']:14s}: {rec['text'][:45]}", flush=True)

def main():
    SHARD_DIR.mkdir(parents=True, exist_ok=True)
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))

    def sort_key(item):
        n = item["name"]
        if n.startswith("PROL"): return (0, n)
        if n.startswith("OPEN"): return (1, n)
        if n.startswith("YUKI") or n.startswith("YS_"): return (2, n)
        if n.startswith("TANO"): return (3, n)
        return (4, n)

    ordered = sorted(inv, key=sort_key)
    n_workers = 3
    shards = [ordered[i::n_workers] for i in range(n_workers)]

    t0 = time.time()
    procs = []
    for wid in range(n_workers):
        p = mp.Process(target=worker, args=(wid, shards[wid]))
        p.start()
        procs.append(p)
    for p in procs:
        p.join()

    # Merge all shards sorted cleanly
    all_recs = {}
    for wid in range(n_workers):
        sp = SHARD_DIR / f"shard_{wid}.jsonl"
        if sp.exists():
            for line in sp.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    all_recs[rec["name"]] = rec
    ordered_recs = [all_recs[x["name"]] for x in ordered if x["name"] in all_recs]
    with open(OUT_MERGED, "w", encoding="utf-8") as fout:
        for rec in ordered_recs:
            fout.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"MERGED {len(ordered_recs)}/{len(inv)} transcripts to {OUT_MERGED} in {time.time()-t0:.1f}s!", flush=True)

if __name__ == "__main__":
    mp.freeze_support()
    main()
