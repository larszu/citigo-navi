#!/usr/bin/env python3
"""Vorschau des Citigo-Layouts am Mac (Nachbildung, nicht Navit selbst).

Liest ein osmium-GeoJSON, ordnet OSM-Tags grob den Navit-Straßenklassen zu und zeichnet
mit Farben/Breiten aus layout-citigo.py ein 480x272-SVG (+ PNG via rsvg-convert).
Aufruf: layout-vorschau.py <geojson> <lon> <lat> <meter_pro_pixel> <ausgabe-ohne-endung> [order]
"""
import importlib.util, json, math, subprocess, sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("lc", Path(__file__).with_name("layout-citigo.py"))
lc = importlib.util.module_from_spec(spec); spec.loader.exec_module(lc)

W, H = 480, 272
HW = {"motorway": "highway_land", "motorway_link": "ramp", "trunk": "street_4_land", "trunk_link": "ramp",
      "primary": "street_4_city", "primary_link": "ramp", "secondary": "street_3_city", "secondary_link": "ramp",
      "tertiary": "street_2_city", "tertiary_link": "street_2_city", "residential": "street_1_city",
      "unclassified": "street_1_land", "living_street": "living_street", "service": "street_0"}


def in_order(order: str, o: int) -> bool:
    a, _, b = order.partition("-")
    lo = int(a); hi = int(b) if b else 99
    if "-" not in order:
        hi = lo
    return lo <= o <= hi


def main():
    src, lon0, lat0, mpp, out = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    order = int(sys.argv[6]) if len(sys.argv) > 6 else 13
    feats = json.load(open(src))["features"]
    k = 111320.0
    def px(c):
        x = (c[0] - lon0) * k * math.cos(math.radians(lat0)) / mpp + W / 2
        y = -(c[1] - lat0) * k / mpp + H / 2
        return f"{x:.1f},{y:.1f}"

    flaechen, strassen, orte = [], [], []
    for f in feats:
        p, g = f["properties"], f["geometry"]
        if g["type"] in ("Polygon", "MultiPolygon"):
            rings = g["coordinates"] if g["type"] == "Polygon" else [r for poly in g["coordinates"] for r in poly]
            art = None
            if p.get("natural") == "water" or p.get("waterway") == "riverbank" or p.get("landuse") == "reservoir":
                art = "wasser"
            elif p.get("landuse") in ("forest",) or p.get("natural") == "wood" or p.get("leisure") == "park":
                art = "wald"
            elif p.get("landuse") in ("residential", "commercial", "retail", "industrial"):
                art = "ort"
            if art:
                flaechen.append((art, rings))
        elif g["type"] == "LineString" and p.get("highway") in HW:
            strassen.append((HW[p["highway"]], g["coordinates"], p.get("name")))
        elif g["type"] == "Point" and p.get("place") in ("city", "town", "suburb", "quarter") and p.get("name"):
            orte.append((p["name"], g["coordinates"]))

    for name, pal in lc.PALETTEN.items():
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="Arial">',
             f'<rect width="{W}" height="{H}" fill="{pal["land"]}"/>']
        for wanted in ("ort", "wald", "wasser"):
            for art, rings in flaechen:
                if art == wanted:
                    d = " ".join("M" + " L".join(px(c) for c in r) + "Z" for r in rings)
                    s.append(f'<path d="{d}" fill="{pal[art]}" fill-rule="evenodd"/>')
        aktiv = [(typen.split(","), rand, fuell, fk) for typen, o, rand, fuell, fk in lc.STRASSEN if in_order(o, order)]
        for schicht in ("rand", "fuell"):
            for typen, rand, fuell, fk in aktiv:
                for t, coords, _ in strassen:
                    if t in typen:
                        w = rand if schicht == "rand" else fuell
                        c = pal["rand"] if schicht == "rand" else pal[fk]
                        s.append(f'<polyline points="{" ".join(px(c_) for c_ in coords)}" fill="none" stroke="{c}" '
                                 f'stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
        # Beispielroute: längste Hauptstraße im Bild
        haupt = [st for st in strassen if st[0] in ("street_4_city", "street_3_city")]
        if haupt:
            route = max(haupt, key=lambda st: len(st[1]))[1]
            pts = " ".join(px(c) for c in route)
            s.append(f'<polyline points="{pts}" fill="none" stroke="{pal["route_rand"]}" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>')
            s.append(f'<polyline points="{pts}" fill="none" stroke="{pal["route"]}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>')
        for n, c in orte:
            x, y = map(float, px(c).split(","))
            if 0 < x < W and 0 < y < H:
                s.append(f'<text x="{x:.0f}" y="{y:.0f}" font-size="15" fill="{pal["ort_text"]}" stroke="{pal["halo"]}" '
                         f'stroke-width="3" paint-order="stroke" text-anchor="middle">{n}</text>')
        # Positionspfeil in der Mitte
        cx, cy = W / 2, H / 2 + 50
        s.append(f'<polygon points="{cx},{cy-16} {cx+11},{cy+12} {cx},{cy+6} {cx-11},{cy+12}" fill="{pal["pfeil"]}" '
                 f'stroke="{pal["pfeil_rand"]}" stroke-width="2"/>')
        s.append('</svg>')
        ziel = Path(f"{out}_{name.split()[-1].lower()}")
        ziel.with_suffix(".svg").write_text("\n".join(s))
        subprocess.run(["rsvg-convert", "-o", str(ziel.with_suffix(".png")), str(ziel.with_suffix(".svg"))], check=True)
        print(ziel.with_suffix(".png"))


if __name__ == "__main__":
    main()
