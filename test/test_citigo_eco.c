#include <stdio.h>
#include <string.h>
#include "../src/navit/citigo_eco.h"
#define OK(x) do { if (!(x)) { printf("FEHLER Zeile %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(void) {
    struct eco e; int i, sanft, wild;
    /* gleichmäßig 50 km/h, 2 km -> 100, kein Tipp */
    eco_init(&e); for (i = 0; i < 144; i++) eco_schritt(&e, 50, 1, 50);
    OK(eco_wert(&e) == 100 && eco_tipp(&e) == ECO_TIPP_KEINER);
    /* unter 1 km -> kein Wert */
    eco_init(&e); for (i = 0; i < 30; i++) eco_schritt(&e, 50, 1, 50); OK(eco_wert(&e) == -1);
    /* sanft: 0->50 in 15 s, 60 s fahren, 0 in 15 s - mehrfach */
    eco_init(&e); for (int r = 0; r < 10; r++) { for (i = 0; i <= 15; i++) eco_schritt(&e, i * 50.0 / 15, 1, 50); for (i = 0; i < 60; i++) eco_schritt(&e, 50, 1, 50); for (i = 15; i >= 0; i--) eco_schritt(&e, i * 50.0 / 15, 1, 50); }
    sanft = eco_wert(&e); OK(sanft >= 95);
    /* wild: 0->50 in 4 s, abrupt bremsen in 3 s */
    eco_init(&e); for (int r = 0; r < 10; r++) { for (i = 0; i <= 4; i++) eco_schritt(&e, i * 12.5, 1, 50); for (i = 0; i < 60; i++) eco_schritt(&e, 50, 1, 50); for (i = 3; i >= 0; i--) eco_schritt(&e, i * 50.0 / 3, 1, 50); }
    wild = eco_wert(&e); OK(wild < sanft - 20 && wild > 30 && wild < 70);
    OK(eco_tipp(&e) == ECO_TIPP_BESCHLEUNIGEN || eco_tipp(&e) == ECO_TIPP_BREMSEN);
    /* zu schnell: 80 bei 50 -> Tempo-Tipp */
    eco_init(&e); for (i = 0; i < 200; i++) eco_schritt(&e, 80, 1, 50); OK(eco_tipp(&e) == ECO_TIPP_TEMPO && eco_wert(&e) < 100);
    /* langer Halt 3 min zwischen Fahrten -> Leerlauf-Tipp */
    eco_init(&e); for (i = 0; i < 80; i++) eco_schritt(&e, 50, 1, 50); for (i = 20; i >= 0; i--) eco_schritt(&e, i * 2.5, 1, 50); for (i = 0; i < 400; i++) eco_schritt(&e, 0, 1, 50); for (i = 0; i <= 20; i++) eco_schritt(&e, i * 2.5, 1, 50);
    OK(eco_tipp(&e) == ECO_TIPP_LEERLAUF);
    /* Lücken (dt > 5 s) zählen nicht als Beschleunigung */
    eco_init(&e); for (i = 0; i < 100; i++) eco_schritt(&e, 50, 1, 50); eco_schritt(&e, 0, 30, 50); eco_schritt(&e, 50, 1, 50); OK(e.straf_beschl == 0 && e.straf_brems == 0);
    OK(strlen(eco_tipp_text(ECO_TIPP_BREMSEN)) > 5);
    printf("alle Tests gruen (sanft %d, wild %d)\n", sanft, wild);
    return 0;
}
