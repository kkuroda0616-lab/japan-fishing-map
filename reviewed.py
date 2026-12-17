"""Apply human-reviewed fishing positions. Never promote source centroids automatically."""
from datetime import date
from math import isfinite
from urllib.parse import urlsplit


def validate(row):
    for key in ("id", "name", "kind", "prefecture", "municipality", "coordinateBasis",
                "structureId", "note"):
        if not isinstance(row.get(key), str) or not row[key].strip():
            raise ValueError(f"Missing {key}")
    if row["kind"] in {"portcandidate", "shop"}:
        raise ValueError("Cannot register a candidate or shop")
    if not (20 <= row["lat"] <= 46 and 122 <= row["lon"] <= 154
            and all(isfinite(row[k]) for k in ("lat","lon"))):
        raise ValueError("Invalid map coordinates")
    if date.fromisoformat(row["checkedAt"]) > date.today():
        raise ValueError("Future verification date")
    sources = row["sources"]
    if not isinstance(sources,list) or not sources or any(
            urlsplit(u).scheme != "https" or not urlsplit(u).hostname for u in sources):
        raise ValueError("Expected HTTPS evidence")
    if row["status"] not in {"unknown", "prohibited", "restricted", "permitted"}:
        raise ValueError("Unknown fishing status")
    if row["status"] != "unknown" and row.get("authorityUrl") not in sources:
        raise ValueError("Missing manager evidence")
    if row.get("coordinateStatus") != "verified":
        raise ValueError("Only verified records belong in the review file")


def integrate(fixed, candidates, reviews):
    """A review explicitly lists the source IDs it replaces, including historic IDs."""
    by_id = {p["id"]: p for p in candidates}
    fixed_ids = {p["id"] for p in fixed}
    structures = {p["structureId"] for p in fixed if p.get("structureId")}
    accepted = {}
    consumed = set()
    for row in reviews:
        validate(row)
        key = row["id"]
        if key in fixed_ids or key in accepted or row["structureId"] in structures:
            raise ValueError(f"Duplicate reviewed facility {key}")
        ids = set(row.get("replaces", [])) | {key}
        if ids & (fixed_ids | consumed):
            raise ValueError(f"Conflicting source assignments for {key}")
        matches = [by_id[i] for i in sorted(ids & by_id.keys())]
        if any(p["kind"] in {"shop","portcandidate"} for p in matches):
            raise ValueError("Port candidates must stay separate")
        aliases = list(row.get("aliases", []))
        sources = list(row["sources"])
        for p in matches:
            aliases.extend([p["name"], *p.get("aliases", [])])
            sources.extend(p["sources"])
        accepted[key] = dict(row, url=row.get("authorityUrl") or sources[0],
                             aliases=list(dict.fromkeys(a for a in aliases if a != row["name"])),
                             sources=list(dict.fromkeys(sources)))
        consumed.update(ids)
        structures.add(row["structureId"])
    return [p for p in candidates if p["id"] not in consumed] + list(accepted.values())


def exclude_closed(points, closures):
    """Suppress confirmed closures even if reimported from another data release."""
    closed = set()
    for entry in closures:
        source = urlsplit(entry["authorityUrl"])
        if (source.scheme != "https" or not source.hostname or not entry["ids"]
                or not date.fromisoformat(entry["closedAt"]) <= date.fromisoformat(entry["checkedAt"]) <= date.today()):
            raise ValueError("Invalid closure evidence")
        closed.update(entry["ids"])
    for point in points:
        if closed.intersection([point["id"], *point.get("replaces", [])]) and (
                point["coordinateStatus"] != "pending" or point["kind"] in {"portcandidate", "shop"}):
            raise ValueError("Conflicting closure requires manual review")
    return [point for point in points if point["id"] not in closed]
