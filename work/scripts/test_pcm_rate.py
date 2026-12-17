from pathlib import Path
import numpy as np
import wave
from faster_whisper import WhisperModel

EXT = Path(r"H:\salesman\work\extracted")
out_dir = Path(r"H:\salesman\work\test_wav")
out_dir.mkdir(parents=True, exist_ok=True)

def decode_rf5c164(raw: bytes) -> np.ndarray:
    arr = np.frombuffer(raw, dtype=np.uint8)
    mag = (arr & 0x7F).astype(np.int16)
    sign = np.where((arr & 0x80) != 0, 1, -1)
    pcm = (sign * mag) * 256
    return pcm.astype(np.int16)

samples = ["PROL0001.PCM", "OPEN0001.PCM", "YUKI0001.PCM", "TANO0005.PCM", "BAKE0002"]
for fn in samples:
    raw = (EXT / fn).read_bytes()
    pcm = decode_rf5c164(raw)
    for sr in [11025, 16000, 16304, 22050, 32000]:
        wp = out_dir / f"{fn}_{sr}.wav"
        with wave.open(str(wp), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())

print("Loading faster-whisper...")
model = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
for sr in [11025, 16000, 16304, 22050, 32000]:
    raw_len = (EXT / "PROL0001.PCM").stat().st_size
    segs, info = model.transcribe(str(out_dir / f"PROL0001.PCM_{sr}.wav"), language="ja")
    txt = " ".join(s.text.strip() for s in segs)
    print(f"PROL0001 @ {sr:5d}Hz ({raw_len/sr:5.2f}s): {txt}")

print("\nTesting all 5 samples at 16000Hz and 22050Hz:")
for fn in samples:
    raw_len = (EXT / fn).stat().st_size
    for sr in [16000, 22050]:
        segs, _ = model.transcribe(str(out_dir / f"{fn}_{sr}.wav"), language="ja")
        txt = " ".join(s.text.strip() for s in segs)
        print(f"  {fn:14s} @ {sr}Hz ({raw_len/sr:5.2f}s): {txt}")
