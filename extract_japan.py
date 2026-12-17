"""Collect OSM evidence only. Run with osmium and a Geofabrik Japan PBF."""
import json
import re
import sys

import osmium

pbf, output = sys.argv[1:]
tags = [('man_made', t) for t in ('pier','breakwater','groyne','quay','embankment')]
tags += [('natural','coastline'),('natural','water'),('waterway','river'),('amenity','parking')]
types = {v for k,v in tags}
pattern = re.compile(r'釣[り堀場台池桟公]|[つツ][りリ][ぼ堀場池公桟]|魚釣|フィッシング|管理釣|[まマ][すス]釣|fishing', re.I)
with open(output, 'w') as out:
    for obj in osmium.FileProcessor(pbf).with_filter(osmium.filter.KeyFilter('name','name:ja','leisure','man_made','natural','waterway','amenity','fishing')):
        t = obj.tags
        name = t.get('name:ja') or t.get('name','')
        hit = bool(pattern.search(name) or t.get('leisure')=='fishing' or t.get('fishing') in ('yes','no'))
        kind = t.get('man_made') or t.get('natural') or t.get('waterway') or t.get('amenity')
        if not hit and not (obj.is_way() and kind in types): continue
        row = [obj.type_str(),obj.id,name,kind,dict(t) if hit else None]
        if obj.is_node():row.append([obj.location.lon,obj.location.lat])
        elif obj.is_way():row.append([n.ref for n in obj.nodes])
        else:row.append([])
        print(json.dumps(row,ensure_ascii=False,separators=(',',':')),file=out)
