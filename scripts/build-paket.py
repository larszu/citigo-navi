#!/usr/bin/env python3
"""Baut das Navit-Paket für das Citigo-Navi (Navigon 70/71 / Garmin 4NSF).

Ergebnis: paket/My Flash Disk/Apps/Navit/  -> 1:1 ins Wurzelverzeichnis des Navi-Laufwerks
          paket/Storage Card/navit/        -> Karte, auf die microSD-Karte

Navit erscheint dadurch im Apps-Menü des VW-Startbildschirms.
Startskript, Bluetooth, Navigon und Fahrzeugkommunikation bleiben unberührt.
"""
import re
import os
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

NAV = 'navigation.nav_status&gt;=3'
FREI = 'navigation.nav_status&lt;3'
# Fahrzeug-Look: fast schwarze Leisten (heben sich von Tag- und Nachtkarte ab), helle Schrift, Akzentgrün
ZOOM_Y1, ZOOM_Y2 = 82, 148   # 56-px-Knöpfe mit Abstand; frei von Abbiegebanner (0-64) und Leiste unten
GRUEN, LEISTE, TEXT_LEISE, TEXT = "#2f7d1f", "#12171d", "#9aa5b1", "#ffffff"
OSD_BLOCK = f"""<!-- citigo-navi: eigene Bedienelemente -->
\t\t<!-- ohne Route -->
\t\t<osd type="button" src="citigo_home" command="citigo_home()" x="8" y="8" w="56" h="56" use_overlay="true" enable_expression="{FREI}"/>
\t\t<osd type="button" src="citigo_wohin" command="gui.menu(1,&quot;#Wohin&quot;)" x="74" y="12" w="332" h="48" use_overlay="true" enable_expression="{FREI}"/>
\t\t<osd type="button" src="citigo_menu" command="gui.menu(1)" x="-64" y="8" w="56" h="56" use_overlay="true" enable_expression="{FREI}"/>
\t\t<osd type="text" label="${{tracking.item.street_name}} ${{tracking.item.street_name_systematic}}" x="0" y="-32" w="100%" h="32" font_size="260" background_color="{LEISTE}" text_color="{TEXT}" enable_expression="vehicle.position_valid &amp;&amp; {FREI}"/>
\t\t<!-- mit Route: Abbiegebanner -->
\t\t<osd type="navigation_next_turn" x="0" y="0" w="68" h="64" icon_w="52" icon_h="52" icon_src="%s_wh" background_color="{GRUEN}" enable_expression="{NAV}"/>
\t\t<osd type="text" label="${{navigation.item[1].length[named]}}" x="68" y="0" w="412" h="30" font_size="340" align="5" background_color="{GRUEN}" text_color="{TEXT}" enable_expression="{NAV}"/>
\t\t<osd type="text" label="${{navigation.item[1].name}}" x="68" y="30" w="412" h="34" font_size="280" align="5" background_color="{GRUEN}" text_color="{TEXT}" enable_expression="{NAV}"/>
\t\t<osd type="text" label="${{navigation.item.destination_time[arrival]}}   ${{navigation.item.destination_length[named]}}" x="0" y="-36" w="408" h="36" font_size="280" background_color="{LEISTE}" text_color="{TEXT}" enable_expression="{NAV}"/>
\t\t<osd type="button" src="citigo_stop" command="gui.abort_navigation()" x="-64" y="-62" w="56" h="56" use_overlay="true" enable_expression="{NAV}"/>
\t\t<!-- Verkehrshinweis mit „Ignorieren" (Standard: Route wird angepasst, wie bei gängigen Karten-Apps) -->
\t\t<osd type="text" label=" ${{navit.citigo_hinweis}}" x="0" y="64" w="300" h="44" font_size="220" align="4" background_color="#a50e0e" text_color="{TEXT}" enable_expression="navit.citigo_hinweis"/>
\t\t<osd type="text" label="Ignorieren" command="citigo_tmc_ignorieren()" x="300" y="64" w="110" h="44" font_size="220" background_color="#5f6368" text_color="{TEXT}" enable_expression="navit.citigo_hinweis"/>
\t\t<!-- immer: Zoom rechts, Zurückzentrieren wenn verschoben -->
\t\t<osd type="button" src="citigo_zoom_in" command="zoom_in()" x="-64" y="{ZOOM_Y1}" w="56" h="56" use_overlay="true"/>
\t\t<osd type="button" src="citigo_zoom_out" command="zoom_out()" x="-64" y="{ZOOM_Y2}" w="56" h="56" use_overlay="true"/>
\t\t<osd type="button" src="citigo_follow" command="follow=0;set_center_cursor()" x="8" y="-100" w="56" h="56" enable_expression="follow&gt;1" use_overlay="true"/>
\t\t<osd type="cmd_interface" update_period="2" command="pitch=autozoom_active==0?pitch:(follow&gt;1?0:20);orientation=autozoom_active==0?orientation:(follow&gt;1?0:-1)" x="-1" y="-1" w="1" h="1"/>"""


def patch_config(xml: str) -> str:
    # GPS
    xml = xml.replace('source="wince:COM2:" baudrate="4800"',
                      f'source="wince:{GPS_PORT}" baudrate="{GPS_BAUD}" follow="1"')
    # Startposition
    xml = re.sub(r'<navit center="[^"]+" zoom="\d+"', f'<navit center="{CENTER}" zoom="64"', xml, count=1)
    # Mapsets: Beispielkarte aus, OSM-Mapset mit beiden Ablageorten an
    xml = xml.replace(
        '<map type="binfile" data="$NAVIT_SHAREDIR/maps/osm_bbox_11.3,47.9,11.7,48.2.bin"/>',
        # Diagnose: kleine Umgebungskarte im internen Speicher zuerst (trennt „SD/große Dateien" von „Speicher/Zeichnen")
        r'<map type="binfile" enabled="yes" data="\My Flash Disk\Apps\Navit\maps\test_umgebung.bin"/>' + "\n\t\t\t"
        + "\n\t\t\t".join(f'<map type="binfile" enabled="yes" data="{MAP_CARD}\\{t}.bin"/>' for t in MAP_TEILE))
    xml = xml.replace('<map type="binfile" enabled="yes" data="/media/mmc2/MapsNavit/osm_europe.bin"/>',
                      '<!-- Vorlage entfernt -->')
    # Sprachausgabe: eingebautes eSpeak, Deutsch
    xml = re.sub(r'<speech type="cmdline"[^>]*/>',
                 lambda _: '<speech type="espeak" language="de" cps="15" '
                           'path="\\My Flash Disk\\Apps\\Navit\\espeak-data"/>', xml, count=1)
    # GPS-Mitschnitt AN (Lars, 11.11.2026: Bewegungsprofile erlaubt). Nur SD-Karte; navit.exe kürzt auf 200 MB.
    xml = xml.replace(
        '<log enabled="no" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,profilename,position_radius" data="track_%Y%m%d-%%i.gpx" flush_size="1000" flush_time="30"/>',
        r'<log enabled="yes" type="gpx" attr_types="position_time_iso8601,position_direction,position_speed,position_radius" data="\Storage Card\citigo-log\gps\track_%Y%m%d-%%i.gpx" flush_size="4000" flush_time="60"/>')
    # Fahrprofil Citigo/Deutschland: realistische Durchschnittswerte statt Navit-Vorgaben.
    # OSM-Tempolimits nutzt Navit ohnehin (min(Schild, Profil)); das Profil ist Obergrenze/Erfahrungswert.
    # Vorher: Wohnstraßen 10 km/h -> große Umwege um Wohngebiete; Feldwege gleich schnell wie Wohnstraßen.
    alt_car = xml[xml.index('<vehicleprofile name="car" '):]
    alt_car = alt_car[:alt_car.index('</vehicleprofile>')]
    kopf = alt_car[:alt_car.index('>') + 1]
    # Routing-Speicher: Navit-Vorgabe 4:25%,8:40000,18:10000 braucht für 58 km ~55 MB (Linux-Messung) -
    # zu viel für das Navi. Gemessen (Linux): 4:5%,8:5000,18:1000 findet Köln/Frankfurt/München, -15..-23 % Speicher.
    kopf = re.sub(r'route_depth="[^"]*"', 'route_depth="4:5%,8:5000,18:1000"', kopf)
    neu_car = kopf + """
\t\t\t<roadprofile item_types="street_0,street_service,street_parking_lane" speed="10"/>
\t\t\t<roadprofile item_types="living_street" speed="7"/>
\t\t\t<roadprofile item_types="track_paved" speed="15"/>
\t\t\t<roadprofile item_types="track_gravelled,track_unpaved" speed="3"/>
\t\t\t<roadprofile item_types="street_1_city" speed="25"/>
\t\t\t<roadprofile item_types="street_2_city" speed="35"/>
\t\t\t<roadprofile item_types="street_3_city" speed="42"/>
\t\t\t<roadprofile item_types="street_4_city" speed="48"/>
\t\t\t<roadprofile item_types="highway_city" speed="80"/>
\t\t\t<roadprofile item_types="street_1_land" speed="50"/>
\t\t\t<roadprofile item_types="street_2_land" speed="70"/>
\t\t\t<roadprofile item_types="street_3_land" speed="80"/>
\t\t\t<roadprofile item_types="street_4_land" speed="88"/>
\t\t\t<roadprofile item_types="street_n_lanes" speed="105"/>
\t\t\t<roadprofile item_types="highway_land" speed="115"/>
\t\t\t<roadprofile item_types="ramp" speed="50"/>
\t\t\t<roadprofile item_types="roundabout" speed="20"/>
\t\t\t<roadprofile item_types="ferry" speed="15"/>
\t\t"""
    xml = xml.replace(alt_car, neu_car, 1)
    # TMC-Verkehrsmeldungen über den UKW-Empfänger (offline); Ortstabelle auf der SD-Karte
    if '<traffic type="null"/>' not in xml:
        sys.exit("Konfiguration: <traffic type=\"null\"/> nicht gefunden")
    xml = xml.replace('<traffic type="null"/>', r'<traffic type="citigo_tmc" data="\My Flash Disk\Apps\Navit\tmc_de.bin"/>', 1)
    # Hinweise (z. B. "Stau A5 ... - Route wird angepasst") 20 s sichtbar lassen
    xml = xml.replace('<navit center=', '<navit message_maxage="20" center=', 1)
    # Bedienung nach Art der bekannten Web-Karten-Apps (480x272, Finger im Auto):
    # ohne Route: Suchleiste „Wohin?" + Menü oben, runde Zoomknöpfe rechts, aktuelle Straße unten
    # mit Route: grünes Abbiegebanner oben, Ankunft/Restweg + Beenden unten
    start = xml.index('<osd type="text" label="${navigation.item[1].name}"')
    ende = xml.index('src="zoom_out.png"/>', start) + len('src="zoom_out.png"/>')
    xml = xml[:start] + OSD_BLOCK + xml[ende:]
    # Layouts direkt einbetten statt xi:include mit Platzhalter: auf dem Gerät fiel Navit auf das Standard-
    # Layout „Car" zurück (hellorange Fläche), obwohl Linux dieselben Dateien lädt. Einbetten umgeht Glob
    # und Include-Pfad unter Windows CE vollständig.
    eingebettet = []
    for name in ("navit_layout_citigo_tag.xml", "navit_layout_citigo_nacht.xml"):
        t = (APP / name).read_text(encoding="utf-8")
        t = re.sub(r"<\?xml[^>]*\?>", "", t)
        t = re.sub(r"<!DOCTYPE[^>]*>", "", t).strip()
        eingebettet.append(t)
    inc_user = '<xi:include href="$NAVIT_USER_DATADIR/navit_layout_*.xml"/>'
    inc_share = '<xi:include href="$NAVIT_SHAREDIR/navit_layout_*.xml"/>'
    if inc_user not in xml or inc_share not in xml:
        sys.exit("Layout-Includes nicht gefunden")
    xml = xml.replace(inc_user, "", 1).replace(inc_share, "\n".join(eingebettet), 1)
    # Layout „Route" (nur Routenlinie, leere Karte) aus der Auswahl nehmen
    xml = re.sub(r'<layout name="Route".*?</layout>', '', xml, count=1, flags=re.S)
    # Eigenes schlankes Layout (scripts/layout-citigo.py), Tag/Nacht nach Sonnenstand + im Tunnel
    xml = re.sub(r'default_layout="[^"]*"', 'default_layout="Citigo Tag" tunnel_nightlayout="1"', xml, count=1)
    # Leistung auf dem alten Cartesio:
    # - Verschieben per Bitmap statt Neuzeichnen bei jedem Fingerzug
    # - Ausdrucks-OSD nur alle 2 s statt jede Sekunde auswerten
    # - Kompass weg (zeichnet bei jedem Update neu); Bildschirmelemente siehe OSD_BLOCK
    xml = xml.replace('drag_bitmap="0"', 'drag_bitmap="1"', 1)
    # Große Bedienelemente für 480x272 im Auto
    xml = xml.replace('<gui type="internal" enabled="yes">',
                      '<gui type="internal" enabled="yes" font_size="240" icon_xs="32" icon_s="48" icon_l="64" '
                      'background_color="#101418" background_color2="#1e252d" text_color="#eef2f5" '
                      'text_background="#101418" on_map_click=\'menu("#Map Point")\'>', 1)
    # „Wohin?"-Seite: große Kacheln wie im Fahrzeug-Navi
    wohin = """<a name='Wohin'><text>Wohin?</text>
\t\t\t\t<img src='gui_search' onclick='town()'><text>Adresse</text></img>
\t\t\t\t<img src='gui_formerdests' onclick='formerdests()'><text>Letzte Ziele</text></img>
\t\t\t\t<img src='gui_bookmark' onclick='bookmarks()'><text>Favoriten</text></img>
\t\t\t\t<img cond='navit.route.route_status&amp;1' src='gui_zoom_route' onclick='navit.zoom_to_route();redraw_map();back_to_map()'><text>Route zeigen</text></img>
\t\t\t\t<img cond='navit.route.route_status&amp;1' src='gui_stop' onclick='abort_navigation();refresh()'><text>Navigation beenden</text></img>
\t\t\t</a>
\t\t\t"""
    xml = xml.replace("<a name='Actions'>", wohin + "<a name='Actions'>", 1)
    haupt_alt = "<a name='Main Menu'><text>Main menu</text>"
    if haupt_alt not in xml:
        sys.exit("Hauptmenü nicht gefunden")
    # Menü (≡): genau 6 Kacheln = 2 Reihen à 3, passt ohne Scrollen auf 480x272.
    # Kartenansicht steht oben links (Karten-Symbol), daher keine eigene Kachel.
    xml = xml.replace(haupt_alt, "<a name='Main Menu'><text>Menü</text>"
                      "\n\t\t\t\t\t<img src='gui_search' onclick='town()'><text>Ziel suchen</text></img>"
                      "\n\t\t\t\t\t<img src='gui_formerdests' onclick='formerdests()'><text>Letzte Ziele</text></img>"
                      "\n\t\t\t\t\t<img src='gui_bookmark' onclick='bookmarks()'><text>Favoriten</text></img>"
                      "\n\t\t\t\t\t<img cond='navit.route.route_status&amp;1' src='gui_stop' onclick='abort_navigation();back_to_map()'><text>Route beenden</text></img>"
                      "\n\t\t\t\t\t<img cond='!(navit.route.route_status&amp;1)' src='gui_tagnacht' onclick='navit.switch_layout_day_night(&quot;manual_toggle&quot;);back_to_map()'><text>Tag / Nacht</text></img>"
                      "\n\t\t\t\t\t<a href='#Settings'><img src='gui_settings'><text>Einstellungen</text></img></a>"
                      "\n\t\t\t\t\t<img src='gui_citigo_start' onclick='navit.citigo_home()'><text>Start</text></img>"
                      "\n\t\t\t\t</a>\n\t\t\t<a name='Hauptmenue alt'><text>alt</text>", 1)
    for alt in ("<a href='#Actions'><img src='gui_actions'>Actions</img></a>",
                "<a href='#Tools'><img src='gui_tools'><text>Tools</text></img></a>",
                "<img src='gui_about' onclick='about()'><text>About</text></img>",
                "<img cond='flags&amp;2' src='gui_map' onclick='back_to_map()'><text>Show\nMap</text></img>"):
        if alt not in xml:
            sys.exit("Hauptmenü-Eintrag nicht gefunden: " + alt)
        xml = xml.replace(alt, "", 1)
    # Beenden nur noch unter Einstellungen
    xml = xml.replace("<img src='gui_rules' onclick='setting_rules()'><text>Rules</text></img>",
                      "<img src='gui_rules' onclick='setting_rules()'><text>Rules</text></img>"
                      "<img src='gui_sound' onclick='navit.announcer_toggle()'><text>Ansage an/aus</text></img>"
                      "<img src='gui_quit' onclick='quit()'><text>Navit beenden</text></img>", 1)
    for nadel in ('drag_bitmap="1"', 'update_period="2"', 'Wohin?', 'street_1_city" speed="25"', "<a name='Wohin'>", 'on_map_click', '<log enabled="yes" type="gpx"', 'type="citigo_tmc"', 'message_maxage="20"', 'citigo_tmc_ignorieren()', 'citigo_home()', 'citigo_wohin', 'Ansage an/aus', 'Ziel suchen', 'Navit beenden', 'navit.citigo_hinweis', 'route_depth="4:5%,8:5000,18:1000"'):
        if nadel not in xml:
            sys.exit(f"Leistungsanpassung nicht gefunden: {nadel}")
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
    # Keine Standard-Layouts: ein stiller Rückfall auf „Car" verdeckte den eigentlichen Fehler
    for f in APP.glob("navit_layout_*.xml"):
        if f.name not in ("navit_layout_citigo_tag.xml", "navit_layout_citigo_nacht.xml"):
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
    # Sicherung fehlt seit 12/2026 auf dem Mac -> ersatzweise vom Gerät selbst
    navi = Path(os.environ.get("NAVI_ZIEL", "/Volumes/NAVIGON"))
    for dll in ("NgAlloc.dll", "Png.dll"):
        quellen = [BACKUP / "Apps" / "ManualReader" / dll, ROOT / "assets" / "laufzeit" / dll,
                   navi / "Apps" / "ManualReader" / dll, navi / "Apps" / "Navit" / dll]
        quelle = next((q for q in quellen if q.is_file()), None)
        if quelle is None:
            sys.exit(f"{dll} nicht gefunden (Sicherung, assets/laufzeit, Gerät)")
        shutil.copy2(quelle, APP / dll)
        (ROOT / "assets" / "laufzeit").mkdir(parents=True, exist_ok=True)
        if not (ROOT / "assets" / "laufzeit" / dll).exists():
            shutil.copy2(quelle, ROOT / "assets" / "laufzeit" / dll)
    for k in (ROOT / "assets" / "knoepfe").glob("*.png"):
        shutil.copy2(k, APP / "icons" / k.name)
    symbole = ROOT / "assets" / "gui-symbole"
    if not any(symbole.glob("*.png")):
        sys.exit("assets/gui-symbole fehlt - erst scripts/gui-symbole.py ausführen")
    for k in symbole.glob("*.png"):
        shutil.copy2(k, APP / "icons" / k.name)
    for alt in (APP / "icons").glob("gui_*.svg*"):   # SVG würde sonst vor der PNG-Größe gewinnen
        alt.unlink()
    shutil.copy2(ROOT / "assets" / "schrift" / "Roboto-Medium.ttf", APP / "Roboto-Medium.ttf")
    icon = ROOT / "assets" / "icon_navit-app.png"
    if icon.exists():
        shutil.copy2(icon, APP / icon.name)
    else:
        print("Hinweis: assets/icon_navit-app.png fehlt")

    CARD.mkdir(parents=True, exist_ok=True)
    test = ROOT / "karten" / "test_umgebung.bin"
    if test.exists():
        (APP / "maps").mkdir(exist_ok=True)
        shutil.copy2(test, APP / "maps" / test.name)
    tmc = ROOT / "karten" / "tmc_de.bin"
    if tmc.exists():
        shutil.copy2(tmc, APP / "tmc_de.bin")   # TMC-Ortstabelle im internen Speicher: geht auch ohne SD-Karte
    else:
        sys.exit("karten/tmc_de.bin fehlt (scripts/lcl-umwandeln.py)")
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
