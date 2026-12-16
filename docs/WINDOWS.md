# Windows handoff for the setup agent

The owner wants the agent to set up the PC and verify the first drive. Use the machine that actually has access to their Windows desktop. A Linux cloud terminal cannot install software on that PC.

1. Check for an existing clone, preserve edits and read [the current plan](PLAN.md). The Unity work lives in `unity/`. If it has not landed on `main`, look for `origin/feature/unity-free-drive` and use a separate worktree. Check the Unity project files before opening the folder. Never replace the owner's checkout or open the repository root as a Unity project.
2. Run `./scripts/windows/PragueDrive.ps1 -Action Inspect` from the repository. This reports local prerequisites and missing project files without changing anything. Use `-EditorPath` and `-HubPath` for installations in other locations.
3. Install missing Git and Unity Hub from their official sources. The helper's `Prepare` action opens interactive WinGet installers and asks Unity Hub to display the matching editor when available. Choose the exact version in `unity/ProjectSettings/ProjectVersion.txt` and Windows desktop support. Check [Unity Personal eligibility](https://unity.com/products/unity-personal) for this account. Hand control to the owner for sign-in, license terms or OS elevation. No paid assets are required. The Windows Mono player needs no IL2CPP compiler toolchain.
4. Use `Open` and let Package Manager resolve the project's pinned Universal Render Pipeline. Verify the scene by entering Play mode and checking the Console. Confirm accelerating, braking, reversing, driving up a curb and returning to the road. Record the machine and observed frame times.
5. Close the editor. Run the helper's `Check`, then `Build`, then `Play` actions one at a time. Review the logs in `unity/Logs/`. Confirm the actual player launches, accepts input and can return from Pod Děvínem. Report any difference between Editor and standalone behavior. Do not mark the Windows build complete based solely on a source check.

The agent should handle installation and verification. Never store a license, sign-in details, private media or local logs in this public repository.
