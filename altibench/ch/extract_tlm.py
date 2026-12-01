"""Extracts the swissTLM3D shapefile layers that AltiBench-CH uses (footprints, land cover, roads, railways, water).

    python -m altibench.ch.extract_tlm swisstlm3d.shp.zip SWISSTLM3D_SHP
"""
import os
import sys
import zipfile
want = ("GEBAEUDE_FOOTPRINT", "BODENBEDECKUNG", "TLM_STRASSE.", "EISENBAHN", "STEHENDES_GEWAESSER", "FLIESSGEWAESSER")
out = sys.argv[2]
os.makedirs(out, exist_ok=True)
z = zipfile.ZipFile(sys.argv[1])
for i in z.infolist():
    name = i.filename.replace("\\", "/").split("/")[-1]
    if any(w in name for w in want) and name.rsplit(".", 1)[-1] in ("shp", "shx", "dbf", "prj", "cpg"):
        with z.open(i) as src, open(os.path.join(out, name), "wb") as dst:
            while True:
                b = src.read(1 << 24)
                if not b:
                    break
                dst.write(b)
        print(name, round(i.file_size / 1e6), "MB", flush=True)
print("DONE")
