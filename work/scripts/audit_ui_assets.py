r"""Audits all non-voice files on the disc to inventory every menu, map, title card, font, and text asset."""
import collections
from pathlib import Path

ext = Path(r"H:\salesman\work\extracted")
by_ext = collections.defaultdict(list)
for p in sorted(ext.iterdir()):
    by_ext[p.suffix.upper()].append((p.name, p.stat().st_size))

print("=== FILE EXTENSIONS SUMMARY ===")
for k, v in sorted(by_ext.items()):
    label = k if k else "(none)"
    print(f"  {label:10s}: {len(v):4d} files")

for k in sorted(by_ext):
    if k in (".PCM", ".SEQ"):
        continue
    items = by_ext[k]
    if k == "":
        items = [
            (n, s) for n, s in items
            if not (n.startswith(("BAKE", "B_V", "KARA", "B_OPV")) and any(c.isdigit() for c in n))
        ]
    label = k if k else "(none)"
    print(f"\n--- Extension {label} ({len(items)} files) ---")
    for n, s in items[:150]:
        print(f"  {n:16s} {s:8d}B")
    if len(items) > 150:
        print(f"  ... (+{len(items) - 150} more)")
