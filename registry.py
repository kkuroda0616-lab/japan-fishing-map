"""Build a searchable source ledger, independent of the verified spot count."""
import csv
from pathlib import Path


def read_rows(name):
    with Path(name).open(encoding='utf-8-sig') as f:
        yield from list(csv.reader(f))[1:]


# Reviewed against GSI imagery. Keep the pond instead of the facility
# marker at Futomi, and the named weir at Hiromi. Neither is verified.
NODE='https://www.openstreetmap.org/node/'
MERGES={NODE+'1420732019': NODE+'9591175154', NODE+'989866832': NODE+'667229385'}


def consolidate(points):
    by_id={p['id']:p for p in points}
    for old,new in MERGES.items():
        source,target=by_id[old],by_id[new]
        for p in (source,target):
            if (p['kind'],p['coordinateStatus'],p['status'])!=('osm','pending','unknown'):
                raise ValueError('Review changed facility before merging '+p['id'])
        target['aliases']=list(dict.fromkeys(target['aliases']+[source['name']]+source['aliases']))
        target['sources']=list(dict.fromkeys(target['sources']+source['sources']))
    return [p for p in points if p['id'] not in MERGES]


def ledger(points):
    by_id={p['id']:p for p in points}
    records=[]
    closed={r[0] for r in read_rows('location-audit.csv') if r[5]=='閉場'}
    for r in read_rows('archive-review.csv'):
        key,pref,name,kind,y,x,state,match=r[:8]
        target='coast-'+key if state=='地形のみ' else match if state=='既存出典' else ''
        if state=='重複要照合' and match and set(match.split())<=closed:
            state='閉場'
        if target.startswith('coast-') and by_id[target].get('unconfirmedWater'):
            state='水際未確認'
        records.append([key,name,pref,kind,state,float(y),float(x),r[11],target])
    for r in read_rows('location-audit.csv'):
        key,name,pref,y,x,state,match=r[:7]
        target=match if state=='審査済み統合' else key if key in by_id or key in MERGES else ''
        point=by_id.get(target,{})
        if point.get('kind')=='shop':
            state='店舗'
        elif state=='pending':
            state='既存地点・座標保留' if key.startswith('fixed-') else '確認保留ピン'
        elif state=='verified':
            state='座標確認済み'
        records.append([key,name,pref or point.get('prefecture') or '', '港湾' if state=='港湾代表点' else '地点調査',state,float(y),float(x),r[10],target])
    if len(records)!=len({r[0] for r in records}):
        raise ValueError('Duplicate ledger ID')
    for row in records:
        if row[8] in MERGES or (row[4]=='重複要照合' and row[0]=='overture-f8d49f98-d37f-4d7e-9ce7-62783035b34f'):
            row[8]=MERGES[row[8] or NODE+'1420732019']
            row[4]='統合済み・確認保留'
        if not row[7].startswith('https://') or row[8] and row[8] not in by_id:
            raise ValueError(row)
    # Resolving a linked record must retain the actual facility restrictions.
    return records,{r[8]:by_id[r[8]] for r in records if r[8] and
                    (by_id[r[8]]['coordinateStatus']=='verified' or r[8] in MERGES.values())}
