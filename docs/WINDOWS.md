# Windows handoff for the setup agent

The owner wants the agent to set up the PC and verify the first drive. Use the machine that actually has access to their Windows desktop. A Linux cloud terminal cannot install software on that PC.

1. Check for an existing clone, preserve edits and read [the current plan](PLAN.md). The Unity work lives in `unity/`. If it has not landed on `main`, look for `origin/feature/unity-free-drive` and use a separate worktree. Check the Unity project files before opening the folder. Never replace the owner's checkout or open the repository root as a Unity project.
2. Run `./scripts/windows/PragueDrive.ps1 -Action Inspect` from the repository. This reports local prerequisites and missing project files without changing anything. Use `-EditorPath` and `-HubPath` for installations in other locations.
3. Install missing Git and Unity Hub from their official sources. The helper's `Prepare` action opens interactive WinGet installers and asks Unity Hub to display the matching editor when available. Choose the exact version in `unity/ProjectSettings/ProjectVersion.txt` and Windows desktop support. Check [Unity Personal eligibility](https://unity.com/products/unity-personal) for this account. Hand control to the owner for sign-in, license terms or OS elevation. No paid assets are required. The Windows Mono player needs no IL2CPP compiler toolchain.
4. Use `Open` and let Package Manager resolve Universal Render Pipeline 17.3.0. In the editor, choose **Prague Drive → Open Street**, then **Prague Drive → Check Project**. The scene populates at runtime. Press Play and watch the Console as the district loads. Verify the [first drive checklist](../unity/README.md#first-drive-checklist), including the tram and curb. Record the GPU model, display resolution, observed frame times and any recurring stutter.
5. Close the editor. Run the helper's `Check`, then `Build`, then `Play` actions one at a time. Review the logs in `unity/Logs/`. Confirm the actual player launches, accepts input and can return from Pod Děvínem. Report any difference between Editor and standalone behavior. Do not mark the Windows build complete based solely on a source check.

The agent should handle installation and verification. Never store a license, sign-in details, private media or local logs in this public repository.

## Optional Windows player smoke test

After building the Windows player, run Smoke from the Windows desktop. Supply an existing directory on a local drive and keep the game window in the foreground without using the controls.

```powershell
./scripts/windows/PragueDrive.ps1 -Action Smoke -SmokeOutput 'C:\Path\To\Smoke Output'
```

Smoke launches the existing player and creates a fresh subdirectory for each run. The player starts at Anděl and accelerates briefly. After capturing the driving view, it recovers to the route, steps out, walks and gets back in. The GT must wait for forward to be released and pressed again. The player also checks the driver’s seat view, photo composition and map pause. The moving GT must freeze in both modes. The smoke tour also opens the district map, selects the hill from the directory and checks for a road route. The car must resume with the pin intact.

Smoke sends commands inside the game and never presses the shutter. A passing run requires exit code zero, a passing JSON report, and PNG captures of the opening and driving views. The report includes distance, rendering checks and runtime errors. Frame timings cover only the initial drive. If the player hangs, the helper ends that launch after three minutes and leaves the captured files available for review. Each run uses local output and requires no editor launch or installation.

Use Play and the first-drive checklist for the full route, keyboard and mouse controls, and audio on the target PC.
