#!/usr/bin/env python3
"""Baut das Navit-Paket für das Citigo-Navi (Navigon 70/71 / Garmin 4NSF).

Ergebnis: paket/My Flash Disk/Apps/Navit/  -> 1:1 ins Wurzelverzeichnis des Navi-Laufwerks
          paket/Storage Card/navit/        -> Karte, auf die microSD-Karte

Navit erscheint dadurch im Apps-Menü des VW-Startbildschirms.
Startskript, Bluetooth, Navigon und Fahrzeugkommunikation bleiben unberührt.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WINCE = ROOT / "downloads" / "wince"
BACKUP = Path.home() / "navigon-backup" / "NAVIGON-183834"
OUT = ROOT / "paket"
APP = OUT / "My Flash Disk" / "Apps" / "Navit"
CARD = OUT / "Storage Card" / "navit"

# Gerätewerte aus NAVIGON/Settings/UserSettings.default
GPS_PORT = "COM2:"
GPS_BAUD = "57600"
# Navit für WinCE liest nur Dateien < 2 GB (32-bit off_t) -> Deutschland in drei überlappenden Streifen
MAP_TEILE = ["de-sued", "de-mitte", "de-nord"]
MAP_CARD = r"\Storage Card\navit"
CENTER = "10.4515 51.1657"  # Deutschland-Mitte, bis zum ersten GPS-Fix

LOCALES_KEEP = {"de", "en_GB"}


def patch_config(xml: str) -> str:
    # GPS
    xml = xml.replace('source="wince:COM2:" baudrate="4800"',
                      f'source="wince:{GPS_PORT}" baudrate="{GPS_BAUD}" follow="1"')
    # Startposition
    xml = re.sub(r'<navit center="[^"]+" zoom="\d+"', f'<navit center="{CENTER}" zoom="256"', xml, count=1)
    # Mapsets: Beispielkarte aus, OSM-Mapset mit beiden Ablageorten an
    xml = xml.replace(
        '<map type="binfile" data="$NAVIT_SHAREDIR/maps/osm_bbox_11.3,47.9,11.7,48.2.bin"/>',
        "\n\t\t\t".join(f'<map type="binfile" enabled="yes" data="{MAP_CARD}\\{t}.bin"/>' for t in MAP_TEILE))
    xml = xml.replace('<map type="binfile" enabled="yes" data="/media/mmc2/MapsNavit/osm_europe.bin"/>',
                      '<!-- Vorlage entfernt -->')
    # Sprachausgabe: eingebautes eSpeak, Deutsch
    xml = re.sub(r'<speech type="cmdline"[^>]*/>',
                 '<speech type="espeak" language="de" cps="15"/>', xml, count=1)
    # GPS-Mitschnitt: bewusst AUS (Lars, 11.11.2026). Pfad bleibt nur als Vorlage.
    xml = xml.replace(
        '<log enabled="no" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,profilename,position_radius" data="track_%Y%m%d-%%i.gpx" flush_size="1000" flush_time="30"/>',
        r'<log enabled="no" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,position_radius" data="\Storage Card\citigo-log\gps\track_%Y%m%d-%%i.gpx" flush_size="4000" flush_time="60"/>')
    # Kartenknöpfe doppelt so groß (Finger im Auto), doppelte Alt-Zoomknöpfe aus
    for alt, neu_ in [
        ('x="-32" y="-126" w="24" h="24"', 'x="-56" y="-170" w="48" h="48"'),
        ('x="8" y="-46" w="24" h="24"', 'x="8" y="-60" w="48" h="48"'),
        ('x="40" y="-46" w="24" h="24"', 'x="64" y="-60" w="48" h="48"'),
        ('x="72" y="-46" w="24" h="24"', 'x="120" y="-60" w="48" h="48"'),
        ('x="8" y="-78" w="24" h="24"', 'x="8" y="-116" w="48" h="48"'),
        ('<osd enabled="yes" type="button" x="-96" y="-96" command="zoom_in()"', '<osd enabled="no" type="button" x="-96" y="-96" command="zoom_in()"'),
        ('<osd enabled="yes" type="button" x="0" y="-96" command="zoom_out()"', '<osd enabled="no" type="button" x="0" y="-96" command="zoom_out()"'),
    ]:
        if alt not in xml:
            sys.exit(f"Knopf nicht gefunden: {alt}")
        xml = xml.replace(alt, neu_)
    # Eigenes schlankes Layout (scripts/layout-citigo.py), Tag/Nacht nach Sonnenstand + im Tunnel
    xml = re.sub(r'default_layout="[^"]*"', 'default_layout="Citigo Tag" nightlayout_auto="1" tunnel_nightlayout="1"', xml, count=1)
    # Leistung auf dem alten Cartesio:
    # - Verschieben per Bitmap statt Neuzeichnen bei jedem Fingerzug
    # - Ausdrucks-OSD nur alle 2 s statt jede Sekunde auswerten
    # - Kompass-OSD aus (zeichnet bei jedem Update neu)
    xml = xml.replace('drag_bitmap="0"', 'drag_bitmap="1"', 1)
    xml = xml.replace('<osd type="cmd_interface" update_period="1"', '<osd type="cmd_interface" update_period="2"', 1)
    xml = xml.replace('<osd type="compass" enabled="yes"', '<osd type="compass" enabled="no"', 1)
    for nadel in ('drag_bitmap="1"', 'update_period="2"', '<osd type="compass" enabled="no"'):
        if nadel not in xml:
            sys.exit(f"Leistungsanpassung nicht gefunden: {nadel}")
    # Große Bedienelemente für 480x272 im Auto
    xml = xml.replace('<gui type="internal" enabled="yes">',
                      '<gui type="internal" enabled="yes" font_size="280" icon_xs="32" icon_s="48" icon_l="64">', 1)
    return xml


APPINFO = """<?xml version='1.0' encoding='ISO-8859-1'?>
<AppCom>
  <Application Name="Navit">
    <Exe>\\My Flash Disk\\Apps\\Navit\\navit.exe</Exe>
    <WindowName>Navit</WindowName>
    <ClassName>NAVGRA</ClassName>
    <Port>27120</Port>

    <IsVisible>1</IsVisible>
    <Autostart>0</Autostart>
    <IconName>\\My Flash Disk\\Apps\\Navit\\icon_navit-app.png</IconName>
{names}
  </Application>
</AppCom>
"""
LANGS = ["ara-ARA", "bul-BGR", "afr-ZAF", "eng-GBR", "eng-USA", "dan-DNK", "cze-CZE", "dut-BEL", "dut-NLD",
         "fin-FIN", "fre-CAN", "fre-FRA", "ger-DEU", "gre-GRC", "hun-HUN", "ita-ITA", "lav-LVA", "lit-LTU",
         "nob-NOR", "pol-POL", "por-BRA", "por-PRT", "rum-ROU", "rus-RUS", "slo-SVK", "slv-SVN", "spa-ESP",
         "spa-MEX", "swe-SWE", "tur-TUR", "scr-HRV"]


def main() -> int:
    if not (WINCE / "navit.exe").exists():
        sys.exit(f"fehlt: {WINCE}/navit.exe")
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(WINCE, APP, ignore=shutil.ignore_patterns("*.bin"))
    for loc in (APP / "locale").iterdir():
        if loc.name not in LOCALES_KEEP:
            shutil.rmtree(loc)
    # eSpeak: nur Deutsch + Englisch behalten
    for f in (APP / "espeak-data").glob("*_dict"):
        if f.name not in ("de_dict", "en_dict"):
            f.unlink()

    import subprocess
    subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "layout-citigo.py"), str(APP)], check=True)
    # Nur Citigo-Layouts + Navit-Standard als Rückfall: weniger XML beim Start
    for f in APP.glob("navit_layout_*.xml"):
        if f.name not in ("navit_layout_citigo_tag.xml", "navit_layout_citigo_nacht.xml", "navit_layout_car.xml"):
            f.unlink()
    # Eigene navit.exe (Patches aus patches/, gebaut mit scripts/build_wince.sh im Navit-Quellbaum)
    eigen = ROOT / "src" / "wince" / "output" / "navit.exe"
    if eigen.exists():
        shutil.copy2(eigen, APP / "navit.exe")
        print("navit.exe: eigener Build mit Patches")
    else:
        print("navit.exe: Original 0.5.7 (ohne Uhr aus GPS)")
    cfg = APP / "navit.xml"
    patched = patch_config(cfg.read_text(encoding="utf-8"))
    for needle in (f"wince:{GPS_PORT}", MAP_CARD, "citigo-log\\gps", 'speech type="espeak"', 'font_size="280"', 'default_layout="Citigo Tag"'):
        if needle not in patched:
            sys.exit(f"Konfiguration nicht angepasst: {needle}")
    with open(cfg, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(patched)

    names = "\n".join(f'\t\t<AppName lc="{lc}">Navit (OSM)</AppName>' for lc in LANGS)
    with open(APP / "NgAppInfo.xml", "w", encoding="iso-8859-1", newline="\r\n") as fh:
        fh.write(APPINFO.format(names=names))

    # Laufzeit-DLLs, die jede App im Apps-Ordner mitbringt (aus der eigenen Sicherung)
    for dll in ("NgAlloc.dll", "Png.dll"):
        shutil.copy2(BACKUP / "Apps" / "ManualReader" / dll, APP / dll)
    icon = ROOT / "assets" / "icon_navit-app.png"
    if icon.exists():
        shutil.copy2(icon, APP / icon.name)
    else:
        print("Hinweis: assets/icon_navit-app.png fehlt")

    CARD.mkdir(parents=True, exist_ok=True)
    for t in MAP_TEILE:
        karte = ROOT / "karten" / f"{t}.bin"
        if not karte.exists():
            print(f"Hinweis: karten/{t}.bin fehlt noch")
        elif karte.stat().st_size >= 2**31 - 1:
            sys.exit(f"{karte.name} ist zu groß für Navit/WinCE (>= 2 GB)")
        else:
            print(f"Kartenteil bereit: {karte.name} ({karte.stat().st_size / 1e9:.2f} GB)")

    size = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file())
    print(f"App-Paket: {APP} ({size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
