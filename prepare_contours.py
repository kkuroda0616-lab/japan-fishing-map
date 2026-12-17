"""Run with pyshp 3 and the Ministry of the Environment kg ZIPs in the cwd."""
import gzip
import io
import json
import pathlib
import zipfile
import shapefile

coastal = set(range(2,48)) - {9,10,11,19,20,21,25,29}
regions = sorted(coastal | {51,52,53,54,56,57})
features = []
counts = {}
for region in regions:
    with zipfile.ZipFile(f"kg{region:02}.zip") as archive:
        paths = [p[:-4] for p in archive.namelist()
                 if p.lower().endswith(".shp") and "/ums_" in p.lower()]
        if len(paths) != 1:
            raise ValueError((region, paths))
        base = paths[0]
        if b"JGD_2000" not in archive.read(base + ".prj"):
            raise ValueError(base)
        files = {ext: io.BytesIO(archive.read(base+"."+ext)) for ext in ("dbf","shp","shx")}
        start = len(features)
        with shapefile.Reader(**files, encoding="cp932") as source:
            for item in source.iterShapeRecords():
                if item.record.DEPTH.strip() != "-10m" or item.record.MAJOR1 != 10:
                    continue
                geom = item.shape.__geo_interface__
                if geom["type"] not in ("LineString","MultiLineString"):
                    raise ValueError(base)
                features.append(dict(type="Feature", geometry=geom,
                                     properties=dict(depth=10,type="marine_contour",region=region)))
        counts[region] = len(features)-start
print(counts, len(features))
data = dict(type="FeatureCollection", features=features, surveyYear="1997～2001年度",
            sourceLabel="環境省 第5回海辺調査・浅海域（加工）",
            source="https://www.biodic.go.jp/shapedata/kg.html",
            licenseUrl="https://www.biodic.go.jp/copyright/terms_of_service.html",
            redistributionAllowed=True)
pathlib.Path("marine-10.json.gz").write_bytes(gzip.compress(
    json.dumps(data,ensure_ascii=False,separators=(",",":")).encode(),mtime=0))

# Bundle pre-indexed cells so Render does not need GIS libraries or a full survey in memory.
import subprocess
import sys
import tempfile
with tempfile.TemporaryDirectory() as folder:
    root = pathlib.Path(folder)
    (root/"marine-10.json").write_bytes(gzip.decompress(pathlib.Path("marine-10.json.gz").read_bytes()))
    subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("build_depth.py").resolve()), "--ten-only"],
                   cwd=root,check=True)
    public = root/"public"
    manifest = json.loads((public/"manifest.js").read_text().split("=",1)[1][:-1])
    with zipfile.ZipFile("coastal-cells.zip","w",compression=zipfile.ZIP_DEFLATED) as target:
        target.writestr("index.json",json.dumps(manifest["10"],ensure_ascii=False))
        for key in manifest["10"]["cells"]:
            name=f"d2-10-{key}.js"
            target.write(public/name,name)
