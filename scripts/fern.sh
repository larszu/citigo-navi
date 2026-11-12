#!/bin/bash
# Fernbedienung des Navis über USB (Gegenstück zu geraet/fern/citigo_fern.c).
#
#   scripts/fern.sh 'ps' 'bild start'            Befehle schicken, Antwort zeigen, Bilder als PNG holen
#   scripts/fern.sh --lebt                       nur Lebenszeichen lesen
#
# Ablauf: befehl.txt auf die SD-Karte schreiben -> Laufwerk am Mac aushängen (Navi hat dann allein Zugriff)
# -> warten, bis das Navi befehl.ok hinterlegt -> wieder einhängen -> antwort.txt und Bilder lesen.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VOL="${FERN_VOL:-/Volumes/NAVIT}"
KANAL="$VOL/citigo-fern"
AUS="${FERN_AUS:-$ROOT/geraet-logs/fern}"
WARTE="${FERN_WARTE:-8}"
mkdir -p "$AUS"

geraet() { diskutil info "$VOL" 2>/dev/null | awk -F': *' '/Device Identifier/{print $2}'; }
einhaengen() {
    local d="$1" i
    for i in $(seq 1 20); do
        diskutil mount "$d" >/dev/null 2>&1 && [ -d "$VOL" ] && return 0
        sleep 1
    done
    echo "Laufwerk $d lässt sich nicht einhängen"; exit 1
}

[ -d "$VOL" ] || { echo "SD-Karte im Navi nicht sichtbar ($VOL)"; exit 1; }
DEV=$(geraet)

# Testprogramm nur ablegen (Navi danach am Ladegerät starten, dann wieder an den Mac): fern.sh --ablegen <datei>
if [ "${1:-}" = "--ablegen" ]; then
    mkdir -p "$KANAL"; rm -f "$KANAL/befehl.ok"
    sed 's/$/\r/' "$2" > "$KANAL/befehl.txt"; sync
    echo "abgelegt: $(grep -cv '^#' "$2") Befehle"; exit 0
fi
# Ergebnisse eines Laufs am Ladegerät abholen: fern.sh --abholen
if [ "${1:-}" = "--abholen" ]; then
    [ -f "$KANAL/befehl.ok" ] || { echo "Navi hat das Programm (noch) nicht ausgeführt"; cat "$KANAL/lebt.txt" 2>/dev/null; exit 1; }
    cat "$KANAL/antwort.txt"; cat "$KANAL/lebt.txt" 2>/dev/null
    for b in "$KANAL"/*.bmp; do
        [ -f "$b" ] || continue
        n=$(basename "$b" .bmp); sips -s format png "$b" --out "$AUS/$n.png" >/dev/null && rm -f "$b" && echo "Bild: $AUS/$n.png"
    done
    mv "$KANAL/antwort.txt" "$AUS/antwort-$(date +%Y%m%d-%H%M%S).txt"; exit 0
fi
if [ "${1:-}" = "--lebt" ]; then
    diskutil unmount "$VOL" >/dev/null; sleep 6; einhaengen "$DEV"
    cat "$KANAL/lebt.txt" 2>/dev/null || echo "kein Lebenszeichen (Fernbedienung läuft nicht)"
    exit 0
fi

mkdir -p "$KANAL"
alt=$(wc -c < "$KANAL/antwort.txt" 2>/dev/null || echo 0)
rm -f "$KANAL/befehl.ok"
printf '%s\r\n' "$@" > "$KANAL/befehl.txt"
sync
diskutil unmount "$VOL" >/dev/null
fertig=0
for runde in 1 2 3 4 5 6; do
    sleep "$WARTE"
    einhaengen "$DEV"
    if [ -f "$KANAL/befehl.ok" ]; then fertig=1; break; fi
    diskutil unmount "$VOL" >/dev/null
done
if [ "$fertig" != 1 ]; then
    echo "Navi hat nicht geantwortet. Lebenszeichen:"; cat "$KANAL/lebt.txt" 2>/dev/null || echo "  keins"
    rm -f "$KANAL/befehl.txt"; exit 1
fi
tail -c +"$((alt + 1))" "$KANAL/antwort.txt"
for b in "$KANAL"/*.bmp; do
    [ -f "$b" ] || continue
    n=$(basename "$b" .bmp)
    sips -s format png "$b" --out "$AUS/$n.png" >/dev/null && rm -f "$b" && echo "Bild: $AUS/$n.png"
done
