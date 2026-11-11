#!/usr/bin/env python3
"""Dekodiert Navigon-PNXF-Bilder aus einem entpackten .nfs-Rohabbild (siehe nfs_entpacken.py) zu PNG.
Format (abgeleitet): 'PNXF' u16 Breite, u16 Höhe, u16 Zeilenbreite, u16 Farbanzahl, 6 Byte Rest,
Palette Farbanzahl x RGB565 (LE), danach Pixelindizes."""
import re, struct, sys, zlib
from pathlib import Path

def png(path, w, h, rows):
    def ch(t, b): return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    data = b"".join(b"\x00" + r for r in rows)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + ch(b"IDAT", zlib.compress(data, 6)) + ch(b"IEND", b""))

def rgb(v): return ((v >> 11) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3)

def main(raw_path, ziel):
    raw = Path(raw_path).read_bytes(); ziel = Path(ziel); ziel.mkdir(parents=True, exist_ok=True)
    pos = [m.start() for m in re.finditer(rb"PNXF", raw)] + [len(raw)]
    stat = {}
    for i, s in enumerate(pos[:-1]):
        w, h, stride, n = struct.unpack("<HHHH", raw[s+4:s+12])
        if not (0 < w <= 2048 and 0 < h <= 2048): continue
        pal_off = s + 12 + 4
        pal = [rgb(struct.unpack("<H", raw[pal_off+2*k:pal_off+2*k+2])[0]) for k in range(n)]
        px = pal_off + 2 * n
        avail = pos[i+1] - px
        bpp = 1 if n <= 256 else 2
        if avail < w * h * bpp:
            stat["zu kurz/komprimiert"] = stat.get("zu kurz/komprimiert", 0) + 1; continue
        rows = []
        for y in range(h):
            r = bytearray()
            for x in range(w):
                o = px + (y * w + x) * bpp
                idx = raw[o] if bpp == 1 else struct.unpack("<H", raw[o:o+2])[0]
                r += bytes(pal[idx] if idx < n else (255, 0, 255))
            rows.append(bytes(r))
        png(ziel / f"pnx_{i:03d}_{w}x{h}_{n}f.png", w, h, rows)
        stat["ok"] = stat.get("ok", 0) + 1
    print(stat)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
