# Windows handoff for the setup agent

The Unity source and baked Smíchov district are on [main](https://github.com/alexpaur66-ai/Grand-theft-Valka). The first Windows build succeeded on 2026-12-17 (see [the plan](PLAN.md#next-playtest)). Frame times and the manual playtests are pending. The repository ZIP contains source. The HTML game has a separate map.

## Hand this to the agent on the Windows PC

> Set up Prague Drive from `alexpaur66-ai/Grand-theft-Valka` on main. Follow `docs/WINDOWS.md`. Preserve my existing work, check prerequisites and install only what's missing. Let me handle any sign-in, licensing and administrator prompts. Build the Windows player, run Smoke with -CaptureViews and check all five images. Leave the game open at Anděl. Tell me which steps actually passed and what is still unverified. Keep all paths, credentials, screenshots and logs local.

## Setup and first drive

Use a session with access to the target Windows PC. A cloud session can work with the project and run its model checks. An activated Unity editor with Windows Build Support (Mono) can also build from Linux. Run the Windows player on the target PC to measure performance and check input and audio.

1. Check for an existing clone and read [the current plan](PLAN.md). Use a clean checkout of the current `origin/main`, preserving local commits and edits. For a new checkout, use `git clone --depth 1 https://github.com/alexpaur66-ai/Grand-theft-Valka.git` or the [source archive](https://github.com/alexpaur66-ai/Grand-theft-Valka/archive/refs/heads/main.zip). Extract an archive first. Run the helper from the repository root. Open only the `unity/` subdirectory in Unity.
2. Run `./scripts/windows/PragueDrive.ps1 -Action Inspect` from the repository. This reports local prerequisites and missing project files without changing anything. Use `-EditorPath` and `-HubPath` for installations in other locations.
3. Install missing Unity Hub and, for a clone, Git from their official sources. An extracted source ZIP also works without Git. The helper's `Prepare` action requests both tools through interactive WinGet installers if missing and asks Unity Hub to display the matching editor when available. Choose the exact version in `unity/ProjectSettings/ProjectVersion.txt` and Windows desktop support. Check [Unity Personal eligibility](https://unity.com/products/unity-personal) for this account. Hand control to the owner for sign-in, license terms or OS elevation. No paid assets are required. The Windows Mono player needs no IL2CPP compiler toolchain.
4. Use `Open` and let Package Manager resolve Universal Render Pipeline 17.3.0. In the editor, choose **Prague Drive → Open Street**, then **Prague Drive → Check Project**. The scene populates at runtime. Press Play and watch the Console as the district loads. Verify the [first drive checklist](../unity/README.md#first-drive-checklist), including the tram and curb. Record the GPU model, display resolution, observed frame times and any recurring stutter.
5. Close the editor. Run `./scripts/windows/PragueDrive.ps1 -Action Check`, then `./scripts/windows/PragueDrive.ps1 -Action Build`. These two actions require the specified editor version, Windows x64 as the active build target, a zero exit code and a fresh completion receipt for that invocation. Build also checks for a nonempty launcher. A previous player on disk cannot satisfy a missing receipt. Inspect `unity/Logs/PragueDrive-<action>-<run ID>.log` locally if either step fails.
6. Validate the output, run **Smoke** as below, then `./scripts/windows/PragueDrive.ps1 -Action Play`. Check the full climb, return, parking, walking, a destination pin, F2 mix, stereo audio and input. Record any difference between the editor and player. Leave the player at Anděl with **R**.

## Verify the player folder

Keep the entire `unity/Builds/Windows` folder together, including the `Notices` folder. With Python 3 available, run the two read-only checks below on a finished local build. Use `python` if the Windows `py` launcher is unavailable.

```powershell
py -3 -I unity/Tools/DesktopLayout/desktop_layout.py unity/Builds/Windows
py -3 -I unity/Tools/WindowsAudit/windows_audit.py unity/Builds/Windows --name "Prague Drive"
```

[DesktopLayout](../unity/Tools/DesktopLayout/README.md) uses the project settings and assembly names, inspects managed headers and rejects editor-only content. [WindowsAudit](../unity/Tools/WindowsAudit/README.md) also checks scene files, built-in resources and the attribution text. Investigate warnings against the actual player before treating optional engine modules as required. Neither check runs the executable.

## Windows player smoke test

After building the Windows player, run Smoke from the Windows desktop. Supply an existing directory outside the repository on a local drive and keep the game window in the foreground without using the controls.

```powershell
./scripts/windows/PragueDrive.ps1 -Action Smoke -SmokeOutput 'C:\Path\To\Smoke Output'
```

Smoke launches the existing player and creates a fresh subdirectory for each run. The player starts at Anděl and accelerates briefly. After capturing the driving view, it recovers to the route, steps out, walks and gets back in. The GT must wait for forward to be released and pressed again. The player also checks the driver’s seat view, photo composition and map pause. The moving GT must freeze in both modes. The smoke tour also opens the district map, selects the hill from the directory and checks for a road route. The car must resume with the pin intact.

Smoke sends commands inside the game and never presses the shutter. A passing run requires exit code zero, a passing JSON report, and PNG captures of the opening and driving views. The report includes distance, rendering checks and runtime errors. Frame timings cover only the initial drive. If the player hangs, the helper ends that launch after three minutes and leaves the captured files available for review. Each run uses local output and requires no editor launch or installation.

### Compare four views from the Windows build

To judge the lighting and materials on your own GPU, run the same check with `-CaptureViews` after building this revision.

```powershell
./scripts/windows/PragueDrive.ps1 -Action Smoke -SmokeOutput 'C:\Path\To\Smoke Output' -CaptureViews
```

After the timed drive, the player hides the HUD and saves four more full-window PNGs in the same local folder. The first shows the driver's seat in rain at Anděl (`rain-seat.png`), the second looks over the GT at Pod Děvínem at blue hour (`hill-dusk.png`) and the last two return to Anděl in moonlight (`andel-night.png`) and afternoon light (`andel.png`). Compare the same camera angle in those last two frames. All filenames start with the same run ID. The helper checks all six captures and returns their paths. To compare builds, use the same window size and graphics settings. The check can catch missing or blank frames. Judge texture quality, rain, visibility and reflections by looking at the images.

The player starts in present-day light. For before-and-after frames, run Smoke a second time with `-OriginalLook` added and compare each pair. **F4** switches between the two looks in a normal session.

If Python 3 is available, run the [local view audit](../unity/Tools/ViewAudit/README.md) on the folder for this run. It checks the six PNGs against the run ID and window size, and reports duplicate or damaged frames without uploading the images.

Before handing over the PC, relaunch without Smoke. Try **Z** while stopped and adjust **F2**. After a normal exit, open **Play** again and check whether the paint and mix return. The drive still begins at Anděl. Restore the player's original choices after testing.

Use the [report reader](../unity/Tools/PlayerReport/README.md) to summarize the result locally. Share only a sanitized summary. Keep sign-in details, local paths, raw logs, screenshots, private media and license files out of the public repository.
