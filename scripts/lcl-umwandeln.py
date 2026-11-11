#!/usr/bin/env python3
"""Wandelt die TMC-Location-Code-List der BASt (LCL 22.0, CC BY 4.0) in eine kompakte Datei fürs Navi.

Quelle: Bundesanstalt für Straßenwesen (BASt), Location Code List LCL 22.0, CC BY 4.0
        https://www.bast.de/DE/Themen/Digitales/HF_1/Massnahmen/LCL/location-code-list.html

Ausgabe tmc_de.bin (little endian):
  Kopf:  "CLCL1\\0\\0\\0", u32 Anzahl Punkte, u32 Offset Namenstabelle
  Punkt (20 Byte, nach LCD sortiert):
         u16 lcd, u16 neg_offset_lcd, u16 pos_offset_lcd, u16 klasse_typ (TCD*100+STCD),
         i32 breite*1e5, i32 laenge*1e5, u32 offset Text "<Straßennummer>|<Name>" in der Namenstabelle
  Namenstabelle: nullterminierte UTF-8-Texte
Gebiete und Linien (Straßen/Segmente) werden nicht gebraucht: TMC-Meldungen verweisen auf Punkte.
"""
import csv
import struct
import sys
from pathlib import Path


def tabelle(ordner: Path, name: str):
    with open(ordner / f"{name}.DAT", encoding="latin-1", newline="") as f:
        text = f.read().lstrip("﻿").lstrip("ï»¿")
    return list(csv.DictReader(text.splitlines(), delimiter=";"))


def main():
    ordner, ziel = Path(sys.argv[1]), Path(sys.argv[2])
    namen = {r["NID"]: r["NAME"] for r in tabelle(ordner, "NAMES")}
    strassen = {r["LCD"]: r["ROADNUMBER"] for r in tabelle(ordner, "ROADS")}
    segmente = {r["LCD"]: (r["ROADNUMBER"], r["ROA_LCD"]) for r in tabelle(ordner, "SEGMENTS")}
    offsets = {r["LCD"]: (r["NEG_OFF_LCD"], r["POS_OFF_LCD"]) for r in tabelle(ordner, "POFFSETS")}
    punkte = []
    for r in tabelle(ordner, "POINTS"):
        if r["CID"] != "58" or r["TABCD"] != "1":
            continue
        lcd = int(r["LCD"])
        if not (0 < lcd < 65536) or not r["XCOORD"] or not r["YCOORD"]:
            continue
        neg, pos = offsets.get(r["LCD"], ("", ""))
        strasse = strassen.get(r["ROA_LCD"], "")
        if not strasse and r["SEG_LCD"] in segmente:
            nr, roa = segmente[r["SEG_LCD"]]
            strasse = nr or strassen.get(roa, "")
        name = namen.get(r["N1ID"], "")
        punkte.append((lcd, int(neg or 0), int(pos or 0), int(r["TCD"] or 0) * 100 + int(r["STCD"] or 0),
                       int(r["YCOORD"]), int(r["XCOORD"]), f"{strasse}|{name}"))
    punkte.sort()
    texte, text_off, blob = {}, [], bytearray()
    for p in punkte:
        if p[6] not in texte:
            texte[p[6]] = len(blob)
            blob += p[6].encode("utf-8") + b"\0"
        text_off.append(texte[p[6]])
    kopf = 16
    namen_off = kopf + 20 * len(punkte)
    out = bytearray(b"CLCL1\0\0\0" + struct.pack("<II", len(punkte), namen_off))
    for p, t in zip(punkte, text_off):
        out += struct.pack("<HHHHiiI", p[0], p[1], p[2], p[3], p[4], p[5], t)
    out += blob
    ziel.write_bytes(out)
    print(f"{len(punkte)} Punkte, {len(blob)} Byte Namen -> {ziel} ({len(out)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
