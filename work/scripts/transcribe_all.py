import json
import sys
import time
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from faster_whisper import WhisperModel

EXT = Path(r"H:\salesman\work\extracted")
INV_PATH = Path(r"H:\salesman\work\voice_inventory.json")
OUT_PATH = Path(r"H:\salesman\work\transcripts_ja.jsonl")

SRC_RATE = 22935  # RF5C164 FD=$05A3 at 12.5MHz/384 = 22934.9 Hz
DST_RATE = 16000

def decode_pcm_16k(raw: bytes) -> np.ndarray:
    arr = np.frombuffer(raw, dtype=np.uint8)
    mag = (arr & 0x7F).astype(np.float32)
    sign = np.where((arr & 0x80) != 0, 1.0, -1.0).astype(np.float32)
    audio = (sign * mag) / 127.0
    # Resample 22935 -> 16000 (16000/22935 ~ 320/459)
    audio16 = resample_poly(audio, 320, 459).astype(np.float32)
    return audio16

def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    inv = json.loads(INV_PATH.read_text(encoding="utf-8"))

    # Load already-done entries for resume
    done = set()
    if OUT_PATH.exists():
        for line in OUT_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    done.add(json.loads(line)["name"])
                except Exception:
                    pass

    # Prioritize PROL, OPEN, YUKI, TANO, then BAKE so early scenes finish first!
    def sort_key(item):
        n = item["name"]
        if n.startswith("PROL"): return (0, n)
        if n.startswith("OPEN"): return (1, n)
        if n.startswith("YUKI") or n.startswith("YS_"): return (2, n)
        if n.startswith("TANO"): return (3, n)
        return (4, n)

    todo = [x for x in sorted(inv, key=sort_key) if x["name"] not in done]
    if limit > 0:
        todo = todo[:limit]

    print(f"Total in inventory: {len(inv)}, already done: {len(done)}, to process: {len(todo)}", flush=True)
    if not todo:
        return

    model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
    t0 = time.time()
    prompt = "笑ゥせぇるすまん。喪黒福造。ドーン！バー魔の巣。"

    with open(OUT_PATH, "a", encoding="utf-8") as fout:
        for idx, item in enumerate(todo, 1):
            raw = (EXT / item["local_name"]).read_bytes()
            dur = len(raw) / float(SRC_RATE)
            audio = decode_pcm_16k(raw)
            segs_iter, info = model.transcribe(
                audio,
                language="ja",
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300, "speech_pad_ms": 150},
                initial_prompt=prompt,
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
            if idx % 25 == 0 or idx <= 10 or idx == len(todo):
                fout.flush()
                el = time.time() - t0
                rate = idx / max(el, 0.01)
                eta = (len(todo) - idx) / max(rate, 0.01)
                print(f"[{idx:4d}/{len(todo)}] ({rate:.1f}/s, ETA {eta:.0f}s) {item['name']:14s} ({dur:4.1f}s): {rec['text'][:60]}", flush=True)

if __name__ == "__main__":
    main()
