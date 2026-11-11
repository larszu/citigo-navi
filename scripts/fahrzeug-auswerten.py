#!/usr/bin/env python3
"""Wertet den Fahrzeugdaten-Mitschnitt (citigo_probe) gegen den GPS-Mitschnitt (Navit-GPX) aus.

Findet die Speicherstellen, deren Verlauf am besten zur GPS-Geschwindigkeit passt
(8/16 bit, little/big endian, linear skaliert). Außerdem: Stellen, die sich langsam
ändern (Temperaturen) und die sich schnell ändern (Drehzahl).

Aufruf: fahrzeug-auswerten.py <probe_*.txt> <track_*.gpx> [weitere gpx ...]
"""
import math
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone


def lese_probe(pfad):
    groesse, voll, zeilen = None, None, []
    with open(pfad, encoding="ascii", errors="replace") as f:
        for z in f:
            z = z.strip()
            if z.startswith("GROESSE "):
                groesse = int(z.split()[1])
            elif z.startswith("VOLL "):
                voll = bytearray.fromhex(z[5:])
            elif re.match(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", z):
                teile = z.split()
                t = datetime.strptime(teile[0] + " " + teile[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()
                aend = []
                for a in teile[3:]:
                    o, w = a.split("=")
                    aend.append((int(o, 16), int(w, 16)))
                zeilen.append((t, aend))
    if voll is None:
        raise SystemExit("keine VOLL-Zeile")
    zustand, reihe = bytearray(voll), []
    for t, aend in zeilen:
        for o, w in aend:
            if o < len(zustand):
                zustand[o] = w
        reihe.append((t, bytes(zustand)))
    return groesse, reihe


def lese_gpx(pfade):
    punkte = []
    for p in pfade:
        for el in ET.parse(p).iter():
            if el.tag.endswith("trkpt"):
                t = v = None
                for k in el:
                    if k.tag.endswith("time") and k.text:
                        t = datetime.fromisoformat(k.text.replace("Z", "+00:00")).timestamp()
                    elif k.tag.endswith("speed") and k.text:
                        v = float(k.text)
                if t is not None and v is not None:
                    punkte.append((t, v))
    punkte.sort()
    return punkte


def gps_bei(punkte, t):
    lo, hi = 0, len(punkte) - 1
    if not punkte or t < punkte[0][0] - 2 or t > punkte[-1][0] + 2:
        return None
    while lo < hi:
        mid = (lo + hi) // 2
        if punkte[mid][0] < t:
            lo = mid + 1
        else:
            hi = mid
    return punkte[lo][1] if abs(punkte[lo][0] - t) <= 2 else None


def korrelation(xs, ys):
    n = len(xs)
    if n < 20:
        return 0.0
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0 or syy == 0:
        return 0.0
    return sxy / math.sqrt(sxx * syy)


def lineare_skala(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return a, my - a * mx


def kandidaten(reihe, punkte):
    paare = [(s, gps_bei(punkte, t)) for t, s in reihe]
    paare = [(s, v) for s, v in paare if v is not None]
    if len(paare) < 20:
        return [], len(paare)
    groesse = len(paare[0][0])
    vs = [v for _, v in paare]
    erg = []
    for o in range(groesse):
        for art, breite in (("u8", 1), ("u16le", 2), ("u16be", 2)):
            if o + breite > groesse:
                continue
            if art == "u8":
                xs = [s[o] for s, _ in paare]
            elif art == "u16le":
                xs = [s[o] | s[o + 1] << 8 for s, _ in paare]
            else:
                xs = [s[o] << 8 | s[o + 1] for s, _ in paare]
            r = korrelation(xs, vs)
            if r > 0.9:
                a, b = lineare_skala(xs, vs)
                erg.append((r, o, art, a, b))
    erg.sort(reverse=True)
    return erg, len(paare)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    groesse, reihe = lese_probe(sys.argv[1])
    punkte = lese_gpx(sys.argv[2:])
    erg, n = kandidaten(reihe, punkte)
    print(f"Speicher {groesse} Byte, {len(reihe)} Zeitpunkte, {n} mit GPS-Geschwindigkeit")
    print("Geschwindigkeit (GPS m/s ~ a*Wert+b), beste Treffer:")
    for r, o, art, a, b in erg[:10]:
        print(f"  Offset 0x{o:04x} {art:6s} r={r:.4f}  km/h = {a*3.6:.5f}*Wert {b*3.6:+.2f}")
    # Änderungsverhalten: Anzahl Änderungen je Byte
    zaehl = [0] * (groesse or 0)
    for i in range(1, len(reihe)):
        a, b = reihe[i - 1][1], reihe[i][1]
        for o in range(len(a)):
            if a[o] != b[o]:
                zaehl[o] += 1
    aktiv = sorted(((c, o) for o, c in enumerate(zaehl) if c), reverse=True)
    print("Bytes, die sich ändern (Anzahl Änderungen):")
    print("  " + ", ".join(f"0x{o:04x}:{c}" for c, o in aktiv[:60]))


if __name__ == "__main__":
    main()
