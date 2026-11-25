# Analyse der Skoda/VW-Originalsoftware (Navigon 70/71, WinCE 6, ARM)

Stand: 25.11.2026. Nur statisch ausgewertet (REA/Hopper, r2, eigene String- und
zlib-Scanner). Keine Datei wurde ausgeführt, die Sicherung unter `~/navigon-backup`
blieb unverändert. Adressen sind virtuelle Adressen (ImageBase 0x10000 bzw. 0x10000000 bei der DLL).

Kennzeichnung: **[B]** beobachtet (Code/Bytes), **[S]** geschlossen (Inferenz), **[?]** offen.

---

## 1. ErrorReporter.exe: setzt das Gerät bei jedem Absturz zurück

**Ursache gefunden.** Der beobachtete Neustart nach einem Absturz von citigo_start.exe oder Navit
kommt von hier.

- [B] `autorunce.mscr` setzt `HKLM\Debug\Debugger_Enable=1` und `JITDebugger="\My Flash Disk\ErrorReporter.exe"`.
  Steht dort ein anderer Wert, schreibt das Skript ihn neu und startet **Reset.exe**. Den Registry-Eintrag
  zu ändern bringt also nichts, beim nächsten Boot wird er wiederhergestellt und das Gerät neu gestartet.
- [B] INI-Pfad = eigener Modulpfad, `.exe` durch `.ini` ersetzt (`sub_401078`), also
  `\My Flash Disk\ErrorReporter.ini`, Sektion `[General]`.
- [B] `sub_4014d4` liest: ShowCrashMessage, UseTimestamps, StackTracePath, WriteImageInformation,
  MaxNumberOfStacktraceFiles, **ResetAfterException** (Byte 0x42c198, gilt als wahr bei Wert `"1"`),
  CrashMessageTimeoutSeconds, **ResetTimeoutSeconds** (0x42c1a0), BeepOnCrashMessage, WriteImageMD5, DumpAllThreads.
  Alle Werte stehen in .bss, sind also ohne INI 0. Ohne INI gibt es demnach keinen Reset.
- [B] Hauptablauf `sub_404a3c`: Argument `0x<pid>` → Prozess debuggen und Stacktrace schreiben (`sub_404964`).
  Argument `Test` → Testpfad (explorer.exe). Danach, **unabhängig vom abgestürzten Prozess**:
  ```
  if (ResetAfterException) {
      Sleep(ResetTimeoutSeconds * 1000);          // coredll #496
      log("[%d] CrashReporter: ResetAfterException");
      SetSystemPowerState(NULL, 0x00800000 /*POWER_STATE_RESET*/, 0x1000 /*POWER_FORCE*/); // #1582 @0x404b9c
  }
  ```
- [B] Die ausgelieferte INI enthält `ResetAfterException=1` und `ResetTimeoutSeconds=0`. Jeder unbehandelte
  Absturz eines beliebigen Prozesses führt deshalb zu einem sofortigen Warmstart.
- **Abhilfe:** in `\My Flash Disk\ErrorReporter.ini` den Wert `ResetAfterException=0` setzen. Den
  JITDebugger-Eintrag nicht anfassen. Die Stacktraces landen weiter in `\My Flash Disk\NAVIGON\ErrorReporter\`
  und helfen bei der Fehlersuche.

Reset.exe und PowerOff.exe [B]: zwei fast identische Binärdateien (gleiche PDB „Reset“), sie unterscheiden sich in einem Immediate-Wert.
Reset.exe ruft `SetSystemPowerState(NULL, POWER_STATE_RESET 0x800000, POWER_FORCE)` auf, PowerOff.exe dasselbe mit
`POWER_STATE_OFF 0x20000`.

## 2. WatchdogPuppy.exe

[B] INI-Parser `sub_1fb08`, Felder und Standardwerte:

| Schlüssel | Sektion | Standard |
|---|---|---|
| Name, PathtoExe, Arguments, WindowName | Executable | – |
| StartupTime | Executable | 1000 ms |
| WaitTime | Executable | 0 |
| DontStartButFindWindow, ShowMessageBox, Debug | General | false |
| **ActionAtTimeout** (+0x80) | General | **0** |
| **ActionAtTermination** (+0x84) | General | **0** |
| MaximumRestartCounter (+0x88) | General | 100 |
| Maxdumpfileamount, DumpPath | General | 100, `\My Flash Disk\NAVIGON\ErrorReporter` |
| NamedEvent1..9: Name, Timeout | NamedEventN | – |

[B] `PerformAction` (`sub_1e46c`):
- **0** = ignorieren („, will be ignored!“)
- **1** = **Gerät zurücksetzen**: `SetSystemPowerState(NULL, POWER_STATE_RESET, POWER_FORCE)` @0x1e5cc
- **2** = Prozess neu starten (Rückgabe 1). Wenn der Neustartzähler (+0xd4) MaximumRestartCounter übersteigt,
  folgt ebenfalls ein Gerätereset („restarted too often“).
- Bei `ShowMessageBox=true` fragt vorher eine MessageBox (MB_YESNO|MB_TOPMOST), ob die Aktion ausgeführt werden soll.

[B] Auslöser: Das Prozessende (`sub_1e7a0`, „Process terminated“) startet ActionAtTermination. Ein Timeout beim
Warten auf ein NamedEvent startet ActionAtTimeout (`sub_1ebdc`: WAIT_TIMEOUT 258 → PerformAction; vorher werden
„FreezeStacktrace_*.txt“ geschrieben). Es wird nur auf den Prozess und die benannten Events gewartet. Ein Test
auf das Vordergrundfenster ist nicht zu sehen. Mit `DontStartButFindWindow` startet die Watchdog den Prozess nicht
selbst, sondern sucht das Fenster `WindowName` und überwacht dessen Prozess.

**Folge für die eigene Shell:** In `Watchdog_VwUserShell.ini`, `Watchdog_MMP.ini` und `Watchdog_PhoneApplication.ini`
steht der Wert 1, also **Reset**. Wird VwUserShell beendet oder signalisiert es ein Event 30 s lang nicht, startet das
Gerät neu. Nur BTCore hat den Wert 2 (Neustart des Prozesses). Wer VwUserShell ersetzt, muss diese Watchdog-Zeile aus
autorunce entfernen oder die INI auf 0/2 setzen. Alternativ setzt die eigene Shell die Events
`VwUshAppThreadAlive`, `VwUshCommandThreadAlive` und `VwUshEventThreadAlive` mindestens alle 30 s per `SetEvent`.

[B] Diese Eventnamen stehen in VwUserShell.exe nicht im Klartext, sondern zlib-komprimiert im
`VW_UserShell.nfs` (Offset 0x168fc). [S] Das NG-Framework liest sie aus der Konfiguration.

## 3. Systemaufgaben von VwUserShell

### Stromversorgung
- [B] VwUserShell ruft selbst weder KernelIoControl noch SetSystemPowerState auf. Alles läuft über
  **HWLHardwareLayer.dll**: `ShutdownDevice`, `SuspendDevice`, `ResetDevice`, `GetPowerInfo` sowie die Listener
  `Connect(IHWLPowerListener / IHWLPowerButtonListener / IHWLSuspendResumeDeviceListener / IHWLCradleListener /
  IHWLUSBListener / IHWLCardListener)`.
- [B] In der HWL ruft 0x1000482c `SetSystemPowerState(NULL, 0x800000 RESET, 0x1000)` auf, 0x10004854 dasselbe mit
  `0x200000 SUSPEND` und 0x1000487c mit `0x20000 OFF`. Das ist ein Nachbau mit drei Aufrufen in C.
- [B] In VwUserShell kapseln GUI-Kommandoobjekte die Aufrufe: Kommando-ID **2009 (0x7d9) → ShutdownDevice**
  (0x9feb4), **2002 (0x7d2) → SuspendDevice** (0x9ff40), **2001 (0x7d1) → ResetDevice** (0x9ffcc), registriert bei 0x9f0d8–0x9f108.
- [S] Die Logik „Zündung aus → Shutdown“ steckt in der GUI- bzw. State-Machine-Konfiguration (Shutdown.kbi,
  STATEMACHINE_TRIGGER_TIMER) und ist nicht als Klartext-Code sichtbar. [?] Die Nachlaufzeit ist nicht ermittelt.
- [B] Weitere HWL-Wege: KernelIoControl 0x01012014/0x01012018 (Kalibrier- bzw. Flashdaten), 0x01013f5c (Ein/Aus-Schalter
  mit 0/1, [?] wahrscheinlich EnableAutoSwitchOn oder Mute), DeviceIoControl auf `NVG1:` mit 0x8d683f34 (ReadFlash).
  Strings: `AcWakeup`, `SYSTEM\CurrentControlSet\Control\Power`, `EVENT_NAME_USB_CONNECT`, `UM_GIO_GET`, `UM_SPK_MUTE_AUTO`,
  `UM_Card_Mute`, `WM_NFORE_CORE_VOICE_OUT_PATH` (aus OEMDll.dll bzw. RegisterWindowMessage).

### Fahrzeugdaten (Zündung, Lenkradtasten, Temperatur)
- [B] VwCommunicationExe liest COM9 (VwCommunicationManager.ini) und dekodiert CAN/BAP (PIDs wie `PID_mMFL_Tasten`,
  `PID_mKombi_K1`, `PID_mSysteminfo_1`).
- [B] Kopplung mit der Shell: `CreateFileMappingW(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0, 0xF45 /*3909 B*/,
  L"VwSharedMemoryFileMapping")` und `MapViewOfFile(...FILE_MAP_WRITE...)` @0x41658. Ein `ERROR_ALREADY_EXISTS` wird
  ausgewertet, also legt die Seite an, die zuerst startet. Ein Mutex wird über einen konfigurierbaren Namen angelegt
  (`CreateMutexW` @0x5c840, Typ „Mutex“ aus der Konfiguration). VwCommunicationExe enthält dazu `TIMEOUT_MUTEX_NAME`.
- [B] Nachrichtentypen mit Namens-Gettern (0x567f0–0x56a3c), in beiden EXEs identisch: `SWITCH_IGNITION`, `SWITCH_KEY`,
  `SWITCH_FUEL_LOW`, `NEW_MFL_TASTEN` (Lenkradtasten), `NEW_OUTSIDE/COOLANT/OIL_TEMPERATURE`, `AUTH_TIMEOUT_EVENT`,
  `BAP_STATUS_EVENT`, `DISCONNECT_EVENT[_2/_3]`, `AMPLIFIER_*` (Lautstärke, Balance und Klang im Fahrzeugverstärker),
  `AUDIOSD_*`, `OPS_*` (Parkpiepser).
- [?] Das Layout der 3909 Byte und der Benachrichtigungsweg (benannte Events oder Polling) sind offen. Als nächster
  Schritt käme VwCommunicationExe dran.

### AppCom (UDP-IPC zwischen den Anwendungen)
- [B] ACAppCom.dll nutzt WS2 (`socket/bind/sendto/recvfrom`, `127.0.0.1`). Jede Anwendung hat in NgAppCom.xml einen
  UDP-Port: UserShell 27010, Navigator 27011, MP3Player 27013, Bluetooth/PhoneApplication 27015, ManualReader 27016,
  **VwUserShell 27017**, MMPMediaPlayer 27018, PictureViewer 27019. Gruppen sind Bluetooth, Volume, Settings,
  StatusIndicators und Temperature.
- [B] VwUserShell sendet per `SendMessageToGroup(L"Temperature", msg)` @0x37d2c eine Nachricht mit **AppCom-ID 0x22**
  und einem Bool-Byte (+0x1c). [S] Das ist das Signal für Übertemperatur an/aus. Gefüllt wird sie aus den
  Datastore-Schlüsseln 0x3f1/0x3f3.
- [B] `SendMessageToGroup(L"Volume", msg)` @0x1d8f9c. [?] Die Nachrichten-ID ist nicht ermittelt.
- [B] `StartApplication`, `GetForegroundApplication`, `SendMessageToApp` (21 Aufrufstellen) und `BroadcastMessage` werden
  genutzt. Startargumente aus der NFS-Datei: `-Mode=LAST_KNOWN`, `-Mode=RADIO`, `-Mode=PICTURE`, `-Mode=NOCONN -ShowWindow=0`,
  ` skin=Skoda/VW/Seat`, ` -Language="…"`.
- [?] Das Wire-Format der AppCom-Nachrichten (IACMessage/CACVariant serialisiert) und die IDs für Telefon-Popups sind
  noch nicht dekodiert. Gegenstellen sind PhoneApplication (Gruppe Bluetooth) und MediaPlayer.

## 4. Fenster

- [B] `sub_d00f0`: `RegisterClassW(lpszClassName=L"VwUserShell")`, danach
  `CreateWindowExW(0, L"VwUserShell", L"VwUserShell", WS_VISIBLE, …)`, aufgerufen mit dem Namen aus `sub_1d778`.
  **Klasse und Titel heißen beide „VwUserShell“**, passend zu NgAppCom.xml. „UserShell“ ist der Eintrag der
  generischen Navigon-Shell (Port 27010) und nicht diese Anwendung.
- [B] Aktivieren (`0xcffb8`): `ShowWindow(hwnd, SW_SHOW)` und danach `SetForegroundWindow(hwnd)`.
  [S] Das wird bei Rückkehr ins Menü bzw. auf AppCom-Anforderung ausgelöst. [?] Die einzelnen Auslöser sind nicht verfolgt.
- [B] Kommandozeile `-ShowWindow=1` (Watchdog-INI) bzw. `ShowWindow` aus den Einstellungen.

## Offene Punkte
1. Layout des Shared Memory (3909 B) und Benachrichtigung von VwCommunicationExe an die Shell.
2. Nachlauf und Ablauf bei Zündung aus (State-Machine in der NFS-Datei).
3. Wire-Format von AppCom und die IDs für Volume, Telefon und Vordergrund.
