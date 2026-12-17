"""Screen pending records against GSI experimental vector tiles. No fishing rights inferred."""
import csv
import json
import math
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = 'https://cyberjapandata.gsi.go.jp/xyz/experimental_bvmap/16/'


def xy(lon, lat):
    return (lon+180)/360*65536, (1-math.asinh(math.tan(math.radians(lat)))/math.pi)*32768


def tiles(lon, lat):
    x,y = xy(lon, lat)
    scale = 40075016.69*math.cos(math.radians(lat))/65536
    margin = 41/scale
    for i in range(int(x-margin),int(x+margin)+1):
        for j in range(int(y-margin),int(y+margin)+1):
            yield f'{i}/{j}.pbf', (x-i,1-y+j),scale


def download(path):
    if path.exists():
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    for delay in (1,3):
        try:
            with urllib.request.urlopen(BASE+path.parent.name+'/'+path.name,timeout=12) as f:
                data=f.read()
            if data and data[:1]!=b'<':
                path.write_bytes(data)
                break
        except OSError:
            time.sleep(delay)
    time.sleep(.25)


def measure(cache,lon,lat):
    import mapbox_vector_tile
    from shapely.geometry import shape,Point
    nearest={}
    for key,center,scale in tiles(lon,lat):
        path=cache/key
        if not path.is_file():
            return {'incomplete':True}
        data=mapbox_vector_tile.decode(path.read_bytes())
        for layer in ('waterarea','river','coastline','building'):
            if layer not in data:
                continue
            extent=data[layer]['extent']
            p=Point(center[0]*extent,center[1]*extent)
            for feature in data[layer]['features']:
                geometry=shape(feature['geometry'])
                distance=geometry.distance(p)*scale/extent
                if distance<=40 and distance<nearest.get(layer,{}).get('metres',41):
                    nearest[layer]=dict(metres=round(distance,2),tile=BASE+key)
    return nearest


def main(source, directory):
    cache=Path(directory)
    snapshot=Path("gsi-screen.json")
    previous=json.loads(snapshot.read_text()) if snapshot.exists() else {}
    with open(source,encoding='utf-8-sig') as f:
        points={r[0]:(float(r[4]),float(r[3])) for r in csv.reader(f)
                if r[0] in previous or r[5] in ('水際未照合','地理院確認保留','建物要確認')}
    files={cache/key for lon,lat in points.values() for key,*_ in tiles(lon,lat)}
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(download,sorted(files)))
    result={k:dict(lon=x,lat=y,near=measure(cache,x,y)) for k,(x,y) in points.items()}
    print(len(points),'rows',len(files),'tiles',sum('incomplete' in r['near'] for r in result.values()),'incomplete')
    Path('gsi-screen.json').write_text(json.dumps(result,indent=1)+'\n')


if __name__=='__main__':
    main(*sys.argv[1:])
