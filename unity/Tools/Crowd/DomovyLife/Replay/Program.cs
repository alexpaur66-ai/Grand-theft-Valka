// Scratch StreetLife replay for the DomovyLife rows (tasks 185–187).
// Loads the production Promenades.csv (rows.csv appended if absent). Nothing in
// Resources is changed. Run: dotnet run -c Release --project unity/Tools/Crowd/DomovyLife/Replay
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using static System.MathF;

internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly string Track = File.ReadAllText(Root+"Track.csv");
    const int First = 213;
    static readonly string[] Production = File.ReadAllLines(Root+"Promenades.csv");
    static readonly string[] Extra = File.ReadAllLines(Root+"rows.csv").Skip(1).Where(l => l.Length > 0).ToArray();
    // The stable slice sits before HillLife. Remove only this group from the
    // comparison, so the merged replay uses the installed crowd exactly once.
    static readonly bool Integrated = Production.Skip(First+1).Take(Extra.Length).SequenceEqual(Extra);
    static int failures;

    static void Check(bool ok, string message)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + message);
        if (!ok) failures++;
    }

    static DriveObstacle Walker(Vector2 p) => new DriveObstacle(p.X, p.Y, .28f, .28f, 0);

    // The two mapped approaches (DomovyEdge/sources.json): Ostrovského along
    // footway 377460101 to the main door, and the Stroupežnického sidewalk
    // 141693320 round E2, then into the E2 stair mouth.
    static readonly Vector2[][] Approaches =
    {
        new[] { new Vector2(-80.91f,-349.77f), new Vector2(-80.28f,-353.31f), new Vector2(-76.67f,-373.34f) },
        new[] { new Vector2(-31.97f,-388.08f), new Vector2(-27.9f,-414.57f), new Vector2(-41.73f,-417.68f),
                new Vector2(-41.16f,-421.57f), new Vector2(-40.0f,-420.6f), new Vector2(-36.5f,-419.9f) },
    };

    static void Main()
    {
        if (Production.Length < First+1 || Extra.Length != 3 || !Integrated && Production.Length != First+1)
            throw new InvalidDataException("Expected the original table or DomovyLife at resident indices 213–215");
        var original = Integrated ? Production.Take(First+1).Concat(Production.Skip(First+1+Extra.Length)) : Production;
        var merged = Integrated ? Production : Production.Concat(Extra);
        var baseline = new StreetLife(string.Join("\n", original), Ground, Track);
        var street = new StreetLife(string.Join("\n", merged), Ground, Track);
        Check(street.Residents.Length == baseline.Residents.Length + Extra.Length,
            $"{street.Residents.Length} combined residents with {Extra.Length} DomovyLife rows at {First}–{First+Extra.Length-1}");
        var added = street.Residents.Skip(First).Take(Extra.Length).ToArray();

        // Static placement, as in Checks/Crowd: pavement and 0.43 m from every obstacle box.
        foreach (var r in added)
        {
            int n = Math.Max(1, (int)Ceiling(Vector2.Distance(r.Start, r.End)*5));
            float worst = float.MaxValue;
            bool paved = true;
            for (int k = 0; k <= n; k++)
            {
                var p = Vector2.Lerp(r.Start, r.End, (float)k/n);
                paved &= Ground.Sample(p.X, p.Y).Kind == DriveSurfaceKind.Sidewalk;
                foreach (var box in Ground.Obstacles)
                {
                    float x = p.X-box.X, z = p.Y-box.Z;
                    worst = Min(worst, Max(Abs(x*box.C-z*box.S)-box.HalfWidth, Abs(x*box.S+z*box.C)-box.HalfLength));
                }
            }
            Check(paved && worst > .43f, $"role {r.Role} at {r.Start}: on pavement, {worst:F2} m from the nearest obstacle box");
        }

        foreach (int hz in new[] { 10, 60, 144 })
        {
            Idle(street, added, hz);
            foreach (var path in Approaches)
            {
                var (seen, near, yields) = Approach(street, added, path, hz);
                var (seen0, near0, _) = Approach(baseline, Array.Empty<StreetLife.Resident>(), path, hz);
                Check(near == 0 && near0 == 0,
                    $"{hz} Hz walk {path[0]} -> {path[^1]}: {seen} new-resident sightings, no visible body within 0.10 m of the player " +
                    $"(production {seen0} sightings), {yields} give-way frames by new residents");
            }
        }
        Console.WriteLine(failures == 0 ? "All DomovyLife replay checks passed" : $"{failures} failures");
        Environment.Exit(failures == 0 ? 0 : 1);
    }

    // Observer stands in the court for 150 s with the GT left at Anděl.
    static void Idle(StreetLife street, StreetLife.Resident[] added, int hz)
    {
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        var observer = Walker(new Vector2(-62, -395));
        float dt = 1f/hz;
        var lo = added.Select(_ => float.MaxValue).ToArray();
        var hi = added.Select(_ => float.MinValue).ToArray();
        float closest = float.MaxValue, canopy = float.MaxValue;
        int frames = (int)(150*hz), visible = 0;
        for (int f = 0; f < frames; f++)
        {
            street.Step(car, dt, observer);
            for (int i = 0; i < added.Length; i++)
            {
                var r = added[i];
                if (!r.Visible) continue;
                visible++;
                var span = r.End - r.Start;
                float t = span.LengthSquared() > 0 ? Vector2.Dot(r.Position - r.Start, span)/span.LengthSquared() : 0;
                lo[i] = Min(lo[i], t); hi[i] = Max(hi[i], t);
                foreach (var o in street.Residents)
                {
                    if (o == r || !o.Visible || o.Role == 4) continue;
                    float d = Vector2.Distance(o.Position, r.Position);
                    closest = Min(closest, d);
                    if (Umbrellas.Eligible(r) && Umbrellas.Eligible(o)) canopy = Min(canopy, d);
                }
            }
        }
        for (int i = 0; i < added.Length; i++)
            if (added[i].Role == 0)
                Check(lo[i] < .03f && hi[i] > .97f, $"{hz} Hz idle 150 s: walker {i} covers {lo[i]:F2}..{hi[i]:F2} of its span");
        Check(visible == frames*added.Length && closest > .98f,
            $"{hz} Hz idle 150 s: new residents always visible, closest other person {closest:F2} m");
        // Two open canopies are 2 x 0.50 m across; the production check reports 3.27 m at the six starts.
        Check(canopy > 2*Umbrellas.Radius + .5f,
            $"{hz} Hz idle 150 s: {added.Count(Umbrellas.Eligible)} of {added.Length} new residents carry an umbrella, " +
            $"closest other carrier {(canopy == float.MaxValue ? "none" : canopy.ToString("F2") + " m")}");
    }

    // A player on foot walks the path at 1.4 m/s; count visible people overlapping the player square.
    static (int seen, int near, int yields) Approach(StreetLife street, StreetLife.Resident[] added, Vector2[] path, int hz)
    {
        var car = new DriveModel();
        var start = Map.Starts[0];
        car.Reset(start.X, start.Z, start.Yaw);
        street.Reset(car);
        float dt = 1f/hz, speed = 1.4f;
        var pos = path[0];
        int leg = 1, seen = 0, near = 0, yields = 0;
        var marked = new HashSet<StreetLife.Resident>(added);
        // Let people settle with the player standing at the start.
        for (int f = 0; f < 3*hz; f++) street.Step(car, dt, Walker(pos));
        while (leg < path.Length)
        {
            var to = path[leg];
            var d = to - pos;
            float step = speed*dt;
            if (d.Length() <= step) { pos = to; leg++; }
            else pos += Vector2.Normalize(d)*step;
            var w = Walker(pos);
            street.Step(car, dt, w);
            foreach (var r in street.Residents)
            {
                if (!r.Visible || r.DistanceSquared > 30*30) continue;
                if (marked.Contains(r)) { seen++; if (r.Yielding) yields++; }
                float gap = Max(Abs(r.Position.X-pos.X), Abs(r.Position.Y-pos.Y)) - .28f - .23f;
                if (r.Role != 4 && gap < -.13f) near++;
            }
        }
        return (seen, near, yields);
    }
}
