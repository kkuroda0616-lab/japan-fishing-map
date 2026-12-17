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
# Public OSM fishing features; spatially bounded regional queries with alternate endpoints.
import concurrent.futures
regions=[("北海道",41,139,46,146),("東北",37,138,41,142),("関東・中部",34,136,37,142),("北陸・近畿",33,134,37,138),("中国・四国",32,130,36,135),("九州",29,128,34,132),("沖縄・離島",24,122,29,132)]
endpoints=["https://overpass.private.coffee/api/interpreter"]
def region_query(region):
    name,s,w,n,e=region
    bbox=f"({s},{w},{n},{e})"
    query=f'[out:json][timeout:30];(nwr["leisure"="fishing"]{bbox};nwr["fishing"="yes"]["name"]{bbox};nwr["sport"="fishing"]["name"]{bbox};);out center;'
    last=None
    for endpoint in endpoints:
        try:
            data=get(endpoint+"?"+urllib.parse.urlencode({"data":query}),timeout=40)
            if data.get("remark") or "elements" not in data:raise ValueError(str(data.get("remark","missing elements")))
            print("REGION",name,len(data["elements"]),flush=True)
            return name,data["elements"],None
        except Exception as exc:last=str(exc);print("REGION_RETRY",name,endpoint,last,flush=True)
    return name,[],last
points=[];errors=[];seen=set()
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    for name,items,err in pool.map(region_query,regions):
        if err:errors.append(name)
        for e in items:
            key=(e["type"],e["id"])
            if key in seen:continue
            seen.add(key);t=e.get("tags",{});p=e.get("center",e)
            if t.get("access") in ("private","no") or t.get("fishing")=="no":continue
            if not all(k in p for k in ("lat","lon")):continue
            if t.get("shop") or t.get("office") or t.get("club") or t.get("craft"):continue
            # Exclude indoor tackle venues and clubs; only retain explicitly tagged fishing places.
            name=t.get("name:ja") or t.get("name") or "釣り場（名称未登録）"
            points.append({"name":name[:150],"lat":p["lat"],"lon":p["lon"],"url":f"https://www.openstreetmap.org/{e['type']}/{e['id']}","kind":"osm","note":"OSMの釣り関連タグ。代表点・釣り可否は現地確認。"})
error="取得できない地域："+ "、".join(errors) if errors else None
# Separate port locations from documented fishing spots, using existing MSIL export.
try:
    pd=get(base+"ports.geojson")
    print("PORT_SCHEMA",str(pd["features"][0])[:1500],flush=True)
    seenports=set();num=0
    for f in pd["features"]:
        g=f.get("geometry") or {};t=f.get("properties") or {}
        if g.get("type")!="Point":continue
        name=next((str(t[k]).strip() for k in ("漁港名","港湾名","港名","名称","name","Name","NAME","PortName","port_name","name_ja","Name_JP") if t.get(k)),None)
        if not name:continue
        lon,lat=g["coordinates"][:2]
        if not (24<=lat<=46 and 122<=lon<=146):continue
        k=(name,round(lat,5),round(lon,5))
        if k in seenports:continue
        seenports.add(k)
        points.append({"name":name,"lat":lat,"lon":lon,"url":"https://www.msil.go.jp/","kind":"portcandidate","note":"海しる由来の港の代表地点（2025年取得）。釣り可能か未確認。釣り場ピンとは区別。"})
        num+=1
    print("PORT_CANDIDATES",num,flush=True)
except Exception as e:print("PORT_ERROR",repr(e),flush=True)
# Licensed fishing-facility importer; keep source failures explicit.
try:
    from collect_fishing_facilities import collect
    fixed=json.loads(pathlib.Path("index.html").read_text(encoding="utf-8").split("const spots=",1)[1].split("; const $",1)[0])
    added,report=collect(fixed+points)
    points.extend(added)
    print("FACILITY_IMPORT",dump(report),flush=True)
except Exception as exc:
    print("FACILITY_IMPORT_FAILED",repr(exc),flush=True)
    error=(error+" / " if error else "")+"追加釣り施設の取得失敗"
if not points:raise RuntimeError("No locations retrieved; keeping last deployed data")
print("OSM_COUNT",sum(p["kind"]=="osm" for p in points),flush=True)
write("points-v2.js","window.receiveFishingPoints("+dump({"points":points,"error":error})+");")
print("POINTS_COUNT",len(points),flush=True)
write("index.html","<!doctype html><meta charset=utf-8><title>Marine depth data</title><p>Source: Japan Coast Guard MSIL, via shiwaku/msil-api-geojson-get (2025-10-14). Fishing points: OpenStreetMap contributors, ODbL. Not for navigation.</p>")
