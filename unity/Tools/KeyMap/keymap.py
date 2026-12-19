#!/usr/bin/env python3
"""List every keyboard key the Unity game reads and fail on clashes.

  python3 -I unity/Tools/KeyMap/keymap.py check [--root REPO]
  python3 -I unity/Tools/KeyMap/keymap.py sheet [--root REPO]

keymap.json declares each key, where it works and what it does. `check`
scans unity/Assets/**/*.cs for KeyCode.<Name> and fails when
  1. the code reads a key the table does not declare,
  2. the table declares a key the code no longer reads (unless marked pending),
  3. one key has two meanings in overlapping contexts,
  4. the number of source lines reading a key differs from the table's
     `reads`, which is how a second use of a key in code gets noticed.
Only the keyboard is covered. Mouse, Xbox pad and the scripted smoke run
(PragueSmokeRun.cs) are skipped. Standard library only.
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ATOMS = ["title", "map", "explorer", "mixer", "photo", "replay", "car", "foot", "indoors"]
GROUPS = {"play": ["title", "map", "car", "foot", "indoors"], "drive": ["car", "foot", "indoors"]}
SKIP_FILES = {"PragueSmokeRun.cs"}
IGNORE_KEYS = {"None"}
# Alpha2..Alpha6 are read by one loop from Alpha1 (Destinations in PragueGame.cs).
ALIASES = {f"Alpha{i}": "Alpha1" for i in range(2, 7)}


def expand(contexts):
    out = set()
    for c in contexts:
        if c in GROUPS: out.update(GROUPS[c])
        elif c in ATOMS: out.add(c)
        else: raise SystemExit(f"unknown context {c!r}")
    return out


def scan(root):
    found = {}
    for p in sorted((root / "unity" / "Assets").rglob("*.cs")):
        if p.name in SKIP_FILES: continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for m in re.finditer(r"KeyCode\.([A-Za-z0-9]+)", line):
                k = ALIASES.get(m.group(1), m.group(1))
                if k not in IGNORE_KEYS:
                    found.setdefault(k, []).append(f"{p.relative_to(root)}:{n}")
    return found


def load():
    return json.loads((HERE / "keymap.json").read_text(encoding="utf-8"))["keys"]


def check(root):
    rows, code, bad = load(), scan(root), []
    declared = {r["key"] for r in rows}
    for k in sorted(set(code) - declared):
        bad.append(f"undeclared key {k}, read at {code[k][0]}")
    for r in rows:
        if r["key"] not in code and not r.get("pending"):
            bad.append(f"declared key {r['key']} is not read by any code ({r['action']})")
    for r in rows:
        if "reads" in r and r["key"] in code and len(code[r["key"]]) != r["reads"]:
            bad.append(f"key {r['key']} is read on {len(code[r['key']])} lines, table expects {r['reads']}: "
                       + ", ".join(code[r["key"]]) + " (review the rows, then update reads)")
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["key"] != b["key"]: continue
            both = expand(a["contexts"]) & expand(b["contexts"])
            if both:
                bad.append(f"key {a['key']} bound twice in {sorted(both)}: '{a['action']}' and '{b['action']}'")
    keys = sorted(declared)
    print(f"{len(keys)} keys declared, {len(code)} read by code, {len(rows)} bindings")
    for b in bad: print("FAIL", b)
    if not bad: print("OK no clashes")
    return 1 if bad else 0


def pretty(k):
    k = re.sub(r"^Alpha", "", k)
    return {"UpArrow": "Up", "DownArrow": "Down", "LeftArrow": "Left", "RightArrow": "Right",
            "Return": "Enter", "KeypadEnter": "Num Enter", "Escape": "Esc", "Slash": "/",
            "LeftShift": "Shift", "RightShift": "Shift"}.get(k, k)


def sheet():
    order = ["Move", "Car", "Walk", "Photo", "Replay", "Map", "Look", "World"]
    out = []
    for g in order:
        merged = {}
        for r in load():
            if r["sheet"] != g: continue
            if r["key"] == "Alpha1": key = "1 to 6"
            else: key = pretty(r["key"])
            merged.setdefault(r["action"], []).append(key)
        out.append(f"**{g}**\n")
        for action, ks in merged.items():
            out.append(f"- `{' / '.join(dict.fromkeys(ks))}` {action}")
        out.append("")
    print("\n".join(out))
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    root = Path(args[args.index("--root") + 1]) if "--root" in args else HERE.parents[2]
    cmd = args[0] if args else "check"
    sys.exit(sheet() if cmd == "sheet" else check(root))
