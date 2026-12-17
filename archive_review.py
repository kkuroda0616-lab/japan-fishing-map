"""Offline review of ODbL places from https://choka-archive.com/spots.json."""
import csv
import json
import sys
import re
from collections import defaultdict, Counter
from pathlib import Path
from collect_fishing_facilities import BASE, metres, norm


def prepare(snapshot, ways, evidence, cache):
    from screen_japan import spatial
    rows = [dict(id=k, name=n, lat=y, lon=x, kind=t, pref=p)
            for k,n,y,x,t,p in json.loads(Path(snapshot).read_text())]
    if len({p['id'] for p in rows}) != len(rows) or len({p['pref'] for p in rows}) != 47:
        raise ValueError('Duplicate IDs or incomplete prefecture coverage')
    spatial(rows, ways, evidence)
    Path(cache).write_text(json.dumps(rows, ensure_ascii=False))


def review(cache, build):
    grid = defaultdict(list)
    linked = {}
    def add(row):
        grid[int(row['lon']*40), int(row['lat']*40)].append(row)
        for url in row.get('sources', []):
            if url.startswith(BASE+'/spot/'):
                linked[url] = row['id']
    existing = json.loads(Path(build).read_text())['rows']
    active = {p['id'] for p in existing}
    for p in existing:
        add(p)
    with open('location-audit.csv', encoding='utf-8-sig') as f:
        for r in list(csv.reader(f))[1:]:
            if r[0] not in active:
                add(dict(id=r[0], name=r[1], lat=float(r[3]), lon=float(r[4])))
    counts = Counter()
    with open('archive-review.csv','w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f,lineterminator='\n')
        writer.writerow(['出典ID','都道府県','名称','分類','緯度','経度','照合結果','照合先','水際概算m','構造物概算m','駐車場概算m','出典','地理院写真','OSM参照way'])
        for p in json.loads(Path(cache).read_text()):
            x,y = p['lon'],p['lat']
            a,b = int(x*40),int(y*40)
            url = BASE+'/spot/'+p['id']+'/'
            matches = []
            for i in range(a-1,a+2):
                for j in range(b-1,b+2):
                    for q in grid[i,j]:
                        dist = metres(p,q)
                        if dist<60 or (dist<1500 and norm(p['name']) in
                                      {norm(t) for t in [q['name'],*q.get('aliases',[])]}):
                            matches.append(q['id'])
            if url in linked:
                state = '既存出典'
                matches = [linked[url]]
            elif matches:
                state = '重複要照合'
            elif p['kind']=='釣り施設':
                if '名称不明' in p['name']:
                    state = '名称不明'
                elif re.search('船|ぶね|丸$|川魚料理|アングル本店', p['name']):
                    state = '船・店舗等の疑い'
                else:
                    state = '施設要調査'
            else:
                state = '地形のみ'
            counts[state]+=1
            near=p['near']
            fields=[p['id'],p['pref'],p['name'],p['kind'],y,x,state,' '.join(matches),
                    *[near.get(k,{}).get('metres','') for k in ('water','structure','parking')],
                    url,f'https://maps.gsi.go.jp/#17/{y}/{x}/&base=seamlessphoto&ls=seamlessphoto',
                    ' '.join(str(v['way']) for v in near.values())]
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in fields])
            add(dict(p,id=url))
    print(counts)


if __name__=='__main__':
    if len(sys.argv)==6:
        prepare(*sys.argv[1:5])
    review(*sys.argv[-2:])
