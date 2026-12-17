"""Reference landmarks only. Never certify a fishing location from shoreline proximity."""
import csv
import json
import re
from pathlib import Path


def reference_points(path=Path("archive-review.csv")):
    seen=set()
    checks=json.loads(Path('coastal-checks.json').read_text())
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["照合結果"]!="地形のみ" or row["分類"] not in ("海岸・浜","磯・岬"):
                continue
            hold=(float(row["駐車場概算m"] or 100)<=3
                    or re.search("禁止|不明|立入|駐車",row["名称"]))
            key=row["出典ID"]
            if not re.fullmatch("[a-f0-9]{10}",key) or key in seen:
                raise ValueError(key)
            seen.add(key)
            url=f"https://choka-archive.com/spot/{key}/"
            lat,lon=float(row["緯度"]),float(row["経度"])
            if not (20<=lat<=46 and 122<=lon<=154 and url==row["出典"]):
                raise ValueError(key)
            distance=float(row["水際概算m"] or 999)
            source="OSM水際"
            links=[url,row["地理院写真"],"https://www.openstreetmap.org/copyright"]
            if not 0<=distance<=40:
                check=checks.get(key,{})
                near=check.get("near",{})
                distance=near.get("coastline",{}).get("metres",999)
                if ((check.get('lat'),check.get('lon'))!=(lat,lon)
                        or near.get('incomplete') or not 0<=distance<=40
                        or near.get('building',{}).get('metres',999)<=2):
                    hold=True
                source="国土地理院ベクトルタイル提供実験の海岸線"
                links.append(f"https://maps.gsi.go.jp/vector/#16/{lat}/{lon}/")
            yield dict(unconfirmedWater=bool(hold),id="coast-"+key,kind="coastal",name=row["名称"],aliases=[],
                       lat=lat,lon=lon,prefecture=row["都道府県"],municipality=None,
                       status="unknown",coordinateStatus="pending",checkedAt=None,
                       coordinateBasis="出典座標。水際未確認。" if hold else "またいこうの地形代表点。"+source+"まで約"+str(distance)+"m。",
                       note=("水際未確認。位置は概略です。" if hold else "")+row["分類"]+"の参考位置。釣り・立入可否、アクセス、安全性は未確認。釣り座を示すものではありません。",
                       url=url,sources=links)


def recheck(cache):
    from gsi_water import tiles, download, measure, ThreadPoolExecutor
    with open("archive-review.csv",encoding="utf-8-sig") as f:
        rows={r[0]:(float(r[5]),float(r[4])) for r in csv.reader(f)
              if r[6]=="地形のみ" and float(r[8] or 999)>40}
    files={cache/key for x,y in rows.values() for key,*_ in tiles(x,y)}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(download,sorted(files)))
    checks={key:dict(lon=x,lat=y,near=measure(cache,x,y)) for key,(x,y) in rows.items()}
    print(len(rows),len(files),sum('incomplete' in r['near'] for r in checks.values()))
    Path('coastal-checks.json').write_text(json.dumps(checks,indent=1)+'\n')


if __name__=='__main__':
    import sys
    recheck(Path(sys.argv[1]))
