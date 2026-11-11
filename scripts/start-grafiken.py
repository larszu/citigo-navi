#!/usr/bin/env python3
"""Erzeugt die vorgerenderten Grafiken für „Citigo Start" (480x272, 24-bit BMP) aus dem Mockup-Stil.

Statische Teile (Kacheln, Symbole, Beschriftungen, leere Ringbahnen) kommen als Hintergrundbild,
dynamische Teile zeichnet das Programm: Texte per GDI, Ringe als vorgerenderte Stufen (0..40).
Ausgabe-Ordner: bg_start.bmp, bg_fahrzeug.bmp, bg_fahrdaten.bmp, ring_gross.bmp (41 Stufen nebeneinander),
ring_eco.bmp, layout.ini (Rechtecke für Berührung und Texte).
"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

spec = importlib.util.spec_from_file_location("m", Path(__file__).with_name("mockup-startbildschirm.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

STUFEN = 21


def png_zu_bmp(png: Path, bmp: Path):
    """PNG (RGB/RGBA, 8 bit, nicht interlaced, von rsvg) -> 24-bit BMP (unten nach oben)"""
    b = png.read_bytes()
    w, h, tiefe, farbtyp = struct.unpack(">IIBB", b[16:26])
    i, dat = 8, b""
    while i < len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        if b[i + 4:i + 8] == b"IDAT":
            dat += b[i + 8:i + 8 + n]
        i += 12 + n
    roh = zlib.decompress(dat)
    bpp = 4 if farbtyp == 6 else 3
    zeilen, vor, pos = [], bytearray(w * bpp), 0
    for _ in range(h):
        f = roh[pos]
        z = bytearray(roh[pos + 1:pos + 1 + w * bpp])
        pos += 1 + w * bpp
        for x in range(len(z)):
            a = z[x - bpp] if x >= bpp else 0
            o = vor[x]
            c = vor[x - bpp] if x >= bpp else 0
            if f == 1:
                z[x] = (z[x] + a) & 255
            elif f == 2:
                z[x] = (z[x] + o) & 255
            elif f == 3:
                z[x] = (z[x] + ((a + o) >> 1)) & 255
            elif f == 4:
                p = a + o - c
                pa, pb, pc = abs(p - a), abs(p - o), abs(p - c)
                z[x] = (z[x] + (a if pa <= pb and pa <= pc else o if pb <= pc else c)) & 255
        zeilen.append(bytes(z))
        vor = z
    zeile_bytes = (w * 3 + 3) & ~3
    pixel = bytearray()
    for z in reversed(zeilen):
        r = bytearray()
        for x in range(w):
            rr, gg, bb = z[x * bpp], z[x * bpp + 1], z[x * bpp + 2]
            if bpp == 4:   # auf Hintergrund mischen
                a = z[x * bpp + 3] / 255
                hg = (0x0d, 0x10, 0x14)
                rr, gg, bb = (round(v * a + h_ * (1 - a)) for v, h_ in zip((rr, gg, bb), hg))
            r += bytes((bb, gg, rr))
        r += b"\0" * (zeile_bytes - len(r))
        pixel += r
    kopf = struct.pack("<2sIHHI", b"BM", 54 + len(pixel), 0, 0, 54)
    info = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(pixel), 2835, 2835, 0, 0)
    bmp.write_bytes(kopf + info + pixel)


def render(svg_text: str, ziel: Path, w=480, h=272):
    with tempfile.TemporaryDirectory() as t:
        s, p = Path(t) / "a.svg", Path(t) / "a.png"
        s.write_text(svg_text)
        subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), str(s), "-o", str(p)], check=True)
        png_zu_bmp(p, ziel)


def ohne_dynamik_start():
    t = m.statusleiste().split('<text x="240"')[0]          # nur linker Teil: Uhr/Status zeichnet das Programm
    namen = [("navi", "Navigation"), ("telefon", "Telefon"), ("musik", "Medien"),
             ("auto", "Fahrzeug"), ("eco", "Fahrdaten"), ("einst", "Einstellungen")]
    for i, (s, name) in enumerate(namen):
        x, y = 12 + (i % 3) * 156, 36 + (i // 3) * 116
        t += f'<rect x="{x}" y="{y}" width="148" height="108" rx="14" fill="{m.KACHEL2 if i == 0 else m.KACHEL}"/>'
        if i == 0:
            t += f'<rect x="{x}" y="{y}" width="148" height="108" rx="14" fill="none" stroke="{m.AKZENT}" stroke-width="1.5" opacity="0.6"/>'
        t += m.sym(s, x + 16, y + 16, 1.4, m.AKZENT if i == 0 else m.TEXT)
        t += f'<text x="{x+16}" y="{y+78}" {m.FONT} font-size="16" fill="{m.TEXT}" font-weight="600">{name}</text>'
    return m.svg(t)


def zurueck_knopf():
    return (f'<rect x="8" y="5" width="70" height="24" rx="12" fill="{m.KACHEL}"/>'
            f'<path d="M24 11l-6 6 6 6" stroke="{m.TEXT}" stroke-width="2" fill="none" stroke-linecap="round"/>'
            f'<text x="32" y="22" {m.FONT} font-size="13" fill="{m.TEXT}">Start</text>')


def ohne_dynamik_fahrzeug():
    t = zurueck_knopf() + f'<text x="90" y="22" {m.FONT} font-size="15" fill="{m.TEXT}" font-weight="600">Fahrzeug</text>'
    for cx, einheit, name in ((120, "U/min", "Drehzahl"), (360, "°C", "Kühlmittel")):
        t += f'<rect x="{cx-108}" y="36" width="216" height="180" rx="16" fill="{m.KACHEL}"/>'
        t += f'<text x="{cx}" y="156" {m.FONT} font-size="13" fill="{m.LEISE}" text-anchor="middle">{einheit}</text>'
        t += f'<text x="{cx}" y="206" {m.FONT} font-size="14" fill="{m.TEXT}" text-anchor="middle">{name}</text>'
    for i, a in enumerate(("Außen", "Öl", "Gang", "Bordnetz")):
        x = 12 + i * 117
        t += f'<rect x="{x}" y="224" width="111" height="40" rx="10" fill="{m.KACHEL}"/>'
        t += f'<text x="{x+12}" y="240" {m.FONT} font-size="11" fill="{m.LEISE}">{a}</text>'
    return m.svg(t)


def ohne_dynamik_fahrdaten():
    t = zurueck_knopf() + f'<text x="90" y="22" {m.FONT} font-size="15" fill="{m.TEXT}" font-weight="600">Fahrdaten · seit Start</text>'
    t += f'<rect x="12" y="36" width="190" height="228" rx="16" fill="{m.KACHEL}"/>'
    t += f'<text x="107" y="162" {m.FONT} font-size="12" fill="{m.LEISE}" text-anchor="middle">Eco-Wert</text>'
    for i, (a, c) in enumerate((("Ø Verbrauch", "l/100 km"), ("Strecke", "km"), ("Fahrzeit", "h"), ("Ø Tempo", "km/h"))):
        x, y = 210 + (i % 2) * 134, 36 + (i // 2) * 116
        t += f'<rect x="{x}" y="{y}" width="126" height="108" rx="14" fill="{m.KACHEL}"/>'
        t += f'<text x="{x+14}" y="{y+26}" {m.FONT} font-size="12" fill="{m.LEISE}">{a}</text>'
        t += f'<text x="{x+14}" y="{y+92}" {m.FONT} font-size="12" fill="{m.LEISE}">{c}</text>'
    return m.svg(t)


def ring_streifen(r, breite, kasten, cx, cy, hg):
    """41 Ringstufen nebeneinander, je kasten x kasten Pixel"""
    teile = []
    for i in range(STUFEN):
        anteil = i / (STUFEN - 1)
        g = m.ring(cx, cy, r, max(anteil, 0.0001), m.AKZENT, breite=breite)
        if i == 0:
            g = g.split("/>")[0] + "/>"     # nur Bahn
        teile.append(f'<g transform="translate({i*kasten} 0)"><rect width="{kasten}" height="{kasten}" fill="{hg}"/>{g}</g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{kasten*STUFEN}" height="{kasten}" '
            f'viewBox="0 0 {kasten*STUFEN} {kasten}">' + "".join(teile) + "</svg>")


LAYOUT = """; Citigo Start - Bildschirmaufteilung (von start-grafiken.py erzeugt)
[start]
kachel1=12,36,148,108,navigation
kachel2=168,36,148,108,telefon
kachel3=324,36,148,108,medien
kachel4=12,152,148,108,fahrzeug
kachel5=168,152,148,108,fahrdaten
kachel6=324,152,148,108,einstellungen
[zurueck]
knopf=0,0,90,34
[ring]
stufen=21
gross_kasten=160
gross_mitte=80,80
eco_kasten=150
"""


def main():
    ziel = Path(sys.argv[1])
    ziel.mkdir(parents=True, exist_ok=True)
    render(ohne_dynamik_start(), ziel / "bg_start.bmp")
    render(ohne_dynamik_fahrzeug(), ziel / "bg_fahrzeug.bmp")
    render(ohne_dynamik_fahrdaten(), ziel / "bg_fahrdaten.bmp")
    render(ring_streifen(66, 10, 160, 80, 80, m.KACHEL), ziel / "ring_gross.bmp", 160 * STUFEN, 160)
    render(ring_streifen(62, 12, 150, 75, 75, m.KACHEL), ziel / "ring_eco.bmp", 150 * STUFEN, 150)
    (ziel / "layout.ini").write_text(LAYOUT)
    for f in sorted(ziel.iterdir()):
        print(f.name, f.stat().st_size)


if __name__ == "__main__":
    main()
