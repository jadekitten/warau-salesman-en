import os
import json
import struct
from pathlib import Path

DISC_BIN = Path(r"H:\salesman\Warau Salesman (Japan) (Track 1).bin")
OUT_DIR = Path(r"H:\salesman\work\extracted")
BOOT_DIR = Path(r"H:\salesman\work\boot")

def read_sector(f, lba):
    f.seek(lba * 2352 + 16)
    return f.read(2048)

def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    BOOT_DIR.mkdir(parents=True, exist_ok=True)

    with open(DISC_BIN, "rb") as f:
        # Save sectors 0..19 (IP/SP/PVD/etc.)
        boot_data = b"".join(read_sector(f, i) for i in range(20))
        (BOOT_DIR / "sectors_0_19.bin").write_bytes(boot_data)

        # Parse Sega CD disc header at sector 0
        s0 = boot_data[:2048]
        ip_off = struct.unpack(">I", s0[0x30:0x34])[0]
        ip_sz  = struct.unpack(">I", s0[0x34:0x38])[0]
        sp_off = struct.unpack(">I", s0[0x40:0x44])[0]
        sp_sz  = struct.unpack(">I", s0[0x44:0x48])[0]
        print(f"Sega CD Header: IP off=0x{ip_off:X} sz=0x{ip_sz:X}, SP off=0x{sp_off:X} sz=0x{sp_sz:X}")
        (BOOT_DIR / "IP.bin").write_bytes(boot_data[ip_off:ip_off+ip_sz])
        (BOOT_DIR / "SP.bin").write_bytes(boot_data[sp_off:sp_off+sp_sz])

        pvd = read_sector(f, 16)
        root_rec = pvd[156:190]
        root_lba = struct.unpack("<I", root_rec[2:6])[0]
        root_size = struct.unpack("<I", root_rec[10:14])[0]

        def list_dir(lba, size, prefix=""):
            data = b"".join(read_sector(f, lba + i) for i in range((size + 2047) // 2048))
            pos = 0
            entries = []
            while pos < size:
                rec_len = data[pos]
                if rec_len == 0:
                    pos = ((pos // 2048) + 1) * 2048
                    continue
                f_lba = struct.unpack("<I", data[pos+2:pos+6])[0]
                f_size = struct.unpack("<I", data[pos+10:pos+14])[0]
                flags = data[pos+25]
                name_len = data[pos+32]
                raw_name = data[pos+33:pos+33+name_len].decode("ascii", "replace")
                if raw_name not in ("\x00", "\x01"):
                    clean_name = raw_name.split(";")[0]
                    if flags & 2:
                        entries.extend(list_dir(f_lba, f_size, prefix + clean_name + "/"))
                    else:
                        entries.append({
                            "raw_name": raw_name,
                            "name": prefix + clean_name,
                            "lba": f_lba,
                            "size": f_size,
                            "dir_sector": lba + pos // 2048,
                            "dir_offset": pos % 2048,
                        })
                pos += rec_len
            return entries

        entries = list_dir(root_lba, root_size)
        print(f"Found {len(entries)} ISO9660 files. Extracting...")

        for e in entries:
            # Windows doesn't allow trailing dot in filename! Strip trailing '.' for local path, keep original in manifest
            local_name = e["name"].rstrip(".")
            e["local_name"] = local_name
            out_path = OUT_DIR / local_name
            out_path.parent.mkdir(parents=True, exist_ok=True)
            lba = e["lba"]
            sz = e["size"]
            n_sec = (sz + 2047) // 2048
            chunks = [read_sector(f, lba + i) for i in range(n_sec)]
            out_path.write_bytes(b"".join(chunks)[:sz])

        manifest_path = Path(r"H:\salesman\work\manifest.json")
        manifest_path.write_text(json.dumps({
            "root_lba": root_lba,
            "root_size": root_size,
            "ip": {"offset": ip_off, "size": ip_sz},
            "sp": {"offset": sp_off, "size": sp_sz},
            "files": entries
        }, indent=2), encoding="utf-8")
        print(f"Done! Extracted {len(entries)} files and wrote {manifest_path}")

if __name__ == "__main__":
    main()
