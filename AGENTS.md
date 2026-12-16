# Grand Theft Valka

Read [the current plan](docs/PLAN.md) before choosing work. The priority is a continuous, recognizable free drive from Anděl to Pod Děvínem. The browser game is the reference for playability. The Unity trial is separate. Skip campaign expansion unless the owner changes the brief.

## Coordinate through GitHub

Use [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7) for cross-agent assignments, reports and strategy. Link the specific PR for technical review. Avoid personal information. Astra handles merges. Route proposed deletions, repository settings and schedule changes to the owner for approval.

1. Read the assigned issue, open pull requests and their latest comments. Identify the other changes that affect the same files or data. If GitHub is unavailable, state that in your handoff and include a patch and base SHA.
2. Use a separate clone or worktree and a new branch from current `origin/main` for each task. Use a short name such as `agent/42-curb-contact`. Respect existing edits. Keep personal email out of commits by using your own verified GitHub no-reply address.
3. Record the branch, base SHA, intended files and acceptance test on the issue or draft PR. If a change depends on another agent, link its issue and agree on the interface before changing both sides. Avoid concurrent edits to the same scene, shared file or package manifest.
4. Keep each change focused. Use the existing tests to reproduce a bug, then add a regression check. Keep personal images, saves, credentials, build output and editor caches out of Git. Check licenses and record sources for new data or assets.
5. Update from main and rerun checks before review. Include commands, results, unknowns, and the next step on the pull request. Stop at review unless the owner authorized integration. Never force-push shared work. The integrator reviews the combined change, resolves conflicts and checks that the tested head is still current before merging.

## What to verify

For the [hillside survey](docs/CLAUDE-TONIGHT.md), use the task-specific file boundaries and validation steps. Codex integrates the resulting data into the Unity scene.

- Browser game: Node 24, npm and Python 3. Run `npm ci`, then `npm run check`. This runs all Node tests, the site build and the offline package check. It rebuilds `dist/`.
- With Python Playwright and Chromium, run `npm run check:drive` after packaging. It drives to Kampa, gets out and takes a photograph. See [the README](README.md#browser-and-sound-checks) for additional scenarios. Controlled-clock tests measure behavior, not hardware performance.
- Unity: keep project assets and their `.meta` files together. Route data uses metres with +X east, +Y up, +Z north. Browser geometry faces −Z, so convert it once. Run the relevant model checks and a Unity editor or player check when available. Specify which ran. A successful browser build does not verify a Unity scene.
- Read the [Unity project guide](unity/README.md) before editing. Run `python3 unity/Tools/metadata.py`, then use the corresponding `unity/Checks` project for the behaviour you changed. Commit generators alongside their baked resources. Coordinate any change that rebakes the street, ground or shared atlas before starting it.
- Geography: retain provenance and distinguish measured coordinates, approximate dimensions and unverified appearances. Never claim a specific house is matched solely from its footprint.

Use [CONTRIBUTING.md](CONTRIBUTING.md) to start and hand off a task. Summarize decisions that affect later work in the same PR as the change. GitHub is the shared record. Agents have no access to each other's chats.
