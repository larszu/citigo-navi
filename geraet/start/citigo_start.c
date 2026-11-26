/*
 * Citigo Start - moderner Startbildschirm für das Citigo-Navi (Windows CE 6, 480x272).
 *
 * Statische Teile sind vorgerendert (scripts/start-grafiken.py), hier werden nur Uhrzeit, Werte und
 * Ringstufen darübergezeichnet. Seiten: Start (6 Kacheln), Fahrzeug, Fahrdaten, Sperrbildschirm (Uhr).
 *
 * Datenquellen (alle optional, fehlt etwas, steht dort „–"):
 *   - Navit schreibt \Temp\citigo_navi.txt (Ziel, Restminuten, Strecke, Fahrzeit, Ø-Tempo)
 *   - Fahrzeugdaten aus dem VW-Speicher "VwSharedMemoryFileMapping"; welche Stelle was ist, steht in
 *     fahrzeug.ini (aus der Auswertung der Messfahrt). Der Speicher wird nur gelesen und erst nach 60 s
 *     Laufzeit geöffnet (CE 6 kennt kein OpenFileMapping; früher könnte er zu klein angelegt werden).
 *
 * Tippen: Navigation -> Navit (starten oder nach vorn), Telefon/Medien/Einstellungen -> VW-Programme nach vorn,
 * Fahrzeug/Fahrdaten -> eigene Seiten. Navit holt den Startbildschirm über das Fensterklassen-Fenster zurück.
 */
#include <windows.h>
#include <stdio.h>
#include <string.h>

#define KLASSE L"CitigoStart"
#define ORDNER L"\\My Flash Disk\\citigo\\start\\"
#define NAVIT_EXE L"\\My Flash Disk\\Apps\\Navit\\navit.exe"
#define NAVI_STATUS "\\Temp\\citigo_navi.txt"
#define SPERRE_MS (2u * 60u * 1000u)
#define STUFEN 21

enum seite { S_START, S_FAHRZEUG, S_FAHRDATEN, S_UHR };

struct bild { HBITMAP h; int w, hgt; };
static struct bild bg_start, bg_fahrzeug, bg_fahrdaten, ring_gross, ring_eco;
static HFONT f_klein, f_mittel, f_gross, f_riesig, f_uhr;
static HWND fenster;
static enum seite seite = S_START;
static DWORD letzte_eingabe;

/* Navit-Status */
static char navi_ziel[64];
static int navi_min = -1;
static double fahrt_km = -1, fahrt_h = -1, fahrt_kmh = -1;
static int eco = -1;
static char eco_tipp[64];

/* Fahrzeugdaten: Name -> (Offset, Typ, Faktor, Versatz) aus fahrzeug.ini */
struct wert { const char *name; int offset; int typ; double faktor, versatz; };   /* typ: 1 u8, 2 u16le, 3 s16le */
static struct wert werte[] = {
    {"drehzahl", -1, 0, 1, 0}, {"kuehlmittel", -1, 0, 1, 0}, {"oel", -1, 0, 1, 0}, {"aussen", -1, 0, 1, 0},
    {"gang", -1, 0, 1, 0}, {"spannung", -1, 0, 1, 0}, {"verbrauch", -1, 0, 1, 0}, {"tempo", -1, 0, 1, 0},
};
#define W_DREHZAHL 0
#define W_KUEHL 1
#define W_OEL 2
#define W_AUSSEN 3
#define W_GANG 4
#define W_SPANNUNG 5
#define W_VERBRAUCH 6
static HANDLE vw_map;
static const unsigned char *vw_speicher;
static DWORD vw_groesse;

static const COLORREF C_TEXT = RGB(0xee, 0xf2, 0xf5), C_LEISE = RGB(0x8b, 0x96, 0xa3), C_BG = RGB(0x0d, 0x10, 0x14),
                      C_AKZENT = RGB(0x78, 0xfa, 0xae);

/* ---------- Grafiken ---------- */

/* Schritt-Protokoll auf der SD-Karte (max. 64 KB), sofort durchgeschrieben, damit Abstürze eingegrenzt werden können */
#define LOGDATEI L"\\Storage Card\\citigo-log\\citigo_start.txt"
#define MARKE L"\\Storage Card\\citigo-log\\citigo_start_laeuft.txt"
#define OHNE L"\\Storage Card\\citigo-log\\citigo_start_ohne.txt"

static void datei_anhaengen(const wchar_t *pfad, const char *zeile, int leeren) {
    HANDLE f = CreateFileW(pfad, GENERIC_WRITE, 0, NULL, leeren ? CREATE_ALWAYS : OPEN_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, NULL);
    DWORD n;
    if (f == INVALID_HANDLE_VALUE)
        return;
    if (!leeren && GetFileSize(f, NULL) > 65536) {
        CloseHandle(f);
        f = CreateFileW(pfad, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_WRITE_THROUGH, NULL);
        if (f == INVALID_HANDLE_VALUE)
            return;
    }
    SetFilePointer(f, 0, NULL, FILE_END);
    WriteFile(f, zeile, strlen(zeile), &n, NULL);
    FlushFileBuffers(f);
    CloseHandle(f);
}

static void schritt(const char *was) {
    char z[160];
    _snprintf(z, sizeof(z), "%lu %s\r\n", (unsigned long)GetTickCount(), was);
    z[sizeof(z) - 1] = 0;
    datei_anhaengen(LOGDATEI, z, 0);
}

/* Selbstheilung: vor jedem riskanten Teil eine Marke setzen. Stürzt das Gerät dabei ab, steht die Marke
   beim nächsten Start noch da; das Teil kommt dann auf die Ohne-Liste und wird künftig übersprungen. */
static char ohne_liste[512];

static void marke_setzen(const char *teil) {
    datei_anhaengen(MARKE, teil, 1);
    schritt(teil);
}

static void selbstheilung_laden(void) {
    char rest[64];
    DWORD n = 0;
    HANDLE f = CreateFileW(MARKE, GENERIC_READ, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (f != INVALID_HANDLE_VALUE) {
        if (ReadFile(f, rest, sizeof(rest) - 1, &n, NULL) && n > 0) {
            char z[96];
            rest[n] = 0;
            _snprintf(z, sizeof(z), "%s\r\n", rest);
            z[sizeof(z) - 1] = 0;
            datei_anhaengen(OHNE, z, 0);
            schritt("letzter Start abgestuerzt bei:");
            schritt(rest);
        }
        CloseHandle(f);
        DeleteFileW(MARKE);
    }
    f = CreateFileW(OHNE, GENERIC_READ, 0, NULL, OPEN_EXISTING, 0, NULL);
    if (f != INVALID_HANDLE_VALUE) {
        n = 0;
        ReadFile(f, ohne_liste, sizeof(ohne_liste) - 1, &n, NULL);
        ohne_liste[n] = 0;
        CloseHandle(f);
    }
}

static int ohne(const char *teil) {
    return strstr(ohne_liste, teil) != NULL;
}

static void marke_loeschen(void) {
    DeleteFileW(MARKE);
}

/* 24-bit-BMP direkt in eine DIB-Section lesen (kein zweiter Puffer) */
static int bmp_laden(const wchar_t *name, struct bild *b) {
    wchar_t pfad[MAX_PATH];
    char teil[64];
    HANDLE f;
    DWORD gelesen, zeile, menge;
    BITMAPFILEHEADER fh;
    BITMAPINFOHEADER ih;
    void *bits = NULL;
    HDC dc;
    _snprintf(teil, sizeof(teil), "bild %ls", name);
    teil[sizeof(teil) - 1] = 0;
    if (ohne(teil)) {
        schritt("uebersprungen (Ohne-Liste)");
        return 0;
    }
    marke_setzen(teil);
    wcscpy(pfad, ORDNER);
    wcscat(pfad, name);
    f = CreateFileW(pfad, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE)
        return 0;
    if (!ReadFile(f, &fh, sizeof(fh), &gelesen, NULL) || gelesen != sizeof(fh) ||
        !ReadFile(f, &ih, sizeof(ih), &gelesen, NULL) || gelesen != sizeof(ih) ||
        fh.bfType != 0x4d42 || ih.biBitCount != 24 || ih.biCompression != BI_RGB ||
        ih.biWidth <= 0 || ih.biWidth > 1024 || ih.biHeight <= 0 || ih.biHeight > 1200) {
        CloseHandle(f);
        schritt("bild ungueltig");
        return 0;
    }
    zeile = ((ih.biWidth * 3 + 3) & ~3);
    menge = zeile * ih.biHeight;
    ih.biSize = sizeof(ih);
    ih.biSizeImage = 0;
    ih.biClrUsed = 0;
    dc = GetDC(NULL);
    b->h = CreateDIBSection(dc, (BITMAPINFO *)&ih, DIB_RGB_COLORS, &bits, NULL, 0);
    ReleaseDC(NULL, dc);
    if (!b->h || !bits) {
        CloseHandle(f);
        schritt("DIB fehlgeschlagen");
        b->h = NULL;
        return 0;
    }
    SetFilePointer(f, fh.bfOffBits, NULL, FILE_BEGIN);
    if (!ReadFile(f, bits, menge, &gelesen, NULL))
        gelesen = 0;
    CloseHandle(f);
    b->w = ih.biWidth;
    b->hgt = ih.biHeight;
    return 1;
}

static void zeichne_bild(HDC dc, struct bild *b, int x, int y, int sx, int sy, int w, int h) {
    HDC m;
    HGDIOBJ alt;
    if (!b->h)
        return;
    m = CreateCompatibleDC(dc);
    alt = SelectObject(m, b->h);
    BitBlt(dc, x, y, w, h, m, sx, sy, SRCCOPY);
    SelectObject(m, alt);
    DeleteDC(m);
}

static HFONT schrift(int hoehe, int dick) {
    LOGFONTW lf;
    memset(&lf, 0, sizeof(lf));
    lf.lfHeight = -hoehe;
    lf.lfWeight = dick;
    lf.lfQuality = 0;   /* DEFAULT: ClearType bei großen Schriften brachte das Gerät zum Neustart (Verdacht) */
    wcscpy(lf.lfFaceName, L"Arial");
    return CreateFontIndirectW(&lf);
}

static void text(HDC dc, HFONT f, COLORREF c, int x, int y, int w, int h, UINT ausrichtung, const char *s) {
    wchar_t ws[160];
    RECT r;
    int i;
    MultiByteToWideChar(CP_UTF8, 0, s, -1, ws, 160);   /* Quelltext und Navit-Datei sind UTF-8 */
    /* deutsche Zahlen: Dezimalkomma (nur zwischen Ziffern, Uhrzeit "14:32" bleibt) */
    for (i = 1; ws[i] && ws[i + 1]; i++)
        if (ws[i] == L'.' && ws[i - 1] >= L'0' && ws[i - 1] <= L'9' && ws[i + 1] >= L'0' && ws[i + 1] <= L'9')
            ws[i] = L',';
    r.left = x; r.top = y; r.right = x + w; r.bottom = y + h;
    SelectObject(dc, f);
    SetTextColor(dc, c);
    SetBkMode(dc, TRANSPARENT);
    DrawTextW(dc, ws, -1, &r, ausrichtung | DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX);
}

/* ---------- Daten ---------- */

static void navi_lesen(void) {
    FILE *f = fopen(NAVI_STATUS, "r");
    char z[96];
    navi_ziel[0] = 0;
    navi_min = -1;
    if (!f)
        return;
    if (fgets(z, sizeof(z), f)) {
        z[strcspn(z, "\r\n")] = 0;
        memcpy(navi_ziel, z, sizeof(navi_ziel) - 1);
        navi_ziel[sizeof(navi_ziel) - 1] = 0;
    }
    if (fgets(z, sizeof(z), f))
        navi_min = atoi(z);
    if (fgets(z, sizeof(z), f))
        fahrt_km = atof(z);
    if (fgets(z, sizeof(z), f))
        fahrt_h = atof(z);
    if (fgets(z, sizeof(z), f))
        fahrt_kmh = atof(z);
    eco = -1;
    eco_tipp[0] = 0;
    if (fgets(z, sizeof(z), f))
        eco = atoi(z);
    if (fgets(z, sizeof(z), f)) {
        z[strcspn(z, "\r\n")] = 0;
        memcpy(eco_tipp, z, sizeof(eco_tipp) - 1);
        eco_tipp[sizeof(eco_tipp) - 1] = 0;
    }
    fclose(f);
}

static void ini_lesen(void) {
    FILE *f = fopen("\\My Flash Disk\\citigo\\start\\fahrzeug.ini", "r");
    char z[128], name[32];
    int off, typ, i;
    double fa, ve;
    if (!f)
        return;
    while (fgets(z, sizeof(z), f)) {
        if (z[0] == ';' || z[0] == '#')
            continue;
        if (sscanf(z, "%31[^=]=%i,%d,%lf,%lf", name, &off, &typ, &fa, &ve) == 5)
            for (i = 0; i < (int)(sizeof(werte) / sizeof(werte[0])); i++)
                if (!strcmp(name, werte[i].name)) {
                    werte[i].offset = off;
                    werte[i].typ = typ;
                    werte[i].faktor = fa;
                    werte[i].versatz = ve;
                }
    }
    fclose(f);
}

static void vw_oeffnen(void) {
    MEMORY_BASIC_INFORMATION mbi;
    if (vw_speicher || GetTickCount() < 60000)
        return;
    vw_map = CreateFileMappingW(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, 4096, L"VwSharedMemoryFileMapping");
    if (!vw_map)
        return;
    if (GetLastError() != ERROR_ALREADY_EXISTS) {   /* VW-Programm läuft nicht: nichts anlegen */
        CloseHandle(vw_map);
        vw_map = NULL;
        return;
    }
    vw_speicher = (const unsigned char *)MapViewOfFile(vw_map, FILE_MAP_READ, 0, 0, 0);
    vw_groesse = 4096;
    if (vw_speicher && VirtualQuery(vw_speicher, &mbi, sizeof(mbi)))
        vw_groesse = mbi.RegionSize;
}

static int vw_wert(int i, double *aus) {
    const struct wert *w = &werte[i];
    unsigned v;
    if (!vw_speicher || w->offset < 0 || w->offset + 2 > (int)vw_groesse)
        return 0;
    if (w->typ == 1) {
        v = vw_speicher[w->offset];
        if (v == 0xff)          /* VW: 255 = noch kein gültiger Wert */
            return 0;
    }
    else {
        v = vw_speicher[w->offset] | (vw_speicher[w->offset + 1] << 8);
        if (v == 0xffff)
            return 0;
    }
    *aus = (w->typ == 3 ? (double)(short)v : (double)v) * w->faktor + w->versatz;
    return 1;
}

/* ---------- Bluetooth-Diagnose: nFore-Registry einmal je Start auf die SD-Karte ---------- */

static void reg_dump(FILE *f, HKEY wurzel, const wchar_t *pfad, int tiefe) {
    HKEY k;
    DWORD i, nl, dl, typ;
    wchar_t name[128], unter[256];
    BYTE daten[256];
    char an[128];
    if (tiefe > 4 || RegOpenKeyExW(wurzel, pfad, 0, 0, &k) != ERROR_SUCCESS)
        return;
    WideCharToMultiByte(CP_UTF8, 0, pfad, -1, an, sizeof(an), NULL, NULL);
    fprintf(f, "[%s]\n", an);
    for (i = 0;; i++) {
        nl = 128;
        dl = sizeof(daten);
        if (RegEnumValueW(k, i, name, &nl, NULL, &typ, daten, &dl) != ERROR_SUCCESS)
            break;
        WideCharToMultiByte(CP_UTF8, 0, name, -1, an, sizeof(an), NULL, NULL);
        if (typ == REG_DWORD && dl >= 4)
            fprintf(f, "%s=dword:%lu\n", an, *(DWORD *)daten);
        else if (typ == REG_SZ) {
            char sv[256];
            WideCharToMultiByte(CP_UTF8, 0, (wchar_t *)daten, -1, sv, sizeof(sv), NULL, NULL);
            fprintf(f, "%s=\"%s\"\n", an, sv);
        } else {
            DWORD j;
            fprintf(f, "%s=hex(%lu):", an, typ);
            for (j = 0; j < dl && j < 64; j++)
                fprintf(f, "%02x", daten[j]);
            fprintf(f, "\n");
        }
    }
    for (i = 0;; i++) {
        nl = 128;
        if (RegEnumKeyExW(k, i, name, &nl, NULL, NULL, NULL, NULL) != ERROR_SUCCESS)
            break;
        if (wcslen(pfad) + wcslen(name) + 2 < 256) {
            wcscpy(unter, pfad);
            wcscat(unter, L"\\");
            wcscat(unter, name);
            reg_dump(f, wurzel, unter, tiefe + 1);
        }
    }
    RegCloseKey(k);
}

static void bt_diagnose(void) {
    static int erledigt;
    FILE *f;
    if (erledigt || GetTickCount() < 90000)   /* nach dem Verbinden des Handys */
        return;
    erledigt = 1;
    CreateDirectoryW(L"\\Storage Card\\citigo-log", NULL);
    f = fopen("\\Storage Card\\citigo-log\\bt_registry.txt", "w");
    if (!f)
        return;
    reg_dump(f, HKEY_LOCAL_MACHINE, L"Software\\nFore", 0);
    reg_dump(f, HKEY_CURRENT_USER, L"Software\\nFore", 0);
    fclose(f);
}

/* ---------- Seiten ---------- */

static void uhrzeit(char *s, char *datum) {
    SYSTEMTIME st;
    static const char *tage[] = {"Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"};
    static const char *monate[] = {"Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
                                   "Oktober", "November", "Dezember"};
    GetLocalTime(&st);
    if (st.wYear < 2024) {   /* Uhr noch nicht aus dem GPS gestellt */
        strcpy(s, "--:--");
        if (datum)
            strcpy(datum, "Uhrzeit kommt mit GPS");
        return;
    }
    sprintf(s, "%02d:%02d", st.wHour, st.wMinute);
    if (datum)
        sprintf(datum, "%s, %d. %s", tage[st.wDayOfWeek % 7], st.wDay, monate[(st.wMonth + 11) % 12]);
}

static void kopfzeile(HDC dc) {
    char t[16], a[16];
    double v;
    uhrzeit(t, NULL);
    if (seite == S_START)
        text(dc, f_mittel, C_TEXT, 190, 4, 100, 26, DT_CENTER, t);
    else
        text(dc, f_mittel, C_TEXT, 400, 4, 68, 26, DT_RIGHT, t);
    if (vw_wert(W_AUSSEN, &v)) {
        sprintf(a, "%.0f °C", v);
        text(dc, f_klein, C_LEISE, seite == S_START ? 330 : 320, 4, 70, 26, DT_RIGHT, a);
    }
}

static void ring(HDC dc, struct bild *b, int kasten, int x, int y, double anteil) {
    int stufe = (int)(anteil * (STUFEN - 1) + 0.5);
    if (stufe < 0) stufe = 0;
    if (stufe > STUFEN - 1) stufe = STUFEN - 1;
    zeichne_bild(dc, b, x, y, (stufe % 3) * kasten, (stufe / 3) * kasten, kasten, kasten);
}

static void zeichne(HDC dc) {
    char s[160], d[96];
    double v;
    switch (seite) {
    case S_START:
        zeichne_bild(dc, &bg_start, 0, 0, 0, 0, 480, 272);
        kopfzeile(dc);
        if (navi_ziel[0] && navi_min >= 0)
            sprintf(s, "%s · %d min", navi_ziel, navi_min);
        else
            strcpy(s, "Wohin?");
        text(dc, f_klein, C_LEISE, 28, 122, 130, 20, DT_LEFT, s);
        text(dc, f_klein, C_LEISE, 184, 122, 130, 20, DT_LEFT, "Freisprechen");
        text(dc, f_klein, C_LEISE, 340, 122, 130, 20, DT_LEFT, "Bluetooth-Audio");
        if (vw_wert(W_KUEHL, &v))
            sprintf(s, "Kühlmittel %.0f °C", v);
        else
            strcpy(s, "Anzeigen");
        text(dc, f_klein, C_LEISE, 28, 238, 130, 20, DT_LEFT, s);
        if (vw_wert(W_VERBRAUCH, &v))
            sprintf(s, "%.1f l/100 km", v);
        else if (eco >= 0)
            sprintf(s, "Eco-Wert %d", eco);
        else if (fahrt_km >= 0)
            sprintf(s, "%.1f km seit Start", fahrt_km);
        else
            strcpy(s, "seit Start");
        text(dc, f_klein, C_LEISE, 184, 238, 130, 20, DT_LEFT, s);
        break;
    case S_FAHRZEUG:
        zeichne_bild(dc, &bg_fahrzeug, 0, 0, 0, 0, 480, 272);
        kopfzeile(dc);
        if (vw_wert(W_DREHZAHL, &v)) {
            ring(dc, &ring_gross, 160, 40, 48, v / 6500.0);
            sprintf(s, "%.0f", v);
        } else {
            ring(dc, &ring_gross, 160, 40, 48, 0);
            strcpy(s, "–");
        }
        text(dc, f_riesig, C_TEXT, 40, 104, 160, 46, DT_CENTER, s);
        if (vw_wert(W_KUEHL, &v)) {
            ring(dc, &ring_gross, 160, 280, 48, (v - 40) / 90.0);
            sprintf(s, "%.0f", v);
        } else {
            ring(dc, &ring_gross, 160, 280, 48, 0);
            strcpy(s, "–");
        }
        text(dc, f_riesig, C_TEXT, 280, 104, 160, 46, DT_CENTER, s);
        text(dc, f_klein, C_LEISE, 40, 146, 160, 20, DT_CENTER, "U/min");
        text(dc, f_klein, C_LEISE, 280, 146, 160, 20, DT_CENTER, "°C");
        text(dc, f_mittel, C_TEXT, 40, 196, 160, 20, DT_CENTER, "Drehzahl");
        text(dc, f_mittel, C_TEXT, 280, 196, 160, 20, DT_CENTER, "Kühlmittel");
        sprintf(s, vw_wert(W_AUSSEN, &v) ? "%.0f °C" : "–", v);
        text(dc, f_mittel, C_TEXT, 24, 244, 100, 20, DT_LEFT, s);
        sprintf(s, vw_wert(W_OEL, &v) ? "%.0f °C" : "–", v);
        text(dc, f_mittel, C_TEXT, 141, 244, 100, 20, DT_LEFT, s);
        if (vw_wert(W_GANG, &v))
            sprintf(s, v < 0.5 ? "N" : "%.0f", v);
        else
            strcpy(s, "–");
        text(dc, f_mittel, C_TEXT, 258, 244, 100, 20, DT_LEFT, s);
        sprintf(s, vw_wert(W_SPANNUNG, &v) ? "%.1f V" : "–", v);
        text(dc, f_mittel, C_TEXT, 375, 244, 100, 20, DT_LEFT, s);
        break;
    case S_FAHRDATEN:
        zeichne_bild(dc, &bg_fahrdaten, 0, 0, 0, 0, 480, 272);
        kopfzeile(dc);
        ring(dc, &ring_eco, 150, 32, 65, eco >= 0 ? eco / 100.0 : 0);
        sprintf(s, eco >= 0 ? "%d" : "–", eco);
        text(dc, f_riesig, C_TEXT, 32, 112, 150, 44, DT_CENTER, s);
        text(dc, f_klein, C_LEISE, 32, 152, 150, 20, DT_CENTER, "Eco-Wert");
        text(dc, f_klein, C_LEISE, 20, 232, 174, 20, DT_CENTER, eco >= 0 ? eco_tipp : "ab 1 km Fahrt");
        sprintf(s, vw_wert(W_VERBRAUCH, &v) ? "%.1f" : "–", v);
        text(dc, f_riesig, C_TEXT, 224, 75, 112, 40, DT_LEFT, s);
        sprintf(s, fahrt_km >= 0 ? "%.1f" : "–", fahrt_km);
        text(dc, f_riesig, C_TEXT, 358, 75, 112, 40, DT_LEFT, s);
        if (fahrt_h >= 0)
            sprintf(s, "%d:%02d", (int)fahrt_h, (int)((fahrt_h - (int)fahrt_h) * 60));
        else
            strcpy(s, "–");
        text(dc, f_riesig, C_TEXT, 224, 191, 112, 40, DT_LEFT, s);
        sprintf(s, fahrt_kmh >= 0 ? "%.0f" : "–", fahrt_kmh);
        text(dc, f_riesig, C_TEXT, 358, 191, 112, 40, DT_LEFT, s);
        break;
    case S_UHR: {
        RECT r = {0, 0, 480, 272};
        HBRUSH b = CreateSolidBrush(RGB(0, 0, 0));
        FillRect(dc, &r, b);
        DeleteObject(b);
        uhrzeit(s, d);
        text(dc, f_uhr, C_TEXT, 0, 52, 480, 130, DT_CENTER, s);
        text(dc, f_mittel, C_LEISE, 0, 182, 480, 30, DT_CENTER, d);
        if (vw_wert(W_AUSSEN, &v)) {
            sprintf(s, "%.0f °C", v);
            text(dc, f_mittel, C_AKZENT, 0, 214, 480, 30, DT_CENTER, s);
        }
        break;
    }
    }
}

/* ---------- Bedienung ---------- */

static void nach_vorn(HWND h) {
    if (!h)
        return;
    ShowWindow(h, SW_SHOW);
    SetForegroundWindow((HWND)((ULONG_PTR)h | 1));
}

static void navigation(void) {
    HWND h = FindWindowW(L"NAVGRA", NULL);
    PROCESS_INFORMATION pi;
#ifndef UNDER_CE
    STARTUPINFOW si_desk;   /* Desktop-Windows (Wine-Test) verlangt STARTUPINFO, CE erwartet NULL */
    STARTUPINFOW *si = &si_desk;
    memset(&si_desk, 0, sizeof(si_desk));
    si_desk.cb = sizeof(si_desk);
#else
    void *si = NULL;
#endif
    if (h) {
        nach_vorn(h);
        return;
    }
    if (CreateProcessW(NAVIT_EXE, NULL, NULL, NULL, FALSE, 0, NULL, NULL, si, &pi)) {
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    }
}

static int skoda_gewollt;   /* 1 = Nutzer hat das Skoda-Menü über „Einstellungen" geöffnet */

static void tippen(int x, int y) {
    letzte_eingabe = GetTickCount();
    if (seite == S_UHR) {
        seite = S_START;
        return;
    }
    if (seite != S_START) {
        if (x < 90 && y < 34)
            seite = S_START;
        return;
    }
    if (y >= 36 && y < 144) {
        if (x >= 12 && x < 160)
            navigation();
        else if (x >= 168 && x < 316)
            nach_vorn(FindWindowW(L"PhoneApplication", NULL));
        else if (x >= 324 && x < 472)
            nach_vorn(FindWindowW(NULL, L"MMPMediaPlayer"));
    } else if (y >= 152 && y < 260) {
        if (x >= 12 && x < 160)
            seite = S_FAHRZEUG;
        else if (x >= 168 && x < 316)
            seite = S_FAHRDATEN;
        else if (x >= 324 && x < 472) {
            skoda_gewollt = 1;   /* Einstellungen: Skoda-Menü bewusst geöffnet */
            nach_vorn(FindWindowW(L"VwUserShell", NULL));
        }
    }
}

static LRESULT CALLBACK proz(HWND h, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_LBUTTONUP:
        tippen((short)LOWORD(lp), (short)HIWORD(lp));
        InvalidateRect(h, NULL, FALSE);
        return 0;
    case WM_TIMER:
        navi_lesen();
        vw_oeffnen();
        bt_diagnose();
        {   /* Skoda-Menü nur im Hintergrund: drängt es sich ungefragt nach vorn, wieder nach hinten */
            static int gemeldet;
            HWND skoda = FindWindowW(L"VwUserShell", NULL);
            if (skoda && !skoda_gewollt && GetForegroundWindow() == skoda) {
                nach_vorn(h);
                if (gemeldet++ < 20)
                    schritt("Skoda-Menue war vorne -> zurueck nach hinten");
            }
        }
        if (seite == S_START && GetForegroundWindow() == h && GetTickCount() - letzte_eingabe > SPERRE_MS
            && !FindWindowW(L"NAVGRA", NULL))
            seite = S_UHR;
        InvalidateRect(h, NULL, FALSE);
        return 0;
    case WM_PAINT: {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps), m = CreateCompatibleDC(dc);
        HBITMAP puffer = CreateCompatibleBitmap(dc, 480, 272);
        HGDIOBJ alt = SelectObject(m, puffer);
        static int gemalt;
        if (gemalt < 3)
            marke_setzen("zeichnen");
        zeichne(m);
        if (gemalt < 3) {
            schritt("zeichnen fertig");
            if (++gemalt == 3)
                marke_loeschen();
        }
        BitBlt(dc, 0, 0, 480, 272, m, 0, 0, SRCCOPY);
        SelectObject(m, alt);
        DeleteObject(puffer);
        DeleteDC(m);
        EndPaint(h, &ps);
        return 0;
    }
    case WM_ACTIVATE:
        if (LOWORD(wp) != WA_INACTIVE) {
            skoda_gewollt = 0;
            letzte_eingabe = GetTickCount();
            InvalidateRect(h, NULL, FALSE);
        }
        return 0;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(h, msg, wp, lp);
}

#ifndef UNDER_CE
#define WinMain wWinMain
#endif
int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev, LPWSTR cmd, int show) {
    WNDCLASSW wc;
    MSG msg;
    HWND schon = FindWindowW(KLASSE, NULL);
    if (schon) {                     /* zweiter Start (z. B. aus Navit): vorhandenes Fenster nach vorn */
        nach_vorn(schon);
        return 0;
    }
    schritt("start");
    selbstheilung_laden();
    bmp_laden(L"bg_start.bmp", &bg_start);
    bmp_laden(L"bg_fahrzeug.bmp", &bg_fahrzeug);
    bmp_laden(L"bg_fahrdaten.bmp", &bg_fahrdaten);
    bmp_laden(L"ring_gross.bmp", &ring_gross);
    bmp_laden(L"ring_eco.bmp", &ring_eco);
    schritt("bilder geladen");
    marke_setzen("ini");
    ini_lesen();
    marke_setzen("schriften");
    f_klein = schrift(12, FW_NORMAL);
    f_mittel = schrift(15, FW_SEMIBOLD);
    f_gross = schrift(22, FW_NORMAL);
    f_riesig = schrift(36, FW_LIGHT);
    f_uhr = schrift(ohne("zeichnen") ? 64 : 110, FW_LIGHT);   /* nach Absturz beim Zeichnen: kleinere Uhr */
    marke_setzen("fenster");
    memset(&wc, 0, sizeof(wc));
    wc.lpfnWndProc = proz;
    wc.hInstance = inst;
    wc.lpszClassName = KLASSE;
    wc.hbrBackground = CreateSolidBrush(C_BG);
    RegisterClassW(&wc);
    fenster = CreateWindowW(KLASSE, L"Citigo Start", WS_VISIBLE | WS_POPUP, 0, 0, 480, 272, NULL, NULL, inst, NULL);
    schritt(fenster ? "fenster erzeugt" : "fenster FEHLER");
    if (!fenster)
        return 1;
    nach_vorn(fenster);   /* vor das Skoda-Menü */
    letzte_eingabe = GetTickCount();
    SetTimer(fenster, 1, 1000, NULL);
    navi_lesen();
    while (GetMessageW(&msg, NULL, 0, 0)) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
    return 0;
}
