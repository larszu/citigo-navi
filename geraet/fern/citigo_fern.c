/*
 * citigo-fern: Fernbedienung des Navis über die Dateifreigabe (USB-Massenspeicher).
 *
 * Kanal: \Storage Card\citigo-fern\  (ohne SD-Karte: \My Flash Disk\citigo\fern\)
 *   befehl.txt   vom Mac geschrieben; je Zeile ein Befehl. Wird nach Ausführung in befehl.ok umbenannt.
 *   antwort.txt  Ergebnisse (angehängt, max. 1 MB, dann neu)
 *   lebt.txt     Lebenszeichen alle 5 s (Zähler, Laufzeit, Uhrzeit, Schreibfehler)
 *   *.bmp        Bildschirmfotos
 *
 * Befehle:
 *   start <exe> [argumente]     Programm starten
 *   ende <name.exe>             Prozess beenden
 *   ps                          Prozessliste
 *   fenster                     sichtbare Fenster (Klasse, Titel, Lage)
 *   vorne <klasse>              Fenster nach vorn holen
 *   bild <name>                 Bildschirmfoto nach <name>.bmp
 *   tipp <x> <y>                kurzer Druck auf den Touchscreen
 *   wisch <x1> <y1> <x2> <y2>   Wischen
 *   halt <x> <y> <ms>           langer Druck
 *   taste <vk>                  virtuelle Taste (dezimal)
 *   warte <ms>                  Pause
 *   reg <HKLM|HKCU> <pfad>      Registry-Zweig lesen (2 Ebenen)
 *   dir <pfad>                  Verzeichnis auflisten
 *   speicher                    freier Speicher
 *   laufwerke                   Datenträger DSK1:..DSK9: mit Größe (nur lesen)
 *   abbild <MB>                 von jedem Datenträger bis 8 GB die ersten <MB> roh nach abbild_DSKn.bin
 *                               (nur lesen, niedrige Priorität)
 * Schreibt nur in den Kanal-Ordner. Ändert keine Registry.
 */
#include <windows.h>
#include <tlhelp32.h>
#include <stdio.h>
#include <string.h>

#ifndef TH32CS_SNAPNOHEAPS
#define TH32CS_SNAPNOHEAPS 0x40000000
#endif

/* toolhelp.dll erst zur Laufzeit laden: fehlt sie, startet das Programm trotzdem */
typedef HANDLE (WINAPI *t_snap)(DWORD, DWORD);
typedef BOOL (WINAPI *t_proc)(HANDLE, LPPROCESSENTRY32);
typedef BOOL (WINAPI *t_close)(HANDLE);
static t_snap th_snap;
static t_proc th_first, th_next;
static t_close th_close;

static int toolhelp(void) {
    static int versucht;
    if (!versucht) {
        HMODULE m = LoadLibraryW(L"toolhelp.dll");
        versucht = 1;
        if (m) {
            th_snap = (t_snap)GetProcAddressW(m, L"CreateToolhelp32Snapshot");
            th_first = (t_proc)GetProcAddressW(m, L"Process32First");
            th_next = (t_proc)GetProcAddressW(m, L"Process32Next");
            th_close = (t_close)GetProcAddressW(m, L"CloseToolhelp32Snapshot");
        }
    }
    return th_snap && th_first && th_next && th_close;
}

static wchar_t kanal[MAX_PATH];
static FILE *aus;
static unsigned long schreibfehler;

static void pfad(wchar_t *ziel, const wchar_t *name) {
    _snwprintf(ziel, MAX_PATH, L"%s\\%s", kanal, name);
}

static FILE *oeffne(const wchar_t *name, const wchar_t *modus) {
    wchar_t p[MAX_PATH];
    pfad(p, name);
    return _wfopen(p, modus);
}

static void w2a(const wchar_t *w, char *a, int n) {
    WideCharToMultiByte(CP_UTF8, 0, w, -1, a, n, NULL, NULL);
}

static void a2w(const char *a, wchar_t *w, int n) {
    MultiByteToWideChar(CP_UTF8, 0, a, -1, w, n);
}

static void kanal_finden(void) {
    if (GetFileAttributesW(L"\\Storage Card") != 0xFFFFFFFF) {
        wcscpy(kanal, L"\\Storage Card\\citigo-fern");
    } else {
        CreateDirectoryW(L"\\My Flash Disk\\citigo", NULL);
        wcscpy(kanal, L"\\My Flash Disk\\citigo\\fern");
    }
    CreateDirectoryW(kanal, NULL);
}

static void lebenszeichen(unsigned long n) {
    SYSTEMTIME st;
    FILE *f = oeffne(L"lebt.txt", L"w");
    GetLocalTime(&st);
    if (!f) {
        schreibfehler++;
        return;
    }
    fprintf(f, "n=%lu tick=%lu zeit=%04d-%02d-%02d %02d:%02d:%02d schreibfehler=%lu\n", n,
            (unsigned long)GetTickCount(), st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond,
            schreibfehler);
    fclose(f);
}

static void klick(int x, int y, DWORD art) {
    mouse_event(art | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE, (DWORD)(x * 65535 / (GetSystemMetrics(SM_CXSCREEN) - 1)),
                (DWORD)(y * 65535 / (GetSystemMetrics(SM_CYSCREEN) - 1)), 0, 0);
}

static void wischen(int x1, int y1, int x2, int y2, int ms) {
    int i, schritte = 12;
    klick(x1, y1, MOUSEEVENTF_LEFTDOWN);
    for (i = 1; i <= schritte; i++) {
        Sleep(ms / schritte);
        klick(x1 + (x2 - x1) * i / schritte, y1 + (y2 - y1) * i / schritte, 0);
    }
    klick(x2, y2, MOUSEEVENTF_LEFTUP);
}

static void prozesse(void) {
    PROCESSENTRY32 pe;
    HANDLE h = toolhelp() ? th_snap(TH32CS_SNAPPROCESS | TH32CS_SNAPNOHEAPS, 0) : INVALID_HANDLE_VALUE;
    char a[MAX_PATH];
    if (h == INVALID_HANDLE_VALUE) {
        fprintf(aus, "Fehler: Snapshot %lu\n", (unsigned long)GetLastError());
        return;
    }
    pe.dwSize = sizeof(pe);
    if (th_first(h, &pe)) {
        do {
            w2a(pe.szExeFile, a, sizeof(a));
            fprintf(aus, "%08lx %s threads=%lu\n", (unsigned long)pe.th32ProcessID, a, (unsigned long)pe.cntThreads);
        } while (th_next(h, &pe));
    }
    th_close(h);
}

static void beenden(const wchar_t *name) {
    PROCESSENTRY32 pe;
    HANDLE h = toolhelp() ? th_snap(TH32CS_SNAPPROCESS | TH32CS_SNAPNOHEAPS, 0) : INVALID_HANDLE_VALUE;
    int n = 0;
    if (h == INVALID_HANDLE_VALUE)
        return;
    pe.dwSize = sizeof(pe);
    if (th_first(h, &pe)) {
        do {
            if (!_wcsicmp(pe.szExeFile, name)) {
                HANDLE p = OpenProcess(0, FALSE, pe.th32ProcessID);
                if (p) {
                    n += TerminateProcess(p, 0) ? 1 : 0;
                    CloseHandle(p);
                }
            }
        } while (th_next(h, &pe));
    }
    th_close(h);
    fprintf(aus, "beendet: %d\n", n);
}

static BOOL CALLBACK fenster_cb(HWND w, LPARAM l) {
    wchar_t k[128], t[128];
    char ka[256], ta[256];
    RECT r;
    if (!IsWindowVisible(w))
        return TRUE;
    GetClassNameW(w, k, 128);
    GetWindowTextW(w, t, 128);
    GetWindowRect(w, &r);
    w2a(k, ka, sizeof(ka));
    w2a(t, ta, sizeof(ta));
    fprintf(aus, "%p klasse=%s titel=\"%s\" %ld,%ld-%ld,%ld%s\n", (void *)w, ka, ta, r.left, r.top, r.right, r.bottom,
            w == GetForegroundWindow() ? " VORN" : "");
    return TRUE;
}

static void bildschirmfoto(const wchar_t *name) {
    int b = GetSystemMetrics(SM_CXSCREEN), h = GetSystemMetrics(SM_CYSCREEN);
    int zeile = (b * 3 + 3) & ~3;
    HDC schirm = GetDC(NULL), mem = CreateCompatibleDC(schirm);
    BITMAPINFO bi;
    BITMAPFILEHEADER fh;
    void *bits = NULL;
    HBITMAP bmp;
    wchar_t datei[64];
    FILE *f;
    memset(&bi, 0, sizeof(bi));
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = b;
    bi.bmiHeader.biHeight = h;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 24;
    bi.bmiHeader.biCompression = BI_RGB;
    bmp = CreateDIBSection(mem, &bi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!bmp || !bits) {
        fprintf(aus, "Fehler: DIB %lu\n", (unsigned long)GetLastError());
        DeleteDC(mem);
        ReleaseDC(NULL, schirm);
        return;
    }
    SelectObject(mem, bmp);
    BitBlt(mem, 0, 0, b, h, schirm, 0, 0, SRCCOPY);
    _snwprintf(datei, 64, L"%s.bmp", name);
    f = oeffne(datei, L"wb");
    if (f) {
        memset(&fh, 0, sizeof(fh));
        fh.bfType = 0x4d42;
        fh.bfOffBits = sizeof(fh) + sizeof(BITMAPINFOHEADER);
        fh.bfSize = fh.bfOffBits + zeile * h;
        fwrite(&fh, sizeof(fh), 1, f);
        fwrite(&bi.bmiHeader, sizeof(BITMAPINFOHEADER), 1, f);
        fwrite(bits, zeile * h, 1, f);
        fclose(f);
        fprintf(aus, "bild ok %dx%d\n", b, h);
    } else
        fprintf(aus, "Fehler: Bilddatei\n");
    DeleteObject(bmp);
    DeleteDC(mem);
    ReleaseDC(NULL, schirm);
}

static void registry(HKEY wurzel, const wchar_t *weg, int tiefe) {
    HKEY k;
    DWORD i, typ, nl, dl;
    wchar_t name[256];
    BYTE daten[512];
    char a[512];
    if (RegOpenKeyExW(wurzel, weg, 0, 0, &k) != ERROR_SUCCESS) {
        w2a(weg, a, sizeof(a));
        fprintf(aus, "fehlt: %s\n", a);
        return;
    }
    w2a(weg, a, sizeof(a));
    fprintf(aus, "[%s]\n", a);
    for (i = 0;; i++) {
        nl = 256;
        dl = sizeof(daten) - 2;
        if (RegEnumValueW(k, i, name, &nl, NULL, &typ, daten, &dl) != ERROR_SUCCESS)
            break;
        w2a(name, a, sizeof(a));
        fprintf(aus, "  %s = ", a);
        if (typ == REG_DWORD)
            fprintf(aus, "dword:%lu\n", *(DWORD *)daten);
        else if (typ == REG_SZ || typ == REG_EXPAND_SZ) {
            daten[dl] = daten[dl + 1] = 0;
            w2a((wchar_t *)daten, a, sizeof(a));
            fprintf(aus, "\"%s\"\n", a);
        } else {
            DWORD j;
            fprintf(aus, "typ%lu:", (unsigned long)typ);
            for (j = 0; j < dl && j < 64; j++)
                fprintf(aus, "%02x", daten[j]);
            fprintf(aus, "\n");
        }
    }
    if (tiefe > 0) {
        for (i = 0;; i++) {
            wchar_t unter[512];
            nl = 256;
            if (RegEnumKeyExW(k, i, name, &nl, NULL, NULL, NULL, NULL) != ERROR_SUCCESS)
                break;
            _snwprintf(unter, 512, L"%s\\%s", weg, name);
            registry(wurzel, unter, tiefe - 1);
        }
    }
    RegCloseKey(k);
}

static void verzeichnis(const wchar_t *weg) {
    WIN32_FIND_DATAW fd;
    wchar_t muster[MAX_PATH];
    char a[MAX_PATH];
    HANDLE h;
    _snwprintf(muster, MAX_PATH, L"%s\\*", weg);
    h = FindFirstFileW(muster, &fd);
    if (h == INVALID_HANDLE_VALUE) {
        fprintf(aus, "leer oder fehlt\n");
        return;
    }
    do {
        w2a(fd.cFileName, a, sizeof(a));
        fprintf(aus, "%s%s %lu\n", a, fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY ? "\\" : "",
                (unsigned long)fd.nFileSizeLow);
    } while (FindNextFileW(h, &fd));
    FindClose(h);
}

/* Rohzugriff auf Datenträger (nur lesen) - Strukturen aus diskio.h (CE) */
typedef struct { DWORD gesamt, bps, zyl, koepfe, sekt, flags; } DISKINFO_C;
typedef struct { unsigned char *buf; DWORD len; } SGBUF_C;
typedef struct { DWORD start, anzahl, num_sg, status; void *cb; SGBUF_C sg[1]; } SGREQ_C;
#define IOCTL_DISK_GETINFO_C 0x00071C00
#define IOCTL_DISK_READ_C 0x00075C08
#define DISK_IOCTL_GETINFO_C 1
#define DISK_IOCTL_READ_C 2

static HANDLE datentraeger(int n, DISKINFO_C *di) {
    wchar_t name[8];
    DWORD r;
    HANDLE h;
    _snwprintf(name, 8, L"DSK%d:", n);
    h = CreateFileW(name, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE)
        return h;
    memset(di, 0, sizeof(*di));
    if (!DeviceIoControl(h, IOCTL_DISK_GETINFO_C, NULL, 0, di, sizeof(*di), &r, NULL) &&
        !DeviceIoControl(h, DISK_IOCTL_GETINFO_C, di, sizeof(*di), NULL, 0, &r, NULL) &&
        !DeviceIoControl(h, DISK_IOCTL_GETINFO_C, di, sizeof(*di), di, sizeof(*di), &r, NULL))
        fprintf(aus, "DSK%d: GETINFO Fehler %lu\n", n, (unsigned long)GetLastError());
    return h;
}

static int lesen_roh(HANDLE h, DWORD start, DWORD anzahl, unsigned char *buf, DWORD bps) {
    SGREQ_C rq;
    DWORD r;
    memset(&rq, 0, sizeof(rq));
    rq.start = start;
    rq.anzahl = anzahl;
    rq.num_sg = 1;
    rq.sg[0].buf = buf;
    rq.sg[0].len = anzahl * bps;
    if (DeviceIoControl(h, IOCTL_DISK_READ_C, &rq, sizeof(rq), NULL, 0, &r, NULL) && rq.status == 0)
        return 1;
    rq.status = 0;
    return DeviceIoControl(h, DISK_IOCTL_READ_C, &rq, sizeof(rq), NULL, 0, &r, NULL) && rq.status == 0;
}

static void laufwerke(void) {
    int n;
    for (n = 1; n <= 9; n++) {
        DISKINFO_C di;
        HANDLE h = datentraeger(n, &di);
        if (h == INVALID_HANDLE_VALUE)
            continue;
        fprintf(aus, "DSK%d: sektoren=%lu bytes/sektor=%lu => %lu MB flags=%lx\n", n, (unsigned long)di.gesamt,
                (unsigned long)di.bps, (unsigned long)((unsigned long long)di.gesamt * di.bps / 1048576),
                (unsigned long)di.flags);
        CloseHandle(h);
    }
}

static void abbild(int mb) {
    static unsigned char buf[64 * 4096];
    int n;
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_IDLE);
    for (n = 1; n <= 9; n++) {
        DISKINFO_C di;
        HANDLE h = datentraeger(n, &di);
        DWORD s, bis, schritt, fehler = 0, gelesen = 0;
        wchar_t datei[32];
        FILE *f;
        if (h == INVALID_HANDLE_VALUE)
            continue;
        if (!di.bps || di.bps > 4096 || (unsigned long long)di.gesamt * di.bps > 8ull * 1024 * 1048576) {
            fprintf(aus, "DSK%d: übersprungen\n", n);
            CloseHandle(h);
            continue;
        }
        bis = (DWORD)((unsigned long long)mb * 1048576 / di.bps);
        if (bis > di.gesamt)
            bis = di.gesamt;
        schritt = sizeof(buf) / di.bps;
        _snwprintf(datei, 32, L"abbild_DSK%d.bin", n);
        f = oeffne(datei, L"wb");
        if (!f) {
            CloseHandle(h);
            continue;
        }
        for (s = 0; s < bis; s += schritt) {
            DWORD k = bis - s < schritt ? bis - s : schritt;
            if (lesen_roh(h, s, k, buf, di.bps))
                gelesen += k;
            else {
                memset(buf, 0, k * di.bps);   /* unlesbar: Nullen, damit Versätze stimmen */
                fehler++;
            }
            fwrite(buf, di.bps, k, f);
            Sleep(2);
        }
        fclose(f);
        CloseHandle(h);
        fprintf(aus, "DSK%d: %lu von %lu Sektoren gelesen, %lu Fehlblöcke\n", n, (unsigned long)gelesen,
                (unsigned long)bis, (unsigned long)fehler);
        fflush(aus);
    }
    SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_NORMAL);
}

static void ausfuehren(char *zeile) {
    char befehl[32] = "", rest[400] = "";
    wchar_t wr[400];
    int x1, y1, x2, y2, ms;
    while (*zeile == ' ')
        zeile++;
    if (!*zeile || *zeile == '#')
        return;
    sscanf(zeile, "%31s %399[^\n]", befehl, rest);
    a2w(rest, wr, 400);
    fprintf(aus, "## %s\n", zeile);
    if (!strcmp(befehl, "start")) {
        PROCESS_INFORMATION pi;
        wchar_t exe[MAX_PATH], klein[MAX_PATH], *args = NULL, *p;
        /* Pfad bis einschließlich ".exe" (Pfade enthalten Leerzeichen), danach Argumente */
        wcscpy(exe, wr);
        wcscpy(klein, wr);
        _wcslwr(klein);
        p = wcsstr(klein, L".exe");
        if (p) {
            int ende = (int)(p - klein) + 4;
            if (exe[ende]) {
                exe[ende] = 0;
                args = exe + ende + 1;
            }
        }
        while (args && *args == L' ')
            args++;
        if (CreateProcessW(exe, args && *args ? args : NULL, NULL, NULL, FALSE, 0, NULL, NULL, NULL, &pi)) {
            fprintf(aus, "gestartet pid=%08lx\n", (unsigned long)pi.dwProcessId);
            CloseHandle(pi.hThread);
            CloseHandle(pi.hProcess);
        } else
            fprintf(aus, "Fehler: start %lu\n", (unsigned long)GetLastError());
    } else if (!strcmp(befehl, "ende"))
        beenden(wr);
    else if (!strcmp(befehl, "ps"))
        prozesse();
    else if (!strcmp(befehl, "fenster"))
        EnumWindows(fenster_cb, 0);
    else if (!strcmp(befehl, "vorne")) {
        HWND w = FindWindowW(wr, NULL);
        fprintf(aus, w && SetForegroundWindow(w) ? "ok\n" : "Fehler: Fenster\n");
    } else if (!strcmp(befehl, "bild"))
        bildschirmfoto(*wr ? wr : L"bild");
    else if (!strcmp(befehl, "tipp") && sscanf(rest, "%d %d", &x1, &y1) == 2) {
        klick(x1, y1, MOUSEEVENTF_LEFTDOWN);
        Sleep(80);
        klick(x1, y1, MOUSEEVENTF_LEFTUP);
        fprintf(aus, "ok\n");
    } else if (!strcmp(befehl, "halt") && sscanf(rest, "%d %d %d", &x1, &y1, &ms) == 3) {
        klick(x1, y1, MOUSEEVENTF_LEFTDOWN);
        Sleep(ms);
        klick(x1, y1, MOUSEEVENTF_LEFTUP);
        fprintf(aus, "ok\n");
    } else if (!strcmp(befehl, "wisch") && sscanf(rest, "%d %d %d %d", &x1, &y1, &x2, &y2) == 4) {
        wischen(x1, y1, x2, y2, 300);
        fprintf(aus, "ok\n");
    } else if (!strcmp(befehl, "taste") && sscanf(rest, "%d", &x1) == 1) {
        keybd_event((BYTE)x1, 0, 0, 0);
        keybd_event((BYTE)x1, 0, KEYEVENTF_KEYUP, 0);
        fprintf(aus, "ok\n");
    } else if (!strcmp(befehl, "warte") && sscanf(rest, "%d", &ms) == 1)
        Sleep(ms);
    else if (!strcmp(befehl, "reg")) {
        HKEY w = !strncmp(rest, "HKCU", 4) ? HKEY_CURRENT_USER : HKEY_LOCAL_MACHINE;
        registry(w, wr[4] == L' ' ? wr + 5 : L"", 2);
    } else if (!strcmp(befehl, "dir"))
        verzeichnis(wr);
    else if (!strcmp(befehl, "speicher")) {
        MEMORYSTATUS m;
        m.dwLength = sizeof(m);
        GlobalMemoryStatus(&m);
        fprintf(aus, "frei=%lu KB von %lu KB, last=%lu%%\n", (unsigned long)(m.dwAvailPhys / 1024),
                (unsigned long)(m.dwTotalPhys / 1024), (unsigned long)m.dwMemoryLoad);
    } else if (!strcmp(befehl, "laufwerke"))
        laufwerke();
    else if (!strcmp(befehl, "abbild") && sscanf(rest, "%d", &ms) == 1)
        abbild(ms);
    else
        fprintf(aus, "unbekannt\n");
    fflush(aus);
}

#define BEFEHL_INTERN L"\\My Flash Disk\\citigo\\befehl.txt"
#define BEFEHL_INTERN_OK L"\\My Flash Disk\\citigo\\befehl.ok"

static int befehle_abarbeiten(void) {
    wchar_t p[MAX_PATH], ok[MAX_PATH];
    char zeile[512];
    wchar_t laeuft[MAX_PATH];
    FILE *f;
    int intern = 0;
    /* Befehlsdatei zuerst umbenennen: stürzt etwas ab (bis hin zum Geräteneustart), läuft sie nie ein zweites Mal */
    pfad(p, L"befehl.txt");
    pfad(laeuft, L"befehl.laeuft");
    if (GetFileAttributesW(p) == 0xFFFFFFFF) {
        wcscpy(p, BEFEHL_INTERN);
        wcscpy(laeuft, L"\\My Flash Disk\\citigo\\befehl.laeuft");
        intern = 1;
        if (GetFileAttributesW(p) == 0xFFFFFFFF)
            return 0;
    }
    DeleteFileW(laeuft);
    if (!MoveFileW(p, laeuft))
        return 0;
    f = _wfopen(laeuft, L"r");
    long groesse;
    if (!f)
        return 0;
    aus = oeffne(L"antwort.txt", L"a");
    if (!aus) {
        fclose(f);
        schreibfehler++;
        return 0;
    }
    fseek(aus, 0, SEEK_END);
    groesse = ftell(aus);
    if (groesse > 1024 * 1024) {
        fclose(aus);
        aus = oeffne(L"antwort.txt", L"w");
        if (!aus) {
            fclose(f);
            return 0;
        }
    }
    while (fgets(zeile, sizeof(zeile), f)) {
        char *e = zeile + strlen(zeile);
        while (e > zeile && (e[-1] == '\n' || e[-1] == '\r'))
            *--e = 0;
        ausfuehren(zeile);
    }
    fclose(f);
    fprintf(aus, "## fertig tick=%lu\n", (unsigned long)GetTickCount());
    fclose(aus);
    if (intern)
        wcscpy(ok, BEFEHL_INTERN_OK);
    else
        pfad(ok, L"befehl.ok");
    DeleteFileW(ok);
    MoveFileW(laeuft, ok);
    return 1;
}

int WINAPI WinMain(HINSTANCE hi, HINSTANCE hp, LPWSTR cmd, int show) {
    unsigned long n = 0;
    HANDLE einmal = CreateMutexW(NULL, FALSE, L"citigo_fern_einmal");
    if (einmal && GetLastError() == ERROR_ALREADY_EXISTS)
        return 0;
    /* auf die SD-Karte warten (bis 30 s) */
    for (n = 0; n < 30 && GetFileAttributesW(L"\\Storage Card") == 0xFFFFFFFF; n++)
        Sleep(1000);
    kanal_finden();
    for (n = 0;; n++) {
        if (n % 5 == 0)
            lebenszeichen(n);
        befehle_abarbeiten();
        Sleep(1000);
    }
    return 0;
}
