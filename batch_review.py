"""Write a review ledger and optional pins. Never promote a row by proximity."""
import csv
import json
from pathlib import Path
import re
import sys
from collections import Counter
from collect_fishing_facilities import norm

GENERIC = re.compile('^(海釣り?公園|釣りデッキ|釣堀センター|釣り桟橋|市民釣り堀場|フィッシング ?[(]Fishing[)])$')
HOLD = re.compile('まつり広場|等々力緑地.*釣り池|中津川マス釣場|漁港$|エサ|えさ|潜水|釣り具|吉羽園|南港魚釣り|釣りスポット|野球場|展望台|カッパ|若洲|大黒ふ頭|鹿島港|新潟東港|南港釣り|柏崎港|桐が作園|釣り橋|平磯|尼崎市|本牧|市原市海釣|フィッシングセンターおおば')


def decision(row, gsi=None):
    if row['possibleMatches']:
        return '重複要照合'
    near = row['near']
    if near.get('parking',{}).get('metres',100)<=3:
        return '駐車場要確認'
    if not any(near.get(k,{}).get('metres',100)<=40 for k in ('water','structure')):
        if not gsi or (row['lon'], row['lat']) != (gsi['lon'], gsi['lat']):
            return '水際未照合'
        evidence = gsi['near']
        if evidence.get('incomplete') or not any(
                evidence.get(k, {}).get('metres', 100) <= 40 for k in ('waterarea','river','coastline')):
            return '水際未照合'
        if evidence.get('building', {}).get('metres', 100) <= 2:
            return '建物要確認'
    else:
        gsi = None
    name = norm(row['name'])
    if (row.get('representative') or len(name)<5 or GENERIC.search(name)
            or HOLD.search(row['name']) or HOLD.search(name) or not re.search('釣|づり|フィッシング|トラウト|へら鮒',name)):
        return '名称・形状要確認'
    return '地理院確認保留' if gsi else '確認保留ピン'


def pin(r):
    links=[r['url']]+['https://www.openstreetmap.org/way/'+str(v['way'])
                      for k,v in r['near'].items() if k!='parking']
    return dict(id=r['id'],name=r['name'],kind='facility',url=r['url'],
                sources=list(dict.fromkeys(links)),aliases=[],lat=r['lat'],lon=r['lon'],
                coordinateBasis='施設の出典座標。OSM水際・構造物との近接のみ機械照合。釣り座は未確定。',
                coordinateStatus='pending',status='unknown',checkedAt=None,
                note='確認保留。営業・釣り可否・立入範囲は未確認。出典 '+', '.join(r['providers']))


def main(path):
    data=json.loads(Path(path).read_text())
    reviews=json.loads(Path('verified-spots.json').read_text())
    used={s:r['id'] for r in reviews for s in r.get('replaces',[])}
    closed={s for r in json.loads(Path("closed-facilities.json").read_text()) for s in r["ids"]}
    screen=json.loads(Path('gsi-screen.json').read_text())
    decisions=Counter()
    pins=[]
    fresh=[r for r in data if 'possibleMatches' in r]
    with open('location-audit.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['ID','名称','都道府県参考値','緯度','経度','状態','既存ID・照合先','水際概算m','構造物概算m','駐車場概算m','出典','地理院写真','OSM参照way','提供元'])
        for r in data:
            result=r.get('coordinateStatus')
            matches=r.get('possibleMatches',[])
            if r['id'] in closed:
                result='閉場'
            elif r['id'] in used:
                result='審査済み統合'
                matches=[used[r['id']]]
            elif 'possibleMatches' in r:
                result=decision(r, screen.get(r['id']))
                if result=='確認保留ピン':
                    pins.append(pin(r))
                elif result=='地理院確認保留':
                    item=pin(r)
                    near=screen[r['id']]['near']
                    water=min((near[k] for k in ('waterarea','river','coastline') if k in near),
                              key=lambda f:f['metres'])
                    item['sources'].append(f"https://maps.gsi.go.jp/vector/#16/{r['lat']}/{r['lon']}/")
                    item['coordinateBasis']='施設の出典座標。国土地理院ベクトルタイル提供実験の水域・河川・海岸線まで約%d m。釣り座は未確定。' % round(water['metres'])
                    item['note']+=' ／水際照合は国土地理院ベクトルタイル提供実験を加工。'
                    pins.append(item)
                decisions[result]+=1
            elif r['kind']=='portcandidate':
                result='港湾代表点'
            near=r['near']
            fields=[r['id'],r['name'],r.get('regionHint') or r.get('prefecture'),r['lat'],r['lon'],
                    result,' '.join(matches),*[near.get(k,{}).get('metres') for k in ('water','structure','parking')],
                    r['url'],f"https://maps.gsi.go.jp/#17/{r['lat']}/{r['lon']}/&base=seamlessphoto&ls=seamlessphoto",
                    ' '.join(str(v['way']) for v in near.values()),' '.join(r.get('providers',[]))]
            w.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in fields])
    print(len(fresh),decisions)
    Path('batch-pending.json').write_text(json.dumps(pins,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    main(sys.argv[1])
