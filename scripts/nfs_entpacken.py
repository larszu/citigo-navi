#!/usr/bin/env python3
"""Entpackt Navigon-.nfs-Container (Blöcke à 4 KB, einzeln zlib) zu einem Rohabbild
und schneidet darin eingebettete Bilder (PNG/BMP) heraus. Nur lesend."""
import re, struct, sys, zlib
from pathlib import Path

def rohabbild(d: bytes) -> bytes:
    out, i = bytearray(), 0
    while i < len(d) - 2:
        if d[i] == 0x78 and d[i+1] in (0x01, 0x5e, 0x9c, 0xda):
            try:
                o = zlib.decompressobj(); blk = o.decompress(d[i:i+16384])
                if o.eof and len(blk) >= 512:
                    out += blk; i += len(d[i:i+16384]) - len(o.unused_data); continue
            except zlib.error:
                pass
        i += 1
    return bytes(out)

def bilder(raw: bytes, ziel: Path):
    n = 0
    for m in re.finditer(rb"\x89PNG\r\n\x1a\n", raw):
        e = raw.find(b"IEND", m.start())
        if e > 0:
            png = raw[m.start():e+8]; w, h = struct.unpack(">II", png[16:24])
            (ziel / f"png_{n:03d}_{w}x{h}.png").write_bytes(png); n += 1
    for m in re.finditer(rb"BM", raw):
        s = m.start()
        if s + 54 > len(raw): continue
        size, = struct.unpack("<I", raw[s+2:s+6]); off, = struct.unpack("<I", raw[s+10:s+14])
        hdr, = struct.unpack("<I", raw[s+14:s+18])
        if hdr in (40, 108, 124) and 54 <= off < 2048 and 64 < size < 4_000_000 and s + size <= len(raw):
            w, h = struct.unpack("<ii", raw[s+18:s+26])
            if 0 < w < 2000 and 0 < abs(h) < 2000:
                (ziel / f"bmp_{n:03d}_{w}x{abs(h)}.bmp").write_bytes(raw[s:s+size]); n += 1
    return n

if __name__ == "__main__":
    src, ziel = Path(sys.argv[1]), Path(sys.argv[2]); ziel.mkdir(parents=True, exist_ok=True)
    raw = rohabbild(src.read_bytes()); (ziel / "roh.bin").write_bytes(raw)
    print(f"{src.name}: roh {len(raw)} B, Bilder {bilder(raw, ziel)}")
