"""National review queue. Does not modify verified data or certify fishing rights."""
import collections
import json
import re
import sys
from pathlib import Path

import shapely as geo
from collect_fishing_facilities import norm, metres

PLACE = re.compile(r'(釣り?|つり|ツリ|づり|ヅリ)(堀|ぼり|ボリ|場|池|公園|施設|センター|広場|桟橋|デッキ|ランド|パーク|体験|護岸|海岸)|フィッシング(パーク|センター|ランド|フィールド|エリア|スポット|ガーデン|リゾート|ビレッジ)|[マま]す[釣つ]|海上釣|魚釣り|渓流釣|トラウト(エリア|ガーデン)|管理釣')
EXCLUDE = re.compile('船|舟|丸$|渡し|渡し場|艇|ボート|釣具|釣り具|つり具|エサ店|ガイド|釣宿|ショップ|事務所|駐車|トイレ|売店|受付|バス停|閉鎖|禁止|廃止|飲食|居酒屋|料理|食堂|用品|本部|協会|組合|釣り橋|つり橋|釣橋|練習場|キャンプ|観光案内')
BLOCK = re.compile('store|restaurant|hotel|charter|rental|shopping|service|cafe|bar$|bus_stop|parking')
STRUCTURE = {'pier','breakwater','groyne','quay','embankment'}


def eligible(name, category, tags):
    if not name or EXCLUDE.search(name) or BLOCK.search(category):
        return False
    if any(k in tags for k in ('shop','building','office','public_transport','highway','disused','abandoned')):
        return False
    if tags.get('access') in ('private','no') or tags.get('fishing')=='no':
        return False
    return category=='fishing_area' or bool(PLACE.search(name)) or tags.get('leisure')=='fishing'


def keyset(row):
    return {norm(n).replace('釣り','釣') for n in [row['name'],*row.get('aliases',[])] if n}


def conflicts(row, prior):
    keys = keyset(row)
    for p in prior:
        d = metres(row,p)
        if d < 60 or (d < 1500 and keys & keyset(p)):
            yield p['id']


def inputs(places, evidence, ways):
    for r in map(json.loads,open(places)):
        name = r['names']['primary']
        cat = (r['taxonomy'] or {}).get('primary') or ''
        if not eligible(name,cat,{}) or r['operating_status'] not in (None,'open'):
            continue
        if not all(s['license'] in ('Apache-2.0','CDLA-Permissive-2.0','CC0-1.0') for s in r['sources']):
            continue
        yield dict(id='overture-'+r['id'],name=name,lat=r['lat'],lon=r['lon'],category=cat,
                   url='https://explore.overturemaps.org/?id='+r['id'],
                   providers=sorted({s['dataset'] for s in r['sources']}))
    targets = {}
    for typ,i,name,kind,t,coords in map(json.loads,open(evidence)):
        if not t or typ=='r' or not eligible(name,kind or '',t):
            continue
        url='https://www.openstreetmap.org/'+('node' if typ=='n' else 'way')+'/'+str(i)
        row=dict(id=url,name=name,category=kind,url=url,providers=['OSM'])
        if typ=='w':
            targets[i]=row
        else:
            yield dict(row,lon=coords[0],lat=coords[1])
    for line in open(ways):
        i,wkb=line.split()
        if int(i) in targets:
            p=geo.from_wkb(wkb).interpolate(.5,normalized=True)
            yield dict(targets[int(i)],lon=p.x,lat=p.y,representative='way midpoint')


def spatial(rows, ways, evidence):
    types={}
    for typ,i,name,kind,t,_ in map(json.loads,open(evidence)):
        if typ=='w' and kind in STRUCTURE|{'coastline','water','river','parking'}:
            types[i]=kind
    print('geometry',collections.Counter(types.values()),flush=True)
    ids=[]
    lines=[]
    for line in open(ways):
        i,wkb=line.split()
        if int(i) in types:
            ids.append(int(i))
            lines.append(wkb)
    geometries=geo.from_wkb(lines)
    del lines
    tree=geo.STRtree(geometries)
    for r in rows:
        p=geo.Point(r['lon'],r['lat'])
        near={}
        for j in tree.query(p,predicate='dwithin',distance=.002):
            i=ids[j]
            kind=types[i]
            g=geometries[j]
            d=metres(r,dict(zip(('lon','lat'),g.interpolate(g.project(p)).coords[0])))
            key='structure' if kind in STRUCTURE else 'water'
            if kind=='parking':
                key='parking'
                if g.is_ring and geo.Polygon(g).covers(p):
                    d=0
            if d<=120 and d<near.get(key,{}).get('metres',121):
                near[key]=dict(way=i,kind=kind,metres=round(d,1))
        r['near']=near


def main(evidence, ways, places, boundaries, baseline, dest):
    prior=json.loads(Path(baseline).read_text())['rows']
    known={s for p in prior for s in [p['id'],*p['sources']]}
    regions=json.loads(Path(boundaries).read_text())['features']
    polygons=[geo.geometry.shape(f['geometry']) for f in regions]
    tree=geo.STRtree(polygons)
    fresh=[]
    counts=collections.Counter()
    for r in inputs(places,evidence,ways):
        source=r['providers'][0] if r['providers']==['OSM'] else 'Overture'
        counts[source]+=1
        if r['id'] in known:
            counts['existing']+=1
            continue
        pt=geo.Point(r['lon'],r['lat'])
        idx=tree.nearest(pt)
        if pt.distance(polygons[idx])>.025:
            counts['outside']+=1
            continue
        r['regionHint']=regions[idx]['properties']['nam_ja']
        known.add(r['id'])
        fresh.append(r)
    spatial(prior+fresh,ways,evidence)
    for r in fresh:
        r['possibleMatches']=list(conflicts(r,prior))
        prior.append(r)
    Path(dest).write_text(json.dumps(prior,ensure_ascii=False))
    print(counts,'new',len(fresh),'regions',len({r['regionHint'] for r in fresh}))


if __name__=='__main__':
    main(*sys.argv[1:])
