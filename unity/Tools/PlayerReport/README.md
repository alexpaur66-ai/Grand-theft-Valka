# Player report

Offline summary of the JSON that the opt-in Windows smoke run writes
(`prague-smoke-<32 hex>-result.json`, from `--prague-smoke <dir>`; see
`unity/Assets/PragueDrive/Runtime/PragueSmokeRun.cs` and
`PragueSmokeChecks.cs`). The tool uses the Python 3 standard library and runs
locally.

```
python3 -I unity/Tools/PlayerReport/player_report.py REPORT.json
python3 -I unity/Tools/PlayerReport/player_report.py REPORT.json --compare OTHER.json
```

On Windows, use `py -3` in place of `python3` if Python is installed through
the Windows Python launcher. Quote paths that contain spaces.

It shows pass/fail and reason, resolution, forward distance, speed, frame
count, median, p95, worst, frames over 50 ms, runtime errors and any missing
evidence. A passing summary requires complete evidence consistent with the
player's checks. The Windows smoke launcher also checks the process exit code
and screenshots. The JSON contains no separate records for the interaction
checks that follow the drive.

Timing comparisons require matching resolutions, two passing reports and at
least 30 recorded drive frames per run. The tool only shows failure codes
defined by the player and omits file names, paths and arbitrary report text.

The command exits with 0 for passing reports, 1 if any report failed or was
invalid, and 2 for incorrect usage.

Run tests from the repository root with
`python3 -I -m unittest discover -s unity/Tools/PlayerReport`.
