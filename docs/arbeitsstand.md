# Arbeitsstand Citigo-Navi (09.12.2026)

- Startschleife vom 28.11. war der Akku; das Gerät startet normal.
- Commit 0450772 (Navit-Autostart, Uhr aus GPS, Wächter, neue fahrzeug.ini) ist aufgespielt und geprüft.
- Aufspielen bei Wackelkontakt (USB hält nur ~30 s): `bash scripts/warten-und-aufspielen.sh` (wartet, Wichtiges zuerst, sichert danach).
- Original-Sicherung `~/navigon-backup/NAVIGON-183834` fehlt; neue Sicherung `~/navigon-backup/NAVIGON-20261209` enthält bereits die eigenen Änderungen. `original-wiederherstellen.sh` und `geraet-anpassen.py --zurueck` brauchen die alte Sicherung.
- Logs vom 09.12.: `geraet-logs/20261209-1709`, `-1922`, `-1923`.
- Als Nächstes: Fahrtest auswerten (Uhr, Öl, Außentemperatur, Gang, Bordnetz gegen Kombiinstrument), Logs vom Gerät holen.

---

# Vorheriger Stand (28.11.2026)

Übergabe für die nächste Sitzung. Alles Folgende ist im Repo `main` gesichert (letzter Code-Commit 0450772).

## Gerätezustand – zuerst klären

- **Navi hängt in einer Startschleife:** nur das Startlogo, dann wieder von vorn. Reset half nicht, kein USB-Symbol, der Mac sieht kein USB-Gerät.
- **Verdacht:** Akku leer. Am Mac-USB nur 0,4 A; dasselbe Verhalten gab es früher an der Powerbank. Meine Programme starten erst nach dem Skoda-Menü und laufen beim Startlogo noch nicht.
- **Nächste Schritte:**
  1. Navi im Auto 20–30 min laden (Zündung an).
  2. Fährt es dort normal hoch, war es der Akku. Dann an den Mac und Logs sichern.
  3. Bleibt es in der Schleife, die microSD-Karte in den Mac stecken:
     - `citigo-log/` sichern (start.log, citigo_start.txt, citigo_start_ohne.txt);
     - als Notbremse `citigo-log/citigo_start_laeuft.txt` anlegen. Dann startet startlog.mscr Citigo Start nicht automatisch, und der Wächter startet es nicht neu.
  4. Stammt die Schleife doch aus meinen Änderungen: `python3 scripts/geraet-anpassen.py /Volumes/NAVIGON --zurueck` nimmt Startprotokoll, Entwicklermodus, citigo-Ordner und ErrorReporter.ini zurück. Original: `scripts/original-wiederherstellen.sh`.
- **Log-Ordner:** `geraet-logs/20261126-0741/` ist angelegt, aber noch leer, weil das Navi nicht mehr erreichbar war.

## Auf dem Gerät (aufgespielt am 25.11.)

- **Navit:** Navit mit Los-Taste in der Tastatur (Ort reicht), Hausnummern-Tastatur, graue Tipp-Markierung, Protokoll „citigo: Ziel …“.
- **Citigo Start:**
  - Ringe im 3×7-Raster;
  - Schritt-Protokoll mit WRITE_THROUGH und Selbstheilung (Marke → Ohne-Liste);
  - Autostart vor dem Skoda-Menü;
  - schiebt das Skoda-Menü (Fensterklasse `VwUserShell`) zurück, außer man öffnet es über die Kachel Einstellungen.
- **ErrorReporter.ini:** `ResetAfterException=0`. Ein Programmabsturz setzt damit das Gerät nicht mehr zurück.

## Gebaut, aber noch nicht auf dem Gerät (Commit 0450772)

- **Startskript (startlog.mscr):**
  - startet Navit beim Einschalten im Hintergrund (Uhr aus GPS, Fahrdaten);
  - Wächter startet abgestürzte Programme neu, jeweils höchstens 5× pro Fahrt.
- **Citigo Start:** Uhr zeigt „--:--“, solange das GPS sie noch nicht gestellt hat; Gang 0 wird als „N“ angezeigt.
- **fahrzeug.ini** – neue Stellen aus den Messfahrten:

  | Wert | Stelle und Umrechnung | Sicherheit |
  |---|---|---|
  | Kühlmittel | 0xEB8 ×0,75 −48 | |
  | Öl | 0xEF7 | vermutlich |
  | Außentemperatur | 0xEFA ×0,5 −25 | vermutlich |
  | Gang | 0xF39 / 17 | |
  | Bordnetz | 0xEDA / 8 | vermutlich |

  Vor dem Aufspielen klären, ob die Startschleife damit zusammenhängt. Danach erst `bash scripts/aufspielen.sh`.

## Rückmeldungen von Lars (Fahrt 25./26.11.)

- Bluetooth funktioniert.
- Uhrzeit war falsch: Navit lief nicht, also wurde die Uhr nicht aus dem GPS gestellt. Behoben im Commit 0450772.
- Außentemperatur, Öl, Gang, Bordnetz und Fahrdaten fehlten. Behoben im Commit 0450772; mit dem Kombiinstrument vergleichen.
- Software ließ sich zum Absturz bringen und startete nicht neu. Wächter eingebaut; die Absturzberichte vom Gerät stehen noch aus (`\My Flash Disk\NAVIGON\ErrorReporter\`).
- Wunsch: Skoda-Menü ganz ersetzen. Erst nach Nachbau von Zündung/Ausschalten, siehe `docs/skoda-shell-analyse.md`. Der Watchdog setzt zurück, wenn VwUserShell fehlt.

## Werkzeuge

- **Linux-Vorschau:** Container `navit-shot`. `build-linux/run/suche.sh` und `ort.sh`, Bilder in `build-linux/run/shots/`.
- **Wine-Test von Citigo Start:** Quelle für Desktop-Windows übersetzbar. Übersetzen mit `x86_64-w64-mingw32-gcc -municode -mwindows … -lgdi32` im Container `navit-shot`, starten mit `wine64`. Ordner „My Flash Disk“ und „Storage Card“ unter `drive_c` anlegen.
- **CE-Build Citigo Start:** `/opt/cegcc-arm/bin/arm-mingw32ce-gcc` im Image `ghcr.io/enlyze/windows-ce-build-environment-arm`.
- **CE-Build Navit:** `-v src:/navit`, `scripts/setup_wince.sh`, `make` in `wince/`. Danach `wince/navit/navit.exe` nach `wince/output/` kopieren.
- **Patch:** `patches/citigo-navit-gesamt.patch` mit einer while-read-Schleife gegen das entpackte `downloads/navit-src.tar.gz` neu erzeugen.
