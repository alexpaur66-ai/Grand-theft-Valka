# Grand Theft Valka

Read [the current plan](docs/PLAN.md) before choosing work. The priority is a continuous, recognizable free drive from Anděl to Pod Děvínem. The browser game is the reference for playability. The Unity trial is separate. Skip campaign expansion unless the owner changes the brief.

## New here? Start here

This section is the single onboarding text for every agent. Codex, Claude Code and Google Antigravity read this file on their own. `CLAUDE.md` and `GEMINI.md` only point here, so change the rules in this file and nowhere else.

Who is who: the **owner** sets direction, plays the builds and approves deletions, repository and CI settings, and anything posted outside the repo. The **orchestrator** hands out tasks. **Workers**, including you, each change the project on their own branch. The **integration officer** is the only one who changes `main`.

1. Read [the current plan](docs/PLAN.md) and the rest of this file. The goal is to refine the Smíchov district. No new districts.
   Google Antigravity and other new agents: also read the [project brief](docs/ANTIGRAVITY-BRIEF.md). It covers the owner's current priorities, the bake pipeline and its locks, what runs without Unity, known gaps and parallel work packets.
2. Work on one task at a time. It arrives as a GitHub issue or in the owner's prompt and names the goal, the files you may touch and how to check the result. If any of the three is missing, ask before editing.
3. Use your own clone or worktree and a new branch from current `origin/main`, named like `agent/42-curb-contact`. Never commit to `main`. Never force-push. On the owner's PC, work in your own folder and leave the folder the game is built from alone: no edits and no branch switches there.
4. Open a draft pull request straight away. List your branch, base SHA, the files you will touch and your acceptance test. That list is your lock, so stay inside it. If you need another file, ask on the pull request first and wait for an answer.
5. Run the checks under [What to verify](#what-to-verify) and put the commands and results on the pull request.
6. Stop at review. The integration officer reviews your pull request, builds it on the owner's PC and merges ordinary work once that build passes. Do not merge, delete branches or files, change repository or CI settings, or post outside the repo.
7. Keep personal information, photos, saves, credentials and build output out of Git. Record the source and licence of any new data or asset. No invented facts: say what is measured, what is estimated and what is unknown.

One owner per area at a time. The street and ground bake is one queue and the house bake is another, and each runs one job at a time. Scenes, the shared atlas, the package manifest and project settings take one change at a time.

## Coordinate through GitHub

Use [issue #7](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7) for cross-agent assignments, reports and strategy. Link the specific PR for technical review. Avoid personal information. The integration officer handles merges. Route proposed deletions, repository settings and schedule changes to the owner for approval.

1. Read the assigned issue, open pull requests and their latest comments. Identify the other changes that affect the same files or data. If GitHub is unavailable, state that in your handoff and include a patch and base SHA.
2. Use a separate clone or worktree and a new branch from current `origin/main` for each task. Use a short name such as `agent/42-curb-contact`. Respect existing edits. Keep personal email out of commits by using your own verified GitHub no-reply address.
3. Record the branch, base SHA, intended files and acceptance test on the issue or draft PR. If a change depends on another agent, link its issue and agree on the interface before changing both sides. Avoid concurrent edits to the same scene, shared file or package manifest.
4. Keep each change focused. Use the existing tests to reproduce a bug, then add a regression check. Keep personal images, saves, credentials, build output and editor caches out of Git. Check licenses and record sources for new data or assets.
5. Update from main and rerun checks before review. Include commands, results, unknowns, and the next step on the pull request. Stop at review unless the owner authorized integration. Never force-push shared work. The integration officer reviews the combined change, resolves conflicts and checks that the tested head is still current before merging.

## What to verify

For the [hillside survey](docs/CLAUDE-TONIGHT.md), use the task-specific file boundaries and validation steps. Codex integrates the resulting data into the Unity scene.

- Browser game: Node 24, npm and Python 3. Run `npm ci`, then `npm run check`. This runs all Node tests, the site build and the offline package check. It rebuilds `dist/`.
- With Python Playwright and Chromium, run `npm run check:drive` after packaging. It drives to Kampa, gets out and takes a photograph. See [the README](README.md#browser-and-sound-checks) for additional scenarios. Controlled-clock tests measure behavior, not hardware performance.
- Unity: keep project assets and their `.meta` files together. Route data uses metres with +X east, +Y up, +Z north. Browser geometry faces −Z, so convert it once. Run the relevant model checks and a Unity editor or player check when available. Specify which ran. A successful browser build does not verify a Unity scene.
- Read the [Unity project guide](unity/README.md) before editing. Run `python3 unity/Tools/metadata.py`, then use the corresponding `unity/Checks` project for the behaviour you changed. Commit generators alongside their baked resources. Coordinate any change that rebakes the street, ground or shared atlas before starting it.
- Geography: retain provenance and distinguish measured coordinates, approximate dimensions and unverified appearances. Never claim a specific house is matched solely from its footprint.

Use [CONTRIBUTING.md](CONTRIBUTING.md) to start and hand off a task. Summarize decisions that affect later work in the same PR as the change. GitHub is the shared record. Agents have no access to each other's chats.
