#!/usr/bin/env python3
"""Lock board: open PRs, their files, and every overlap. Reads `gh api` only.

Usage: python3 scripts/lock-board.py [--repo OWNER/NAME] [--files]
Overlaps: two or more PRs touching one file, and any PR touching a bake pack
(*.bytes baked resources, which take one change at a time).
"""
import argparse
import json
import subprocess
import sys
from collections import defaultdict

REPO = "alexpaur66-ai/Grand-theft-Valka"


def is_bake_pack(path):
    return path.endswith(".bytes")


def find_overlaps(pr_files):
    """pr_files: {pr_number: [paths]} -> (shared, packs).
    shared: {path: [prs]} for paths in 2+ PRs; packs: {path: [prs]} for any bake pack."""
    by_file = defaultdict(set)
    for pr, files in pr_files.items():
        for f in files:
            by_file[f].add(pr)
    shared = {f: sorted(p) for f, p in by_file.items() if len(p) > 1}
    packs = {f: sorted(p) for f, p in by_file.items() if is_bake_pack(f)}
    return dict(sorted(shared.items())), dict(sorted(packs.items()))


def pair_counts(pr_files):
    shared, _ = find_overlaps(pr_files)
    pairs = defaultdict(int)
    for prs in shared.values():
        for i, a in enumerate(prs):
            for b in prs[i + 1:]:
                pairs[(a, b)] += 1
    return dict(sorted(pairs.items()))


def render(titles, pr_files, show_files=False):
    shared, packs = find_overlaps(pr_files)
    out = [f"Open PRs: {len(pr_files)}", ""]
    for pr in sorted(pr_files, reverse=True):
        out.append(f"#{pr} {titles.get(pr, '')} ({len(pr_files[pr])} files)")
        if show_files:
            out += [f"    {f}" for f in sorted(pr_files[pr])]
    out += ["", f"Bake packs touched by open PRs: {len(packs)}"]
    for f, prs in packs.items():
        flag = "  CLASH" if len(prs) > 1 else ""
        out.append(f"  {f}: " + ", ".join(f"#{p}" for p in prs) + flag)
    out += ["", f"Files in two or more PRs: {len(shared)}"]
    for f, prs in shared.items():
        out.append(f"  {f}: " + ", ".join(f"#{p}" for p in prs))
    out += ["", "PR pairs sharing files:"]
    for (a, b), n in pair_counts(pr_files).items():
        out.append(f"  #{a} + #{b}: {n} file(s)")
    return "\n".join(out)


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"gh api {path} failed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def paged(path):
    page, items = 1, []
    while True:
        sep = "&" if "?" in path else "?"
        chunk = gh(f"{path}{sep}per_page=100&page={page}")
        items += chunk
        if len(chunk) < 100:
            return items
        page += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--files", action="store_true", help="list every file per PR")
    a = ap.parse_args()
    prs = paged(f"repos/{a.repo}/pulls?state=open")
    titles = {p["number"]: p["title"] for p in prs}
    pr_files = {n: [f["filename"] for f in paged(f"repos/{a.repo}/pulls/{n}/files")]
                for n in titles}
    print(render(titles, pr_files, a.files))


if __name__ == "__main__":
    main()
