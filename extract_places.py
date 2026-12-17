"""Stream Overture Places parquet. Keep fishing references, never personal contacts."""
import json
import sys
import pyarrow.compute as pc
import pyarrow.parquet as pq
from shapely import from_wkb

regex = '釣|[つツ][りリ]|フィッシング|[まマ][すス]池|トラウト|Fishing|fishing'
with open(sys.argv[1],'w') as out:
    for path in sys.argv[2:]:
        for b in pq.ParquetFile(path).iter_batches(columns=['id','names.primary','geometry','sources','confidence','operating_status','taxonomy.primary','basic_category','websites','addresses']):
            name = b.column('names').field('primary')
            cat = b.column('taxonomy').field('primary')
            hits = pc.or_(pc.fill_null(pc.match_substring_regex(name,regex),False),
                          pc.fill_null(pc.match_substring(cat,'fish'),False))
            for r in b.filter(hits).to_pylist():
                g=from_wkb(r.pop('geometry'))
                if not 122<g.x<154 or not 20<g.y<46:continue
                a=next((v for v in r.pop('addresses') or [] if v.get('country')=='JP'),{})
                r.update(lat=g.y,lon=g.x,city=a.get('locality'),jp=bool(a))
                print(json.dumps(r,ensure_ascii=False),file=out)
