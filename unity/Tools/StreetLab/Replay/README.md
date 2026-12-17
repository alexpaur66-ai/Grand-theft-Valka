# StreetLab Replay · check picture coverage without the network

Tasks 149–151 from [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7790851559). [replay.py](replay.py) reproduces the [StreetLab](../README.md) coverage decision (`../shortlist.csv`, `../summary.json`) from a local, metadata-only cache, and reports drift when the pictures or the tool change.

```sh
# Offline: replay from a raw search response or a cache, compare with the committed decision
python3 -I unity/Tools/StreetLab/Replay/replay.py replay <response-or-cache.json>
python3 -I unity/Tools/StreetLab/Replay/replay.py replay <new.json> --against <old.json>   # pictures added/removed/changed
python3 -I unity/Tools/StreetLab/Replay/replay.py replay <file> --strict                  # also reject pictures with no recorded FOV
python3 -I unity/Tools/StreetLab/Replay/replay.py replay <file> --json                    # full per-row drift
python3 -I unity/Tools/StreetLab/Replay/replay.py replay <raw.json> --write-cache ~/.cache/streetlab-replay/x.json

# Opt-in, the only command that uses the network
python3 -I unity/Tools/StreetLab/Replay/replay.py fetch --user-agent '<your client and contact URL>'

python3 -I -B -m unittest discover -s unity/Tools/StreetLab/Replay -p 'test_*.py'
```

Python 3 standard library only. `replay` exits 0 with `decision REPRODUCED` when every summary count and every shortlist row match, otherwise 1 with `decision DRIFT`. The tests use only original synthetic pictures and a fake HTTP opener, so they need no network and no fetched file.

## 149 · Why there is no committed fixture

The terms do not clearly allow a fixture in this repository, so none is committed.

- The [catalogue's usage notes](https://api.panoramax.xyz/llms.txt) (read 2026-12-17) say pictures are under LO 2.0 or CC BY-SA 4.0, that attribution is mandatory, and that CC BY-SA derivatives, "including derived databases", must be published back under LO 2.0, CC BY 4.0 or ODbL 1.0, with closed derivative databases not permitted. All 1,485 pictures in our area carry `CC-BY-SA-4.0`.
- Neither those notes, the [OpenAPI description](https://api.panoramax.xyz/openapi.json) nor the [data export page](https://docs.panoramax.fr/federated-catalog/data_export/) states a separate licence for the picture metadata (positions, headings, dates).
- A compact table of 1,485 positions and headings could count as a derived database of CC BY-SA items. This repository is private, so committing one would risk the "no closed derivative databases" condition. **Hold** until that is settled. The 104 winners already in `../shortlist.csv` (links, camera X/Z/yaw) predate this task and are unchanged.
- A raw response also holds EXIF, original file names and contributor names. `replay.py` never writes those.

Instead the tool keeps a **metadata-only cache outside git**: `$XDG_CACHE_HOME/streetlab-replay/` or `~/.cache/streetlab-replay/` by default. It refuses any cache path inside the repository. Each record has only `id, collection, lon, lat, azimuth, fov, date, licence`. A picture's link (from its collection and id) leads to its author and licence.

## The opt-in fetcher

| Limit | Value |
| --- | --- |
| Origin | `https://api.panoramax.xyz/api/search` only, fixed in code |
| Box | default 14.3985–14.4085 E, 50.0530–50.0745 N (the `buildings.json` extent used for #166); at most 0.05° a side |
| Paging | `limit=1000`; a tile that returns 1,000 is split into quarters, depth ≤ 6. The search response has no `next` link, so tiling is the only way to page |
| Requests | ≤ 32 per run, 1 s apart |
| Retries | ≤ 4 attempts on 429, 5xx or connection errors; `Retry-After` honoured up to 60 s, else 2, 4, 8 s. Other 4xx fail at once |
| Response size | ≤ 32 MiB each |
| Identity | `--user-agent` is required. The catalogue asks for one with a contact URL; supply your own |
| De-duplication | identical records from overlapping tiles collapse; records that disagree on a kept field are all rejected |

The catalogue's notes ask not to enumerate territory with sequential `bbox` grids and point to its weekly [GeoParquet export](https://api.panoramax.xyz/data/geoparquet/panoramax.parquet) for bulk use. This fetcher is for one small, already-used box (9 requests). Reading the GeoParquet export would need a Parquet reader, which is not in the standard library, so it was not used.

## Normalized hash

`normalized_sha256` is the SHA-256 of the canonical JSON list of `[id, collection, lon, lat, azimuth, fov, date, licence]`, sorted by id. Key order, extra fields, EXIF and duplicate tiles do not change it; any change to a kept field does. It differs from `input_sha256` in `../summary.json`, which hashes the raw bytes of one response.

## 150 · Reproduction on our data (2026-12-17)

| Run | Input | Result |
| --- | --- | --- |
| Raw response used for #166 (SHA-256 `b1eab10b…61fb6`, kept locally, not committed) | 1,485 features | 1,485 records, 0 rejected, 10 with no recorded FOV. **All 17 summary fields and all 169 shortlist rows reproduced**, 0 winner changes. Normalized hash `d2008073…c6f4f` |
| Same response through a written cache | cache | Reproduced, same hash |
| Fresh `fetch` from this container | 9 requests, 18 s, 1,486 features (1 duplicate across tiles) | 1,485 records, same normalized hash, 0 pictures added, removed or changed. Reproduced |
| Strict mode on the same data | 1,475 records (10 rejected for no FOV) | DRIFT, as expected: pictures 1485 → 1475, collections 22 → 12, buildings seen/facing 80/77 → 79/73, route frontage seen/facing 18/18 → 17/17, pictures inside a footprint 63 → 62. One row changes: Ženské domovy `35184402714333` loses its only frame |

Replay takes about 2.5–3 s in this container. [expected.json](expected.json) records the normalized hash, record and rejection counts, the committed summary and a SHA-256 of the 169 (building, best frame) pairs, so a later run can tell whether pictures or winners moved without storing the pictures.

## 151 · Checks, precise claims and limits

- **Rejected and counted:** missing heading (`no_heading`; `frames.py` drops these without counting), non-numeric, boolean or non-finite heading, non-Point or out-of-range position, missing id, field of view that is non-numeric, ≤ 0 or > 360, and conflicting duplicates.
- **Ambiguous field of view:** a missing FOV is kept and flagged, because `frames.py` then assumes 60°, as #166 did. `--strict` rejects those instead. On our data the 10 pictures without a FOV are each the only picture in its own collection, dated 2026-01 or 2026-07.
- **The assumed FOV matters once:** the Ženské domovy frontage row (`35184402714333`, route 641.1 m) rests on one picture with an assumed 60° FOV. Treat that row as weaker evidence than the rest. The three facing survey targets in zone A all use pictures with a recorded 72° FOV and are unaffected.
- **What REPRODUCED means:** the same counts and the same per-building winners with the same camera X, Z, yaw, FOV, distance, width, incidence and walls. It says nothing about whether a picture actually shows the wall. All the geometric limits in [../README.md](../README.md#limits) still apply.
- **Drift sources:** new or removed pictures, edited headings or positions upstream, and changes to `buildings.json`, `targets.csv`, `Route.csv` or `frames.py`. `--against` separates picture changes from tool or map changes.
- **Not in CI:** the unit tests are offline and could run in CI. The network command never runs in tests.

## Attribution

Picture metadata from the [Panoramax](https://panoramax.fr/) federated catalogue; each picture keeps its own licence (CC BY-SA 4.0 for every picture in this area on 2026-12-17). Map data © OpenStreetMap contributors, ODbL 1.0.
