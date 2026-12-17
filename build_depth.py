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
import sys,zipfile
manifest={}
ten_only="--ten-only" in sys.argv
# Optional reviewed WGS84 marine contour export. No interpolated lines.
ten_file=pathlib.Path("marine-10.json")
if ten_only and not ten_file.is_file():
    raise RuntimeError("Missing reviewed input")
if not ten_file.exists() and pathlib.Path("coastal-cells.zip").exists():
    with zipfile.ZipFile("coastal-cells.zip") as bundle:
        meta=json.loads(bundle.read("index.json"))
        for key in meta["cells"]:
            if key.count("_")!=1 or not key.replace("_","").isdigit():
                raise ValueError(key)
            name=f"d2-10-{key}.js"
            write(name,bundle.read(name).decode())
        manifest["10"]=meta
        print("DEPTH 10",len(meta["cells"]),meta["features"],flush=True)
for depth in ([10] if ten_file.is_file() else [])+([] if ten_only else [20,50,100]):
    url=base+f"depth_contour_{depth}m.geojson"
    if depth==10:
        data=json.loads(ten_file.read_text(encoding="utf-8"))
        url=data["source"]
        if not (url.startswith("https://") and data["sourceLabel"] and data["surveyYear"]
                and data["redistributionAllowed"] is True and data["licenseUrl"].startswith("https://")):
            raise ValueError("Missing marine source metadata")
        for feature in data["features"]:
            props=feature["properties"]
            if props.get("depth")!=10 or props.get("type")!="marine_contour":
                raise ValueError("Expected a marine 10 m contour")
    else:
        data=get(url)
    features=[]; cells=collections.defaultdict(list)
    for f in data["features"]:
        g=f.get("geometry") or {}
        if g.get("type") not in ("LineString","MultiLineString"):continue
        features.append({"type":"Feature","geometry":g,"properties":{"depth":depth}})
        lines=[g["coordinates"]] if g["type"]=="LineString" else g["coordinates"]
        for line in lines:
            runs={}
            for a,b in zip(line,line[1:]):
                ax,ay=a[:2];bx,by=b[:2]
                if depth==10 and not all(120<=x<=155 and 19<=y<=47 for x,y in [(ax,ay),(bx,by)]):
                    raise ValueError("Invalid coastal coordinates")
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
    if depth==10:
        manifest["10"].update({k:data[k] for k in ("sourceLabel","surveyYear","licenseUrl")})
    print("DEPTH",depth,"cells",len(keys),"max_bytes",max(sizes),"median_bytes",sorted(sizes)[len(sizes)//2],"features",len(features),flush=True)
write("index-v2.js","window.receiveDepthIndex("+dump(manifest)+");")
write("manifest.js","window.marineManifest="+dump(manifest)+";")
if ten_only:sys.exit(0)
# Public OSM fishing features; spatially bounded regional queries with alternate endpoints.
import concurrent.futures
import re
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
snapshot=pathlib.Path("survey-candidates.json")
use_snapshot=snapshot.exists() and "--refresh" not in sys.argv
if use_snapshot:
    points=json.loads(snapshot.read_text(encoding="utf-8"))
    batch=pathlib.Path("batch-pending.json")
    if batch.exists() and "--baseline" not in sys.argv:
        pending=json.loads(batch.read_text(encoding="utf-8"))
        for row in pending:
            if (row.get("coordinateStatus")!="pending" or row.get("status")!="unknown"
                    or row.get("kind")!="facility" or row.get("checkedAt") is not None):
                raise ValueError("Batch imports may only add pending facilities")
        points.extend(pending)
    for license_name in ("Apache-2.0.txt","NOTICE.txt","CDLA-Permissive-2.0.txt"):
        write(license_name,(pathlib.Path("licenses")/license_name).read_text(encoding="utf-8"))
    error=None
else:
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
                points.append({"name":name[:150],"lat":p["lat"],"lon":p["lon"],"url":f"https://www.openstreetmap.org/{e['type']}/{e['id']}","kind":"osm","aliases":t.get("alt_name","").split(";") if t.get("alt_name") else [],"note":"OSMの釣り関連タグ。代表点・釣り可否は現地確認。"})
    error="取得できない地域："+ "、".join(errors) if errors else None
# Separate port locations from documented fishing spots, using existing MSIL export.
try:
    pd=get(base+"ports.geojson")
    print("PORT_RAW",len(pd["features"]),flush=True)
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
        address=str(t.get("所在地") or "")
        prefecture=re.match(r"北海道|東京都|京都府|大阪府|.{2,3}?県",address)
        points.append({"prefecture":prefecture[0] if prefecture else None,
                       "address":address,"sourceYear":t.get("データ年度"),
                       "sources":[base+"ports.geojson","https://www.msil.go.jp/"],
                       "name":name,"lat":lat,"lon":lon,"url":"https://www.msil.go.jp/","kind":"portcandidate","note":"海しる由来の港の代表地点（2025年取得）。釣り可能か未確認。釣り場ピンとは区別。"})
        num+=1
    print("PORT_CANDIDATES",num,flush=True)
    if not num:raise ValueError("Missing port data")
except Exception as e:
    raise RuntimeError("Port data unavailable") from e
# Licensed fishing-facility importer; keep source failures explicit.
if not use_snapshot:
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
from collect_fishing_facilities import norm, metres
fixed=json.loads(pathlib.Path("index.html").read_text(encoding="utf-8").split("const spots=",1)[1].split("; const $",1)[0])
def names(row):
    return {norm(n) for n in [row["name"],*row.get("aliases",[])] if n}

def nearby_match(a,b):
    # Flag ambiguous matches for review. Never collapse different piers by proximity.
    if not names(a).intersection(names(b)) or metres(a,b)>200:
        return False
    return not (a.get("structureId") and b.get("structureId") and a["structureId"]!=b["structureId"])

grid=collections.defaultdict(list)
review=[]
for i,row in enumerate(fixed+points):
    port=row["kind"]=="portcandidate"
    row.setdefault("id",f"fixed-{i}" if i<len(fixed) else
                   f'port-{row["name"]}-{row["lon"]}-{row["lat"]}' if port else row["url"])
    row.setdefault("sources",list(dict.fromkeys(filter(None,[row["url"],row.get("anglers")]))))
    row.setdefault("aliases",[])
    row.setdefault("prefecture",None)
    row.setdefault("municipality",None)
    row.setdefault("checkedAt",None)
    row.setdefault("coordinateBasis","港湾代表点" if port else row["note"] if i>=len(fixed) else "既存登録座標")
    row.setdefault("coordinateStatus","pending")
# Optional curator file, separate from the generated review queue.
from reviewed import integrate, exclude_closed
reviews=pathlib.Path("verified-spots.json")
if reviews.exists():
    points=integrate(fixed,points,json.loads(reviews.read_text(encoding="utf-8")))
points=exclude_closed(points,json.loads(pathlib.Path("closed-facilities.json").read_text(encoding="utf-8")))
if "--baseline" not in sys.argv:
    if use_snapshot:
        from registry import consolidate
        points=consolidate(points)
    from coastal import reference_points
    points.extend(reference_points())
    from port_catches import CONFIRMED
    facilities={p['id']:p for p in points if p['coordinateStatus']=='verified'}
    for point in points:
        if point['kind']=='portcandidate' and point['id'] in CONFIRMED:
            point['fishingFacility']=facilities[CONFIRMED[point['id']]]
if "--baseline" not in sys.argv and use_snapshot:
    from registry import ledger
    write("ledger.js","window.receiveLedger("+dump(ledger(fixed+points))+");")
for row in fixed+points:
    x,y=math.floor(row["lon"]*100),math.floor(row["lat"]*100)
    for dx in (-1,0,1):
        for dy in (-1,0,1):
            for other in grid.get((x+dx,y+dy),[]):
                if nearby_match(row,other):
                    review.append([row["id"],other["id"]])
    grid[x,y].append(row)
print("REVIEW_PAIRS",len(review),flush=True)
pathlib.Path("location-review.json").write_text(dump({"rows":fixed+points,"pairs":review}),encoding="utf-8")
tiles=collections.defaultdict(list)
for row in points:
    tiles[f'{math.floor(row["lon"])}_{math.floor(row["lat"])}'].append(row)
for key,rows in tiles.items():
    write(f"points-{key}.js","window.receivePointCell("+dump(key)+","+dump(rows)+");")
verified=[row for row in points if row["coordinateStatus"]=="verified"]
write("verified-search.js","window.receiveVerifiedSearch("+dump(verified)+");")
write("point-index.js","window.receivePointIndex("+dump({"cells":sorted(tiles),"error":error,"verified":len(verified)})+");")
print("OSM_COUNT",sum(p["kind"]=="osm" for p in points),flush=True)
write("points-v2.js","window.receiveFishingPoints("+dump({"points":points,"error":error})+");")
print("POINTS_COUNT",len(points),flush=True)
write("index.html","<!doctype html><meta charset=utf-8><title>Marine depth data</title><p>Source: Japan Coast Guard MSIL, via shiwaku/msil-api-geojson-get (2025-10-14). Fishing points: OpenStreetMap contributors, ODbL. Fishing candidates: OpenStreetMap contributors (ODbL) via Overpass and choka-archive.com. 10m: <a href='https://www.biodic.go.jp/shapedata/kg.html'>環境省 第5回海辺調査（加工）</a> 1997–2001. Not for navigation.</p>")
