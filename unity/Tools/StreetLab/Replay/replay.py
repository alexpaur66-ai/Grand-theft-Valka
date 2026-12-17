"""Replay the StreetLab coverage decision offline and detect drift.

Tasks 149-151 (issue #7). frames.py needs a Panoramax search response that is
not stored in the repository, because the raw response carries EXIF, file
names and contributor names. This tool:

* normalizes a raw response (or a fresh opt-in fetch) to the few public fields
  frames.py uses: picture id, collection id, longitude, latitude, compass
  heading, horizontal field of view, capture date and licence;
* rejects pictures with a missing or invalid heading, an invalid field of view
  or conflicting duplicates, and flags a missing field of view;
* hashes the normalized records, so two fetches of the same pictures compare
  equal whatever their order, extra fields or duplicate tiles;
* keeps that metadata-only cache outside git;
* runs frames.build on it and compares counts and per-building winners with
  the committed ../shortlist.csv and ../summary.json.

Standard library only. Nothing touches the network unless the `fetch`
command is given; the tests never do.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB))
import frames as F  # noqa: E402

EXPECTED = HERE / 'expected.json'
REPO = LAB.parents[2]

ORIGIN = 'https://api.panoramax.xyz'
SEARCH = ORIGIN + '/api/search'
# Extent of unity/Tools/Smichov/data/buildings.json, as used for #166.
DEFAULT_BBOX = (14.3985, 50.0530, 14.4085, 50.0745)
MAX_BBOX_DEG = 0.05           # keep requests targeted: no country-wide crawling
PAGE_LIMIT = 1000             # the API's maximum items per response
MAX_REQUESTS = 32
MAX_DEPTH = 6
MAX_BYTES = 32 * 1024 * 1024  # per response
MAX_ATTEMPTS = 4
RETRY_AFTER_CAP_S = 60.0
DELAY_S = 1.0

FIELDS = ('id', 'collection', 'lon', 'lat', 'azimuth', 'fov', 'date', 'licence')
REASONS = ('no_position', 'no_heading', 'heading_invalid', 'fov_invalid',
           'conflicting_duplicate', 'no_id')


# ---------------------------------------------------------------- normalize

def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return v if math.isfinite(v) else None


def _record(f):
    """One feature to (record, None) or (None, reason)."""
    if not isinstance(f, dict) or not f.get('id'):
        return None, 'no_id'
    g = f.get('geometry') or {}
    c = g.get('coordinates') if g.get('type') == 'Point' else None
    if not isinstance(c, list) or len(c) < 2 or _num(c[0]) is None or _num(c[1]) is None \
            or not (-180 <= c[0] <= 180 and -90 <= c[1] <= 90):
        return None, 'no_position'
    p = f.get('properties') or {}
    if p.get('view:azimuth') is None:
        return None, 'no_heading'
    az = _num(p['view:azimuth'])
    if az is None:
        return None, 'heading_invalid'
    io_ = p.get('pers:interior_orientation') or {}
    fov = io_.get('field_of_view') if isinstance(io_, dict) else None
    if fov is not None:
        fov = _num(fov)
        if fov is None or not 0 < fov <= 360:
            return None, 'fov_invalid'
    return {'id': str(f['id']), 'collection': str(f.get('collection') or ''),
            'lon': c[0], 'lat': c[1], 'azimuth': az, 'fov': fov,
            'date': str(p.get('datetime') or '')[:10],
            'licence': str(p.get('license') or '')}, None


def normalize(features, strict=False):
    """Return (records sorted by id, rejected counts, flags).

    Identical duplicates (same id seen in two tiles) collapse to one record.
    Duplicates that disagree on any kept field are all rejected. A missing
    field of view is flagged as `fov_missing`; frames.py then assumes 60 deg.
    With strict=True those pictures are rejected as `fov_missing` instead.
    """
    rejected = {r: 0 for r in REASONS}
    if strict:
        rejected['fov_missing'] = 0
    by_id, bad = {}, set()
    for f in features:
        rec, why = _record(f)
        if why:
            rejected[why] += 1
            continue
        old = by_id.get(rec['id'])
        if old is not None and old != rec:
            bad.add(rec['id'])
        by_id.setdefault(rec['id'], rec)
    for i in bad:
        del by_id[i]
    rejected['conflicting_duplicate'] = len(bad)
    recs = sorted(by_id.values(), key=lambda r: r['id'])
    if strict:
        keep = [r for r in recs if r['fov'] is not None]
        rejected['fov_missing'] = len(recs) - len(keep)
        recs = keep
    flags = {'fov_missing': sum(r['fov'] is None for r in recs)}
    return recs, rejected, flags


def records_hash(recs):
    """SHA-256 of the canonical normalized records (order and extras ignored)."""
    rows = [[r[k] for k in FIELDS] for r in sorted(recs, key=lambda r: r['id'])]
    text = json.dumps(rows, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
    return hashlib.sha256(text.encode('ascii')).hexdigest()


def to_geojson(recs):
    """Rebuild the minimal GeoJSON that frames.pictures_from_geojson reads."""
    feats = []
    for r in recs:
        props = {'view:azimuth': r['azimuth'], 'datetime': r['date'], 'license': r['licence']}
        if r['fov'] is not None:
            props['pers:interior_orientation'] = {'field_of_view': r['fov']}
        feats.append({'type': 'Feature', 'id': r['id'], 'collection': r['collection'],
                      'geometry': {'type': 'Point', 'coordinates': [r['lon'], r['lat']]},
                      'properties': props})
    return {'type': 'FeatureCollection', 'features': feats}


# ---------------------------------------------------------------- cache

def default_cache_dir():
    base = os.environ.get('XDG_CACHE_HOME') or str(Path.home() / '.cache')
    return Path(base) / 'streetlab-replay'


def _inside_repo(path):
    p = Path(path).resolve()
    return p == REPO or REPO in p.parents


def write_cache(path, recs, rejected, flags, meta):
    if _inside_repo(path):
        raise ValueError('Cache must stay outside the repository: %s' % path)
    doc = dict(meta)
    doc.update({'format': 'streetlab-replay/1', 'fields': list(FIELDS),
                'normalized_sha256': records_hash(recs), 'records': len(recs),
                'rejected': rejected, 'flags': flags,
                'pictures': [[r[k] for k in FIELDS] for r in recs]})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=0, ensure_ascii=False) + '\n', encoding='utf-8')
    return doc


def load_input(path, strict=False):
    """A raw search response or a replay cache -> (records, rejected, flags, source)."""
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    if doc.get('format') == 'streetlab-replay/1':
        feats = [{'id': p[0], 'collection': p[1],
                  'geometry': {'type': 'Point', 'coordinates': [p[2], p[3]]},
                  'properties': {'view:azimuth': p[4], 'datetime': p[6], 'license': p[7],
                                 **({'pers:interior_orientation': {'field_of_view': p[5]}}
                                    if p[5] is not None else {})}}
                 for p in doc['pictures']]
        # Verify the full set before filtering. The original discarded records
        # are no longer in pictures, so replay must carry their counts forward.
        recs, rej, flags = normalize(feats)
        if (len(recs) != doc['records'] or len(feats) != len(recs)
                or records_hash(recs) != doc['normalized_sha256']):
            raise ValueError('Cache hash mismatch: %s' % path)
        saved = doc.get('rejected', {})
        if not isinstance(saved, dict) or any(
                k not in (*REASONS, 'fov_missing') or type(n) is not int or n < 0
                for k, n in saved.items()):
            raise ValueError('Invalid cache rejection counts: %s' % path)
        rej.update(saved)
        if strict:
            rej['fov_missing'] = rej.get('fov_missing', 0) + flags['fov_missing']
            recs = [r for r in recs if r['fov'] is not None]
            flags['fov_missing'] = 0
        return recs, rej, flags, 'cache'
    if 'features' not in doc:
        raise ValueError('Not a search response or replay cache: %s' % path)
    recs, rej, flags = normalize(doc['features'], strict)
    return recs, rej, flags, 'raw'


# ---------------------------------------------------------------- fetch (opt-in)

def _split(b):
    w, s, e, n = b
    mx, my = (w + e) / 2, (s + n) / 2
    return [(w, s, mx, my), (mx, s, e, my), (w, my, mx, n), (mx, my, e, n)]


def _get(url, user_agent, opener, sleep):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        req = urllib.request.Request(url, headers={'User-Agent': user_agent,
                                                   'Accept': 'application/geo+json'})
        try:
            with opener(req, timeout=60) as resp:
                body = resp.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError('Response over %d bytes: %s' % (MAX_BYTES, url))
            return json.loads(body.decode('utf-8'))
        except urllib.error.HTTPError as err:
            if err.code != 429 and err.code < 500 or attempt == MAX_ATTEMPTS:
                raise
            ra = err.headers.get('Retry-After') if err.headers else None
            try:
                wait = float(ra)
            except (TypeError, ValueError):
                wait = 2.0 ** attempt
            sleep(min(max(wait, 0.0), RETRY_AFTER_CAP_S))
        except urllib.error.URLError:
            if attempt == MAX_ATTEMPTS:
                raise
            sleep(2.0 ** attempt)
    raise RuntimeError('unreachable')


def fetch(bbox, user_agent, opener=urllib.request.urlopen, sleep=time.sleep):
    """Search one bounded box, quartering any tile the API fills to its limit.

    Only the fixed public origin is contacted. Returns (features, requests).
    """
    if not user_agent or not user_agent.strip():
        raise ValueError('A User-Agent is required (the Panoramax usage rules ask for one)')
    w, s, e, n = bbox
    if not (w < e and s < n) or e - w > MAX_BBOX_DEG or n - s > MAX_BBOX_DEG:
        raise ValueError('Box must be non-empty and at most %.2f deg a side' % MAX_BBOX_DEG)
    feats, todo, count = [], [(tuple(bbox), 0)], 0
    while todo:
        b, depth = todo.pop(0)
        if count >= MAX_REQUESTS:
            raise RuntimeError('Request ceiling %d reached' % MAX_REQUESTS)
        if count:
            sleep(DELAY_S)
        q = urllib.parse.urlencode({'bbox': ','.join('%.7f' % v for v in b), 'limit': PAGE_LIMIT})
        doc = _get(SEARCH + '?' + q, user_agent, opener, sleep)
        count += 1
        got = doc.get('features') or []
        if len(got) >= PAGE_LIMIT:
            if depth >= MAX_DEPTH:
                raise RuntimeError('Tile still full at depth %d: %s' % (depth, b))
            todo.extend((c, depth + 1) for c in _split(b))
        else:
            feats.extend(got)
    return feats, count


# ---------------------------------------------------------------- replay and drift

def run(recs):
    pics, _ = F.pictures_from_geojson(to_geojson(recs)), None
    ids, edges = F.load_buildings()
    rows, summary = F.build(pics, ids, edges, F.load_targets(), F.load_route())
    return rows, summary


def _rows_text(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=F.FIELDS, lineterminator='\n')
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, '') for k in F.FIELDS})
    return out.getvalue()


def committed():
    """The committed shortlist rows (as strings) and summary, without input provenance."""
    lines = [l for l in F.SHORTLIST.read_text(encoding='utf-8').splitlines(True)
             if not l.startswith('#')]
    rows = list(csv.DictReader(io.StringIO(''.join(lines))))
    summary = json.loads(F.SUMMARY.read_text(encoding='utf-8'))
    return rows, summary


SKIP = ('input_sha256', 'retrieved')


def compare(rows, summary, base_rows, base_summary):
    """Differences between a replay and the committed decision.

    Returns a dict with changed summary fields and changed shortlist rows,
    keyed by building id. Empty lists mean the decision is reproduced.
    """
    new_rows = list(csv.DictReader(io.StringIO(_rows_text(rows))))
    fields = []
    for k in sorted(set(summary) | set(base_summary)):
        if k in SKIP:
            continue
        a = json.loads(json.dumps(base_summary.get(k)))
        b = json.loads(json.dumps(summary.get(k)))
        if a != b:
            fields.append({'field': k, 'committed': a, 'replay': b})
    old = {r['target_id']: r for r in base_rows}
    new = {r['target_id']: r for r in new_rows}
    changed = []
    for t in sorted(set(old) | set(new)):
        a, b = old.get(t), new.get(t)
        if a != b:
            diff = sorted(k for k in F.FIELDS if (a or {}).get(k) != (b or {}).get(k))
            changed.append({'target_id': t, 'fields': diff,
                            'best_frame': [(a or {}).get('best_frame', ''), (b or {}).get('best_frame', '')]})
    winners = sum(1 for c in changed if c['best_frame'][0] != c['best_frame'][1])
    return {'summary_fields': fields, 'rows': changed, 'winner_changes': winners}


def diff_records(old, new):
    """Pictures added, removed or changed between two normalized sets."""
    a = {r['id']: r for r in old}
    b = {r['id']: r for r in new}
    changed = sorted(i for i in set(a) & set(b) if a[i] != b[i])
    return {'added': len(set(b) - set(a)), 'removed': len(set(a) - set(b)), 'changed': len(changed)}


def expected_doc(recs, rejected, flags, summary, rows):
    winners = [(r['target_id'], r.get('best_frame', '')) for r in rows]
    w = hashlib.sha256(json.dumps(winners, separators=(',', ':')).encode()).hexdigest()
    return {'normalized_sha256': records_hash(recs), 'records': len(recs),
            'rejected': rejected, 'flags': flags,
            'summary': {k: v for k, v in summary.items() if k not in SKIP},
            'winners_sha256': w}


# ---------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    fe = sub.add_parser('fetch', help='opt-in: search Panoramax and write a metadata-only cache')
    fe.add_argument('--user-agent', required=True,
                    help='identify your client; the Panoramax rules ask for a contact URL')
    fe.add_argument('--bbox', default=','.join(str(v) for v in DEFAULT_BBOX),
                    help='W,S,E,N in degrees (default: the buildings.json extent)')
    fe.add_argument('--out', default=None, help='cache file (default: %s/<date>.json)' % default_cache_dir())
    rp = sub.add_parser('replay', help='rebuild counts and winners from a raw response or cache')
    rp.add_argument('input')
    rp.add_argument('--strict', action='store_true', help='also reject pictures with no recorded FOV')
    rp.add_argument('--against', help='a second raw response or cache to diff pictures with')
    rp.add_argument('--write-cache', help='write the normalized cache here (outside the repository)')
    rp.add_argument('--write-expected', action='store_true', help='update expected.json')
    rp.add_argument('--json', action='store_true', help='print the full drift report')
    a = ap.parse_args(argv)

    if a.cmd == 'fetch':
        bbox = tuple(float(v) for v in a.bbox.split(','))
        feats, n = fetch(bbox, a.user_agent)
        recs, rej, flags = normalize(feats)
        today = dt.date.today().isoformat()
        out = Path(a.out) if a.out else default_cache_dir() / ('%s.json' % today)
        doc = write_cache(out, recs, rej, flags, {'source': SEARCH, 'bbox': list(bbox),
                                                  'retrieved': today, 'requests': n,
                                                  'features_received': len(feats)})
        print(json.dumps({k: doc[k] for k in ('records', 'rejected', 'flags', 'requests',
                                               'features_received', 'normalized_sha256')}, indent=1))
        print('cache', out)
        return 0

    recs, rej, flags, kind = load_input(a.input, a.strict)
    if a.write_cache:
        write_cache(a.write_cache, recs, rej, flags, {'source': 'replay of ' + kind + ' input'})
    t0 = time.perf_counter()
    rows, summary = run(recs)
    took = time.perf_counter() - t0
    base_rows, base_summary = committed()
    drift = compare(rows, summary, base_rows, base_summary)
    exp = json.loads(EXPECTED.read_text(encoding='utf-8')) if EXPECTED.exists() else None
    mine = expected_doc(recs, rej, flags, summary, rows)
    report = {'input': kind, 'records': len(recs), 'rejected': rej, 'flags': flags,
              'normalized_sha256': mine['normalized_sha256'],
              'matches_expected_hash': bool(exp) and exp['normalized_sha256'] == mine['normalized_sha256'],
              'summary_fields_changed': len(drift['summary_fields']),
              'rows_changed': len(drift['rows']), 'winner_changes': drift['winner_changes'],
              'seconds': round(took, 1)}
    if a.against:
        other, _, _, _ = load_input(a.against, a.strict)
        report['pictures_vs_against'] = diff_records(other, recs)
    print(json.dumps(drift if a.json else report, indent=1, ensure_ascii=False))
    if a.write_expected:
        EXPECTED.write_text(json.dumps(mine, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    reproduced = not drift['summary_fields'] and not drift['rows']
    print('decision', 'REPRODUCED' if reproduced else 'DRIFT')
    return 0 if reproduced else 1


if __name__ == '__main__':
    sys.exit(main())
