# Citigo-Navi – Stand und Befunde

Gerät: Navigon 70/71 Premium bzw. Garmin 4NSF aus dem Škoda Citigo („Move & Fun“), Navigon 7.6.15, Windows CE 6, ST Cartesio, 480×272.
Vollsicherung: `~/navigon-backup/NAVIGON-183834` (geprüft per Prüfsumme). Die Sicherung enthält FIN und Lizenzschlüssel und gehört nicht in ein Repo.

## Umgesetzt
| Was | Wo | Zurück |
|---|---|---|
| Navit 0.5.7 als App | `\My Flash Disk\Apps\Navit\` | Ordner löschen |
| OSM-Karte Deutschland (3,55 GB, Stand 08.11.2026) | SD: `\Storage Card\navit\deutschland.bin` | – |
| Navigationsknopf → Navit, Navigon startet nicht mehr | `scripts/navit-als-navigation.py` | `--zurueck` |
| CAN-Protokoll an (alle 10 s, Ziel SD-Karte) | `VwUserShell/VwCommunicationManager.ini` | `VwLogTime=0` |
| Startprotokoll + Entwicklermodus (vorbereitet) | `scripts/geraet-anpassen.py` | `--zurueck` |

## Protokolle: Regeln
- Nur auf die SD-Karte schreiben, nie in den internen Speicher (dort sind nur ~300 MB frei).
- Größe begrenzen: Startprotokoll max. 64 KB + eine `.alt`-Datei.
- Keine privaten Daten im Startprotokoll: nur Uhrzeit und Programmteile.
- Das CAN-Protokoll kann die FIN enthalten (Nachricht FzgIdent). Bei der Auswertung schwärzen und nicht weitergeben. Nach der Messfahrt wieder abschalten.

## Offene Befunde
### Temperatur steht immer bei 90 °C
Vermutung: Das Kombiinstrument glättet die Kühlmitteltemperatur absichtlich (etwa 75–105 °C → 90), und das Navi bekommt diesen Anzeigewert, nicht den Sensorwert. Ob der Citigo die Öltemperatur überhaupt an die Halterung sendet, ist offen.
Klärung: CAN-Protokoll einer Fahrt mit Kaltstart. Bewegt sich der Rohwert, ist es ein Anzeigefehler. Steht er fest, kommt der echte Wert nur über OBD.

### Gerät startet im Alltag manchmal nicht
Kandidaten: gealterter Akku (Tiefentladung), Dateisystemschaden durch hartes Abschalten, Neustart-Fallen im Startskript (Speicher nach 6 s nicht bereit, JIT-Registry-Wert).
Klärung: Startprotokoll (`citigo-log\start.log` auf der SD-Karte). Fehlt der START-Eintrag, ist das Gerät gar nicht bis zum Skript gekommen, also eher Hardware oder Akku.

### Mikrofon knackt beim Telefonieren
Software-Stellschraube: `MicroGain` (Werkseinstellung 15, erlaubt 10–31). Test außerhalb der Halterung trennt Gerät und Bordnetz/Halterung.

### Träges System
Navigon startet nicht mehr. Die Wartezeiten im Startskript (1 + 10 + 5 s) und `ChangeStartupScreens` bei jedem Start sind Kandidaten. Sie werden erst angefasst, wenn das Startproblem verstanden ist.

### Nicht machbar
- Albumcover per Bluetooth: Der nFore-Stack kann nur AVRCP-Steuerbefehle, keine Metadaten.
- Ein eigenes Betriebssystem-Abbild: Das OS-Image liegt nicht auf dem USB-Laufwerk.
- Lizenzschlüssel (`NAVIGON/device.xml`) erzeugen oder ändern.
