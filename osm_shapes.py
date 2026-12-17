"""Second pass: geometry for the selected ways. Skip incomplete extracts."""
import json
import sys
import osmium

pbf, evidence, dest = sys.argv[1:]
with open(evidence) as f:
    ids = [int(s.split(',',2)[1]) for s in f if s.startswith('["w",')]
ways = osmium.FileProcessor(pbf).with_locations().with_filter(
    osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(ids))
factory = osmium.geom.WKBFactory()
missing = 0
with open(dest,'w') as out:
    for way in ways:
        try:
            wkb = factory.create_linestring(way)
        except (RuntimeError,osmium.InvalidLocationError):
            missing += 1
            continue
        print(way.id, wkb, file=out)
print('ways',len(ids),'incomplete',missing)
