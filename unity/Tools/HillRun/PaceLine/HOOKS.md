# PaceLine hooks (for the integrator)

Targets main `70f454c`. Nothing here is applied. Four small edits; HillRun, its save key and its string format stay as they are.

## 1. Compile the class

Move `Tools/HillRun/PaceLine/PaceLine.cs` to `Assets/PragueDrive/HillRun/PaceLine.cs` (new `.meta`), and add the same path to `Checks/HillRun/HillRun.csproj` if the suite should cover it. It uses only `System`, so no asmdef change.

## 2. Own one instance beside the hill run (`Runtime/DriveChallenges.cs`)

```csharp
internal PaceLine Pace { get; }
// constructor, after Hill = new HillRun(...):
Pace = new PaceLine(Hill.Course);
```

## 3. Observe every frame, then store (`Runtime/PragueGame.Challenges.cs`)

```csharp
const string HillPaceKey = "PragueDrive.HillRun.AndelKesnerka.Pace.v1";   // separate from HillBestKey

// InitChallenges, right after Challenges.Hill.ImportBest(...):
Challenges.Pace.Import(PlayerPrefs.GetString(HillPaceKey), Challenges.Hill);   // false = gate-only or nothing

// ScoreChallenges, replacing its first line:
bool best = Challenges.Step(Car, seconds, OnFoot);
Challenges.Pace.Observe(Challenges.Hill, seconds);       // must run before the save below
if (!best || !challengeStorage) return;
// ...and inside the HillSelected branch, after SetString(HillBestKey, ...):
PlayerPrefs.SetString(HillPaceKey, Challenges.Pace.Export());
```

`Observe` notices voids, cancels, pin changes and restarts on its next call, so `Invalidate`, `Select` and `SetVehicle` need no extra call. If the game skips `ScoreChallenges` while paused, the next call catches up; the HUD guard below keeps a stale value off screen.

## 4. Show it in the running hill card (`Runtime/DrivePanel.Challenges.cs`, `HillHud`, Running branch)

```csharp
var pace = challenges.Pace;
if (!armed && pace.Active)
{
    // One line only: the last line crossed, for 4 s; otherwise the live gap.
    float shown = pace.FlashRemaining > 0 ? pace.FlashDelta : pace.LiveDelta;
    HillMetric(x + 210, y + 62, pace.FlashRemaining > 0 ? $"LINE {pace.FlashGate}" : "VS BEST",
        $"{(shown < 0 ? "−" : "+")}{Mathf.Abs(shown):0.0} s");
    // Two ticks on the existing segment bar of the next gate: Cream for you, Mint for your best.
    float segment = (ChallengeWidth - 28) / count, left = x + 14 + segment * (run.NextGate - 1);
    Box(left + (segment - 3) * pace.YouProgress, y + 109, 2, 9, Cream, 1);
    Box(left + (segment - 3) * pace.BestProgress, y + 109, 2, 9, Mint, 1);
}
```

Where the score metric moves is a layout call; the card has three metric slots today. No full-screen element, no ghost car.

## Player check on Windows

1. Pin the hill run, finish one clean climb. Nothing extra shows on that first run.
2. Arm again. The card shows `VS BEST` with a signed gap; at each line it shows `LINE n` with HillRun's own split delta for 4 s.
3. Pause, travel, leave the car, switch cars, move the pin: the gap disappears and the stored best is unchanged.
4. Quit and relaunch: the gap is back from the first frame of the next run.
