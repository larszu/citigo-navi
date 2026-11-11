# NgFs-Container (.nfs)

Navigon-Dateisystemabbild (Navigon 70/71, Windows CE). Werkzeug: `scripts/ngfs.py`
(`unpack`, `pack`, `verify`, `list`), Rundlauftest: `test/test_ngfs.py`.

Alle Zahlen Little Endian, sofern nicht anders angegeben. Jede Pruefsumme ist Adler-32
(zlib) und steht als u32 direkt hinter dem Bereich, den sie absichert. Alle
Kompressionen sind zlib-Stroeme (RFC 1950, Kopf `78 01`) mit **Stufe 1, Fenster 15,
memLevel 8, Standardstrategie**; damit erzeugt Pythons zlib byte-identische Stroeme.

## Aufbau

| Offset | Inhalt |
|---|---|
| `0x0000` | Kopf, 17 × u32 (`0x44` Byte) |
| `0x0044` | Adler-32 ueber `0x00–0x43` |
| `0x0048` | Metadaten-Strom (zlib), danach Adler-32 ueber den komprimierten Strom |
| … `0x0FFF` | Nullen bis `0x1000` |
| `0x1000` | Index: `num_files` × 8 Byte, danach Adler-32 ueber den Index |
| danach | Namenstabelle (zlib), danach Adler-32 ueber den komprimierten Strom |
| danach | Dateielemente, lueckenlos in Indexreihenfolge |
| Ende | ggf. Restbytes (in allen Mustern leer) |

## Kopf

| Off | Feld | Muster | Bedeutung |
|---|---|---|---|
| 00 | magic | `0x0BD5FE11` | Kennung |
| 04 | version | 5 | Containerversion |
| 08 | block_size | `0x1000` | Beginn des Index / Seitengroesse |
| 0C | unk_0c | 0 | unbekannt |
| 10 | unk_10 | 4 | unbekannt (vermutlich Pruefsummenbreite) |
| 14 | unk_14 | 3 | unbekannt (passt zur Elementversion 3) |
| 18 | meta_packed | z. B. `0x78` | Laenge Metadaten-Strom komprimiert |
| 1C | meta_unpacked | `0x7E` | Laenge Metadaten entpackt |
| 20 | unk_20 | 0 | unbekannt |
| 24 | num_files | | Anzahl Indexeintraege |
| 28 | unk_28 | 3 | unbekannt (auch bei 1 oder 31 Dateien immer 3) |
| 2C | names_packed | | Laenge Namenstabelle komprimiert |
| 30 | names_unpacked | | Laenge Namenstabelle entpackt |
| 34 | unk_34 | 8 | unbekannt (passt zur Indexeintragsgroesse) |
| 38 | unk_38 | 2 | unbekannt (passt zur Breite der Laengenpraefixe) |
| 3C | unk_3c | `0x13` | unbekannt |
| 40 | meta_offset | `0x48` | Offset des Metadaten-Stroms |

Beim Packen werden `meta_*`, `num_files` und `names_*` neu berechnet, alle anderen
Felder kommen unveraendert aus dem Manifest.

## Metadaten (entpackt)

Folge von Paaren: Name = u16 **Big Endian** Laenge + Bytes, Wert = u8 Laenge + Bytes.
In den Mustern: `NgFs.Guid`, `NgFs.User` (`buildserver`), `NgFs.Host` (leer),
`NgFs.CreationDate` (z. B. `Wed Dec 07 19:30:06 2011`).

## Index und Namenstabelle

Indexeintrag k: u32 Offset des Namens in der entpackten Namenstabelle, u32 Laenge des
Dateielements k (Kopf + Daten + Tabellen) im Container. Die Elemente liegen in
Indexreihenfolge hintereinander; Element 0 beginnt direkt hinter der
Namenstabellen-Pruefsumme. Es gibt keine absoluten Offsets im Index.

Namenstabelle entpackt: Folge von u16-Laenge + Name (ohne Nullbyte). Die Namen der
Muster sind flach (`Bitmaps_480x272.kbi`, `ger-DEU_480x272.kbi` …), ohne Verzeichnisse.
Der Index verweist ueber den Offset auf den Namen; in den Mustern stimmt die
Reihenfolge von Index und Namenstabelle ueberein.

## Dateielement

40-Byte-Kopf:

| Off | Typ | Feld | Bedeutung |
|---|---|---|---|
| 0 | u32 | magic | `0x05D30D17` |
| 4 | u32 | version | 3 = blockweise zlib, 0 = unkomprimiert |
| 8 | u32 | tag | unbekannt; je Paket gleich (`0x1B68` MediaPlayer/VwBrandDevice, `0x17BC` PictureViewer/VwUserShell), vermutlich Build-/Datenstandsnummer |
| 12 | u32 | size | Laenge der entpackten Datei |
| 16 | u16 | page_size | `0x1000`, Groesse eines entpackten Blocks |
| 18 | u16 | – | 0 |
| 20 | u32 | blocks | Anzahl Bloecke = ceil(size / page_size) |
| 24 | u32 | table_offset | **absoluter** Dateioffset der Blocklaengentabelle |
| 28 | u32 | – | 0 |
| 32 | u32 | data_adler | Adler-32 ueber alle komprimierten Bloecke (v0: ueber die Rohdaten) |
| 36 | u32 | head_adler | Adler-32 ueber Kopfbytes 0–35 |

Version 3, danach:

1. `blocks` zlib-Stroeme; jeder entpackt genau `page_size` Byte (der letzte den Rest)
   und endet wie jeder zlib-Strom mit der Adler-32 seines Inhalts.
2. Blocklaengentabelle: `blocks` × u16 (komprimierte Laenge je Block).
3. Adler-32 ueber die Blocklaengentabelle.

Die „Luecke am Ende" eines Containers ist diese Tabelle des letzten Elements.
Version 0 (in den Mustern nicht vorhanden): Rohdaten ab Byte 40.

## Pruefsummen (vollstaendig)

Kopf (`0x44`), Metadaten-Strom, Index, Namenstabellen-Strom, je Element Kopf (Byte 36),
Daten (Byte 32) und Blocklaengentabelle, dazu die zlib-eigene Adler-32 in jedem
Strom. `ngfs.py verify` prueft alle davon sowie Laengenfelder und Blockgroessen.

## Manifest (`manifest.json`)

Enthaelt die nicht abgeleiteten Kopffelder, die Metadatenpaare, die Namenstabelle in
Originalreihenfolge, je Datei Version, `tag`, `page_size`, reservierte Felder,
Namensindex, Pfad unter `files/`, Groesse und SHA-256 (nur Information) sowie
Restbytes. Ersetzte Dateien unter `files/` duerfen eine andere Groesse haben; Bloecke,
Laengen, Offsets und Pruefsummen werden beim Packen neu erzeugt.

## Abweichungen des Java-Extraktors (NgFs-Extract.jar)

- schreibt `blocks` nur als Byte 20 und uebernimmt Byte 21 aus dem Original; bei
  65 536 oder mehr Bloecken falsch.
- haengt bei Version 3 ein zusaetzliches Nullbyte an das Containerende; die Originale
  haben es nicht, sein Neubau ist daher nie byte-identisch.
- liest Namen in Indexreihenfolge statt ueber den Namensoffset.

## Inhalt

`.kbi`-Dateien sind ein eigenes Navigon-Format (beginnt mit `tnatxes`); die
Skin-Grafiken stecken als PNXF-Bilder in `Bitmaps_480x272.kbi` (siehe
`scripts/pnx_dekoder.py`). Dieses Innenformat ist hier nicht beschrieben.
