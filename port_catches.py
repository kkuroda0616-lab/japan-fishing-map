"""Local URL-only triage. Area name matches never certify individual piers."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import json
import re
import sys
import unicodedata

REGIONS = dict(tohoku='青森 岩手 宮城 秋田 山形 福島', kanto='茨城 千葉 東京 神奈川',
               chubu='新潟 富山 石川 福井 静岡 愛知 三重', kansai='三重 滋賀 京都 大阪 兵庫 和歌山',
               chugoku='鳥取 島根 岡山 広島 山口', shikoku='徳島 香川 愛媛 高知',
               kyushu='福岡 佐賀 長崎 熊本 大分 宮崎 鹿児島 沖縄')
# Verified mapping of distinct facilities to their parent port. Keep the original port point.
CONFIRMED = {
    'port-鹿島-140.7211876140001-35.93082532200003':'kashima-park',
    'port-新潟-139.22889749-38.00885780900006':'niigata-east-2',
    'port-直江津-138.25156927800003-37.207082885000034':'naoetsu-east-3',
}


def related(name,area):
    base=unicodedata.normalize('NFKC',name).split('(')[0]
    if not base:
        return False
    return any(part.startswith((base+'港',base+'漁港')) or part==base
               for part in re.split('[・、〜～/]',area))


def screen(directory):
    verified={p['id']:p for p in json.loads(Path('verified-spots.json').read_text())}
    groups=defaultdict(set)
    for path in sorted(Path(directory).glob('*.json')):
        group=re.sub(r'\d+$','',path.stem)
        if group.startswith('兵庫県'):
            group='兵庫県'
        for name,url in json.loads(path.read_text()):
            if not re.fullmatch(r'https://fishing.ne.jp/fishingpost/\d+',url):
                raise ValueError(url)
            groups[group].add((name,url))
    with open('port-review.csv',encoding='utf-8-sig') as f:
        public={i for r in list(csv.reader(f))[1:] for i in r[2].split()}
    with open('location-audit.csv',encoding='utf-8-sig') as f:
        ports=[r for r in csv.reader(f) if r[5]=='港湾代表点']
    log=Path(directory).parent/'report.log'
    responses={s.split()[0]:s.split()[1] for s in log.read_text().splitlines()} if log.exists() else {}
    counts=Counter()
    print('Unique report links',len({url for data in groups.values() for _,url in data}))
    with open('port-catches.csv','w',encoding='utf-8-sig',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['港湾ID','都道府県参考','港名','国交省掲載港と同名','照合範囲','照合対象URL数','結果','要確認の陸釣り記事URL','別登録の施設ID','管理者釣果URL','釣果日','記事の初回HTTP応答（URL順）'])
        for key,name,pref,*_ in ports:
            regions=[k for k,v in REGIONS.items() if pref[:-1] in v.split()]
            scope=groups[pref].union(*(groups[k] for k in regions))
            if not scope:
                raise ValueError(pref)
            urls=sorted({url for area,url in scope if related(name,area)})
            facility=verified.get(CONFIRMED.get(key),{})
            evidence=facility.get('catchEvidence',{})
            result='施設別登録' if evidence else '地名候補・未確認' if urls else '対象内一致なし'
            counts[result]+=1
            out.writerow([key,pref,name,int(key in public),'県別・地方' if groups[pref] else '地方のみ',
                          len({u for _,u in scope}),result,' '.join(urls),facility.get('id',''),
                          evidence.get('url',''),evidence.get('date',''),' '.join(responses.get(u,'未取得') for u in urls)])
    print(counts)


if __name__=='__main__':
    screen(sys.argv[1])
