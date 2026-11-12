#!/bin/bash
# Spielt das gebaute Paket auf das Navi (Laufwerk NAVIGON) und prüft es.
# Navits Benutzerdaten (Apps\Navit\data: letzte Ziele, Favoriten, gespeicherte Route) bleiben erhalten.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ZIEL="${NAVI_ZIEL:-/Volumes/NAVIGON}"
[ -f "$ZIEL/autorunce.mscr" ] || { echo "Navi nicht gefunden ($ZIEL)"; exit 1; }
python3 -I "$ROOT/scripts/build-paket.py" | tail -1
export COPYFILE_DISABLE=1
rsync -rt --delete --no-perms --exclude 'data/' --exclude 'navit.log' "$ROOT/paket/My Flash Disk/Apps/Navit/" "$ZIEL/Apps/Navit/"
python3 -I "$ROOT/scripts/geraet-anpassen.py" "$ZIEL"
dot_clean -m "$ZIEL/Apps" "$ZIEL/citigo" 2>/dev/null || true
sync
if diff -rq --exclude data --exclude navit.log "$ROOT/paket/My Flash Disk/Apps/Navit" "$ZIEL/Apps/Navit"; then
    echo "Navit auf dem Gerät identisch mit dem Paket."
else
    echo "ABWEICHUNG - bitte erneut ausführen"; exit 1
fi
