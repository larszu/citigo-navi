"""Synthetischer Test: Geschwindigkeit liegt als u16le*0.01 km/h an Offset 0x40 -> muss gefunden werden."""
import importlib.util, math, os, random, subprocess, sys, tempfile
from datetime import datetime, timezone, timedelta
random.seed(1)
d = tempfile.mkdtemp()
t0 = datetime(2026, 11, 12, 7, 30, tzinfo=timezone.utc)
mem = bytearray(256)
probe = ["GROESSE 256", "VOLL " + mem.hex()]
gpx = ['<?xml version="1.0"?><gpx><trk><trkseg>']
for i in range(600):
    t = t0 + timedelta(seconds=i)
    kmh = max(0, 50 + 40 * math.sin(i / 40) + random.uniform(-2, 2))
    roh = int(kmh * 100)
    neu = bytearray(mem)
    neu[0x40], neu[0x41] = roh & 255, roh >> 8
    neu[0x80] = random.randrange(256)            # Störer
    neu[0x10] = (i // 120) & 255                  # langsamer Wert
    aend = " ".join(f"{o:x}={neu[o]:02x}" for o in range(256) if neu[o] != mem[o])
    mem = neu
    if aend:
        probe.append(t.strftime("%Y-%m-%d %H:%M:%S") + f" {i*1000} " + aend)
    gpx.append(f'<trkpt lat="49" lon="9"><time>{t.strftime("%Y-%m-%dT%H:%M:%SZ")}</time><speed>{kmh/3.6:.3f}</speed></trkpt>')
gpx.append("</trkseg></trk></gpx>")
open(os.path.join(d, "p.txt"), "w").write("\n".join(probe) + "\n")
open(os.path.join(d, "t.gpx"), "w").write("".join(gpx))
out = subprocess.run([sys.executable, "-I", "scripts/fahrzeug-auswerten.py", os.path.join(d, "p.txt"), os.path.join(d, "t.gpx")],
                     capture_output=True, text=True, check=True).stdout
print(out)
erste = [z for z in out.splitlines() if "Offset" in z][0]
assert "0x0040 u16le" in erste, erste
assert "0.0100" in erste, erste
print("Test gruen")
