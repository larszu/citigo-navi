/*
 * citigo-probe: liest den Fahrzeugdaten-Speicher des VW-Kommunikationsprogramms mit (nur lesen).
 *
 * VwCommunicationExe legt die Fahrzeugdaten in den benannten Speicher "VwSharedMemoryFileMapping"
 * und meldet Änderungen über benannte Ereignisse (NEW_VEHICLE_VELOCITY ...). Dieses Programm
 * wartet NICHT auf diese Ereignisse (das würde dem Startbildschirm Signale wegnehmen), sondern
 * vergleicht den Speicher einmal pro Sekunde und schreibt nur geänderte Bytes auf die SD-Karte.
 *
 * Ausgabe: \Storage Card\citigo-log\fahrzeug\probe_<n>.txt
 *   Kopfzeile: "GROESSE <bytes>", erste Zeile "VOLL <hex>", danach je Sekunde
 *   "<YYYY-MM-DD hh:mm:ss UTC> <tick_ms> <offset>=<byte> ..." (nur Änderungen)
 * Grenzen: max. 20 MB je Datei, max. 5 Dateien (älteste wird überschrieben), Laufzeit max. 4 h je Start.
 */
#include <windows.h>
#include <stdio.h>

#define NAME L"VwSharedMemoryFileMapping"
#define ORDNER L"\\Storage Card\\citigo-log\\fahrzeug"
#define MAX_GROESSE 65536
#define MAX_DATEI (20 * 1024 * 1024)
#define MAX_DATEIEN 5
#define LAUFZEIT_S (4 * 3600)

static unsigned char alt[MAX_GROESSE];

static FILE *neue_datei(void) {
    wchar_t pfad[MAX_PATH];
    char apfad[MAX_PATH];
    int i, waehle = 0;
    FILETIME aeltest;
    aeltest.dwHighDateTime = 0xffffffff;
    aeltest.dwLowDateTime = 0xffffffff;
    CreateDirectoryW(L"\\Storage Card\\citigo-log", NULL);
    CreateDirectoryW(ORDNER, NULL);
    for (i = 0; i < MAX_DATEIEN; i++) {
        WIN32_FIND_DATAW fd;
        HANDLE h;
        swprintf(pfad, L"%s\\probe_%d.txt", ORDNER, i);
        h = FindFirstFileW(pfad, &fd);
        if (h == INVALID_HANDLE_VALUE) {
            waehle = i;
            break;
        }
        FindClose(h);
        if (CompareFileTime(&fd.ftLastWriteTime, &aeltest) < 0) {
            aeltest = fd.ftLastWriteTime;
            waehle = i;
        }
    }
    swprintf(pfad, L"%s\\probe_%d.txt", ORDNER, waehle);
    WideCharToMultiByte(CP_ACP, 0, pfad, -1, apfad, MAX_PATH, NULL, NULL);
    return fopen(apfad, "w");
}

int WINAPI WinMain(HINSTANCE hi, HINSTANCE hp, LPWSTR cmd, int show) {
    HANDLE map = NULL;
    unsigned char *p = NULL;
    MEMORY_BASIC_INFORMATION mbi;
    DWORD groesse, start = GetTickCount();
    FILE *f;
    long geschrieben = 0;
    int i, versuch;

    /* bis zu 2 min warten, bis das VW-Programm den Speicher angelegt hat */
    for (versuch = 0; versuch < 120; versuch++) {
        map = CreateFileMappingW(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, 4096, NAME);
        if (map && GetLastError() == ERROR_ALREADY_EXISTS)
            break;
        if (map) {               /* wir hätten ihn neu angelegt -> wieder schließen, VW-Programm noch nicht da */
            CloseHandle(map);
            map = NULL;
        }
        Sleep(1000);
    }
    if (!map)
        return 1;
    p = (unsigned char *)MapViewOfFile(map, FILE_MAP_READ, 0, 0, 0);
    if (!p) {
        CloseHandle(map);
        return 2;
    }
    /* nur tatsächlich lesbare Seiten: VirtualQuery meldet auf CE mitunter mehr, Lesen dahinter stürzt ab */
    groesse = 0;
    if (VirtualQuery(p, &mbi, sizeof(mbi)) && mbi.RegionSize > 0)
        groesse = mbi.RegionSize;
    if (groesse > MAX_GROESSE)
        groesse = MAX_GROESSE;
    {
        DWORD lesbar = 0;
        while (lesbar + 4096 <= groesse && !IsBadReadPtr(p + lesbar, 4096))
            lesbar += 4096;
        groesse = lesbar;
    }
    if (!groesse) {
        UnmapViewOfFile(p);
        CloseHandle(map);
        return 4;
    }

    f = neue_datei();
    if (!f)
        return 3;
    geschrieben += fprintf(f, "GROESSE %lu\nVOLL ", (unsigned long)groesse);
    for (i = 0; i < (int)groesse; i++) {
        alt[i] = p[i];
        geschrieben += fprintf(f, "%02x", p[i]);
    }
    geschrieben += fprintf(f, "\n");
    fflush(f);

    while (GetTickCount() - start < LAUFZEIT_S * 1000u && geschrieben < MAX_DATEI) {
        SYSTEMTIME st;
        int aenderungen = 0;
        Sleep(1000);
        for (i = 0; i < (int)groesse; i++) {
            if (p[i] != alt[i]) {
                if (!aenderungen) {
                    GetSystemTime(&st);
                    geschrieben += fprintf(f, "%04d-%02d-%02d %02d:%02d:%02d %lu", st.wYear, st.wMonth, st.wDay,
                                           st.wHour, st.wMinute, st.wSecond, (unsigned long)GetTickCount());
                }
                geschrieben += fprintf(f, " %x=%02x", i, p[i]);
                alt[i] = p[i];
                aenderungen++;
            }
        }
        if (aenderungen) {
            geschrieben += fprintf(f, "\n");
            fflush(f);
        }
    }
    fclose(f);
    UnmapViewOfFile(p);
    CloseHandle(map);
    return 0;
}
