#!/usr/bin/env python3
"""Erzeugt das schlanke Navit-Kartenlayout „Citigo" (Tag + Nacht) für 480x272.

Ziel: schnell zeichnen auf dem alten ST-Cartesio und ruhig/modern aussehen.
- nur Fahrrelevantes: Flächen (Ort, Wasser, Wald/Park), Straßen mit Rand, Route, Namen
- keine Gebäude, Bahn, POI-Symbole, Höhenlinien
- je Zoomstufe (order) nur die Straßenklassen, die man dort braucht
Ausgabe: navit_layout_citigo.xml (beide Layouts in einer Datei ist in Navit nicht erlaubt ->
         zwei Dateien: navit_layout_citigo_tag.xml, navit_layout_citigo_nacht.xml)
"""
import sys
from pathlib import Path

PALETTEN = {
    "Citigo Tag": dict(
        land="#f2efe9", ort="#e8e3da", wasser="#aad3df", wald="#d6e7c9",
        rand="#c9c2b6", s1="#ffffff", s2="#ffffff", s3="#fff3c4", s4="#ffd97a", bahn="#f4a63b",
        route="#2a7de1", route_rand="#1b5bb0", text="#3a3a3a", halo="#ffffff",
        ort_text="#222222", pfeil="#2a7de1", pfeil_rand="#ffffff", ziel="#e2462f"),
    "Citigo Nacht": dict(
        land="#1d2329", ort="#252c33", wasser="#16324a", wald="#1f2d24",
        rand="#11161b", s1="#3a434c", s2="#46505a", s3="#68717c", s4="#9a7f45", bahn="#c08a35",
        route="#4ea3ff", route_rand="#1d4f86", text="#d6dde4", halo="#1d2329",
        ort_text="#eef2f5", pfeil="#4ea3ff", pfeil_rand="#0b0f13", ziel="#ff6b52"),
}

# (item_types, Zoomstufen, Breite Rand, Breite Füllung, Farbschlüssel)
STRASSEN = [
    ("street_0,living_street", "15-", 5, 3, "s1"),
    ("street_1_city,street_1_land", "13-", 6, 4, "s1"),
    ("street_1_city,street_1_land", "12", 3, 2, "s1"),
    ("street_2_city,street_2_land", "11-", 8, 6, "s2"),
    ("street_2_city,street_2_land", "9-10", 4, 3, "s2"),
    ("street_3_city,street_3_land,ramp", "10-", 10, 7, "s3"),
    ("street_3_city,street_3_land,ramp", "7-9", 5, 3, "s3"),
    ("street_4_city,street_4_land,street_n_lanes", "9-", 12, 9, "s4"),
    ("street_4_city,street_4_land,street_n_lanes", "5-8", 5, 3, "s4"),
    ("highway_city,highway_land", "8-", 14, 10, "bahn"),
    ("highway_city,highway_land", "2-7", 5, 3, "bahn"),
]

ORTE = [
    ("town_label_2e5,town_label_5e5,town_label_1e6,town_label_2e6,town_label_5e6,town_label_1e7", "3-", 20),
    ("town_label_5e4,town_label_1e5", "6-", 18),
    ("town_label_1e4,town_label_2e4", "8-", 16),
    ("town_label_2e3,town_label_5e3,town_label_1e3", "10-", 15),
    ("town_label,town_label_0e0,town_label_1e0,town_label_2e0,town_label_5e0,town_label_1e1,"
     "town_label_2e1,town_label_5e1,town_label_1e2,town_label_2e2,town_label_5e2,"
     "district_label_1e3,district_label_2e3,district_label_5e3,district_label_1e4", "12-", 14),
]


def layout(name: str, p: dict) -> str:
    z = []
    a = z.append
    a('<?xml version="1.0"?>')
    a('<!DOCTYPE layout SYSTEM "navit.dtd">')
    partner = 'nightlayout="Citigo Nacht"' if name == "Citigo Tag" else 'daylayout="Citigo Tag"'
    a(f'<layout name="{name}" {partner} color="{p["land"]}" font="Arial" icon_w="24" icon_h="24">')
    # Positionspfeil: gefüllter Pfeil mit Rand, dreht mit der Fahrtrichtung
    a('\t<cursor w="44" h="44">')
    a('\t\t<itemgra>')
    pfeil = '<coord x="0" y="-16"/><coord x="11" y="12"/><coord x="0" y="6"/><coord x="-11" y="12"/><coord x="0" y="-16"/>'
    a(f'\t\t\t<polygon color="{p["pfeil"]}">{pfeil}</polygon>')
    a(f'\t\t\t<polyline color="{p["pfeil_rand"]}" width="2">{pfeil}</polyline>')
    a('\t\t</itemgra>')
    a('\t</cursor>')

    a('\t<layer name="flaechen">')
    a(f'\t\t<itemgra item_types="poly_town" order="7-"><polygon color="{p["ort"]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="poly_wood,poly_park,poly_nature_reserve" order="9-"><polygon color="{p["wald"]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="poly_water,poly_reservoir,poly_water_tiled" order="5-"><polygon color="{p["wasser"]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="water_river,water_canal" order="9-"><polyline width="4" color="{p["wasser"]}"/></itemgra>')
    a('\t</layer>')

    a('\t<layer name="strassen">')
    for typen, order, rand, fuell, f in STRASSEN:   # erst alle Ränder ...
        a(f'\t\t<itemgra item_types="{typen}" order="{order}"><polyline width="{rand}" color="{p["rand"]}"/></itemgra>')
    for typen, order, rand, fuell, f in STRASSEN:   # ... dann alle Füllungen: saubere Kreuzungen
        a(f'\t\t<itemgra item_types="{typen}" order="{order}"><polyline width="{fuell}" color="{p[f]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="street_route" order="2-"><polyline width="13" color="{p["route_rand"]}"/>'
      f'<polyline width="9" color="{p["route"]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="waypoint,route_end" order="0-"><circle color="{p["ziel"]}" radius="10" width="4"/></itemgra>')
    a('\t</layer>')

    a('\t<layer name="namen">')
    a(f'\t\t<itemgra item_types="street_2_city,street_2_land,street_3_city,street_3_land,street_4_city,street_4_land,street_n_lanes,highway_city,highway_land" order="12-">'
      f'<text text_size="14" color="{p["text"]}" background_color="{p["halo"]}"/></itemgra>')
    a(f'\t\t<itemgra item_types="street_0,street_1_city,street_1_land,living_street" order="14-">'
      f'<text text_size="13" color="{p["text"]}" background_color="{p["halo"]}"/></itemgra>')
    for typen, order, groesse in ORTE:
        a(f'\t\t<itemgra item_types="{typen}" order="{order}">'
          f'<text text_size="{groesse}" color="{p["ort_text"]}" background_color="{p["halo"]}"/></itemgra>')
    a('\t</layer>')
    a('\t<layer name="Found items" ref="Found items"/>')
    a('</layout>')
    return "\r\n".join(z) + "\r\n"


def main():
    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    for name, p in PALETTEN.items():
        datei = ziel / ("navit_layout_citigo_" + name.split()[-1].lower() + ".xml")
        datei.write_bytes(layout(name, p).encode("utf-8"))
        print("geschrieben:", datei.name)


if __name__ == "__main__":
    main()
