#!/usr/bin/env python3
"""Vorschau von „Citigo Start" wie auf dem Gerät: echte Gerätegrafiken (BMP) + Texte an den Pixelpositionen
aus geraet/start/citigo_start.c. Schrift auf dem Mac: Arial/Helvetica statt der CE-Arial (leicht abweichend)."""
import base64
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATEN = ROOT / "geraet" / "start" / "daten"
TEXT, LEISE, AKZENT = "#eef2f5", "#8b96a3", "#78faae"
STUFEN = 21


def bild(name, sips_crop=None):
    with tempfile.TemporaryDirectory() as t:
        p = Path(t) / "a.png"
        subprocess.run(["sips", "-s", "format", "png", str(DATEN / name), "--out", str(p)], check=True, capture_output=True)
        return base64.b64encode(p.read_bytes()).decode()


def txt(x, y, w, h, s, groesse, farbe, gewicht=400, anker="start"):
    tx = {"start": x, "middle": x + w / 2, "end": x + w}[anker]
    return (f'<text x="{tx}" y="{y + h / 2}" dominant-baseline="central" text-anchor="{anker}" '
            f'font-family="Arial, Helvetica, sans-serif" font-size="{groesse}" font-weight="{gewicht}" fill="{farbe}">{s}</text>')


def ring(name, kasten, x, y, anteil, b64):
    stufe = max(0, min(STUFEN - 1, round(anteil * (STUFEN - 1))))
    return (f'<svg x="{x}" y="{y}" width="{kasten}" height="{kasten}" viewBox="{(stufe % 3)*kasten} {(stufe // 3)*kasten} {kasten} {kasten}">'
            f'<image href="data:image/png;base64,{b64}" width="{kasten*3}" height="{kasten*7}"/></svg>')


def seite(bg, inhalt):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="480" height="272" viewBox="0 0 480 272">'
            f'<image href="data:image/png;base64,{bg}" width="480" height="272"/>{inhalt}</svg>')


def main():
    ziel = Path(sys.argv[1])
    ziel.mkdir(parents=True, exist_ok=True)
    bg = {n: bild(f"bg_{n}.bmp") for n in ("start", "fahrzeug", "fahrdaten")}
    rg, re_ = bild("ring_gross.bmp"), bild("ring_eco.bmp")
    kopf = txt(190, 4, 100, 26, "14:32", 15, TEXT, 600, "middle") + txt(330, 4, 70, 26, "8 °C", 12, LEISE, 400, "end")
    kopf_unter = txt(400, 4, 68, 26, "14:32", 15, TEXT, 600, "end") + txt(320, 4, 70, 26, "8 °C", 12, LEISE, 400, "end")
    seiten = {
        "1_start": seite(bg["start"], kopf
                         + txt(28, 122, 130, 20, "Ziel · 12 min", 12, LEISE) + txt(184, 122, 130, 20, "Freisprechen", 12, LEISE)
                         + txt(340, 122, 130, 20, "Bluetooth-Audio", 12, LEISE) + txt(28, 238, 130, 20, "Kühlmittel 91 °C", 12, LEISE)
                         + txt(184, 238, 130, 20, "5,1 l/100 km", 12, LEISE)),
        "2_fahrzeug": seite(bg["fahrzeug"], kopf_unter
                            + ring("g", 160, 40, 48, 2450 / 6500, rg) + txt(40, 104, 160, 46, "2450", 36, TEXT, 300, "middle")
                            + ring("g", 160, 280, 48, (91 - 40) / 90, rg) + txt(280, 104, 160, 46, "91", 36, TEXT, 300, "middle")
                            + txt(40, 146, 160, 20, "U/min", 12, LEISE, 400, "middle") + txt(280, 146, 160, 20, "°C", 12, LEISE, 400, "middle")
                            + txt(40, 196, 160, 20, "Drehzahl", 15, TEXT, 600, "middle") + txt(280, 196, 160, 20, "Kühlmittel", 15, TEXT, 600, "middle")
                            + txt(24, 244, 100, 20, "8 °C", 15, TEXT, 600) + txt(141, 244, 100, 20, "96 °C", 15, TEXT, 600)
                            + txt(258, 244, 100, 20, "4", 15, TEXT, 600) + txt(375, 244, 100, 20, "14,2 V", 15, TEXT, 600)),
        "3_fahrdaten": seite(bg["fahrdaten"], kopf_unter
                             + ring("e", 150, 32, 65, 0, re_) + txt(32, 112, 150, 44, "–", 36, TEXT, 300, "middle")
                             + txt(32, 152, 150, 20, "Eco-Wert", 12, LEISE, 400, "middle")
                             + txt(224, 75, 112, 40, "5,1", 36, TEXT, 300) + txt(358, 75, 112, 40, "38,4", 36, TEXT, 300)
                             + txt(224, 191, 112, 40, "0:46", 36, TEXT, 300) + txt(358, 191, 112, 40, "50", 36, TEXT, 300)),
        "4_sperrbildschirm": ('<svg xmlns="http://www.w3.org/2000/svg" width="480" height="272"><rect width="480" height="272" fill="#000"/>'
                              + txt(0, 52, 480, 130, "14:32", 110, TEXT, 300, "middle")
                              + txt(0, 182, 480, 30, "Donnerstag, 12. November", 15, LEISE, 600, "middle")
                              + txt(0, 214, 480, 30, "8 °C", 15, AKZENT, 600, "middle") + "</svg>"),
    }
    for name, s in seiten.items():
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "a.svg"
            p.write_text(s)
            subprocess.run(["rsvg-convert", "-w", "960", "-h", "544", str(p), "-o", str(ziel / f"{name}.png")], check=True)
        print(ziel / f"{name}.png")


if __name__ == "__main__":
    main()
