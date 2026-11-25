#!/usr/bin/env python3
"""Zweite Anpassungsrunde für das Citigo-Navi.

- Startprotokoll: kopiert geraet/citigo/ nach \\My Flash Disk\\citigo\\ und startet es aus dem
  Startskript als eigenen MortScript-Prozess (eine zusätzliche Zeile, direkt nach ErrorLevel).
  Protokoll landet nur auf der SD-Karte, max. ~128 KB.
- Entwicklermodus: Active=1 und IgnorePidStatus=1 im Startbildschirm und Mediaplayer
  (Gerät läuft auch ohne Halterung). Simulationswerte bleiben unangetastet.

Aufruf:  geraet-anpassen.py <Laufwerk>            anwenden
         geraet-anpassen.py <Laufwerk> --zurueck   Protokollzeile entfernen, Entwicklermodus aus Sicherung
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKUP = Path.home() / "navigon-backup" / "NAVIGON-183834"
START = "autorunce.mscr"
ZEILE = r'Run("\My Flash Disk\MortScript.exe", """\My Flash Disk\citigo\startlog.mscr""")'
# Werkbank-Modus für genau EINEN Start (Testen ohne Auto): liegt citigo\werkbank.txt vor, wird sie gelöscht,
# und es starten nur Fernbedienung + Startprotokoll - ohne VW-Oberfläche, die ohne Zündsignal abschaltet.
WERKBANK = (r'If ( FileExists("\My Flash Disk\citigo\werkbank.txt") )' "\r\n"
            r'  Delete("\My Flash Disk\citigo\werkbank.txt")' "\r\n"
            r'  Run("\My Flash Disk\citigo\citigo_fern.exe")' "\r\n"
            r'  Run("\My Flash Disk\MortScript.exe", """\My Flash Disk\citigo\startlog.mscr""")' "\r\n"
            r'  Exit' "\r\n"
            r'EndIf' "\r\n")
DEVMODE = ["VwUserShell/Settings/UserSettingsDevMode.default", "MediaPlayer/Settings/UserSettingsDevMode.default"]


def lesen(p): return p.read_bytes().decode("iso-8859-1")
def schreiben(p, s): p.write_bytes(s.encode("iso-8859-1"))


def main():
    ziel = Path(sys.argv[1])
    if not (ziel / START).exists() or not (ziel / "MortScript.exe").exists():
        sys.exit(f"{ziel}: kein Navi-Laufwerk")
    start = lesen(ziel / START)

    if "--zurueck" in sys.argv:
        schreiben(ziel / START, start.replace(WERKBANK, "").replace(ZEILE + "\r\n", ""))
        for rel in DEVMODE:
            shutil.copyfile(BACKUP / rel, ziel / rel)
        shutil.rmtree(ziel / "citigo", ignore_errors=True)
        shutil.copyfile(BACKUP / "ErrorReporter.ini", ziel / "ErrorReporter.ini")
        print("zurück: Protokollzeile, Entwicklermodus, citigo-Ordner, ErrorReporter.ini")
        return

    # Startprotokoll
    shutil.rmtree(ziel / "citigo", ignore_errors=True)
    (ziel / "citigo").mkdir()
    quelle = ROOT / "geraet" / "citigo"
    for f in sorted(quelle.rglob("*")):
        rel = f.relative_to(quelle)
        if f.is_dir():
            (ziel / "citigo" / rel).mkdir(parents=True, exist_ok=True)
            continue
        data = f.read_bytes()
        if f.suffix.lower() in (".mscr", ".ini"):   # Text auf CRLF, Programme und Bilder unverändert
            data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        (ziel / "citigo" / rel).parent.mkdir(parents=True, exist_ok=True)
        (ziel / "citigo" / rel).write_bytes(data)
    if ZEILE not in start:
        anker = 'ErrorLevel ( "syntax" )\r\n'
        if anker not in start:
            sys.exit("Startskript: ErrorLevel-Zeile nicht gefunden – nichts geändert")
        start = start.replace(anker, anker + ZEILE + "\r\n", 1)
        schreiben(ziel / START, start)
    start = lesen(ziel / START)
    if WERKBANK not in start:
        anker = 'ErrorLevel ( "syntax" )\r\n'
        start = start.replace(anker, anker + WERKBANK, 1)
        schreiben(ziel / START, start)
    print("Startprotokoll eingebunden (+ Werkbank-Modus)")

    # Absturz eines einzelnen Programms soll nicht mehr das ganze Gerät neu starten
    # (ErrorReporter.exe ist JIT-Debugger; ResetAfterException=1 -> SetSystemPowerState RESET, siehe docs/skoda-shell-analyse.md)
    er = ziel / "ErrorReporter.ini"
    if er.exists():
        t = lesen(er)
        t2 = t.replace("ResetAfterException=1", "ResetAfterException=0")
        if "ResetAfterException=0" not in t2:
            sys.exit("ErrorReporter.ini: Schalter nicht gefunden")
        schreiben(er, t2)
        print("ErrorReporter: kein Geräte-Neustart mehr bei Programmabsturz")

    # Entwicklermodus
    for rel in DEVMODE:
        s = lesen(ziel / rel)
        s2 = s.replace("<Active>0</Active>", "<Active>1</Active>").replace(
            "<IgnorePidStatus>0</IgnorePidStatus>", "<IgnorePidStatus>1</IgnorePidStatus>")
        if "<Active>1</Active>" not in s2 or "<IgnorePidStatus>1</IgnorePidStatus>" not in s2:
            sys.exit(f"{rel}: Schalter nicht gefunden")
        schreiben(ziel / rel, s2)
        print("Entwicklermodus an:", rel)


if __name__ == "__main__":
    main()
