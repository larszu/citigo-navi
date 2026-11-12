#!/usr/bin/env python3
"""Erzeugt flache Menü-Symbole und die Kartenknöpfe für Navit (gui_*.png in 32/48/64 px) - Stil wie moderne Fahrzeug-UIs:
farbiger Kreis, weißes Linien-Symbol. Ausgabe: assets/gui-symbole/ (wird von build-paket.py kopiert).
Braucht rsvg-convert (brew install librsvg)."""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUS = ROOT / "assets" / "gui-symbole"
KNOEPFE = ROOT / "assets" / "knoepfe"
SCHRIFT = ROOT / "assets" / "schrift" / "Roboto-Medium.ttf"
FLAECHE, TEXT_LEISE = "#12171d", "#c4cbd3"
GROESSEN = (32, 48, 64)

BLAU, TUERKIS, GELB, GRUEN, ROT, GRAU, DUNKEL, LILA = (
    "#1a73e8", "#0f9d9a", "#e8a200", "#1e8e3e", "#d93025", "#5f6b78", "#3c4652", "#5b5fc7")

PIN = '<path d="M12 21s-6-5.6-6-10.2a6 6 0 0 1 12 0C18 15.4 12 21 12 21z"/><circle cx="12" cy="10.8" r="2.2"/>'
HAUS = '<path d="M4.5 11.5L12 5l7.5 6.5M7 10v9h10v-9"/>'
SYMBOLE = {
    # Kopfleiste: Karte = zurück zur Karte, Home = Menü (wie der ≡-Knopf auf der Karte)
    "gui_map": (BLAU, '<path d="M4 6.5l5-2 6 2 5-2v13l-5 2-6-2-5 2z"/><path d="M9 4.5v13M15 6.5v13"/>'),
    "gui_home": (DUNKEL, '<path d="M5 7h14M5 12h14M5 17h14"/>'),
    "gui_menu": (DUNKEL, '<path d="M5 7h14M5 12h14M5 17h14"/>'),
    "gui_search": (BLAU, '<circle cx="10.5" cy="10.5" r="5.5"/><path d="M14.6 14.6L19.5 19.5"/>'),
    "gui_town": (BLAU, PIN),
    "gui_select_town": (BLAU, PIN),
    "gui_select_street": (BLAU, '<path d="M8 20L10 4M16 20L14 4M12 6v2.5M12 11v2.5M12 16v2.5"/>'),
    "gui_select_house_number": (BLAU, HAUS),
    "gui_select_country": (BLAU, '<circle cx="12" cy="12" r="7.5"/><path d="M4.5 12h15M12 4.5c-3 3.5-3 11.5 0 15M12 4.5c3 3.5 3 11.5 0 15"/>'),
    "gui_formerdests": (TUERKIS, '<circle cx="12" cy="12" r="7.5"/><path d="M12 7.5V12l3 2"/>'),
    "gui_bookmark": (GELB, '<path d="M12 4.5l2.3 4.7 5.2.8-3.8 3.6.9 5.2L12 16.4l-4.6 2.4.9-5.2-3.8-3.6 5.2-.8z"/>'),
    "gui_zoom_route": (GRUEN, '<circle cx="6.5" cy="17.5" r="2"/><circle cx="17.5" cy="6.5" r="2"/><path d="M8.5 17.5H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.5"/>'),
    "gui_heightprofile": (GRUEN, '<path d="M4 18l5-7 4 4 3-5 4 8z"/>'),
    "gui_stop": (ROT, '<path d="M7.5 7.5l9 9M16.5 7.5l-9 9"/>'),
    "gui_settings": (GRAU, '<path d="M5 7h14M5 12h14M5 17h14"/><circle cx="9" cy="7" r="1.8" fill="#fff"/><circle cx="15" cy="12" r="1.8" fill="#fff"/><circle cx="8" cy="17" r="1.8" fill="#fff"/>'),
    "gui_quit": (ROT, '<path d="M12 4.5v7"/><path d="M7.6 7.6a6.5 6.5 0 1 0 8.8 0"/>'),
    "gui_citigo_start": (DUNKEL, '<rect x="5" y="5" width="5.5" height="5.5" rx="1.2"/><rect x="13.5" y="5" width="5.5" height="5.5" rx="1.2"/><rect x="5" y="13.5" width="5.5" height="5.5" rx="1.2"/><rect x="13.5" y="13.5" width="5.5" height="5.5" rx="1.2"/>'),
    "gui_tagnacht": (LILA, '<path d="M18.5 14.5A7 7 0 1 1 9.5 5.5a5.5 5.5 0 0 0 9 9z"/>'),
    "gui_display": (GRAU, '<rect x="4" y="5.5" width="16" height="10.5" rx="1.5"/><path d="M9 19h6M12 16v3"/>'),
    "gui_maps": (GRAU, '<path d="M12 4.5l8 4-8 4-8-4z"/><path d="M4 12.5l8 4 8-4M4 16.5l8 4 8-4"/>'),
    "gui_layers": (GRAU, '<path d="M12 4.5l8 4-8 4-8-4z"/><path d="M4 12.5l8 4 8-4M4 16.5l8 4 8-4"/>'),
    "gui_vehicle": (GRAU, '<path d="M5 15.5v-3l2-4.5h10l2 4.5v3z"/><path d="M5 12.5h14"/><circle cx="8" cy="17" r="1.5"/><circle cx="16" cy="17" r="1.5"/>'),
    "gui_vehicle_pedestrian": (GRAU, '<circle cx="12" cy="5.5" r="1.6"/><path d="M12 8v6l-3 5M12 14l3 5M8.5 11l3.5-2 3.5 2"/>'),
    "gui_rules": (GRAU, '<path d="M9 7h10M9 12h10M9 17h10"/><path d="M5 7h.5M5 12h.5M5 17h.5"/>'),
    "gui_log": (GRAU, '<path d="M7 4.5h7l3.5 3.5v11.5H7z"/><path d="M9.5 12h5M9.5 15.5h5"/>'),
    "gui_sound": (GRAU, '<path d="M5 10v4h3l4.5 3.5v-11L8 10z"/><path d="M15.5 9.5a4 4 0 0 1 0 5"/>'),
    "gui_sound_off": (GRAU, '<path d="M5 10v4h3l4.5 3.5v-11L8 10z"/><path d="M15.5 10l4 4M19.5 10l-4 4"/>'),
    "gui_help": (GRAU, '<path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 .9-1 1.7v.5"/><path d="M12 17.5v.1"/>'),
    "gui_about": (GRAU, '<path d="M12 11v6"/><path d="M12 7.5v.1"/>'),
    "gui_actions": (BLAU, '<path d="M13 4.5L7 13h5l-1 6.5 6-8.5h-5z"/>'),
    "gui_tools": (GRAU, '<path d="M14.5 5.5a4 4 0 0 0-4.7 5.2L5 15.5 8.5 19l4.8-4.8a4 4 0 0 0 5.2-4.7l-2.5 2.5-2.5-.5-.5-2.5z"/>'),
    "gui_fullscreen": (GRAU, '<path d="M5 9.5V5h4.5M19 9.5V5h-4.5M5 14.5V19h4.5M19 14.5V19h-4.5"/>'),
    "gui_leave_fullscreen": (GRAU, '<path d="M9.5 5v4.5H5M14.5 5v4.5H19M9.5 19v-4.5H5M14.5 19v-4.5H19"/>'),
    "gui_plus": (DUNKEL, '<path d="M12 6v12M6 12h12"/>'),
    "gui_minus": (DUNKEL, '<path d="M6 12h12"/>'),
    "gui_zoom_in": (DUNKEL, '<path d="M12 6v12M6 12h12"/>'),
    "gui_zoom_out": (DUNKEL, '<path d="M6 12h12"/>'),
    "gui_zoom_auto": (DUNKEL, '<circle cx="10.5" cy="10.5" r="5.5"/><path d="M14.6 14.6L19.5 19.5M8.5 10.5h4"/>'),
    "gui_zoom_manual": (GRAU, '<circle cx="10.5" cy="10.5" r="5.5"/><path d="M14.6 14.6L19.5 19.5"/>'),
    "gui_arrow_left": (DUNKEL, '<path d="M14 6.5L8.5 12l5.5 5.5"/>'),
    "gui_arrow_right": (DUNKEL, '<path d="M10 6.5l5.5 5.5-5.5 5.5"/>'),
    "gui_arrow_up": (DUNKEL, '<path d="M6.5 14L12 8.5l5.5 5.5"/>'),
    "gui_arrow_down": (DUNKEL, '<path d="M6.5 10l5.5 5.5 5.5-5.5"/>'),
    # Auswahl: blauer Kreis mit Haken bzw. leerer Ring
    "gui_citigo_los": (BLAU, '<path d="M12 4l6.5 15.5L12 16l-6.5 3.5z" fill="#fff"/>'),
    "gui_active": (BLAU, '<path d="M7 12.5l3.2 3.2L17 9"/>'),
}


def svg(farbe, inhalt):
    if farbe is None:
        return ""
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<circle cx="12" cy="12" r="11.5" fill="{farbe}"/>'
            '<g fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{inhalt}</g></svg>')


INAKTIV = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
           '<circle cx="12" cy="12" r="10" fill="none" stroke="#5f6b78" stroke-width="2"/></svg>')


def main():
    AUS.mkdir(parents=True, exist_ok=True)
    for alt in AUS.glob("*"):
        alt.unlink()
    alle = {n: svg(f, i) for n, (f, i) in SYMBOLE.items()}
    alle["gui_inactive"] = INAKTIV
    for name, quelle in alle.items():
        (AUS / f"{name}.svg").write_text(quelle)
        for g in GROESSEN:
            subprocess.run(["rsvg-convert", "-w", str(g), "-h", str(g), "-o", str(AUS / f"{name}_{g}_{g}.png"),
                            str(AUS / f"{name}.svg")], check=True)
        # unskalierte Variante (image_new ohne Größe) = 64 px
        (AUS / f"{name}.png").write_bytes((AUS / f"{name}_64_64.png").read_bytes())
        (AUS / f"{name}.svg").unlink()
    print(f"{len(alle)} Symbole in {AUS}")
    knoepfe()


# Kartenknöpfe: gleicher Kreis, gleiche Linienstärke, gleiche Symbole wie im Menü
KARTE = {
    "citigo_home": SYMBOLE["gui_citigo_start"][1],
    "citigo_menu": SYMBOLE["gui_menu"][1],
    "citigo_zoom_in": SYMBOLE["gui_plus"][1],
    "citigo_zoom_out": SYMBOLE["gui_minus"][1],
    "citigo_follow": '<circle cx="12" cy="12" r="4"/><path d="M12 4v3M12 17v3M4 12h3M17 12h3"/>',
    "citigo_sound_on": SYMBOLE["gui_sound"][1],
    "citigo_sound_off": SYMBOLE["gui_sound_off"][1],
    "citigo_stop": SYMBOLE["gui_stop"][1],
}


GROESSE_KNOPF = 56   # Kartenknöpfe: gut mit dem Finger zu treffen


def knopf_svg(inhalt, farbe=FLAECHE, b=GROESSE_KNOPF, h=GROESSE_KNOPF, extra=""):
    # kein Schatten: das Navi kennt keine Halbtransparenz in Knöpfen (Schlüsselfarbe)
    r = h / 2 - 1
    sk = h / 44 * 1.0
    versatz = (h - 24 * sk) / 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{b}" height="{h}" viewBox="0 0 {b} {h}">'
            f'<rect x="1" y="1" width="{b-2}" height="{h-2}" rx="{r}" fill="{farbe}"/>'
            f'<g transform="translate({versatz:.2f} {versatz:.2f}) scale({sk:.3f})" fill="none" stroke="#fff" stroke-width="2.2" '
            f'stroke-linecap="round" stroke-linejoin="round">{inhalt}</g>{extra}</svg>')


def knoepfe():
    for name, inhalt in KARTE.items():
        farbe = "#d93025" if name == "citigo_stop" else FLAECHE
        (KNOEPFE / f"{name}.svg").write_text(knopf_svg(inhalt, farbe))
        subprocess.run(["rsvg-convert", "-o", str(KNOEPFE / f"{name}.png"), str(KNOEPFE / f"{name}.svg")], check=True)
    # Suchleiste „Wohin?“: Pille mit Lupe, Text in Roboto Medium (fest eingebrannt, unabhängig von Gerätefonts)
    from PIL import Image, ImageDraw, ImageFont
    b, h, f = 332, 48, 4
    lupe = SYMBOLE["gui_search"][1].replace('stroke="#fff"', '')
    svg = knopf_svg(f'<g stroke="{TEXT_LEISE}">{lupe}</g>', FLAECHE, b, h)
    (KNOEPFE / "citigo_wohin.svg").write_text(svg)
    roh = KNOEPFE / "citigo_wohin.png"
    subprocess.run(["rsvg-convert", "-w", str(b * f), "-h", str(h * f), "-o", str(roh), str(KNOEPFE / "citigo_wohin.svg")], check=True)
    bild = Image.open(roh).convert("RGBA")
    zeichnen = ImageDraw.Draw(bild)
    schrift = ImageFont.truetype(str(SCHRIFT), 18 * f)
    zeichnen.text((int(24 * h / 44 + 22) * f, h * f // 2), "Wohin?", font=schrift, fill=TEXT_LEISE, anchor="lm")
    bild.resize((b, h), Image.LANCZOS).save(roh)
    print(f"{len(KARTE) + 1} Kartenknöpfe in {KNOEPFE}")


if __name__ == "__main__":
    sys.exit(main())
