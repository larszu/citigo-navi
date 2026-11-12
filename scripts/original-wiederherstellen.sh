#!/bin/bash
# Spielt den Originalzustand des Citigo-Navis (Stand 11.11.2026, vor allen Änderungen) zurück.
#
# Benutzung:
#   1. Navi einschalten und per USB an den Mac stecken (Laufwerk "NAVIGON" muss im Finder erscheinen)
#   2. Im Terminal:   bash ~/Desktop/Navi-Original-wiederherstellen.sh
#      Nur prüfen, ohne etwas zu ändern:   bash ~/Desktop/Navi-Original-wiederherstellen.sh --probe
#
# Quelle: ~/navigon-backup/NAVIGON-183834. Fehlt sie, wird sie aus dem privaten GitHub-Release
#         larszu/citigo-navi (geraet-sicherung-2026-11-11) geladen (braucht `gh auth login`).
# Die SD-Karte wird nicht angefasst (Karten/Protokolle stören das Original nicht).
set -euo pipefail

SICHERUNG="$HOME/navigon-backup/NAVIGON-183834"
ZIEL="${NAVI_ZIEL:-/Volumes/NAVIGON}"
PROBE=0
[ "${1:-}" = "--probe" ] && PROBE=1

rot() { printf '\033[31m%s\033[0m\n' "$*"; }
gruen() { printf '\033[32m%s\033[0m\n' "$*"; }

# 1. Sicherung vorhanden? Sonst von GitHub holen
if [ ! -f "$SICHERUNG/autorunce.mscr" ]; then
    echo "Lokale Sicherung fehlt - lade sie von GitHub (ca. 3,3 GB) ..."
    command -v gh >/dev/null || { rot "gh (GitHub CLI) fehlt: brew install gh && gh auth login"; exit 1; }
    TMP="$HOME/navigon-backup/release"
    mkdir -p "$TMP"
    gh release download geraet-sicherung-2026-11-11 --repo larszu/citigo-navi --dir "$TMP" --clobber
    (cd "$TMP" && shasum -a 256 -c SHA256SUMS) || { rot "Prüfsummen der Downloads stimmen nicht - Abbruch"; exit 1; }
    cat "$TMP"/geraet-sicherung.tar.part-* | tar -xf - -C "$HOME/navigon-backup"
fi
[ -f "$SICHERUNG/autorunce.mscr" ] || { rot "Sicherung unvollständig: $SICHERUNG"; exit 1; }

# 2. Navi angeschlossen?
if [ ! -d "$ZIEL" ] || [ ! -f "$ZIEL/autorunce.mscr" ]; then
    rot "Navi nicht gefunden ($ZIEL). Einschalten, per USB anstecken, im Finder prüfen, dann erneut starten."
    exit 1
fi
echo "Quelle: $SICHERUNG  ($(find "$SICHERUNG" -type f | wc -l | tr -d ' ') Dateien)"
echo "Ziel:   $ZIEL"

if [ "$PROBE" = 1 ]; then
    echo "--probe: Unterschiede zum Original (nichts wird geändert):"
    rsync -rcn --delete --no-perms --itemize-changes --exclude '.Spotlight-V100' --exclude '.fseventsd' \
        "$SICHERUNG/" "$ZIEL/" | sed 's/^/  /' | head -50
    exit 0
fi

read -r -p "Originalzustand jetzt zurückspielen? Alle Änderungen auf dem Navi gehen verloren. [j/N] " a
[ "$a" = "j" ] || [ "$a" = "J" ] || { echo "Abgebrochen."; exit 0; }

# 3. Zurückspielen (1:1, entfernt alles, was nicht im Original war). Mehrfachversuch wegen Wackelkontakt.
export COPYFILE_DISABLE=1
for versuch in 1 2 3; do
    if rsync -rtc --delete --no-perms --exclude '.Spotlight-V100' --exclude '.fseventsd' "$SICHERUNG/" "$ZIEL/"; then
        break
    fi
    rot "Kopieren abgebrochen (Versuch $versuch) - Stecker prüfen, warte 10 s ..."
    sleep 10
    [ "$versuch" = 3 ] && { rot "Fehlgeschlagen. Navi neu anstecken und Skript erneut starten."; exit 1; }
done
dot_clean -m "$ZIEL" 2>/dev/null || true
sync

# 4. Prüfen (Inhalt per Prüfsumme)
echo "Prüfe ..."
ABW=$(rsync -rcn --delete --no-perms --itemize-changes --exclude '.Spotlight-V100' --exclude '.fseventsd' \
      "$SICHERUNG/" "$ZIEL/" | { grep -v '^\.d' || true; } | wc -l | tr -d ' ')
if [ "$ABW" != "0" ]; then
    rot "$ABW Abweichungen nach dem Kopieren - Skript bitte erneut starten."
    exit 1
fi
gruen "Original wiederhergestellt und geprüft."

# 5. Auswerfen
diskutil eject "$ZIEL" >/dev/null && gruen "Navi ausgeworfen - abziehen und neu starten (Reset-Knopf)."
