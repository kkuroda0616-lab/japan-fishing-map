import json, pathlib, urllib.request, math
out=pathlib.Path("public");out.mkdir(exist_ok=True)
base="https://raw.githubusercontent.com/shiwaku/msil-api-geojson-get/main/geojson_20251014/"
manifest={}
for depth in (20,50,100):
    url=base+f"depth_contour_{depth}m.geojson"
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"JapanFishingMap/1.0"}),timeout=45) as r: raw=r.read(80_000_001)
        if len(raw)>80_000_000: raise ValueError("source too large")
        data=json.loads(raw)
        features=[]
        for f in data["features"]:
            g=f.get("geometry") or {}
            if g.get("type") not in ("LineString","MultiLineString"): continue
            features.append({"type":"Feature","geometry":g,"properties":{"depth":depth}})
        if not features: raise ValueError("no line geometry")
        obj={"type":"FeatureCollection","features":features}
        payload=json.dumps(obj,ensure_ascii=False,separators=(",",":"))
        (out/f"depth-{depth}.js").write_text(f"window.receiveMarineDepth({depth},"+payload+");",encoding="utf-8")
        manifest[str(depth)]={"features":len(features),"bytes":len(payload),"source":url}
        print("VERIFIED",depth,len(features),len(payload),str(data["features"][0].get("properties"))[:400],flush=True)
    except Exception as e:
        manifest[str(depth)]={"error":str(e)};print("ERROR",depth,repr(e),flush=True)
(out/"index.html").write_text("<!doctype html><meta charset=utf-8><title>Marine depth data</title><p>Source: Japan Coast Guard MSIL, via shiwaku/msil-api-geojson-get (2025-10-14). Not for navigation.</p>",encoding="utf-8")
(out/"manifest.js").write_text("window.marineManifest="+json.dumps(manifest)+";",encoding="utf-8")
print("MANIFEST",json.dumps(manifest),flush=True)
if "features" not in manifest["20"]: raise RuntimeError("No verified 20m contours")
