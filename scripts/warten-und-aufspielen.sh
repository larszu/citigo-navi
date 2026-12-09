#!/bin/bash
# Wartet, bis das Navi per USB auftaucht (Wackelkontakt), hängt es ein,
# spielt auf und sichert danach Logs + Gerätestand. Wiederholt, bis alles geklappt hat.
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SICHERUNG="${NAVI_SICHERUNG:-$HOME/navigon-backup/NAVIGON-$(date +%Y%m%d)}"
ENDE=$(( $(date +%s) + ${WARTEN_MIN:-180} * 60 ))
aufgespielt=0; gesichert=0
while [ "$(date +%s)" -lt "$ENDE" ]; do
  for n in NAVIGON NAVIT; do
    [ -d "/Volumes/$n" ] || { d=$(diskutil list external 2>/dev/null | awk -v n="$n" '$2==n{print $NF}'); [ -n "$d" ] && diskutil mount "$d" >/dev/null 2>&1; }
  done
  if [ -f /Volumes/NAVIGON/autorunce.mscr ]; then
    echo "$(date +%T) Navi da"
    if [ $aufgespielt = 0 ]; then
      # Wackelkontakt: erst das Wichtige (klein), dann der Rest stückweise mit --inplace
      [ -f "$ROOT/paket/My Flash Disk/Apps/Navit/navit.exe" ] || python3 -I "$ROOT/scripts/build-paket.py" | tail -1
      export COPYFILE_DISABLE=1
      python3 -I "$ROOT/scripts/geraet-anpassen.py" /Volumes/NAVIGON && echo "$(date +%T) citigo-Ordner + Startskript drauf"
      mkdir -p /Volumes/NAVIGON/Apps/Navit
      for f in navit.exe navit.xml; do
        rsync -t --inplace --modify-window=2 --no-perms "$ROOT/paket/My Flash Disk/Apps/Navit/$f" /Volumes/NAVIGON/Apps/Navit/ && echo "$(date +%T) $f drauf"
      done
      rsync -rt --inplace --modify-window=2 --no-perms --exclude 'data/' --exclude 'navit.log' "$ROOT/paket/My Flash Disk/Apps/Navit/" /Volumes/NAVIGON/Apps/Navit/ \
        && sync && find /Volumes/NAVIGON/Apps/Navit -name ".*.??????????" -delete 2>/dev/null; diff -rq --exclude data --exclude navit.log --exclude ".*" "$ROOT/paket/My Flash Disk/Apps/Navit" /Volumes/NAVIGON/Apps/Navit \
        && aufgespielt=1 && echo "$(date +%T) AUFGESPIELT (geprüft)"
    fi
    if [ $aufgespielt = 1 ] && [ $gesichert = 0 ]; then
      mkdir -p "$SICHERUNG"
      COPYFILE_DISABLE=1 rsync -rt --inplace --modify-window=2 --no-perms --exclude .Spotlight-V100 --exclude .fseventsd --exclude .Trashes /Volumes/NAVIGON/ "$SICHERUNG/" && gesichert=1 && echo "$(date +%T) GERÄT GESICHERT nach $SICHERUNG"
    fi
    if [ -d /Volumes/NAVIT/citigo-log ]; then
      L="$ROOT/geraet-logs/$(date +%Y%m%d-%H%M)"; mkdir -p "$L"
      rsync -rt /Volumes/NAVIT/citigo-log /Volumes/NAVIT/citigo-fern "$L/" 2>/dev/null && echo "$(date +%T) Logs nach $L"
    fi
    [ $aufgespielt = 1 ] && [ $gesichert = 1 ] && { echo FERTIG; exit 0; }
  fi
  sleep 5
done
echo "ZEIT ABGELAUFEN aufgespielt=$aufgespielt gesichert=$gesichert"; exit 1
