"""Find where the game's own traffic paths cross the mapped tram line.

Reads two shipped resources (read-only):
  Assets/PragueDrive/Resources/Transit/Track.csv   tram centre line, X east, Z north
  Assets/PragueDrive/Resources/Traffic/Lanes.csv   traffic paths used by StreetTraffic
  Assets/PragueDrive/Resources/Smichov/Route.csv   the player's drive line (s = 0 at Anděl)

Writes paths.csv: for each traffic path and the drive line, how often it
crosses the tram centre line and how close it comes. wheel_gap_m is the
closest distance minus half the gauge minus the GT's half track: the room
left between a centred GT's nearer wheel and the nearer rail.

  python3 survey.py          write paths.csv
  python3 survey.py --check  fail if paths.csv is not current
"""
import csv, io, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "..", "..", "Assets", "PragueDrive", "Resources")
TRACK = os.path.join(RES, "Transit", "Track.csv")
LANES = os.path.join(RES, "Traffic", "Lanes.csv")
ROUTE = os.path.join(RES, "Smichov", "Route.csv")
OUT = os.path.join(HERE, "paths.csv")
# RailCrossings.HalfGauge and DriveModel.Track (GT half track), both in metres.
HALF_GAUGE = 1.435 / 2
GT_HALF_TRACK = .766


def track():
    rows = list(csv.DictReader(open(TRACK, encoding="utf-8")))
    pts = [(float(r["x"]), float(r["z"])) for r in rows]
    andel = [i for i, r in enumerate(rows) if r["andel"] != "0"]
    return pts, rows, andel


def lanes():
    out, name, pts = [], None, []
    with open(LANES, encoding="utf-8") as f:
        next(f)
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("@"):
                if pts:
                    out.append((name, pts))
                name, pts = line[1:].split(",")[0], []
                continue
            c = line.split(",")
            pts.append((float(c[0]), float(c[1]), float(c[2])))
    if pts:
        out.append((name, pts))
    # The drive line has no speed limit column; nan marks "not given".
    with open(ROUTE, encoding="utf-8") as f:
        route = [(float(r["x"]), float(r["z"]), float("nan")) for r in csv.DictReader(f)]
    out.append(("Route", route))
    return out


def seg_cross(a, b, c, d):
    # Intersection parameters of segments ab and cd, or None.
    rx, rz = b[0] - a[0], b[1] - a[1]
    sx, sz = d[0] - c[0], d[1] - c[1]
    den = rx * sz - rz * sx
    if abs(den) < 1e-12:
        return None
    qx, qz = c[0] - a[0], c[1] - a[1]
    t = (qx * sz - qz * sx) / den
    u = (qx * rz - qz * rx) / den
    if 0 <= t < 1 and 0 <= u < 1:
        return t, u
    return None


def dist_to(p, tp):
    best = (float("inf"), 0)
    for i in range(len(tp) - 1):
        a, b = tp[i], tp[i + 1]
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = dx * dx + dz * dz
        if L < 1e-12:
            continue
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dz) / L))
        d = math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dz)
        if d < best[0]:
            best = (d, i)
    return best


def survey():
    tp, trows, andel = track()
    rows = []
    for li, (name, pts) in enumerate(lanes()):
        crossings = 0
        for j in range(len(pts) - 1):
            a, b = pts[j], pts[j + 1]
            for i in range(len(tp) - 1):
                if seg_cross(a, b, tp[i], tp[i + 1]):
                    crossings += 1
        d, at, row = float("inf"), None, 0
        for p in pts:
            dd, i = dist_to(p, tp)
            if dd < d:
                d, at, row = dd, p, i
        rows.append({
            "path": li, "name": name, "points": len(pts),
            "crosses_track": crossings,
            "closest_m": f"{d:.2f}",
            "wheel_gap_m": f"{d - HALF_GAUGE - GT_HALF_TRACK:.2f}",
            "x": f"{at[0]:.3f}", "z": f"{at[1]:.3f}",
            "track_row": row + 2,
        })
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue(), rows


def main():
    text, rows = survey()
    if "--check" in sys.argv:
        cur = open(OUT, encoding="utf-8").read() if os.path.exists(OUT) else ""
        if cur != text:
            sys.exit("paths.csv is out of date: run survey.py")
        print(f"paths.csv current: {len(rows)} paths")
        return
    open(OUT, "w", encoding="utf-8", newline="\n").write(text)
    for r in rows:
        print(r["name"], r["crosses_track"], r["closest_m"], r["wheel_gap_m"], r["track_row"])


if __name__ == "__main__":
    main()
