#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "../src/navit/citigo_segmente.h"
#define OK(x) do { if (!(x)) { printf("FEHLER Zeile %d: %s\n", __LINE__, #x); return 1; } } while (0)

int main(void) {
    struct cs_tabelle *t = malloc(sizeof(*t)), *u = malloc(sizeof(*u));
    struct cs_schluessel a = {cs_hash_text("\\Storage Card\\navit\\de-sued.bin"), 1234, 5678}, b = a, c;
    int i, f = cs_fenster(1);
    cs_init(t);
    OK(cs_fenster(1) == 0 && cs_fenster(3) == 1 && cs_fenster(2) == 2 && cs_fenster(0) == 2 && cs_fenster(7) == 3 && cs_fenster(11) == 3);
    OK(cs_hash_text("a") != cs_hash_text("b"));
    b.lo = 5679;
    /* unbekannt -> Basis */
    OK(cs_geschwindigkeit(t, a, f, 50) == 50);
    /* zu wenig Messzeit -> Basis */
    for (i = 0; i < 30; i++) cs_messung(t, a, f, 20, 1);
    OK(cs_geschwindigkeit(t, a, f, 50) == 50);
    /* 240 s mit 20 km/h -> Mitte zwischen 50 und 20 = 35 */
    for (i = 30; i < 240; i++) cs_messung(t, a, f, 20, 1);
    OK(cs_geschwindigkeit(t, a, f, 50) == 35);
    /* anderer Abschnitt, anderes Fenster unberührt */
    OK(cs_geschwindigkeit(t, b, f, 50) == 50);
    OK(cs_geschwindigkeit(t, a, cs_fenster(7), 50) == 50);
    /* Unsinn verwerfen */
    cs_messung(t, a, f, 500, 1); cs_messung(t, a, f, 20, 60); cs_messung(t, a, 9, 20, 1);
    OK(t->anzahl == 1);
    /* Speichern/Laden */
    OK(cs_speichern(t, "/tmp/cs_test.dat"));
    OK(cs_laden(u, "/tmp/cs_test.dat"));
    OK(u->anzahl == 1 && cs_geschwindigkeit(u, a, f, 50) == 35);
    { FILE *x = fopen("/tmp/cs_kaputt.dat", "wb"); fputs("xx", x); fclose(x); }
    OK(!cs_laden(u, "/tmp/cs_kaputt.dat"));
    /* Füllgrenze: nicht mehr als CS_MAX_FUELLUNG Einträge, kein Absturz, Suche bleibt korrekt */
    cs_init(t);
    for (i = 0; i < CS_KAPAZITAET + 500; i++) { c.karte = 7; c.hi = i; c.lo = i * 3; cs_messung(t, c, 2, 30, 1); }
    OK(t->anzahl == CS_MAX_FUELLUNG);
    c.karte = 7; c.hi = 5; c.lo = 15; for (i = 0; i < 300; i++) cs_messung(t, c, 2, 30, 1);
    OK(cs_geschwindigkeit(t, c, 2, 30) == 30);
    c.hi = CS_KAPAZITAET + 10; c.lo = 1; OK(cs_geschwindigkeit(t, c, 2, 77) == 77);
    OK(cs_speichern(t, "/tmp/cs_voll.dat") && cs_laden(u, "/tmp/cs_voll.dat") && u->anzahl == CS_MAX_FUELLUNG);
    /* Rotation: 5 Dateien à 60, Grenze 200 -> die 2 ältesten weg */
    {
        unsigned long g[5] = {60, 60, 60, 60, 60}; double z[5] = {5, 1, 4, 2, 3}; int w[5];
        int n = cs_rotation(g, z, 5, 200, w);
        OK(n == 2 && w[0] == 1 && w[1] == 3);
        OK(cs_rotation(g, z, 5, 1000, w) == 0);
        OK(cs_rotation(g, z, 0, 10, w) == 0);
    }
    /* Rotation mit mehr als 256 Dateien stürzt nicht ab */
    {
        unsigned long g[300]; double z[300]; int w[300];
        for (i = 0; i < 300; i++) { g[i] = 10; z[i] = i; }
        OK(cs_rotation(g, z, 300, 100, w) == 246);
    }
    printf("alle Tests gruen (Speicher Tabelle: %lu KB)\n", (unsigned long)(sizeof(struct cs_tabelle) / 1024));
    return 0;
}
