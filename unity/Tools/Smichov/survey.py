"""Validate the public hillside survey before applying it to the house generator."""
import argparse
import csv
import json
import re
from collections import Counter
from datetime import date
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

SURVEY = Path(__file__).resolve().parents[1] / "Survey"
FIELDS = {"wall", "roof", "height_m", "floors", "bays", "roof_shape"}
CITATION = {"url", "license", "credit", "date", "supports"}


def targets():
    with (SURVEY / "targets.csv").open(encoding="utf-8", newline="") as src:
        return {row["id"]: row["zone"] for row in csv.DictReader(src)}


def garage_ids(rows, zones):
    """Keep exact string IDs. The Dec 16 OSM tags in Survey/GARAGES.md establish use only."""
    ids = set()
    ways = set()
    for row in rows:
        key, way = row["id"], row["way_id"]
        if (key not in zones or key in ids or not isinstance(way, str)
                or not re.fullmatch(r"[1-9][0-9]*", way) or way in ways
                or key != str((1 << 45) + int(way))):
            raise ValueError(f"unknown or duplicate garage or invalid way: {key!r} / {way!r}")
        if (None in row or row["building"] not in ("garage", "garages")
                or row["source_url"] != f"https://www.openstreetmap.org/way/{way}"
                or row["checked_on"] != "2026-12-16"):
            raise ValueError(f"invalid garage evidence for {key}")
        ids.add(key)
        ways.add(way)
    return frozenset(ids)


@lru_cache(maxsize=1)
def garages():
    with (SURVEY / "garages.csv").open(encoding="utf-8", newline="") as src:
        rows = csv.DictReader(src)
        if rows.fieldnames != ["id", "way_id", "building", "source_url", "checked_on"]:
            raise ValueError("unexpected garages.csv columns")
        return garage_ids(rows, targets())


def checked_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def valid_value(field, value):
    if field in ("roof", "wall"):
        return isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value)
    if field == "roof_shape":
        return value in ("gable", "hip", "flat")
    if field == "height_m":
        return type(value) in (float, int) and 2 <= value <= 120
    return type(value) is int and 1 <= value <= (30 if field == "floors" else 40)


def evidence(citation, fields):
    if not isinstance(citation, dict) or set(citation) != CITATION:
        raise ValueError("expected url, license, credit, date and supports in each source")
    for key in CITATION - {"supports"}:
        text = citation[key]
        if not isinstance(text, str) or not text.strip() or not text.isprintable():
            raise ValueError(f"invalid source {key}")
    url = urlsplit(citation["url"])
    if (url.scheme != "https" or not url.hostname or "." not in url.hostname
            or url.username is not None or any(c.isspace() for c in citation["url"])
            or url.hostname in ("example.org", "example.net", "example.com")):
        raise ValueError("supply a specific public HTTPS source")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", citation["date"]):
        raise ValueError("expected inspection date YYYY-MM-DD")
    date.fromisoformat(citation["date"])
    supported = citation["supports"]
    if (not isinstance(supported, list) or not supported
            or not all(isinstance(s, str) and s in fields for s in supported)
            or len(supported) != len(set(supported))):
        raise ValueError("supports must list distinct fields in this entry")
    return set(supported)


def validate(records, zones):
    if not isinstance(records, list):
        raise ValueError("facades.json must contain an array")
    result = {}
    for i, record in enumerate(records, 1):
        if not isinstance(record, dict):
            raise ValueError(f"expected object at entry {i}")
        key = record.get("id")
        if not isinstance(key, str) or key not in zones or key in result:
            raise ValueError(f"entry {i} has unknown or duplicate target {key!r}")
        fields = set(record) - {"id", "sources"}
        if not fields or not fields <= FIELDS:
            raise ValueError(f"{key} needs at least one valid field, received {sorted(fields)}")
        for field in fields:
            if not valid_value(field, record[field]):
                raise ValueError(f"{key} has invalid {field}")
        sources = record.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError(f"{key} needs sources")
        covered = set()
        for source in sources:
            try:
                covered.update(evidence(source, fields))
            except ValueError as exc:
                raise ValueError(f"{key} source error: {exc}") from exc
        if covered != fields:
            raise ValueError(f"{key} missing evidence for {sorted(fields - covered)}")
        result[key] = {field: record[field] for field in sorted(fields)}
    return result


@lru_cache(maxsize=1)
def load():
    raw = (SURVEY / "facades.json").read_text(encoding="utf-8")
    return validate(json.loads(raw, object_pairs_hook=checked_object), targets())


def style_for(feature_id):
    return load().get(feature_id, {}).copy()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-data", action="store_true", help="reject an empty survey")
    args = parser.parse_args()
    try:
        matched, zones = load(), targets()
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.require_data and not matched:
        parser.error("no surveyed buildings yet")
    counts = Counter(zones[key] for key in matched)
    print(f"{len(matched)} of {len(zones)} targets have cited fields. "
          f"A {counts['A']}, B {counts['B']}, C {counts['C']}. Review sources manually.")
