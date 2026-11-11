/*
 * citigo-tmc-probe: schaltet den UKW-TMC-Empfänger (Si4703 über TmcHal.dll) wie Navigon ein
 * und zeichnet die rohen RDS-Gruppen auf, damit der TMC-Dekoder gegen echte Daten geprüft werden kann.
 *
 * Ablauf wie TmcHal!TmcOpen: AmarylloDyn_Config(NULL, "COM6:", 38400, 3, 16, 0, 0.0), dann AmarylloDyn_Start().
 * Rohdaten über AmarylloDyn_MapRawRDSUpdated (Rückruf mit den 4 RDS-Blöcken).
 * Ausgabe: \Storage Card\citigo-log\tmc\rds_<n>.txt  ("<tick_ms> A B C D" je Gruppe, dazu Status-Zeilen)
 * Grenzen: 30 min Laufzeit, max. 5 MB je Datei, 3 Dateien im Wechsel. Navigon darf nicht laufen.
 */
#include <windows.h>
#include <stdio.h>

typedef unsigned long (*f_void)(void);
typedef unsigned long (*f_config)(HWND, char *, unsigned long, unsigned long, unsigned int, unsigned int, double);
typedef void (*rds_cb)(HWND, unsigned int *, unsigned int *, unsigned int *, unsigned int *);
typedef unsigned long (*f_maprds)(rds_cb);
typedef unsigned long (*f_getfreq)(int *);
typedef unsigned long (*f_search)(int, int);

#define ORDNER L"\\Storage Card\\citigo-log\\tmc"
#define LAUFZEIT_MS (30u * 60u * 1000u)
#define MAX_DATEI (5L * 1024 * 1024)

static FILE *aus;
static long geschrieben;
static volatile long gruppen;
static CRITICAL_SECTION cs;

static void zeile(const char *s) {
    EnterCriticalSection(&cs);
    if (aus && geschrieben < MAX_DATEI) {
        geschrieben += fprintf(aus, "%lu %s\n", (unsigned long)GetTickCount(), s);
        fflush(aus);
    }
    LeaveCriticalSection(&cs);
}

static void rds(HWND h, unsigned int *a, unsigned int *b, unsigned int *c, unsigned int *d) {
    char t[64];
    if (!a || !b || !c || !d)
        return;
    sprintf(t, "%04x %04x %04x %04x", *a & 0xffff, *b & 0xffff, *c & 0xffff, *d & 0xffff);
    InterlockedIncrement((LONG *)&gruppen);
    zeile(t);
}

static FILE *datei(void) {
    wchar_t w[MAX_PATH];
    char a[MAX_PATH];
    int i, wahl = 0;
    FILETIME alt;
    alt.dwHighDateTime = alt.dwLowDateTime = 0xffffffff;
    CreateDirectoryW(L"\\Storage Card\\citigo-log", NULL);
    CreateDirectoryW(ORDNER, NULL);
    for (i = 0; i < 3; i++) {
        WIN32_FIND_DATAW fd;
        HANDLE h;
        swprintf(w, L"%s\\rds_%d.txt", ORDNER, i);
        h = FindFirstFileW(w, &fd);
        if (h == INVALID_HANDLE_VALUE) { wahl = i; break; }
        FindClose(h);
        if (CompareFileTime(&fd.ftLastWriteTime, &alt) < 0) { alt = fd.ftLastWriteTime; wahl = i; }
    }
    swprintf(w, L"%s\\rds_%d.txt", ORDNER, wahl);
    WideCharToMultiByte(CP_ACP, 0, w, -1, a, MAX_PATH, NULL, NULL);
    return fopen(a, "w");
}

#define HOLE(var, typ, name) var = (typ)GetProcAddressW(dll, name); \
    sprintf(t, "FUNKTION %s %s", #var, var ? "ok" : "FEHLT"); zeile(t)

int WINAPI WinMain(HINSTANCE hi, HINSTANCE hp, LPWSTR cmd, int show) {
    HMODULE dll;
    f_void load, start, stop, rssi;
    f_config config;
    f_maprds maprds;
    f_getfreq getfreq;
    f_search search;
    char t[128];
    DWORD beginn = GetTickCount(), letzt = 0;
    long gruppen_alt = 0;
    int gesucht = 0;

    InitializeCriticalSection(&cs);
    aus = datei();
    if (!aus)
        return 1;
    zeile("START citigo-tmc-probe");
    dll = LoadLibraryW(L"\\My Flash Disk\\NAVIGON\\TmcHal.dll");
    sprintf(t, "DLL %s (Fehler %lu)", dll ? "geladen" : "FEHLT", (unsigned long)GetLastError());
    zeile(t);
    if (!dll)
        return 2;
    HOLE(load, f_void, L"?AmarylloDyn_LoadKernelDriver@@YAKXZ");
    HOLE(config, f_config, L"?AmarylloDyn_Config@@YAKPAUHWND__@@PADKKIID@Z");
    HOLE(start, f_void, L"?AmarylloDyn_Start@@YAKXZ");
    HOLE(stop, f_void, L"?AmarylloDyn_Stop@@YAKXZ");
    HOLE(maprds, f_maprds, L"?AmarylloDyn_MapRawRDSUpdated@@YAKP6AXPAUHWND__@@PAI111@Z@Z");
    HOLE(getfreq, f_getfreq, L"?AmarylloDyn_Getfreq@@YAKPAH@Z");
    HOLE(rssi, f_void, L"?AmarylloDyn_GetRSSI@@YAKXZ");
    HOLE(search, f_search, L"?AmarylloDyn_Search@@YAKHH@Z");
    if (!config || !start || !maprds)
        return 3;

    if (load) {
        sprintf(t, "LoadKernelDriver -> %lu", load());
        zeile(t);
    }
    sprintf(t, "MapRawRDSUpdated -> %lu", maprds(rds));
    zeile(t);
    sprintf(t, "Config(COM6:,38400,3,16,0,0) -> %lu", config(NULL, "COM6:", 0x9600, 3, 0x10, 0, 0.0));
    zeile(t);
    sprintf(t, "Start -> %lu", start());
    zeile(t);

    while (GetTickCount() - beginn < LAUFZEIT_MS && geschrieben < MAX_DATEI) {
        Sleep(1000);
        if (GetTickCount() - letzt >= 10000) {
            int f = 0;
            unsigned long r = rssi ? rssi() : 0;
            if (getfreq)
                getfreq(&f);
            sprintf(t, "STATUS freq=%d rssi=%lu gruppen=%ld", f, r, gruppen);
            zeile(t);
            /* nach 60 s ohne jede RDS-Gruppe einmal einen Suchlauf anstoßen */
            if (!gesucht && GetTickCount() - beginn > 60000 && gruppen == gruppen_alt && gruppen == 0 && search) {
                sprintf(t, "Search(1,0) -> %lu", search(1, 0));
                zeile(t);
                gesucht = 1;
            }
            gruppen_alt = gruppen;
            letzt = GetTickCount();
        }
    }
    if (stop) {
        sprintf(t, "Stop -> %lu", stop());
        zeile(t);
    }
    zeile("ENDE");
    EnterCriticalSection(&cs);
    fclose(aus);
    aus = NULL;
    LeaveCriticalSection(&cs);
    return 0;
}
