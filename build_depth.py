import json,pathlib,urllib.request,urllib.parse,math,collections
out=pathlib.Path("public");out.mkdir(exist_ok=True)
base="https://raw.githubusercontent.com/shiwaku/msil-api-geojson-get/main/geojson_20251014/"
def get(url,body=None,timeout=45):
    req=urllib.request.Request(url,data=body,headers={"User-Agent":"JapanFishingMap/1.1 (personal fishing map)","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=timeout) as r: raw=r.read(80_000_001)
    if len(raw)>80_000_000:raise ValueError("source too large")
    return json.loads(raw)
def dump(obj):return json.dumps(obj,ensure_ascii=False,separators=(",",":"))
def write(name,content):(out/name).write_text(content,encoding="utf-8")
manifest={}
for depth in (20,50,100):
    url=base+f"depth_contour_{depth}m.geojson"
    data=get(url); features=[]; cells=collections.defaultdict(list)
    for f in data["features"]:
        g=f.get("geometry") or {}
        if g.get("type") not in ("LineString","MultiLineString"):continue
        features.append({"type":"Feature","geometry":g,"properties":{"depth":depth}})
        lines=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]
        for line in lines:
            runs={}
            for a,b in zip(line,line[1:]):
                ax,ay=a[:2];bx,by=b[:2]
                if not all(math.isfinite(v) for v in (ax,ay,bx,by)):continue
                if abs(ax-bx)>180:raise ValueError("dateline crossing")
                keys={(x,y) for x in range(math.floor(min(ax,bx)),math.floor(max(ax,bx))+1) for y in range(math.floor(min(ay,by)),math.floor(max(ay,by))+1)}
                for k in list(runs):
                    if k not in keys:cells[k].append(runs.pop(k))
                for k in keys:
                    if k in runs:runs[k].append(b[:2])
                    else:runs[k]=[a[:2],b[:2]]
            for k,run in runs.items():cells[k].append(run)
    if not features or not cells:raise ValueError("No contour geometry")
    write(f"depth-{depth}.js",f"window.receiveMarineDepth({depth},"+dump({"type":"FeatureCollection","features":features})+");")
    keys=[];sizes=[]
    for (x,y),lines in sorted(cells.items()):
        key=f"{x}_{y}";keys.append(key)
        # Retain original coordinates. Cell-crossing segments are duplicated to prevent gaps.
        p=dump({"type":"MultiLineString","coordinates":lines})
        write(f"d2-{depth}-{key}.js",f"window.receiveDepthCell({depth},"+dump(key)+","+p+");")
        sizes.append(len(p))
    manifest[str(depth)]={"cells":keys,"features":len(features),"source":url}
    print("DEPTH",depth,"cells",len(keys),"max_bytes",max(sizes),"median_bytes",sorted(sizes)[len(sizes)//2],"features",len(features),flush=True)
write("index-v2.js","window.receiveDepthIndex("+dump(manifest)+");")
write("manifest.js","window.marineManifest="+dump(manifest)+";")
# Public OSM fishing features only; no catches, no user posts. Area centers are representative.
query='[out:json][timeout:45];area["ISO3166-1"="JP"]["admin_level"="2"]->.jp;(nwr["leisure"="fishing"](area.jp);nwr["fishing"="yes"]["name"](area.jp);nwr["sport"="fishing"]["name"](area.jp););out center;'
points=[];error=None
try:
    data=get("https://overpass-api.de/api/interpreter",urllib.parse.urlencode({"data":query}).encode(),65)
    for e in data.get("elements",[]):
        t=e.get("tags",{});p=e.get("center",e)
        if t.get("access") in ("private","no") or t.get("fishing")=="no":continue
        if not all(k in p for k in ("lat","lon")):continue
        if t.get("shop") or t.get("office") or t.get("club") or t.get("craft"):continue
        name=t.get("name:ja") or t.get("name") or "釣り場（名称未登録）"
        points.append({"name":name[:150],"lat":p["lat"],"lon":p["lon"],"url":f"https://www.openstreetmap.org/{e['type']}/{e['id']}","kind":"osm","note":"OSMの釣り関連タグ。代表点・釣り可否は現地確認。"})
    if not points:raise ValueError("No public fishing features")
except Exception as e:
    error=str(e);print("POINTS_ERROR",repr(e),flush=True)
write("points-v2.js","window.receiveFishingPoints("+dump({"points":points,"error":error})+");")
print("POINTS_COUNT",len(points),flush=True)
write("index.html","<!doctype html><meta charset=utf-8><title>Marine depth data</title><p>Source: Japan Coast Guard MSIL, via shiwaku/msil-api-geojson-get (2025-10-14). Fishing points: OpenStreetMap contributors, ODbL. Not for navigation.</p>")
