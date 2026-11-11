#!/usr/bin/env python3
"""Erzeugt aus der BASt-Event-Code-List (ECL 4.01, CC BY 4.0) die Zuordnung TMC-Ereignis -> Navit-Ereignis.

Regeln (Reihenfolge = Vorrang), angewandt auf den englischen CEN-Text:
  aufgehoben/frei      -> Aufhebung (Meldung wird gelöscht)
  Stillstand           -> congestion / stationary_traffic
  lange Staus          -> congestion / long_queue
  Stau                 -> congestion / queue
  zähfließend          -> congestion / slow_traffic
  dichter Verkehr      -> congestion / heavy_traffic
  Sperrung Fahrstreifen-> restriction / lane_closed
  Ausfahrt/Einfahrt/Rampe gesperrt -> restriction / exit_/entry_/ramp_blocked
  gesperrt/blockiert   -> restriction / closed
  einspurig/wechselseitig -> restriction / single_alternate_line_traffic / reduced_lanes
  lange Verzögerung    -> delay / long_delay
  Verzögerung          -> delay / delay
  Baustelle/Unfall/Behinderung -> delay / delay_possible
  sonst                -> ignoriert (Wetter, Hinweise, Parkplätze ...)
Ausgabe: C-Header mit sortierter Tabelle {code, klasse, typ, aufhebung} und deutschem Kurztext.
"""
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

REGELN = [
    (r"\b(cleared|flowing freely|no (problems|longer)|traffic problem cleared|reopened|open(ed)? again|lifted)\b", None, None, 1),
    (r"stationary traffic", "event_class_congestion", "event_congestion_stationary_traffic", 0),
    (r"long queues", "event_class_congestion", "event_congestion_long_queue", 0),
    (r"queu", "event_class_congestion", "event_congestion_queue", 0),
    (r"slow traffic", "event_class_congestion", "event_congestion_slow_traffic", 0),
    (r"heavy traffic", "event_class_congestion", "event_congestion_heavy_traffic", 0),
    (r"lanes? (closed|blocked)|lane closures?", "event_class_restriction", "event_restriction_lane_closed", 0),
    (r"exit (slip road )?(closed|blocked)", "event_class_restriction", "event_restriction_exit_blocked", 0),
    (r"(entry|entrance) (slip road )?(closed|blocked)", "event_class_restriction", "event_restriction_entry_blocked", 0),
    (r"(ramp|slip roads?|connecting carriageway) (closed|blocked)", "event_class_restriction", "event_restriction_ramp_closed", 0),
    (r"\b(closed|blocked)\b", "event_class_restriction", "event_restriction_closed", 0),
    (r"single alternate line", "event_class_restriction", "event_restriction_single_alternate_line_traffic", 0),
    (r"reduced to (one|two) lanes?|carriageway reduced", "event_class_restriction", "event_restriction_reduced_lanes", 0),
    (r"long delays|very long delays", "event_class_delay", "event_delay_long_delay", 0),
    (r"\bdelays?\b", "event_class_delay", "event_delay_delay", 0),
    (r"roadworks|construction|accident|obstruction|traffic problem|broken down", "event_class_delay",
     "event_delay_delay_possible", 0),
]


def zeilen(pfad):
    z = zipfile.ZipFile(pfad)
    ss = ["".join(t.itertext()) for t in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)]
    sh = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    for r in sh.find("m:sheetData", NS):
        werte = {}
        for c in r:
            v = c.find("m:v", NS)
            x = v.text if v is not None else ""
            if c.get("t") == "s" and x:
                x = ss[int(x)]
            werte[re.sub(r"\d", "", c.get("r"))] = x
        yield werte


def c_text(s):
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def main():
    eintraege = {}
    for w in zeilen(sys.argv[1]):
        code = w.get("G", "").strip()
        if not code.isdigit():
            continue
        en = (w.get("B") or "").lower()
        de = re.sub(r"^\([A-Z]\)\s*", "", (w.get("D") or w.get("C") or "").strip())   # „(L) Stau" -> „Stau"
        for muster, klasse, typ, aufhebung in REGELN:
            if re.search(muster, en):
                eintraege[int(code)] = (klasse or "event_class_congestion", typ or "event_congestion_cleared", aufhebung, de)
                break
    zeilen_c = [f"    {{{c}, {k}, {t}, {a}, \"{c_text(d)[:60]}\"}}," for c, (k, t, a, d) in sorted(eintraege.items())]
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write("/* Erzeugt von scripts/ecl-umwandeln.py aus BASt ECL 4.01 (CC BY 4.0). Nicht von Hand ändern. */\n")
        f.write("struct citigo_ecl { unsigned short code; enum event_class klasse; enum event_type typ; "
                "unsigned char aufhebung; const char *text; };\n")
        f.write("static const struct citigo_ecl citigo_ecl_tabelle[] = {\n" + "\n".join(zeilen_c) + "\n};\n")
    zaehl = {}
    for k, t, a, d in eintraege.values():
        zaehl[t] = zaehl.get(t, 0) + 1
    print(f"{len(eintraege)} Ereignisse zugeordnet:")
    for t, n in sorted(zaehl.items(), key=lambda x: -x[1]):
        print(f"  {n:4d} {t}")


if __name__ == "__main__":
    main()
