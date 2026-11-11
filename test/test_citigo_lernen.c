#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "../src/navit/citigo_lernen.h"
#define OK(x) do { if (!(x)) { printf("FEHLER Zeile %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(void) {
    struct cl_profil p, q; struct cl_eta e; int i, f;
    cl_init(&p);
    OK(cl_fenster(1, 8) == 1); OK(cl_fenster(6, 8) == 7); OK(cl_fenster(0, 23) == 11); OK(cl_fenster(3, 12) == 2);
    f = cl_fenster(2, 17);
    /* zu wenig Daten -> Vorgabe */
    for (i = 0; i < 100; i++) cl_messung(&p, CL_STREET_3_LAND, f, 60, 1);
    OK(cl_geschwindigkeit(&p, CL_STREET_3_LAND, f, 80) == 80);
    /* 30 min mit 60 km/h -> halb Vorgabe, halb gelernt = 70 */
    for (i = 100; i < 1800; i++) cl_messung(&p, CL_STREET_3_LAND, f, 60, 1);
    OK(fabs(cl_mittel(&p, CL_STREET_3_LAND, f) - 60) < 0.01);
    OK(cl_geschwindigkeit(&p, CL_STREET_3_LAND, f, 80) == 70);
    /* Stau: Stillstand zählt mit, Lücken > 5 s nicht, Unsinn nicht */
    cl_messung(&p, CL_STREET_3_LAND, f, 0, 5); cl_messung(&p, CL_STREET_3_LAND, f, 60, 30);
    cl_messung(&p, CL_STREET_3_LAND, f, 400, 1); cl_messung(&p, 99, f, 60, 1); cl_messung(&p, 0, 99, 60, 1);
    OK(fabs(p.z[CL_STREET_3_LAND][f].sekunden - 1805) < 0.01);
    /* andere Zeitfenster unberührt */
    OK(cl_geschwindigkeit(&p, CL_STREET_3_LAND, cl_fenster(6, 12), 80) == 80);
    /* nie unpassierbar */
    cl_init(&q); for (i = 0; i < 100000; i++) cl_messung(&q, CL_STREET_0, 0, 0, 1);
    OK(cl_geschwindigkeit(&q, CL_STREET_0, 0, 10) >= 3);
    /* Speichern/Laden, kaputte Datei wird abgelehnt */
    OK(cl_speichern(&p, "/tmp/cl_test.dat")); cl_init(&q); OK(cl_laden(&q, "/tmp/cl_test.dat"));
    OK(q.z[CL_STREET_3_LAND][f].sekunden == p.z[CL_STREET_3_LAND][f].sekunden);
    { FILE *x = fopen("/tmp/cl_kaputt.dat", "wb"); fputs("murks", x); fclose(x); }
    OK(!cl_laden(&q, "/tmp/cl_kaputt.dat")); OK(!cl_laden(&q, "/tmp/gibtsnicht.dat"));
    /* ETA: doppelt so langsam wie vorhergesagt -> Faktor steigt Richtung 1.8 (Kappe), Start = 1 */
    cl_eta_reset(&e); OK(cl_eta_faktor(&e) == 1.0);
    { double t = 0, rest = 3600; for (i = 0; i < 60; i++) { cl_eta_update(&e, t, rest); t += 60; rest -= 30; } }
    OK(cl_eta_faktor(&e) > 1.5 && cl_eta_faktor(&e) <= 1.8);
    /* genau wie vorhergesagt -> Faktor gegen 1 */
    cl_eta_reset(&e); { double t = 0, rest = 3600; for (i = 0; i < 50; i++) { cl_eta_update(&e, t, rest); t += 60; rest -= 60; } }
    OK(fabs(cl_eta_faktor(&e) - 1.0) < 0.02);
    /* Ziel erreicht -> zurück */
    cl_eta_update(&e, 9999, 0); OK(cl_eta_faktor(&e) == 1.0);
    printf("alle Tests gruen\n");
    return 0;
}
