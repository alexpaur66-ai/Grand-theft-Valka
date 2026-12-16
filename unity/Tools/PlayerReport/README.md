# Player report

Offline summary of the JSON that the opt-in Windows smoke run writes
(`prague-smoke-<32 hex>-result.json`, from `--prague-smoke <dir>`; see
`unity/Assets/PragueDrive/Runtime/PragueSmokeRun.cs` and
`PragueSmokeChecks.cs`). The parser is based on what that writer emits, not on
a separate schema. Python 3 standard library only; nothing is uploaded.

```
python3 -I unity/Tools/PlayerReport/player_report.py REPORT.json
python3 -I unity/Tools/PlayerReport/player_report.py REPORT.json --compare OTHER.json
```

It shows pass/fail and reason, resolution, forward distance, speed, frame
count, median, p95, worst, frames over 50 ms, runtime errors and any missing
evidence. Comparison warns about different resolutions, failed runs and too few
frames (this tool's own threshold, 30 frames; the drive lasts 2.25 s).

Output never includes file names, paths or report text beyond a lowercase
reason token. Exit status: 0 pass, 1 failed or invalid report, 2 usage.

Tests: `cd unity/Tools/PlayerReport && python3 -I -m unittest`
