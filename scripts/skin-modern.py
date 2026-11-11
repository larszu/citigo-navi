#!/usr/bin/env python3
"""Modernisiert die Grafiken des VW-Startbildschirms (Škoda-Skin) über die Farbpaletten.

Nur Paletteneinträge der PNXF-Bilder in Bitmaps_480x272.kbi werden geändert (gleiche Größe, gleiche Pixel),
der Container wird mit scripts/ngfs.py bitgenau neu gepackt. Dadurch bleibt jedes Bild an seiner Stelle.

Farbregeln (HSV):
  - dunkle Grautöne (Helligkeit < 20 %) -> eine flache Fläche: entfernt Rasterlinien und Glanzverläufe
  - übrige Grautöne bleiben -> Fahrzeugfotos, Schrift, Kantenglättung unverändert
  - Blau/Cyan (Farbton 180-260°) -> neutrales Graphit mit leichtem Kühlton (moderne Fahrzeug-Displays)
  - Grün (70-170°)              -> einheitliches Škoda-Grün (Farbton 104°), Helligkeit bleibt
  - alles andere bleibt
Aufruf: skin-modern.py <VW_UserShell_SkodaSkin.nfs> <ausgabe.nfs> [<vorschau-ordner>]
"""
import colorsys
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HIER = Path(__file__).resolve().parent


def rgb565(v):
    return ((v >> 11) & 31) * 255 / 31, ((v >> 5) & 63) * 255 / 63, (v & 31) * 255 / 31


def zu565(r, g, b):
    return (round(r * 31 / 255) << 11) | (round(g * 63 / 255) << 5) | round(b * 31 / 255)


# Flache dunkle Stufen statt Rasterlinien und Glanzverläufen (wie aktuelle Fahrzeug-Displays)
DUNKEL_STUFEN = [(0.20, (0x12, 0x16, 0x1b))]   # eine flache Fläche: Rasterlinien und Glanz verschwinden


def umfaerben(v, foto=False):
    r, g, b = rgb565(v)
    h, s, val = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    grad = h * 360
    hell = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    if s < 0.15 and hell < (0.10 if foto else 0.20):   # Fotos (viele Farben): nur tiefer Hintergrund
        for grenze, (r2, g2, b2) in DUNKEL_STUFEN:
            if hell < grenze:
                return zu565(r2, g2, b2)
    if s < 0.15:
        return v
    if 180 <= grad <= 260:
        r2, g2, b2 = colorsys.hsv_to_rgb(210 / 360, 0.10, val * 0.92)
    elif 70 <= grad <= 170:
        r2, g2, b2 = colorsys.hsv_to_rgb(104 / 360, min(0.75, s), val)
    else:
        return v
    return zu565(r2 * 255, g2 * 255, b2 * 255)


def bilder(raw):
    """(Start, Breite, Höhe, Farbanzahl) je PNXF-Bild"""
    for m in re.finditer(rb"PNXF", raw):
        s = m.start()
        w, h, stride, n = struct.unpack_from("<HHHH", raw, s + 4)
        if 0 < w <= 2048 and 0 < h <= 2048 and 0 < n <= 4096:
            yield s, w, h, n


def rand_indizes(raw, s, w, h, n):
    """Palettenindizes, die im linken/rechten Bildrand (je 24 px) vorkommen = Hintergrund"""
    px, bpp, menge = s + 16 + 2 * n, 1 if n <= 256 else 2, set()
    for y in range(h):
        for x in list(range(min(24, w))) + list(range(max(0, w - 24), w)):
            o = px + (y * w + x) * bpp
            if o + bpp <= len(raw):
                menge.add(raw[o] if bpp == 1 else struct.unpack_from("<H", raw, o)[0])
    return menge


def palette_bearbeiten(raw):
    raw = bytearray(raw)
    geaendert = 0
    for s, w, h, n in bilder(raw):
        foto = n > 128
        rand = rand_indizes(raw, s, w, h, n) if foto and w >= 200 else set()
        for k in range(n):
            o = s + 16 + 2 * k
            alt = struct.unpack_from("<H", raw, o)[0]
            # Fotos: Hintergrundfarben (im Rand vorkommend) wie UI glätten, Fahrzeug selbst schonen
            neu = umfaerben(alt, foto=foto and k not in rand)
            if neu != alt:
                struct.pack_into("<H", raw, o, neu)
                geaendert += 1
    return bytes(raw), geaendert


def png(pfad, w, h, rows):
    def ch(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    Path(pfad).write_bytes(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + ch(b"IDAT", zlib.compress(b"".join(b"\x00" + r for r in rows), 6)) + ch(b"IEND", b""))


def bild_zeilen(raw, s, w, h, n):
    pal = [tuple(int(x) for x in rgb565(struct.unpack_from("<H", raw, s + 16 + 2 * k)[0])) for k in range(n)]
    px = s + 16 + 2 * n
    bpp = 1 if n <= 256 else 2
    rows = []
    for y in range(h):
        r = bytearray()
        for x in range(w):
            o = px + (y * w + x) * bpp
            if o + bpp > len(raw):
                r += b"\x00\x00\x00"
                continue
            i = raw[o] if bpp == 1 else struct.unpack_from("<H", raw, o)[0]
            r += bytes(pal[i] if i < n else (255, 0, 255))
        rows.append(bytes(r))
    return rows


def main():
    quelle, ziel = Path(sys.argv[1]), Path(sys.argv[2])
    vorschau = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    arbeit = Path(tempfile.mkdtemp())
    subprocess.run([sys.executable, "-I", str(HIER / "ngfs.py"), "unpack", str(quelle), str(arbeit / "d")],
                   check=True, capture_output=True)
    kbi = arbeit / "d" / "files" / "Bitmaps_480x272.kbi"
    alt = kbi.read_bytes()
    neu, k = palette_bearbeiten(alt)
    if len(neu) != len(alt):
        sys.exit("Größe hat sich geändert - Abbruch")
    kbi.write_bytes(neu)
    # Manifest-Prüfsummen der Datei anpassen, falls ngfs.py sie prüft
    man = arbeit / "d" / "manifest.json"
    m = json.loads(man.read_text())
    for f in m.get("files", []):
        if f.get("name") == "Bitmaps_480x272.kbi" and "sha256" in f:
            import hashlib
            f["sha256"] = hashlib.sha256(neu).hexdigest()
    man.write_text(json.dumps(m, indent=1, ensure_ascii=False))
    subprocess.run([sys.executable, "-I", str(HIER / "ngfs.py"), "pack", str(arbeit / "d"), str(ziel)],
                   check=True, capture_output=True)
    r = subprocess.run([sys.executable, "-I", str(HIER / "ngfs.py"), "verify", str(ziel)], capture_output=True, text=True)
    if r.returncode:
        sys.exit("Prüfung des neuen Containers fehlgeschlagen:\n" + r.stdout + r.stderr)
    print(f"{k} Paletteneinträge umgefärbt, Container geprüft: {ziel}")
    if vorschau:
        vorschau.mkdir(parents=True, exist_ok=True)
        i = 0
        for (s, w, h, n) in bilder(alt):
            if (w, h) == (480, 272) or w * h >= 200 * 100:
                png(vorschau / f"{i:03d}_{w}x{h}_vorher.png", w, h, bild_zeilen(alt, s, w, h, n))
                png(vorschau / f"{i:03d}_{w}x{h}_nachher.png", w, h, bild_zeilen(neu, s, w, h, n))
            i += 1
        print(f"Vorschau: {vorschau}")
    shutil.rmtree(arbeit, ignore_errors=True)


if __name__ == "__main__":
    main()
