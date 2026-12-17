"""Check generated map data from the directory used to run build_depth.py."""
import json
import math
from pathlib import Path

root = Path("public")


def arguments(filename, callback):
    script = (root / filename).read_text(encoding="utf-8")
    prefix = f"window.{callback}("
    assert script.startswith(prefix) and script.endswith(");"), filename
    return json.loads("[" + script[len(prefix):-2] + "]")


index, = arguments("point-index.js", "receivePointIndex")
legacy, = arguments("points-v2.js", "receiveFishingPoints")
points = []
for key in index["cells"]:
    cell, rows = arguments(f"points-{key}.js", "receivePointCell")
    assert cell == key
    for row in rows:
        assert key == f'{math.floor(row["lon"])}_{math.floor(row["lat"])}'
        assert row["sources"] and row["coordinateBasis"]
        if row["kind"] == "portcandidate":
            assert row["coordinateStatus"] == "pending"
    points.extend(rows)
assert points and len({p["id"] for p in points}) == len(points)
assert sorted(points,key=lambda p:p["id"]) == sorted(legacy["points"],key=lambda p:p["id"])
print(len(points), "points in", len(index["cells"]), "cells")
depths, = arguments("index-v2.js", "receiveDepthIndex")
assert {"10","20","50","100"} <= depths.keys()
for depth, meta in depths.items():
    assert meta["cells"] and meta["features"] > 0
    if depth == "10":
        assert meta["surveyYear"] and meta["sourceLabel"] and meta["licenseUrl"]
    for key in meta["cells"]:
        d, cell, geom = arguments(f"d2-{depth}-{key}.js", "receiveDepthCell")
        assert str(d) == depth and cell == key
        assert geom["type"] == "MultiLineString" and geom["coordinates"]
        assert all(len(line) >= 2 for line in geom["coordinates"])
    print(depth, "m", len(meta["cells"]), "cells")
if index["error"]:
    print("Source coverage incomplete:", index["error"])

verified, = arguments("verified-search.js", "receiveVerifiedSearch")
assert len(verified) == index["verified"]
assert all(p["kind"] not in {"portcandidate", "shop"} for p in verified)
assert {p["id"] for p in verified} == {
    p["id"] for p in points if p["coordinateStatus"] == "verified"
}
print(len(verified), "verified additional locations")

from registry import MERGES
(records, links), = arguments('ledger.js','receiveLedger')
assert len(records)==len({r[0] for r in records})==4815
targets={r[0]:r[8] for r in records}
assert not set(MERGES).intersection(p['id'] for p in points)
assert not set(MERGES).intersection(targets.values())
for old,new in MERGES.items():
    assert targets[old]==targets[new]==new
    assert old in links[new]['sources'] and links[new]['coordinateStatus']=='pending'
print(len(records),'ledger entries')
