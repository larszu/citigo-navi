#!/usr/bin/env python3
"""Mockups für einen modernisierten Startbildschirm (480x272), als SVG + PNG (rsvg-convert).

Stil: flache dunkle Flächen, Linien-Symbole, ein Akzent (Škoda „Electric Green"), große Ziele für den Finger.
Nur Entwurf zum Abstimmen - auf dem Gerät müssen neue Grafiken in die vorhandenen Bildgrößen passen.
"""
import math
import subprocess
import sys
from pathlib import Path

BG, KACHEL, KACHEL2, TEXT, LEISE, AKZENT, WARN, ROT = "#0d1014", "#1a1f26", "#232a33", "#eef2f5", "#8b96a3", "#78faae", "#ffb020", "#ff4d4d"
FONT = 'font-family="Helvetica Neue, Helvetica, Arial, sans-serif"'


def svg(inhalt):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="272" viewBox="0 0 480 272">'
            f'<rect width="480" height="272" fill="{BG}"/>{inhalt}</svg>')


def statusleiste(titel=""):
    return (f'<text x="16" y="22" {FONT} font-size="15" fill="{TEXT}" font-weight="600">{titel}</text>'
            f'<text x="240" y="22" {FONT} font-size="15" fill="{TEXT}" text-anchor="middle" font-weight="600">14:32</text>'
            f'<text x="402" y="22" {FONT} font-size="13" fill="{LEISE}" text-anchor="end">8 °C</text>'
            # Bluetooth-Symbol + Netz
            f'<path d="M414 11l9 8-4.5 4V7l4.5 4-9 8" stroke="{AKZENT}" stroke-width="1.6" fill="none" stroke-linejoin="round"/>'
            f'<g fill="{TEXT}"><rect x="436" y="18" width="3" height="4"/><rect x="441" y="15" width="3" height="7"/>'
            f'<rect x="446" y="12" width="3" height="10"/><rect x="451" y="9" width="3" height="13" opacity="0.35"/></g>'
            f'<rect x="458" y="11" width="14" height="9" rx="2" stroke="{TEXT}" fill="none" stroke-width="1.3"/>'
            f'<rect x="460" y="13" width="8" height="5" fill="{TEXT}"/>')


# --- Linien-Symbole (24x24, Strich 2) ---
def sym(name, x, y, s=1.0, farbe=TEXT):
    st = f'stroke="{farbe}" stroke-width="{2/s:.2f}" fill="none" stroke-linecap="round" stroke-linejoin="round"'
    pfade = {
        "navi": f'<path d="M12 2l8 19-8-4-8 4z" {st}/>',
        "telefon": f'<path d="M5 3h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 12l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 5a2 2 0 0 1 2-2z" {st}/>',
        "musik": f'<path d="M9 18V5l11-2v13" {st}/><circle cx="6" cy="18" r="3" {st}/><circle cx="17" cy="16" r="3" {st}/>',
        "auto": f'<path d="M3 13l2-5a2 2 0 0 1 2-1h10a2 2 0 0 1 2 1l2 5v5h-3v-2H6v2H3z" {st}/><path d="M3 13h18" {st}/>'
                f'<circle cx="7.5" cy="15.5" r="0.6" fill="{farbe}"/><circle cx="16.5" cy="15.5" r="0.6" fill="{farbe}"/>',
        "bilder": f'<rect x="3" y="4" width="18" height="16" rx="2" {st}/><circle cx="9" cy="10" r="2" {st}/><path d="M21 16l-5-5-9 9" {st}/>',
        "einst": f'<circle cx="12" cy="12" r="3" {st}/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1" {st}/>',
        "eco": f'<path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15" {st}/><path d="M5 19l8-8" {st}/>',
        "park": f'<rect x="4" y="3" width="16" height="18" rx="3" {st}/><path d="M10 17V7h3a3 3 0 0 1 0 6h-3" {st}/>',
    }
    return f'<g transform="translate({x} {y}) scale({s})">{pfade[name]}</g>'


def start():
    kacheln = [("navi", "Navigation", "Würzburg · 12 min"), ("telefon", "Telefon", "iPhone verbunden"),
               ("musik", "Medien", "Bluetooth-Audio"), ("auto", "Fahrzeug", "Alles in Ordnung"),
               ("eco", "Fahrdaten", "5,1 l/100 km"), ("einst", "Einstellungen", "")]
    t = statusleiste()
    for i, (s, name, info) in enumerate(kacheln):
        x, y = 12 + (i % 3) * 156, 36 + (i // 3) * 116
        hervor = i == 0
        t += f'<rect x="{x}" y="{y}" width="148" height="108" rx="14" fill="{KACHEL2 if hervor else KACHEL}"/>'
        if hervor:
            t += f'<rect x="{x}" y="{y}" width="148" height="108" rx="14" fill="none" stroke="{AKZENT}" stroke-width="1.5" opacity="0.6"/>'
        t += sym(s, x + 16, y + 16, 1.4, AKZENT if hervor else TEXT)
        t += f'<text x="{x+16}" y="{y+78}" {FONT} font-size="16" fill="{TEXT}" font-weight="600">{name}</text>'
        if info:
            t += f'<text x="{x+16}" y="{y+96}" {FONT} font-size="12" fill="{LEISE}">{info}</text>'
    return svg(t)


def ring(cx, cy, r, anteil, farbe, breite=10, start=135, umfang=270):
    def pkt(a):
        w = math.radians(a)
        return cx + r * math.cos(w), cy + r * math.sin(w)
    x0, y0 = pkt(start)
    x1, y1 = pkt(start + umfang)
    xa, ya = pkt(start + umfang * anteil)
    bahn = f'<path d="M{x0:.1f} {y0:.1f} A{r} {r} 0 1 1 {x1:.1f} {y1:.1f}" stroke="{KACHEL2}" stroke-width="{breite}" fill="none" stroke-linecap="round"/>'
    gross = 1 if umfang * anteil > 180 else 0
    wert = f'<path d="M{x0:.1f} {y0:.1f} A{r} {r} 0 {gross} 1 {xa:.1f} {ya:.1f}" stroke="{farbe}" stroke-width="{breite}" fill="none" stroke-linecap="round"/>'
    return bahn + wert


def instrumente():
    t = statusleiste("Fahrzeug")
    for cx, anteil, wert, einheit, name, farbe in ((120, 0.38, "2.450", "U/min", "Drehzahl", AKZENT),
                                                   (360, 0.55, "92", "°C", "Kühlmittel", AKZENT)):
        t += f'<rect x="{cx-108}" y="36" width="216" height="180" rx="16" fill="{KACHEL}"/>'
        t += ring(cx, 128, 66, anteil, farbe)
        t += f'<text x="{cx}" y="134" {FONT} font-size="34" fill="{TEXT}" text-anchor="middle" font-weight="300">{wert}</text>'
        t += f'<text x="{cx}" y="156" {FONT} font-size="13" fill="{LEISE}" text-anchor="middle">{einheit}</text>'
        t += f'<text x="{cx}" y="206" {FONT} font-size="14" fill="{TEXT}" text-anchor="middle">{name}</text>'
    chips = [("Außen", "8 °C"), ("Öl", "96 °C"), ("Gang", "4 → 5"), ("Bordnetz", "14,2 V")]
    for i, (a, b) in enumerate(chips):
        x = 12 + i * 117
        t += f'<rect x="{x}" y="224" width="111" height="40" rx="10" fill="{KACHEL}"/>'
        t += f'<text x="{x+12}" y="240" {FONT} font-size="11" fill="{LEISE}">{a}</text>'
        t += f'<text x="{x+12}" y="257" {FONT} font-size="15" fill="{TEXT}" font-weight="600">{b}</text>'
    return svg(t)


def parkhilfe():
    t = statusleiste("Parkhilfe")
    # Auto von oben, schlicht
    t += (f'<rect x="214" y="102" width="52" height="96" rx="20" fill="#d7dde3"/>'
          f'<rect x="219" y="120" width="42" height="22" rx="6" fill="#2c343d"/>'
          f'<rect x="221" y="166" width="38" height="17" rx="5" fill="#2c343d"/>')
    # Abstandsbögen hinten (rot nah, gelb mittel, grün fern) und vorne
    def boegen(cy, nach_oben, stufen):
        s = ""
        for i, farbe in enumerate(stufen):
            r = 30 + i * 11
            y0 = cy + (-1 if nach_oben else 1) * 0
            for seg in range(3):
                a0 = (200 + seg * 47) if nach_oben else (20 + seg * 47)
                a1 = a0 + 40
                p0 = (240 + r * math.cos(math.radians(a0)), y0 + r * math.sin(math.radians(a0)))
                p1 = (240 + r * math.cos(math.radians(a1)), y0 + r * math.sin(math.radians(a1)))
                aktiv = farbe if not (seg == 1 and i == 0 and not nach_oben) else farbe
                s += (f'<path d="M{p0[0]:.1f} {p0[1]:.1f} A{r} {r} 0 0 1 {p1[0]:.1f} {p1[1]:.1f}" '
                      f'stroke="{aktiv}" stroke-width="9" fill="none" stroke-linecap="round"/>')
        return s
    t += boegen(112, True, [KACHEL2, KACHEL2, AKZENT])
    t += boegen(188, False, [ROT, WARN, AKZENT])
    t += f'<rect x="330" y="196" width="138" height="64" rx="14" fill="{KACHEL}"/>'
    t += f'<text x="399" y="226" {FONT} font-size="26" fill="{ROT}" text-anchor="middle" font-weight="600">35 cm</text>'
    t += f'<text x="399" y="247" {FONT} font-size="12" fill="{LEISE}" text-anchor="middle">hinten Mitte</text>'
    return svg(t)


def fahrdaten():
    t = statusleiste("Fahrdaten · seit Start")
    t += f'<rect x="12" y="36" width="190" height="228" rx="16" fill="{KACHEL}"/>'
    t += ring(107, 140, 62, 0.72, AKZENT, breite=12)
    t += f'<text x="107" y="140" {FONT} font-size="34" fill="{TEXT}" text-anchor="middle" font-weight="300">72</text>'
    t += f'<text x="107" y="162" {FONT} font-size="12" fill="{LEISE}" text-anchor="middle">Eco-Wert</text>'
    t += f'<text x="107" y="244" {FONT} font-size="12" fill="{LEISE}" text-anchor="middle">früher hochschalten: +4</text>'
    werte = [("Ø Verbrauch", "5,1", "l/100 km"), ("Strecke", "38,4", "km"), ("Fahrzeit", "0:46", "h"), ("Ø Tempo", "50", "km/h")]
    for i, (a, b, c) in enumerate(werte):
        x, y = 210 + (i % 2) * 134, 36 + (i // 2) * 116
        t += f'<rect x="{x}" y="{y}" width="126" height="108" rx="14" fill="{KACHEL}"/>'
        t += f'<text x="{x+14}" y="{y+26}" {FONT} font-size="12" fill="{LEISE}">{a}</text>'
        t += f'<text x="{x+14}" y="{y+70}" {FONT} font-size="32" fill="{TEXT}" font-weight="300">{b}</text>'
        t += f'<text x="{x+14}" y="{y+92}" {FONT} font-size="12" fill="{LEISE}">{c}</text>'
    # kleines Verbrauchs-Balkendiagramm in der ersten Kachel
    return svg(t)


def symbole():
    t = f'<text x="16" y="28" {FONT} font-size="15" fill="{TEXT}" font-weight="600">Symbolsatz (Linie 2 px, abgerundet)</text>'
    namen = [("navi", "Navigation"), ("telefon", "Telefon"), ("musik", "Medien"), ("auto", "Fahrzeug"),
             ("eco", "Fahrdaten"), ("park", "Parkhilfe"), ("bilder", "Bilder"), ("einst", "Einstellungen")]
    for i, (s, n) in enumerate(namen):
        x, y = 16 + (i % 4) * 116, 50 + (i // 4) * 110
        t += f'<rect x="{x}" y="{y}" width="104" height="98" rx="14" fill="{KACHEL}"/>'
        t += sym(s, x + 28, y + 14, 2.0, AKZENT if i == 0 else TEXT)
        t += f'<text x="{x+52}" y="{y+86}" {FONT} font-size="12" fill="{LEISE}" text-anchor="middle">{n}</text>'
    return svg(t)


def main():
    ziel = Path(sys.argv[1])
    ziel.mkdir(parents=True, exist_ok=True)
    for name, f in (("1_start", start), ("2_instrumente", instrumente), ("3_parkhilfe", parkhilfe),
                    ("4_fahrdaten", fahrdaten), ("5_symbole", symbole)):
        p = ziel / f"{name}.svg"
        p.write_text(f())
        subprocess.run(["rsvg-convert", "-w", "960", "-h", "544", str(p), "-o", str(ziel / f"{name}.png")], check=True)
        print(ziel / f"{name}.png")


if __name__ == "__main__":
    main()
