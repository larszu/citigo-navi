#!/usr/bin/env python3
"""Hängt Navit an die Stelle des Navigon-Navis (Knopf „Navigation" im VW-Startbildschirm).

Wirkung:
- In den AppCom-Registern von Startbildschirm, Telefon, Mediaplayer und Bildbetrachter zeigt
  „MobileNavigator" (und „MobileNavigatorPM") auf Navit statt auf navigon.exe / PM.exe.
  So startet bzw. holt jeder „zur Navigation"-Sprung Navit nach vorn.
- Das Startskript startet Navigon (PM.exe) nicht mehr beim Hochfahren -> mehr freier Arbeitsspeicher.
- NAVIGON/NgAppCom.xml (Navigons eigenes Register) bleibt unverändert.

Aufruf:  navit-als-navigation.py <Laufwerk>           anwenden
         navit-als-navigation.py <Laufwerk> --zurueck  Originale aus der Sicherung zurückspielen
"""
import re
import shutil
import sys
from pathlib import Path

BACKUP = Path.home() / "navigon-backup" / "NAVIGON-183834"
REGISTER = ["VwUserShell/NgAppCom.xml", "BT/NgAppCom.xml", "MediaPlayer/NgAppCom.xml", "PictureViewer/NgAppCom.xml"]
START = "autorunce.mscr"
NAVIT = r"\My Flash Disk\Apps\Navit\navit.exe"


def patch_register(xml: str) -> str:
    def ersetze(block: str) -> str:
        block = re.sub(r"<Exe>[^<]*</Exe>", lambda _: f"<Exe>{NAVIT}</Exe>", block)
        block = re.sub(r"<WindowName>[^<]*</WindowName>", "<WindowName>Navit</WindowName>", block)
        block = re.sub(r"<ClassName>[^<]*</ClassName>", "<ClassName>NAVGRA</ClassName>", block)
        return block
    return re.sub(r'<Application Name="MobileNavigator(?:PM)?">.*?</Application>',
                  lambda m: ersetze(m.group(0)), xml, flags=re.S)


def patch_start(s: str) -> str:
    alt = r'Run("\My Flash Disk\NAVIGON\PM.exe")'
    if alt not in s:
        sys.exit("Startskript: PM.exe-Zeile nicht gefunden – nichts geändert")
    return s.replace(alt, "# Navigon abgeschaltet, Navit ersetzt es (citigo-navi)\r\n# " + alt)


def lesen(p: Path) -> str:
    return p.read_bytes().decode("iso-8859-1")


def schreiben(p: Path, s: str):
    p.write_bytes(s.encode("iso-8859-1"))


def main():
    ziel = Path(sys.argv[1])
    if not (ziel / START).exists() or not (ziel / "Apps/Navit/navit.exe").exists():
        sys.exit(f"{ziel}: kein Navi-Laufwerk mit installierter Navit-App")
    dateien = REGISTER + [START]
    if "--zurueck" in sys.argv:
        for rel in dateien:
            shutil.copyfile(BACKUP / rel, ziel / rel)
            print("zurück:", rel)
        return
    for rel in dateien:
        if (ziel / rel).read_bytes() != (BACKUP / rel).read_bytes():
            sys.exit(f"{rel} weicht von der Sicherung ab – erst prüfen, nichts geändert")
    for rel in REGISTER:
        neu = patch_register(lesen(BACKUP / rel))
        if neu.count(NAVIT) != 2:
            sys.exit(f"{rel}: Einträge nicht gefunden – nichts geändert")
    for rel in REGISTER:
        schreiben(ziel / rel, patch_register(lesen(BACKUP / rel)))
        print("geändert:", rel)
    schreiben(ziel / START, patch_start(lesen(BACKUP / START)))
    print("geändert:", START)


if __name__ == "__main__":
    main()
