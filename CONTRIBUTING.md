# Work on Prague Drive

[Project plan](docs/PLAN.md) · [Shared agent instructions](AGENTS.md) · [Tasks](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues) · [Pull requests](https://github.com/alexpaur66-ai/Grand-theft-Valka/pulls)

## Send a task to another agent

Open one [task](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/new?template=task.yml) per outcome. Include the goal, the part of the project the agent can change, and what the reviewer should test. Use this prompt with the issue number filled in.

> Work on issue #NUMBER in https://github.com/alexpaur66-ai/Grand-theft-Valka. Read AGENTS.md, docs/PLAN.md, the issue and related pull requests. Start from the latest main in your own branch, state which files you will touch, run the checks and open a pull request. Include results and anything still uncertain. Leave merging to the integrator.

A public repository allows reading. To propose code without write access, fork the repo and open a pull request from the fork. Never share credentials in a prompt, issue or commit. Relay the PR link to the integrator. Each agent should check its issue and related reviews again when resuming.

## Start from a clean checkout

Use Node.js 24 and Python 3. Use your own GitHub no-reply address from [email settings](https://github.com/settings/emails) in this clone. Replace the example branch with your task.

```sh
git clone https://github.com/alexpaur66-ai/Grand-theft-Valka.git
cd Grand-theft-Valka
git switch -c agent/42-curb-contact origin/main
npm ci
npm run check
```

If the home directory is read-only, set a writable npm cache, e.g. `npm ci --cache /tmp/prague-drive-npm`. To play locally run `npm run dev`. For parallel work on one computer, give each branch a separate worktree and port.

## Test and hand off

Run the [browser smoke test](README.md#browser-and-sound-checks) after building. In a Python virtual environment with Playwright available, a single check is enough to start.

```sh
python3 -m pip install playwright==1.62.0
python3 -m playwright install chromium
npm run check:drive
```

Commit only the intended files. Fetch the latest main, integrate any intervening changes in the task branch, and rerun the affected tests before pushing. If another agent changes a shared interface, describe the exact incompatibility on the PR and link the dependency. For agents without issue access, include the same information in the PR body or return a patch made with `git format-patch --stdout origin/main..HEAD`.

Each handoff should answer four questions.

- What changed and where can I try it?
- Which revision, commands and specific player actions passed?
- What remains uncertain, including anything the environment could not test?
- Which branch, issue or decision comes next?

## Review

Review the diff, the changed interfaces and the latest checks on the combined branch. Test gameplay changes with a real drive. Resolve outstanding review threads and confirm the pull request is current before merging. Recheck main after merging. If a regression escapes, revert the affected change in a new PR and retain a test for the failure. Keep the public history intact.

## Main branch protection

The [Prague Drive workflow](.github/workflows/prague-drive.yml) runs on pull requests. A check can fail without blocking a merge unless the repository enforces a rule. The owner can import [this branch ruleset](.github/rulesets/prague-drive-main.json) under **Settings → Rules → Rulesets → New ruleset → Import a ruleset**. Inspect and activate it for `main` only. It requires a current pull request, resolved review threads and the specific GitHub Actions check **Test, package and drive**. It also blocks force pushes and deletion. It allows a solo maintainer to integrate passing work without a second account.
