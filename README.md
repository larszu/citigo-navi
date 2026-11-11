# citigo-navi

Umbau des Navis aus dem Škoda Citigo („Move & Fun“, baugleich mit VW up! „maps + more“ und Seat Mii „Portable System“; intern Navigon 70/71 Premium bzw. Garmin 4NSF) auf **Navit mit OpenStreetMap**. Bluetooth, Telefon und Fahrzeuganzeigen bleiben erhalten.

**Privat.** Das Release `geraet-sicherung-2026-11-11` enthält die vollständige Original-Sicherung des Geräts mit Fahrgestellnummer, Navigon-Lizenzschlüsseln und urheberrechtlich geschützter Software und Karten. Nur für die Wiederherstellung des eigenen Geräts.

## Gerät
- ST Cartesio (ARM), Windows CE 6, 480×272, resistiver Touchscreen
- Navigon 7.6.15 (2011), Startskript `autorunce.mscr` (MortScript)
- Programmteile: `BT/` (Bluetooth/Telefon, nFore), `VwUserShell/` (Startbildschirm, Fahrzeuganzeigen), `VwCommunicationExe` (Halterung/CAN/BAP über COM9), `NAVIGON/` (Navi)
- GPS an COM2, 57600 Baud
- USB zeigt zwei Laufwerke: `NAVIGON` (interner Speicher) und die SD-Karte

## Aufbau
| Pfad | Inhalt |
|---|---|
| `scripts/build-paket.py` | baut `paket/` mit Navit-App, Konfiguration, Layouts und App-Eintrag |
| `scripts/layout-citigo.py` | Kartenlayout „Citigo Tag/Nacht“ (schlank, im Stil gängiger Web-Karten) |
| `scripts/layout-vorschau.py` | Vorschau des Layouts am Mac (Nachbildung) |
| `scripts/navit-als-navigation.py` | hängt Navit an den Navigationsknopf, Navigon aus (`--zurueck`) |
| `scripts/geraet-anpassen.py` | Startprotokoll und Entwicklermodus (`--zurueck`) |
| `scripts/teile.json` | Zuschnitt Deutschland in 3 Streifen (Navit/WinCE liest nur < 2 GB) |
| `scripts/nfs_entpacken.py`, `scripts/pnx_dekoder.py` | Navigon-Container und PNXF-Bilder auslesen |
| `geraet/citigo/startlog.mscr` | Startprotokoll (nur SD-Karte, max. ~128 KB, keine privaten Daten) |
| `patches/` | Änderungen an Navit 0.5.7 (z. B. Uhr und Zeitzone aus GPS) |
| `docs/STAND.md` | Befunde, offene Punkte, was nicht geht |

## Bauen
```bash
# Navit-Quellen 0.5.7 nach src/, Patches anwenden, dann WinCE-Build:
docker run --rm --platform linux/amd64 -v "$PWD/src":/navit -w /navit \
  ghcr.io/enlyze/windows-ce-build-environment-arm \
  bash -c 'bash scripts/setup_wince.sh && bash scripts/build_wince.sh'

# Karten (Geofabrik Deutschland -> 3 Teile -> Navit binfile)
osmium extract -c scripts/teile.json -s smart downloads/germany-latest.osm.pbf
maptool --protobuf -i karten/teile/de-sued.osm.pbf karten/de-sued.bin   # usw.

python3 scripts/build-paket.py
```

## Aufspielen
- `paket/My Flash Disk/Apps/Navit/` → `NAVIGON/Apps/Navit/`
- Kartenteile → SD-Karte `\navit\de-*.bin`
- `scripts/navit-als-navigation.py /Volumes/NAVIGON`

## Wiederherstellen
Release-Archiv herunterladen, Teile zusammensetzen (`cat geraet-sicherung.tar.part-* > geraet-sicherung.tar`), entpacken und den Inhalt 1:1 auf das Laufwerk `NAVIGON` kopieren.

## Tests
```bash
cc -o /tmp/t test/test_citigo_lernen.c src/navit/citigo_lernen.c -lm && /tmp/t
```
