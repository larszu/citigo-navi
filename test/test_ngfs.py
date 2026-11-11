#!/usr/bin/env python3
"""Rundlauf-Test fuer scripts/ngfs.py ueber alle Beispiel-Container.

Je Datei: unpack -> pack.
  Stufe A: neu gepackter Container ist byte-identisch zum Original.
  Stufe B: (falls A scheitert) unpack(neu) liefert identische Dateiinhalte, Index und
           Metadaten, und alle Pruefsummen/Laengenfelder des neuen Containers stimmen.
Zusaetzlich ein Ersetzungstest: eine Datei wird veraendert, gepackt, erneut entpackt
und muss den neuen Inhalt bei gueltigen Pruefsummen liefern.

    python3 test/test_ngfs.py [Quellordner] [Arbeitsordner]
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import ngfs  # noqa: E402

SRC = Path(sys.argv[1] if len(sys.argv) > 1 else "/Users/larszumpe/navigon-backup/NAVIGON-183834")
WORK = Path(sys.argv[2] if len(sys.argv) > 2 else
            "/private/tmp/claude-501/-Users-larszumpe/8ab7312d-1a86-43a0-8336-81b90ae68804/scratchpad/ngfs/work")
GROUPS = ["VwUserShell", "MediaPlayer", "PictureViewer", "VwBrandDevice"]


def view(d):
    """Vergleichbare Sicht eines entpackten Ordners: Manifest ohne Quellangaben + Datei-Hashes."""
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    for k in ("source", "source_size", "source_sha256"):
        m.pop(k)
    files = {p.relative_to(d / "files").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in (d / "files").rglob("*") if p.is_file()}
    return m, files


def roundtrip(nfs):
    tag = f"{nfs.parent.name}_{nfs.stem}"
    d1, d2 = WORK / f"{tag}.dir", WORK / f"{tag}.re.dir"
    rep = WORK / f"{tag}.re.nfs"
    for p in (d1, d2):
        shutil.rmtree(p, ignore_errors=True)
    orig = nfs.read_bytes()
    assert not ngfs.verify(nfs), f"Original {nfs} hat Pruefsummenfehler"
    ngfs.unpack(nfs, d1)
    new = ngfs.pack(d1, rep)
    if new == orig:
        level = "A"
    else:
        errs = ngfs.verify(rep)
        ngfs.unpack(rep, d2)
        assert not errs, f"{tag}: Pruefsummenfehler im Neubau: {errs}"
        assert view(d1) == view(d2), f"{tag}: Inhalt/Index/Metadaten weichen ab"
        level = "B"
    return level, len(orig), len(json.loads((d1 / "manifest.json").read_text())["files"]), d1


def replace_test(d1):
    """Ersetzt die erste Datei durch veraenderten Inhalt und prueft den Neubau."""
    m = json.loads((d1 / "manifest.json").read_text())
    target = d1 / "files" / m["files"][0]["path"]
    data = bytearray(target.read_bytes())
    data[-1] ^= 0xFF          # ein Byte kippen
    data += b"\x00" * 5000    # und verlaengern (zusaetzliche Bloecke)
    target.write_bytes(bytes(data))
    out = WORK / "replace_test.nfs"
    ngfs.pack(d1, out)
    assert not ngfs.verify(out), "Pruefsummen nach Ersetzung ungueltig"
    c = ngfs.parse(out.read_bytes())
    assert c["files"][0]["data"] == bytes(data), "ersetzte Datei kommt nicht zurueck"
    return target.name, len(data)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    files = sorted(p for g in GROUPS for p in (SRC / g).glob("*.nfs"))
    assert files, f"keine .nfs unter {SRC}"
    results, dirs = [], {}
    for f in files:
        level, size, n, d1 = roundtrip(f)
        results.append((f.relative_to(SRC).as_posix(), size, n, level))
        dirs[f.name] = d1
        print(f"Stufe {level}  {size:9d} B  {n:2d} Dateien  {f.relative_to(SRC)}")
    name, newlen = replace_test(dirs.get("VW_BrandDevice_Skin.nfs", d1))
    print(f"Ersetzung: {name} -> {newlen} B, Pruefsummen gueltig, Inhalt kommt zurueck")
    a = sum(r[3] == "A" for r in results)
    print(f"\n{a}/{len(results)} byte-identisch (Stufe A), {len(results) - a} nur Stufe B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
