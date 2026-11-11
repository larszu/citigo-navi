#!/usr/bin/env python3
"""Navigon-NgFs-Container (.nfs) verlustfrei entpacken und wieder packen.

    ngfs.py unpack <datei.nfs> <ordner>   Dateien nach <ordner>/files/, Bauplan in <ordner>/manifest.json
    ngfs.py pack   <ordner> <datei.nfs>   baut den Container aus manifest.json + files/ neu
    ngfs.py verify <datei.nfs>            prueft alle Pruefsummen und Laengenfelder
    ngfs.py list   <datei.nfs>            Dateiliste

Format: docs/ngfs-format.md. Nur Python-Standardbibliothek.
Ersetzte Dateien in files/ werden beim Packen neu komprimiert; alle Laengen,
Offsets und Adler-32-Summen werden neu berechnet.
"""
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

MAGIC = 0x0BD5FE11
ELEM_MAGIC = 0x05D30D17
HDR_SIZE = 0x44          # Kopf ohne seine Adler-32
META_OFS = 0x48          # Metadaten-Strom direkt nach Kopf + Adler
DATA_OFS = 0x1000        # Index beginnt hier (= Kopffeld block_size)
ELEM_HDR = 40
ZLEVEL = 1               # Navigon-Werkzeug: zlib Stufe 1, memLevel 8, Fenster 15

HEADER_FIELDS = [        # 17 x u32 LE ab 0x00
    "magic", "version", "block_size", "unk_0c", "unk_10", "unk_14",
    "meta_packed", "meta_unpacked", "unk_20", "num_files", "unk_28",
    "names_packed", "names_unpacked", "unk_34", "unk_38", "unk_3c", "meta_offset",
]
DERIVED = {"meta_packed", "meta_unpacked", "num_files", "names_packed", "names_unpacked"}
ENC = "latin-1"          # Namen/Metadaten sind ASCII; latin-1 bildet jedes Byte verlustfrei ab


class NgFsError(Exception):
    pass


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def adler(b):
    return zlib.adler32(b) & 0xFFFFFFFF


def deflate(data, level=ZLEVEL):
    c = zlib.compressobj(level, zlib.DEFLATED, 15, 8, zlib.Z_DEFAULT_STRATEGY)
    return c.compress(data) + c.flush()


def inflate_exact(stream, what):
    d = zlib.decompressobj()
    out = d.decompress(stream)
    if not d.eof or d.unused_data:
        raise NgFsError(f"{what}: zlib-Strom unvollstaendig oder mit Restbytes")
    return out


def check(cond, msg, errors):
    if not cond:
        errors.append(msg)


# ---------------------------------------------------------------- Lesen

def parse(b, strict=True):
    """Zerlegt einen Container. Liefert dict mit allen Feldern; errors = Liste von Pruefsummenfehlern."""
    errors = []
    if len(b) < DATA_OFS or u32(b, 0) != MAGIC:
        raise NgFsError("kein NgFs-Container (Magic 0x0bd5fe11 fehlt)")
    hv = struct.unpack_from("<17I", b, 0)
    hdr = dict(zip(HEADER_FIELDS, hv))
    check(u32(b, HDR_SIZE) == adler(b[:HDR_SIZE]), "Kopf-Adler-32 falsch", errors)
    if hdr["meta_offset"] != META_OFS:
        raise NgFsError(f"unerwarteter meta_offset {hdr['meta_offset']:#x}")
    if hdr["block_size"] != DATA_OFS:
        raise NgFsError(f"unerwartete block_size {hdr['block_size']:#x}")

    # Metadaten
    mp = hdr["meta_packed"]
    mstream = b[META_OFS:META_OFS + mp]
    check(u32(b, META_OFS + mp) == adler(mstream), "Metadaten-Adler-32 falsch", errors)
    meta_raw = inflate_exact(mstream, "Metadaten")
    check(len(meta_raw) == hdr["meta_unpacked"], "meta_unpacked passt nicht", errors)
    meta = []
    i = 0
    while i < len(meta_raw):
        nl = struct.unpack_from(">H", meta_raw, i)[0]; i += 2
        name = meta_raw[i:i + nl]; i += nl
        vl = meta_raw[i]; i += 1
        val = meta_raw[i:i + vl]; i += vl
        meta.append([name.decode(ENC), val.decode(ENC)])
    if i != len(meta_raw):
        raise NgFsError("Metadaten-Strom endet mitten im Eintrag")
    pad1 = b[META_OFS + mp + 4:DATA_OFS]

    # Index
    n = hdr["num_files"]
    idx = b[DATA_OFS:DATA_OFS + 8 * n]
    check(u32(b, DATA_OFS + 8 * n) == adler(idx), "Index-Adler-32 falsch", errors)
    entries = [struct.unpack_from("<II", idx, 8 * k) for k in range(n)]

    # Namenstabelle
    p = DATA_OFS + 8 * n + 4
    nstream = b[p:p + hdr["names_packed"]]
    check(u32(b, p + hdr["names_packed"]) == adler(nstream), "Namen-Adler-32 falsch", errors)
    names_raw = inflate_exact(nstream, "Namenstabelle")
    check(len(names_raw) == hdr["names_unpacked"], "names_unpacked passt nicht", errors)
    names, by_ofs, i = [], {}, 0
    while i + 2 <= len(names_raw):
        nl = struct.unpack_from("<H", names_raw, i)[0]
        by_ofs[i] = len(names)
        names.append(names_raw[i + 2:i + 2 + nl].decode(ENC))
        i += 2 + nl
    if i != len(names_raw):
        raise NgFsError("Namenstabelle endet mitten im Eintrag")
    p += hdr["names_packed"] + 4

    files = []
    for k, (nofs, size) in enumerate(entries):
        if nofs not in by_ofs:
            raise NgFsError(f"Index {k}: Namensoffset {nofs} zeigt nicht auf Eintragsanfang")
        e = b[p:p + size]
        if len(e) < size:
            raise NgFsError(f"Index {k}: Datei ueber Containerende hinaus")
        f = parse_element(e, p, names[by_ofs[nofs]], errors)
        f["name_index"] = by_ofs[nofs]
        files.append(f)
        p += size
    return {"header": hdr, "meta": meta, "pad_after_meta": pad1, "names": names,
            "files": files, "trailer": b[p:], "errors": errors}


def parse_element(e, pos, name, errors):
    magic, ver, tag, ulen = struct.unpack_from("<4I", e, 0)
    page = struct.unpack_from("<H", e, 16)[0]
    w18 = struct.unpack_from("<H", e, 18)[0]
    nblk, tabofs, w28, dsum, hsum = struct.unpack_from("<5I", e, 20)
    if magic != ELEM_MAGIC:
        raise NgFsError(f"{name}: Element-Magic fehlt")
    check(hsum == adler(e[:36]), f"{name}: Elementkopf-Adler-32 falsch", errors)
    f = {"name": name, "version": ver, "tag": tag, "page_size": page,
         "reserved_18": w18, "reserved_28": w28}
    if ver == 3:
        t = tabofs - pos
        sizes = struct.unpack_from(f"<{nblk}H", e, t)
        check(ELEM_HDR + sum(sizes) == t, f"{name}: Blocktabelle liegt nicht hinter den Bloecken", errors)
        check(dsum == adler(e[ELEM_HDR:t]), f"{name}: Daten-Adler-32 falsch", errors)
        check(u32(e, t + 2 * nblk) == adler(e[t:t + 2 * nblk]), f"{name}: Blocktabellen-Adler-32 falsch", errors)
        out, o = [], ELEM_HDR
        for s in sizes:
            blk = inflate_exact(e[o:o + s], f"{name} Block")
            check(len(blk) <= page, f"{name}: Block groesser als page_size", errors)
            out.append(blk)
            o += s
        data = b"".join(out)
        tail = e[t + 2 * nblk + 4:]
        f["blocks"] = nblk
    elif ver == 0:
        data = e[ELEM_HDR:ELEM_HDR + ulen]
        check(dsum == adler(data), f"{name}: Daten-Adler-32 falsch", errors)
        tail = e[ELEM_HDR + ulen:]
        f["table_offset_v0"] = tabofs   # bei v0 vom Original uebernommen
    else:
        raise NgFsError(f"{name}: unbekannte Elementversion {ver}")
    check(len(data) == ulen, f"{name}: Laenge entpackt passt nicht", errors)
    f["data"] = data
    f["tail"] = tail
    return f


# ---------------------------------------------------------------- Schreiben

def build_element(f, pos, level=ZLEVEL):
    data, ver, page = f["data"], f["version"], f["page_size"]
    if ver == 3:
        blocks = [deflate(data[o:o + page], level) for o in range(0, len(data), page)]
        body = b"".join(blocks)
        tab = struct.pack(f"<{len(blocks)}H", *map(len, blocks))
        nblk, tabofs = len(blocks), pos + ELEM_HDR + len(body)
        rest = body + tab + struct.pack("<I", adler(tab))
        dsum = adler(body)
    elif ver == 0:
        nblk, tabofs, rest, dsum = 0, f.get("table_offset_v0", 0), data, adler(data)
    else:
        raise NgFsError(f"unbekannte Elementversion {ver}")
    h = struct.pack("<4IHH4I", ELEM_MAGIC, ver, f["tag"], len(data), page,
                    f.get("reserved_18", 0), nblk, tabofs, f.get("reserved_28", 0), dsum)
    h += struct.pack("<I", adler(h))
    return h + rest + f["tail"]


def build(c, level=ZLEVEL):
    meta_raw = b"".join(struct.pack(">H", len(k.encode(ENC))) + k.encode(ENC)
                        + bytes([len(v.encode(ENC))]) + v.encode(ENC) for k, v in c["meta"])
    names_raw = b"".join(struct.pack("<H", len(n.encode(ENC))) + n.encode(ENC) for n in c["names"])
    name_ofs, o = [], 0
    for n in c["names"]:
        name_ofs.append(o)
        o += 2 + len(n.encode(ENC))
    mstream, nstream = deflate(meta_raw, level), deflate(names_raw, level)
    hdr = dict(c["header"])
    hdr.update(meta_packed=len(mstream), meta_unpacked=len(meta_raw), num_files=len(c["files"]),
               names_packed=len(nstream), names_unpacked=len(names_raw))
    head = struct.pack("<17I", *(hdr[k] for k in HEADER_FIELDS))
    out = bytearray(head + struct.pack("<I", adler(head)))
    out += mstream + struct.pack("<I", adler(mstream))
    pad = c.get("pad_after_meta")
    if pad is None or META_OFS + len(mstream) + 4 + len(pad) != DATA_OFS:
        pad = bytes(DATA_OFS - len(out))
    if len(out) > DATA_OFS:
        raise NgFsError("Metadaten passen nicht vor 0x1000")
    out += pad
    pos = DATA_OFS + 8 * len(c["files"]) + 4 + len(nstream) + 4
    elems = []
    for f in c["files"]:
        e = build_element(f, pos, level)
        elems.append(e)
        pos += len(e)
    idx = b"".join(struct.pack("<II", name_ofs[f["name_index"]], len(e)) for f, e in zip(c["files"], elems))
    out += idx + struct.pack("<I", adler(idx))
    out += nstream + struct.pack("<I", adler(nstream))
    for e in elems:
        out += e
    out += c.get("trailer", b"")
    return bytes(out)


# ---------------------------------------------------------------- Ordner <-> Container

def safe_relpath(name):
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    if not parts:
        raise NgFsError(f"unbrauchbarer Dateiname {name!r}")
    return "/".join(parts)


def unpack(nfs, outdir):
    b = Path(nfs).read_bytes()
    c = parse(b)
    if c["errors"]:
        raise NgFsError("Pruefsummenfehler: " + "; ".join(c["errors"]))
    out = Path(outdir)
    (out / "files").mkdir(parents=True, exist_ok=True)
    seen = set()
    files = []
    for f in c["files"]:
        rel = safe_relpath(f["name"])
        if rel.lower() in seen:
            raise NgFsError(f"doppelter Pfad {rel}")
        seen.add(rel.lower())
        p = out / "files" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f["data"])
        m = {k: v for k, v in f.items() if k not in ("data", "tail", "blocks")}
        m.update(path=rel, size=len(f["data"]), sha256=hashlib.sha256(f["data"]).hexdigest(),
                 tail_hex=f["tail"].hex())
        files.append(m)
    manifest = {
        "format": "NgFs", "tool": "ngfs.py", "manifest_version": 1,
        "source": Path(nfs).name, "source_size": len(b), "source_sha256": hashlib.sha256(b).hexdigest(),
        "zlib": {"level": ZLEVEL, "wbits": 15, "memlevel": 8, "strategy": "default"},
        "header": {k: v for k, v in c["header"].items() if k not in DERIVED},
        "metadata": c["meta"],
        "pad_after_meta_hex": c["pad_after_meta"].hex() if any(c["pad_after_meta"]) else None,
        "names": c["names"],
        "files": files,
        "trailer_hex": c["trailer"].hex(),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


def load_dir(d):
    d = Path(d)
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    hdr = {k: 0 for k in HEADER_FIELDS}
    hdr.update(m["header"])
    files = []
    for f in m["files"]:
        g = dict(f)
        g["data"] = (d / "files" / f["path"]).read_bytes()
        g["tail"] = bytes.fromhex(f.get("tail_hex", ""))
        files.append(g)  # size/sha256 im Manifest sind nur Info; ersetzte Dateien duerfen abweichen
    pad = m.get("pad_after_meta_hex")
    return {"header": hdr, "meta": m["metadata"], "names": m["names"], "files": files,
            "pad_after_meta": bytes.fromhex(pad) if pad else None,
            "trailer": bytes.fromhex(m.get("trailer_hex", ""))}, m["zlib"]["level"]


def pack(indir, nfs):
    c, level = load_dir(indir)
    b = build(c, level)
    Path(nfs).write_bytes(b)
    return b


def verify(nfs):
    return parse(Path(nfs).read_bytes())["errors"]


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    cmd = argv[1]
    try:
        if cmd == "unpack" and len(argv) == 4:
            m = unpack(argv[2], argv[3])
            print(f"{argv[2]}: {len(m['files'])} Dateien -> {argv[3]}")
        elif cmd == "pack" and len(argv) == 4:
            b = pack(argv[2], argv[3])
            errs = verify(argv[3])
            print(f"{argv[3]}: {len(b)} Bytes, Pruefsummen {'ok' if not errs else errs}")
            return 1 if errs else 0
        elif cmd == "verify" and len(argv) == 3:
            errs = verify(argv[2])
            print("ok" if not errs else "\n".join(errs))
            return 1 if errs else 0
        elif cmd == "list" and len(argv) == 3:
            for f in parse(Path(argv[2]).read_bytes())["files"]:
                print(f"{len(f['data']):10d}  v{f['version']}  {f['name']}")
        else:
            print(__doc__); return 2
    except NgFsError as e:
        print(f"Fehler: {e}", file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
