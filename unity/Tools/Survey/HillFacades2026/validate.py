#!/usr/bin/env python3
"""Validate hill-facades-2026.csv. Run: python3 -I validate.py"""
import csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["storeys", "window_bays", "roof_form", "colour", "door_side", "fence_garden"]
LABELS = {"seen", "estimated", "unknown"}
rows = list(csv.DictReader(open(os.path.join(HERE, "hill-facades-2026.csv"), encoding="utf-8")))
errs = []
if len(rows) != 49:
    errs.append(f"expected 49 address rows, got {len(rows)}")
if len({r["address"] for r in rows}) != len(rows):
    errs.append("duplicate address")
for r in rows:
    a = r["address"]
    for f in FIELDS:
        if r[f + "_label"] not in LABELS:
            errs.append(f"{a}: bad label for {f}")
        if r[f + "_label"] != "unknown" and not r[f].strip():
            errs.append(f"{a}: {f} empty but not unknown")
    if not r["evidence_files"].strip():
        errs.append(f"{a}: no evidence_files")
    if r["evidence_files"] != "none usable":
        for e in r["evidence_files"].split(";"):
            if "[" not in e or not e.endswith("]"):
                errs.append(f"{a}: evidence entry {e!r} lacks a confidence tag")
for e in errs:
    print("FAIL", e)
print(("FAILED" if errs else "OK"), len(rows), "rows")
sys.exit(1 if errs else 0)
