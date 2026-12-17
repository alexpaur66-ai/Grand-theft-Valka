using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;
using PragueDrive;
using static System.MathF;

// Explains a jolt from the baked ground and from mapped features nearby.
sealed class GroundEvidence
{
    readonly DistrictGround ground;
    readonly List<(Vector2 p, string what)> features = new();
    readonly List<Vector2> rails = new();

    public GroundEvidence(DistrictGround ground, string signalsCsv, string trackCsv)
    {
        this.ground = ground;
        var rows = signalsCsv.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        var head = rows[0].Trim().Split(',');
        int cls = Array.IndexOf(head, "class"), id = Array.IndexOf(head, "osm_id"),
            xi = Array.IndexOf(head, "x_m"), zi = Array.IndexOf(head, "z_m");
        for (int i = 1; i < rows.Length; ++i)
        {
            var v = rows[i].Trim().Split(',');
            if (v.Length <= zi || v[xi] == "") continue;
            features.Add((new Vector2(float.Parse(v[xi], CultureInfo.InvariantCulture), float.Parse(v[zi], CultureInfo.InvariantCulture)),
                          $"{v[cls]} node {v[id]}"));
        }
        var track = trackCsv.Split('\n', StringSplitOptions.RemoveEmptyEntries);
        for (int i = 1; i < track.Length; ++i)
        {
            var v = track[i].Split(',');
            rails.Add(new Vector2(float.Parse(v[0], CultureInfo.InvariantCulture), float.Parse(v[1], CultureInfo.InvariantCulture)));
        }
    }

    public readonly struct Step
    {
        public readonly float Height, X, Z;
        public readonly DriveSurfaceKind Low, High;
        public Step(float h, float x, float z, DriveSurfaceKind low, DriveSurfaceKind high) { Height = h; X = x; Z = z; Low = low; High = high; }
        public override string ToString() => Height < .005f ? "no step" :
            $"{Height * 100:F1} cm {(Low == High ? Low.ToString().ToLowerInvariant() + " seam" : $"{Low.ToString().ToLowerInvariant()}→{High.ToString().ToLowerInvariant()}")}";
    }

    // Largest sudden height change (over 1 cm of travel) under any of the
    // four wheel tracks within ±0.8 m along the heading.
    public Step Under(float x, float z, float yaw)
    {
        float s = Sin(yaw * PI / 180), c = Cos(yaw * PI / 180);
        var best = new Step(0, x, z, DriveSurfaceKind.Asphalt, DriveSurfaceKind.Asphalt);
        for (int w = 0; w < 4; ++w)
        {
            float side = (w & 1) == 0 ? -DriveModel.Track : DriveModel.Track, end = w < 2 ? DriveModel.Axle : -DriveModel.Axle;
            float wx = x + side * c + end * s, wz = z - side * s + end * c;
            var prev = ground.Sample(wx - .8f * s, wz - .8f * c);
            for (float d = -.79f; d <= .8f; d += .01f)
            {
                float px = wx + d * s, pz = wz + d * c;
                var cur = ground.Sample(px, pz);
                float h = Abs(cur.Height - prev.Height);
                if (h > best.Height)
                {
                    bool up = cur.Height > prev.Height;
                    best = new Step(h, px, pz, up ? prev.Kind : cur.Kind, up ? cur.Kind : prev.Kind);
                }
                prev = cur;
            }
        }
        return best;
    }

    public string Mapped(float x, float z)
    {
        var p = new Vector2(x, z);
        string near = "";
        float best = 12f;
        foreach (var (f, what) in features)
        {
            float d = Vector2.Distance(p, f);
            if (d < best) { best = d; near = $"{what} at {d:F1} m"; }
        }
        float rail = float.PositiveInfinity;
        for (int i = 1; i < rails.Count; ++i)
        {
            var a = rails[i - 1]; var b = rails[i]; var l = b - a;
            float t = Math.Clamp(Vector2.Dot(p - a, l) / Math.Max(l.LengthSquared(), 1e-6f), 0, 1);
            rail = Min(rail, Vector2.Distance(p, a + t * l));
        }
        string tram = rail < 2.5f ? $"tram track {rail:F1} m" : "";
        if (near == "" && tram == "") return "none mapped";
        return near == "" ? tram : tram == "" ? near : near + "; " + tram;
    }

    // Sudden steps (>= 2 cm over 1 cm of travel) along the five lines a GT's
    // wheels can use: the gold line and ±0.77 m, ±1.5 m beside it.
    public List<(float s, float offset, Step step)> Corridor(RouteDriver route, float spacing = .01f)
    {
        var found = new List<(float, float, Step)>();
        foreach (float offset in new[] { -1.5f, -.77f, 0f, .77f, 1.5f })
        {
            Vector2 Point(float st)
            {
                var a = route.At(st); var f = Vector2.Normalize(route.At(st + .5f) - route.At(st - .5f));
                return a + offset * new Vector2(f.Y, -f.X);
            }
            var q = Point(0); var prev = ground.Sample(q.X, q.Y);
            float lastS = -10;
            for (float st = spacing; st < route.Length; st += spacing)
            {
                var p = Point(st);
                var cur = ground.Sample(p.X, p.Y);
                float h = Abs(cur.Height - prev.Height);
                if (h >= .02f)
                {
                    bool up = cur.Height > prev.Height;
                    var step = new Step(h, p.X, p.Y, up ? prev.Kind : cur.Kind, up ? cur.Kind : prev.Kind);
                    if (found.Count > 0 && st - lastS < .5f && found[^1].Item2 == offset)
                    {
                        if (found[^1].Item3.Height < h) found[^1] = (st, offset, step);
                    }
                    else found.Add((st, offset, step));
                    lastS = st;
                }
                prev = cur;
            }
        }
        found.Sort((a, b) => b.Item3.Height.CompareTo(a.Item3.Height));
        return found;
    }

    // The first lip (>= 2 cm rise within 2 cm) met when stepping sideways
    // from the gold line every 2 m, up to 12 m each side. Its full height is
    // measured 6 cm either side. Lips under a static obstacle are marked.
    public List<(float s, int side, float offset, float height, DriveSurfaceKind low, DriveSurfaceKind high, bool blocked, float x, float z)>
        Kerbs(RouteDriver route, DriveObstacle[] obstacles, float spacing = 2f)
    {
        var list = new List<(float, int, float, float, DriveSurfaceKind, DriveSurfaceKind, bool, float, float)>();
        for (float st = 1; st < route.Length - 1; st += spacing)
        {
            var a = route.At(st); var f = Vector2.Normalize(route.At(st + .5f) - route.At(st - .5f));
            var right = new Vector2(f.Y, -f.X);
            foreach (int side in new[] { -1, 1 })
            {
                var prev = ground.Sample(a.X, a.Y);
                for (float o = .02f; o <= 12f; o += .02f)
                {
                    var p = a + side * o * right;
                    var cur = ground.Sample(p.X, p.Y);
                    if (cur.Height - prev.Height >= .02f)
                    {
                        var lo = a + side * (o - .08f) * right; var hi = a + side * (o + .06f) * right;
                        var l = ground.Sample(lo.X, lo.Y); var h = ground.Sample(hi.X, hi.Y);
                        bool blocked = false;
                        foreach (var b in obstacles)
                        {
                            float dx = p.X - b.X, dz = p.Y - b.Z;
                            if (Abs(dx) > 6 || Abs(dz) > 6) continue;
                            float u = dx * b.C - dz * b.S, v = dx * b.S + dz * b.C;
                            if (Abs(u) <= b.HalfWidth + .05f && Abs(v) <= b.HalfLength + .05f) { blocked = true; break; }
                        }
                        list.Add((st, side, o, h.Height - l.Height, l.Kind, h.Kind, blocked, p.X, p.Y));
                        break;
                    }
                    prev = cur;
                }
            }
        }
        return list;
    }
}
