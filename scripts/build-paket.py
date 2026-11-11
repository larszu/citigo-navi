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
MAP_CARD = r"\Storage Card\navit\deutschland.bin"
MAP_FLASH = r"\My Flash Disk\Apps\Navit\maps\deutschland.bin"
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
        f'<map type="binfile" enabled="yes" data="{MAP_CARD}"/>\n'
        f'\t\t\t<map type="binfile" enabled="yes" data="{MAP_FLASH}"/>')
    xml = xml.replace('<map type="binfile" enabled="yes" data="/media/mmc2/MapsNavit/osm_europe.bin"/>',
                      '<!-- Vorlage entfernt -->')
    # Sprachausgabe: eingebautes eSpeak, Deutsch
    xml = re.sub(r'<speech type="cmdline"[^>]*/>',
                 '<speech type="espeak" language="de" cps="15"/>', xml, count=1)
    # GPS-Mitschnitt: nur SD-Karte, eine GPX-Datei pro Tag (Ordner legt build/deploy an)
    xml = xml.replace(
        '<log enabled="no" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,profilename,position_radius" data="track_%Y%m%d-%%i.gpx" flush_size="1000" flush_time="30"/>',
        r'<log enabled="yes" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,position_radius" data="\Storage Card\citigo-log\gps\track_%Y%m%d-%%i.gpx" flush_size="4000" flush_time="60"/>')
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

    cfg = APP / "navit.xml"
    patched = patch_config(cfg.read_text(encoding="utf-8"))
    for needle in (f"wince:{GPS_PORT}", MAP_CARD, "citigo-log\\gps", 'speech type="espeak"', 'font_size="280"'):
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
    karte = ROOT / "karten" / "deutschland.bin"
    if karte.exists():
        print(f"Karte bereit: {karte} ({karte.stat().st_size / 1e9:.2f} GB) -> auf die SD-Karte nach \\navit\\")
    else:
        print("Hinweis: karten/deutschland.bin fehlt noch")

    size = sum(p.stat().st_size for p in APP.rglob("*") if p.is_file())
    print(f"App-Paket: {APP} ({size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
