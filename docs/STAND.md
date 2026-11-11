# Citigo-Navi – Stand und Befunde

Gerät: Navigon 70/71 Premium bzw. Garmin 4NSF aus dem Škoda Citigo („Move & Fun“), Navigon 7.6.15, Windows CE 6, ST Cartesio, 480×272.
Vollsicherung: `~/navigon-backup/NAVIGON-183834` (geprüft per Prüfsumme). Die Sicherung enthält FIN und Lizenzschlüssel und gehört nicht in ein Repo.

## Umgesetzt
| Was | Wo | Zurück |
|---|---|---|
| Navit 0.5.7 als App | `\My Flash Disk\Apps\Navit\` | Ordner löschen |
| OSM-Karte Deutschland in 3 Teilen < 2 GB (Stand 08.11.2026) | SD: `\Storage Card\navit\de-sued/mitte/nord.bin` | – |
| Navigationsknopf → Navit, Navigon startet nicht mehr | `scripts/navit-als-navigation.py` | `--zurueck` |
| CAN-Protokoll-Schalter (wirkungslos: in der Auslieferung entfernt) | `VwUserShell/VwCommunicationManager.ini` | Original zurückspielen |
| Startprotokoll + Entwicklermodus | `scripts/geraet-anpassen.py` | `--zurueck` |
| Startbildschirm flach/modern (nur Paletten, gleiche Bildgrößen) | `scripts/skin-modern.py` → `VwUserShell/VW_UserShell_SkodaSkin.nfs` | Original aus Sicherung kopieren |
| Navigon-Karten, -Stimmen, -Sonderziele gelöscht (3,1 GB) | `NAVIGON/map, sounds, poi` | aus Sicherung/Release |
| TMC über UKW in Navit (BASt-LCL/ECL, CC BY 4.0) | `traffic citigo_tmc`, `Apps/Navit/tmc_de.bin` | Navit-Paket ohne |

## Navit-Erweiterungen (patches/, eigener WinCE-Build)
| Funktion | Wie | Daten |
|---|---|---|
| Uhr + Zeitzone aus GPS | beim ersten gültigen RMC, dann stündlich | – |
| Fahrprofil je Straßenklasse x Zeitfenster | ersetzt Pauschalgeschwindigkeiten gleitend | `\\navit\\fahrprofil.dat` (~3 KB) |
| Lernen je Straßenabschnitt x 4 Zeitfenster | wirkt in `route_seg_speed` | `\\navit\\abschnitte.dat` (max. ~600 KB) |
| Live-Ankunftszeit | Fortschritt vs. Vorhersage alle 2 min, geglättet, 0,75–1,8 | – |
| GPS-Mitschnitt | GPX, nur SD, Navit kürzt auf 200 MB | `\\citigo-log\\gps\\` |
| Fahrzeug-Look | Menüs dunkel, Akzentgrün, Leisten dunkel | – |
| Bedienung | Suchleiste „Wohin?“ → Seite mit Adresse/Letzte/Favoriten, Abbiegebanner, Zoom rechts | – |

Tests: `test/test_citigo_lernen.c`, `test/test_citigo_segmente.c` (mit AddressSanitizer), `test/test_fahrzeug_auswerten.py`.

## Fahrzeugdaten
`VwCommunicationExe` schreibt alle Werte in den benannten Speicher `VwSharedMemoryFileMapping` und signalisiert per benannten Ereignissen (`NEW_VEHICLE_VELOCITY`, `NEW_ENGINE_RPM`, `NEW_COOLANT_TEMPERATURE`, `NEW_OIL_TEMPERATURE`, `NEW_OUTSIDE_TEMPERATURE`, `NEW_CURRENT_GEAR`, `NEW_BATTERY_VOLTAGE`, Verbrauch …). Die Ereignisse sind Auto-Reset: **nie darauf warten**, sonst fehlen sie dem Startbildschirm.
`geraet/probe/citigo_probe.c` liest den Speicher einmal pro Sekunde nur lesend und schreibt Änderungen nach `\\citigo-log\\fahrzeug\\` (5 Dateien à max. 20 MB, 4 h je Start). Es startet erst 30 s nach dem VW-Programm, weil CE 6 kein OpenFileMapping hat und ein zu früher Aufruf den Speicher zu klein anlegen würde.
Auswertung: `scripts/fahrzeug-auswerten.py probe_0.txt track_*.gpx` findet die Stellen für Geschwindigkeit usw.

## Protokolle: Regeln
- Nur auf die SD-Karte schreiben, nie in den internen Speicher (dort sind nur ~300 MB frei).
- Größe begrenzen: Startprotokoll max. 64 KB + eine `.alt`-Datei.
- Keine privaten Daten im Startprotokoll: nur Uhrzeit und Programmteile.
- Seit 11.11.2026 sind Bewegungsprofile ausdrücklich erlaubt (GPS-Mitschnitt, Lernen je Abschnitt). Trotzdem gilt: nur SD-Karte, gedeckelt, nie ins Repo.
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
