#include <stdio.h>
#include "../src/navit/citigo_tmc.h"
#define OK(x) do { if (!(x)) { printf("FEHLER Zeile %d: %s\n", __LINE__, #x); return 1; } } while (0)
/* Hilfsfunktionen bauen Gruppen nach ISO 14819-1 */
static unsigned b8(int f, int dp_ci) { return (8u << 12) | (0u << 11) | (f ? 8u : 0u) | (unsigned)(dp_ci & 7); }
static unsigned c_ein(int div, int dir, int ext, int ev) { return ((unsigned)div << 15) | ((unsigned)dir << 14) | ((unsigned)ext << 11) | (unsigned)ev; }
int main(void) {
    struct tmc t; struct tmc_meldung m;
    tmc_init(&t);
    /* 3A: AID CD46, Variante 0, LTN 1 */
    OK(!tmc_gruppe(&t, 0xD312, (3u << 12) | 0x10, (0u << 14) | (1u << 6), 0xCD46, 0, &m));
    OK(t.ltn == 1);
    /* Einzelgruppe: Stau (101), Ort 12709, negative Richtung, Ausdehnung 2, Dauer 3 */
    OK(tmc_gruppe(&t, 0xD312, b8(1, 3), c_ein(0, 1, 2, 101), 12709, 10, &m));
    OK(m.ereignis == 101 && m.ort == 12709 && m.richtung == 1 && m.ausdehnung == 2 && m.dauer == 3 && m.ltn == 1 && !m.mehrgruppe);
    /* Wiederholung innerhalb 60 s unterdrückt, danach wieder gemeldet */
    OK(!tmc_gruppe(&t, 0xD312, b8(1, 3), c_ein(0, 1, 2, 101), 12709, 20, &m));
    OK(!tmc_gruppe(&t, 0xD312, b8(1, 3), c_ein(0, 1, 2, 101), 12709, 75, &m));   /* Wiederholung verlängert */
    OK(tmc_gruppe(&t, 0xD312, b8(1, 3), c_ein(0, 1, 2, 101), 12709, 200, &m));
    /* andere Richtung = andere Meldung */
    OK(tmc_gruppe(&t, 0xD312, b8(1, 3), c_ein(0, 0, 2, 101), 12709, 201, &m));
    /* Mehrgruppe: erste Gruppe (C Bit15=1) zählt, Folgegruppe nicht */
    OK(tmc_gruppe(&t, 0xD312, b8(0, 5), c_ein(1, 0, 1, 401), 30054, 300, &m));
    OK(m.mehrgruppe && m.ereignis == 401 && m.ort == 30054 && m.ausdehnung == 1 && m.dauer == -1);
    OK(!tmc_gruppe(&t, 0xD312, b8(0, 5), 0x4123, 0x5555, 301, &m));
    /* T=1 (Abstimminfo) und andere Gruppentypen ignorieren */
    OK(!tmc_gruppe(&t, 0xD312, (8u << 12) | 0x10, 0x1234, 0x5678, 302, &m));
    OK(!tmc_gruppe(&t, 0xD312, (2u << 12), 0x1234, 0x5678, 303, &m));
    OK(!tmc_gruppe(&t, 0xD312, (8u << 12) | (1u << 11) | 8, c_ein(0, 0, 0, 101), 1, 304, &m)); /* 8B */
    /* Ereignis 0 ist keine Meldung */
    OK(!tmc_gruppe(&t, 0xD312, b8(1, 0), c_ein(0, 0, 0, 0), 1, 305, &m));
    /* Ringpuffer läuft über ohne Fehler */
    { int i, n = 0; for (i = 0; i < 200; i++) n += tmc_gruppe(&t, 1, b8(1, 1), c_ein(0, 0, 0, 115), (unsigned)(1000 + i), 400 + i * 0.1, &m); OK(n == 200); }
    OK(t.meldungen == 204);   /* 101@10, 101@200, Gegenrichtung, Mehrgruppe + 200 */
    /* Echte Mitschnitte aus redsea/test/components-tmc.cc (windytan/redsea, MIT) mit dortigen Sollwerten */
    tmc_init(&t);
    OK(!tmc_gruppe(&t, 0x9602, 0x3410, 0x0267, 0xCD46, 0, &m)); OK(t.ltn == 9);
    OK(!tmc_gruppe(&t, 0x9602, 0x3410, 0x5B49, 0xCD46, 0, &m)); OK(t.ltn == 9);       /* Variante 1 ändert LTN nicht */
    OK(tmc_gruppe(&t, 0x9602, 0x8405, 0xC852, 0x2550, 1, &m));
    OK(m.ereignis == 82 && m.ort == 9552 && m.richtung == 1 && m.ausdehnung == 1 && m.mehrgruppe);  /* extent "-1" */
    OK(!tmc_gruppe(&t, 0x9602, 0x8405, 0x48F4, 0x0000, 1, &m));                           /* Folgegruppe */
    OK(tmc_gruppe(&t, 0x9602, 0x8406, 0xD2BD, 0x06DB, 2, &m));
    OK(m.ereignis == 701 && m.ort == 1755 && m.richtung == 1 && m.ausdehnung == 2);           /* extent "-2" */
    tmc_init(&t);
    OK(!tmc_gruppe(&t, 0xA502, 0x3410, 0x0064, 0xCD46, 0, &m)); OK(t.ltn == 1);
    OK(tmc_gruppe(&t, 0xA502, 0x8405, 0xC201, 0x7BEB, 1, &m));
    OK(m.ereignis == 513 && m.ort == 31723 && m.richtung == 1 && m.ausdehnung == 0);          /* extent "-0" */
    printf("alle Tests gruen\n");
    return 0;
}
