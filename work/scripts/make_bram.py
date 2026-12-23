"""Write a formatted, empty 8 KB Mega-CD backup RAM image over a MAME nvram file: make_bram.py FILE [FILE...]"""
import sys
def image(size=0x2000):
    free = (size // 64 - 3).to_bytes(2, "big")
    tail = b"_" * 11 + b"\0\0\0\0\x40" + free * 4 + b"\0" * 8 + b"SEGA_CD_ROM\0\x01\0\0\0" + b"RAM_CARTRIDGE___"
    return b"\0" * (size - 64) + tail
if __name__ == "__main__":
    for p in sys.argv[1:]: open(p, "wb").write(image())
