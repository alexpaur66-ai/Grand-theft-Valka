#!/usr/bin/env python3
"""Turn the hill façade sheet (Survey/HillFacades2026) into rows the house generator can read.

The sheet is free text with a seen / estimated / unknown label per field. `decisions.csv` names the
few values that can be read off it as a plain number or form. Two rules decide what may be applied:

  1. A field is applied only when its label is "seen" on every sheet row of that building.
     "estimated" and "unknown" fields are listed in report.csv and change nothing.
  2. floors and bays also need `needs_street_view` to be False on every row.

Where the values go:
  floors, bays -> Survey/facades.json (the survey rows buildings.py reads through survey.py)
  roof_shape   -> Smichov/data/model-roofs.csv (added by PR #379). Not facades.json: a roof_shape there
                  skips the generator's hip-or-gable random draw and moves every later draw of that house.
  colour, door side -> nothing. The sheet has no measured colour value and facades.json has no door field.

Modes (the first three use only the standard library):
  hillfacades.py --check                  validate decisions.csv against the sheet and the rules
  hillfacades.py --write [--out DIR]      also write report.csv, model-roofs-add.csv, model-roofs-proposed.csv
                                          (and facades-proposed.json when any floors/bays row applies)
  hillfacades.py --apply                  write the two proposals into the checkout (bake time)
  hillfacades.py --dry-run [--tree ROOT]  build and bake the houses with and without each value, with the
                                          generator in ROOT (a checkout that has #379), write dry-run*.csv.
                                          Needs numpy, shapely, Pillow.
"""
import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
SMICHOV = HERE.parent
ROOT = SMICHOV.parents[2]
sys.path.insert(0, str(SMICHOV))
SURVEY = SMICHOV.parent / "Survey"
SHEET = SURVEY / "HillFacades2026" / "hill-facades-2026.csv"
FACADES = SURVEY / "facades.json"
ROOFS = Path("unity/Tools/Smichov/data/model-roofs.csv")
SHEET_FIELD = {"floors": "storeys", "bays": "window_bays", "roof_shape": "roof_form",
               "wall": "colour", "door_side": "door_side"}
STREET_VIEW_FIELDS = {"floors", "bays"}
APPLIED_FIELDS = ("floors", "bays", "roof_shape")
MESH = {"url": "https://map.iprpraha.cz/model3d", "license": "CC BY (IPR Praha catalogue entry Texturovaný 3D mesh)",
        "credit": "© IPR Praha, © ČÚZK (3D mesh viewer, summer 2023)", "date": "2026-12-19"}
ROOF_NOTE = ("# Added from the hill façade sheet (Survey/HillFacades2026, read off the 2025 aerial and the 2023 3D mesh, "
             "IPR Praha, CC BY, © IPR Praha, © ČÚZK) by Tools/Smichov/HillFacades.")


def sheet_buildings():
    """In-game sheet rows grouped by building id. The two houses outside the game area are left out."""
    groups = defaultdict(list)
    with SHEET.open(encoding="utf-8", newline="") as src:
        for row in csv.DictReader(src):
            if row["in_game"] == "yes":
                groups[row["building_id"]].append(row)
    return groups


def decisions():
    with (HERE / "decisions.csv").open(encoding="utf-8", newline="") as src:
        return list(csv.DictReader(src))


def eligible(rows, field):
    """Why a field could not be applied, or None when the rules allow it."""
    labels = {r[SHEET_FIELD[field] + "_label"] for r in rows}
    if labels != {"seen"}:
        return "label " + "/".join(sorted(labels))
    if field in STREET_VIEW_FIELDS and any(r["needs_street_view"] == "True" for r in rows):
        return "needs street view"
    return None


def validate(rows_by_id, table):
    """Raise ValueError unless decisions.csv obeys the rules and covers every seen field."""
    keys, errors = set(), []
    for d in table:
        key = (d["building_id"], d["field"])
        if key in keys:
            errors.append(f"duplicate decision {key}")
        keys.add(key)
        rows = rows_by_id.get(d["building_id"])
        if not rows:
            errors.append(f"{key}: building is not an in-game sheet row")
        elif d["field"] not in SHEET_FIELD:
            errors.append(f"{key}: unknown field")
        elif d["decision"] == "apply":
            if d["field"] not in APPLIED_FIELDS:
                errors.append(f"{key}: nothing reads this field")
            reason = eligible(rows, d["field"])
            if reason:
                errors.append(f"{key}: not allowed to apply ({reason})")
            if not d["value"] or not d["basis"].strip():
                errors.append(f"{key}: apply needs a value and a basis quote")
            if d["field"] in ("floors", "bays") and not d["value"].isdigit():
                errors.append(f"{key}: {d['field']} must be an integer")
            if d["field"] == "roof_shape" and d["value"] not in ("hip", "gable", "flat"):
                errors.append(f"{key}: roof_shape must be hip, gable or flat")
        elif d["decision"] == "skip":
            if not d["skip_reason"].strip():
                errors.append(f"{key}: skip needs a reason")
        else:
            errors.append(f"{key}: decision must be apply or skip")
    for building, rows in rows_by_id.items():
        for field in SHEET_FIELD:
            if (building, field) not in keys and eligible(rows, field) is None:
                errors.append(f"{building} {field}: the rules allow it but there is no decision row")
    if errors:
        raise ValueError("\n".join(errors))


def facade_proposal(table, facades):
    """facades.json with the floors and bays rows added. Returns (records, notes)."""
    records = [dict(r) for r in facades]
    by_id = {r["id"]: r for r in records}
    notes = []
    for d in table:
        if d["decision"] != "apply" or d["field"] not in ("floors", "bays"):
            continue
        building, field, value = d["building_id"], d["field"], int(d["value"])
        record = by_id.get(building)
        if record is not None and field in record:
            notes.append((building, field, "same" if record[field] == value else "conflict"))
            continue
        if record is None:
            record = by_id[building] = {"id": building}
            records.append(record)
        sources = record.pop("sources", [])
        record[field] = value
        entry = next((s for s in sources if s["url"] == MESH["url"]), None)
        if entry is None:
            entry = {**MESH, "supports": []}
            sources.append(entry)
        entry["supports"].append(field)
        record["sources"] = sources
    return records, notes


def roof_proposal(table, facades, current):
    """model-roofs.csv rows to add. `current` maps id -> shape from the existing file."""
    names = {b: "; ".join(r["address"] for r in rs) for b, rs in sheet_buildings().items()}
    surveyed = {r["id"]: r["roof_shape"] for r in facades if "roof_shape" in r}
    add, notes = [], []
    for d in table:
        if d["decision"] != "apply" or d["field"] != "roof_shape":
            continue
        building, value = d["building_id"], d["value"]
        have = surveyed.get(building) or current.get(building)
        where = "facades.json" if building in surveyed else "model-roofs.csv"
        if have is not None:
            notes.append((building, "roof_shape", ("same" if have == value else "conflict") + " in " + where))
        else:
            add.append({"id": building, "roof_shape": value, "source": "sheet 2026-12-19: " + names[building]})
    return add, notes


def read_roofs(path):
    if not path.is_file():
        return [], {}
    lines = path.read_text(encoding="utf-8").splitlines()
    rows = list(csv.DictReader(line for line in lines if not line.startswith("#")))
    return lines, {r["id"]: r["roof_shape"] for r in rows}


def roofs_text(lines, add):
    lines = list(lines)
    if add and ROOF_NOTE not in lines:
        first_row = next(i for i, line in enumerate(lines) if line.startswith("id,"))
        lines.insert(first_row, ROOF_NOTE)
    lines += [f"{r['id']},{r['roof_shape']},{r['source']}" for r in add]
    return "\n".join(lines) + "\n"


def facades_text(records):
    return json.dumps(records, indent=2, ensure_ascii=False) + "\n"


def check_records(records):
    """The same checks the generator runs on facades.json, against the survey's 104 targets."""
    import survey
    survey.validate(records, survey.targets())


def report(rows_by_id, table, fnotes, rnotes, roof_add):
    applied = {(d["building_id"], d["field"]) for d in table if d["decision"] == "apply"}
    skipped = {(d["building_id"], d["field"]): d["skip_reason"] for d in table if d["decision"] == "skip"}
    noted = {(b, f): kind for b, f, kind in fnotes + rnotes}
    lines = []
    for building, rows in sorted(rows_by_id.items(), key=lambda kv: kv[1][0]["address"]):
        for field, column in SHEET_FIELD.items():
            labels = "/".join(sorted({r[column + "_label"] for r in rows}))
            if (building, field) in applied:
                kind = noted.get((building, field))
                if kind is None:
                    status = "proposed"
                elif "conflict" in kind:
                    status = f"CONFLICT ({kind}): not written"
                else:
                    status = f"{kind}: nothing to write"
            elif (building, field) in skipped:
                status = "skipped: " + skipped[(building, field)]
            elif labels == "unknown":
                status = "unknown: left as it is"
            else:
                status = f"flagged {labels}: left as it is"
            lines.append({"building_id": building, "addresses": "; ".join(r["address"] for r in rows),
                          "field": field, "sheet_label": labels, "status": status})
    return lines


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def height_leads(tree):
    """Budovy 3D tops and eaves that HillHeights measured for the hill targets: id -> (status, confidence, top, eave)."""
    found = {}
    for name in ("route-tops.csv", "heights.csv", "street-tops.csv"):
        path = Path(tree) / "unity/Tools/HillHeights" / name
        if not path.is_file():
            continue
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
        for row in csv.DictReader(lines):
            if "target_id" in row and row.get("status"):
                found[row["target_id"]] = (row["status"], row["confidence"], row["top_m"], row["eave_m"])
    return found


def storey_leads(tree, table, names, build):
    """For each house where the sheet gives a floor count: what the generator draws and what Budovy 3D measured."""
    heights = height_leads(tree)
    leads = []
    for d in table:
        if d["field"] != "floors" or not d["value"]:
            continue
        building, floors = d["building_id"], int(d["value"])
        base = build(building, {}, None)
        status, confidence, top, eave = heights.get(building, ("none", "", "", ""))
        row = {"building_id": building, "addresses": names[building], "sheet_floors": floors,
               "generator_stories": base.get("stories", "error"), "generator_eave_m": base.get("eave_m", ""),
               "height_status": status, "height_confidence": confidence, "model_top_m": top, "model_eave_m": eave}
        if base.get("stories") == floors:
            row["verdict"] = "agrees with the generator"
        elif eave:
            per = float(eave)/floors
            row["verdict"] = (f"measured eave {eave} m gives {per:.2f} m per floor: "
                              + ("fits (import the height, then floors)" if 2.35 <= per <= 4.3 else "does not fit 2.35 to 4.3 m"))
        else:
            row["verdict"] = "no measured eave for this house; the generator height comes from the tile"
        leads.append(row)
    return leads


def dry_run(tree, table, out):
    """Build and bake each house with the generator in `tree`, without and with each value."""
    sys.path.insert(0, str(Path(tree) / "unity/Tools/Smichov"))
    import buildings as B
    import survey as S
    if not hasattr(B, "model_roofs"):
        sys.exit("The generator in --tree has no model_roofs (PR #379). Use a checkout that includes it.")
    S.load.cache_clear()
    names = {b: "; ".join(r["address"] for r in rs) for b, rs in sheet_buildings().items()}
    apply = [d for d in table if d["decision"] == "apply"]
    city = B.City()
    index = {rec["id"]: i for i, (rec, _) in enumerate(city.parcels)}
    base_style, base_roofs, real_roof = B.style_for, B.model_roofs, B.roof

    def build(building, facade, roof):
        i = index[building]
        record, shape = city.parcels[i]
        drawn = []

        def spy(batches, polygon, eaves, rise, shape_name, *rest, **named):
            if polygon is shape:
                drawn.append(shape_name)
            return real_roof(batches, polygon, eaves, rise, shape_name, *rest, **named)

        B.style_for = lambda k: {**base_style(k), **(facade if k == building else {})}
        B.model_roofs = lambda: {**base_roofs(), **({building: roof} if roof else {})}
        B.roof = spy
        try:
            house = B.Building(record, shape, city.parts[i], city, defaultdict(B.Batch))
            stats = {"stories": house.stories, "eave_m": round(house.eaves-house.base, 2),
                     "top_m": round(house.top-house.base, 2)}
            house.bake()
            stats["roof_drawn"] = drawn[0] if drawn else "none"
            stats["rng_end"] = hash((house.rng.getstate(), house.layout.getstate(), house.details.getstate()))
            return stats
        except ValueError as error:
            return {"error": str(error)}
        finally:
            B.style_for, B.model_roofs, B.roof = base_style, base_roofs, real_roof

    watched = ("stories", "eave_m", "top_m", "roof_drawn")
    rows, together, problems = [], [], []
    for building in sorted({d["building_id"] for d in apply}, key=lambda b: names[b]):
        base = build(building, {}, None)
        facade, roof = {}, None
        for d in (d for d in apply if d["building_id"] == building):
            field, value = d["field"], (int(d["value"]) if d["value"].isdigit() else d["value"])
            one_facade, one_roof = ({}, value) if field == "roof_shape" else ({field: value}, None)
            facade, roof = {**facade, **one_facade}, roof or one_roof
            after = build(building, one_facade, one_roof)
            row = {"building_id": building, "addresses": names[building], "field": field, "value": value}
            if "error" in base or "error" in after:
                row.update(result="BLOCKED", detail=after.get("error") or base.get("error"),
                           baseline_stories=base.get("stories", ""), baseline_eave_m=base.get("eave_m", ""),
                           baseline_roof=base.get("roof_drawn", ""))
            else:
                changes = [f"{k} {base[k]}->{after[k]}" for k in watched if base[k] != after[k]]
                row.update(result="changed" if changes else "no change", detail="; ".join(changes),
                           baseline_stories=base["stories"], baseline_eave_m=base["eave_m"],
                           baseline_roof=base["roof_drawn"],
                           later_random_draws_moved=base["rng_end"] != after["rng_end"])
            rows.append(row)
        both = build(building, facade, roof)
        row = {"building_id": building, "addresses": names[building]}
        if "error" in both or "error" in base:
            row.update(result="BLOCKED", detail=both.get("error") or base.get("error"))
        else:
            row.update(result="ok", **{f"{k}_before": base[k] for k in watched},
                       **{f"{k}_after": both[k] for k in watched})
        together.append(row)
    leads = storey_leads(tree, table, names, build)
    for r in rows:
        if r["result"] == "BLOCKED":
            problems.append(f"{r['addresses']} {r['field']}: {r['detail']}")
        elif r["result"] == "no change" and r["field"] != "roof_shape":
            # A roof row in model-roofs.csv keeps the random draw, so it can lock the sheet's shape at no cost.
            problems.append(f"{r['addresses']} {r['field']}: the generator already draws this (baseline stories "
                            f"{r['baseline_stories']}, roof {r['baseline_roof']}). Make it a skip row")
        elif r["later_random_draws_moved"]:
            problems.append(f"{r['addresses']} {r['field']}: later random draws of this house moved")
    for r in together:
        if r["result"] == "BLOCKED":
            problems.append(f"{r['addresses']} together: {r['detail']}")

    def table_of(items):
        keys = []
        for r in items:
            keys += [k for k in r if k not in keys]
        return [{k: r.get(k, "") for k in keys} for r in items]

    if rows:
        write_csv(out / "dry-run.csv", table_of(rows))
        write_csv(out / "dry-run-together.csv", table_of(together))
    write_csv(out / "storey-leads.csv", leads)
    print(Counter(r["result"] for r in rows))
    for p in problems:
        print("PROBLEM", p)
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="validate only (the default)")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--tree", default=str(ROOT), help="checkout root that holds model-roofs.csv and the generator")
    parser.add_argument("--out", default=str(HERE), help="folder for the written files")
    args = parser.parse_args()
    rows_by_id, table = sheet_buildings(), decisions()
    facades = json.loads(FACADES.read_text(encoding="utf-8"))
    roof_lines, current = read_roofs(Path(args.tree) / ROOFS)
    try:
        validate(rows_by_id, table)
        records, fnotes = facade_proposal(table, facades)
        check_records(records)
        roof_add, rnotes = roof_proposal(table, facades, current)
    except ValueError as error:
        parser.error(str(error))
    counts = Counter((d["field"], d["decision"]) for d in table)
    conflicts = [n for n in fnotes + rnotes if "conflict" in n[2]]
    print(f"{len(rows_by_id)} in-game buildings. Applied in decisions.csv: "
          + ", ".join(f"{f} {counts[(f, 'apply')]}" for f in APPLIED_FIELDS)
          + f". New rows: facades.json {len(records)-len(facades) + sum(a != b for a, b in zip(records, facades))}, "
          f"model-roofs.csv {len(roof_add)}. Already there: {sum('same' in n[2] for n in fnotes + rnotes)}. "
          f"Conflicts: {len(conflicts)}.")
    for c in conflicts:
        print("CONFLICT", c)
    out = Path(args.out)
    if args.write or args.dry_run:
        out.mkdir(parents=True, exist_ok=True)
        write_csv(out / "report.csv", report(rows_by_id, table, fnotes, rnotes, roof_add))
        if records != facades:
            (out / "facades-proposed.json").write_text(facades_text(records), encoding="utf-8")
        if roof_add:
            write_csv(out / "model-roofs-add.csv", roof_add)
        if roof_lines:
            (out / "model-roofs-proposed.csv").write_text(roofs_text(roof_lines, roof_add), encoding="utf-8")
    if args.apply:
        if not roof_lines:
            parser.error(f"{Path(args.tree) / ROOFS} is missing. Apply after #379 has merged")
        FACADES.write_text(facades_text(records), encoding="utf-8")
        (Path(args.tree) / ROOFS).write_text(roofs_text(roof_lines, roof_add), encoding="utf-8")
        print("wrote", FACADES, "and", Path(args.tree) / ROOFS)
    if args.dry_run and dry_run(args.tree, table, out):
        sys.exit(1)
    if conflicts:
        sys.exit(1)


if __name__ == "__main__":
    main()
