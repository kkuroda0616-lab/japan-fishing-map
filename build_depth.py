import io, json, pathlib, zipfile, urllib.request, collections
import shapefile
from pyproj import CRS, Transformer

out=pathlib.Path("public")
out.mkdir(exist_ok=True)
(out/"index.html").write_text("<!doctype html><meta charset=utf-8><title>Depth data</title>Marine contour data source files",encoding="utf-8")
def download(url, limit=100_000_000):
    req=urllib.request.Request(url,headers={"User-Agent":"JapanFishingMap/1.0 (public environmental data)"})
    with urllib.request.urlopen(req,timeout=50) as r:
        data=r.read(limit+1)
        if len(data)>limit: raise ValueError("download too large")
        return data
def archives(data, level=0):
    if level>3:return
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=z.namelist()
        for name in names:
            if name.lower().endswith(".zip"):
                yield from archives(z.read(name),level+1)
            if name.lower().endswith(".shp") and "ums" in name.lower():
                files={p.lower():p for p in names}
                stem=name[:-4]
                def get(ext):
                    f=files.get((stem+ext).lower())
                    return z.read(f) if f else None
                yield name,get(".shp"),get(".shx"),get(".dbf"),get(".prj"),get(".cpg")
report={}
for code in ("22","23"):
    try:
        url=f"https://www.biodic.go.jp/shapedata/kg/kg_{code}.zip"
        arr=[]
        for name,shp,shx,dbf,prj,cpg in archives(download(url)):
            kw={"shp":io.BytesIO(shp),"dbf":io.BytesIO(dbf),"encoding":"cp932","encodingErrors":"replace"}
            if shx:kw["shx"]=io.BytesIO(shx)
            reader=shapefile.Reader(**kw)
            print("SCHEMA",code,name,"shape",reader.shapeTypeName,"fields",reader.fields,"bbox",reader.bbox,"prj",prj,"cpg",cpg,flush=True)
            sample=collections.Counter(tuple(str(v)[:100] for v in rec) for rec in reader.iterRecords())
            print("SAMPLE",sample.most_common(12),flush=True)
            arr.append({"name":name,"shape":reader.shapeTypeName,"fields":reader.fields,"bbox":reader.bbox,"prj":prj.decode("ascii","replace") if prj else None,"samples":[[list(k),v] for k,v in sample.most_common(20)]})
        report[code]=arr
    except Exception as e:
        report[code]={"error":str(e)}
        print("ERROR",code,repr(e),flush=True)
(out/"schema.json").write_text(json.dumps(report,ensure_ascii=False),encoding="utf-8")
print("REPORT",json.dumps(report,ensure_ascii=False)[:12000],flush=True)
