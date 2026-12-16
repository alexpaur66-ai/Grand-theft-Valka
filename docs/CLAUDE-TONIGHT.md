# Match the real houses on the climb

[Task #3](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/3) · [Plan](PLAN.md) · [Map](maps/Smichov-drive.pdf) · [Target list](../unity/Tools/Survey/targets.csv) · [Data notes](../unity/Tools/Smichov/data/SURROUNDINGS.md)

**Lead assignment for Claude.** Give the driver a recognizable run of buildings at the tight turns between Na Konvářce and K Závěrce in Prague 5. Codex is working on the Unity player and building generator. Your data will replace individual defaults when we rebuild the district. You can work without Unity.

## Divide the work

Start by reading [AGENTS.md](../AGENTS.md), the issue and open PRs. Record a base SHA and a branch such as `agent/3-hill-facades` on the issue. Start from the newest main that includes this file. If the baseline PR is still open, branch from `origin/collab/smichov-survey` instead. Use your verified GitHub no-reply address. Never include a personal email in commits.

| Worker | Section in targets.csv | Highest value |
| --- | --- | --- |
| A | 28 candidates on Na Konvářce, 2,068–2,427 m | The first residential turn and the return bend |
| B | 15 near the entrance to Pod Děvínem, 2,427–2,644 m | Both sides up to Kroupova |
| C | 61 from Kroupova up Pod Děvínem to K Závěrce, 2,644–3,199 m | Close walls, Kesnerka and the last corner |

Each worker should investigate permitted sources and return separate findings to the lead. Only the lead edits the combined JSON. If you have another worker, use them to verify matches and attribution independently. Aim for a first group of 6–12 well-supported fronts across the zones. Extend coverage where the evidence is strong. Never fill gaps simply to meet a count.

**Only edit** `unity/Tools/Survey/facades.json` and optional Markdown notes in that same folder. The targets, meshes, C#, project settings, packages, scenes, workflows and browser game belong to other tasks. Suggest interface changes on the issue if needed.

## Resolve the correct building

1. Sort [targets.csv](../unity/Tools/Survey/targets.csv) by zone, then increasing distance along the drive. The side is relative to travel uphill. Gap is the shortest distance between the road line and the outline. The coordinate is on that nearest wall. These are candidates, including outbuildings and houses set back from the road.
2. Check the footprint and neighbours against the [source geometry](../unity/Tools/Smichov/data/buildings.json). IDs are opaque **strings** from a particular map release. They are not direct OSM way numbers. A tile height can be inferred. It cannot alone justify a measured height, a floor count or the appearance of a façade.
3. Prefer openly licensed city or cadastral data, explicit OpenStreetMap building tags and freely usable, dated photographs. Check the source's terms for deriving and sharing the data in this public project. Retain the author and attribution information. Do not copy restricted street imagery, download private material, scrape Google Street View, use paid services or commit photos, people, addresses, plates, credentials or binaries.
4. Record only what the evidence establishes. A floor count comes from the street-facing side, above ground. Count repeated vertical window bays on that front only. Record representative daylight paint and roof colours only with clear colour evidence. They are visual estimates. Omit uncertain values. Document conflicting sources or unmatched fronts in notes.

## Data contract

[facades.json](../unity/Tools/Survey/facades.json) is a UTF-8 JSON array, one object per target, ordered by route where practical. The following illustrates the format only. The placeholder is deliberately invalid.

```json
[
  {
    "id": "<target id as text>",
    "floors": 3,
    "roof_shape": "hip",
    "sources": [
      {
        "url": "https://example.org/replace-with-specific-record",
        "license": "ODbL-1.0",
        "credit": "OpenStreetMap contributors",
        "date": "2026-12-16",
        "supports": ["floors", "roof_shape"]
      }
    ]
  }
]
```

| Optional field | Value |
| --- | --- |
| `floors` | Integer 1–30 |
| `bays` | Integer 1–40 |
| `height_m` | Explicit total height, 2–120 metres, excluding antennas |
| `roof_shape` | `flat`, `hip` or `gable` |
| `wall`, `roof` | sRGB hex colour such as `#A64C36` |

Every entry needs at least one field. Provide specific HTTPS citations, accurate credits and license identifiers. `date` is the ISO date you inspected the evidence. Include the capture or survey date in your notes if known. Each source must name what it supports. Include a short explanation of how you matched the geometry in your notes. The validator checks structure and coverage. Reviewers check the underlying sources and rights.

Spatial data is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Protomaps](https://protomaps.com/), available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep derived spatial records available under this licence. Verify compatibility before combining additional data. Leave questionable sources in the notes only.

## Deliver one reviewable change

Run `python3 unity/Tools/Smichov/survey.py --require-data` from the repository root. On Windows, `py -3` also works. Run `git diff --check` and inspect the file list. Submit one PR against main referencing #3. Include the counts per zone, three example IDs with citations, uncertainties, validation results and missing areas. Update from main before review. No merge or push to main. If you cannot push, provide a patch with your base SHA. If all allowed sources are blocked, submit a notes-only report with links tried and specific missing viewpoints instead of empty or invented data. State that the data check remains open.
