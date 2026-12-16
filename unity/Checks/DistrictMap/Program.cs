using System;
using System.IO;
using System.Linq;
using PragueDrive;

static class Program
{
    static string Data(string name) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, name));
    static void Check(bool ok, string label)
    {
        if (!ok) throw new Exception(label);
    }
    static void Main()
    {
        var map = new FreeDriveMap(Data("Route.csv"));
        var directory = new DistrictDirectory(map, Data("Streets.txt"), Data("Places.txt"));
        Check(directory.StreetCount == 47 && directory.Results.Count == 12, "District coverage");
        Check(directory.Results.Any(p => p.Name == "Anděl" && p.Kind == "Stop"), "First stop");
        Check(directory.Results.Count(p => p.Kind == "Junction") == 4, "Four mapped junctions");
        foreach (var p in directory.Results)
            Check(FreeDriveMap.EdgeDistance(p.X, p.Z) >= 0, p.Name);
        foreach (var (query, name) in new[] {
            (" AnDel", "Anděl"), ("divci  hrady", "Dívčí hrady"),
            ("DEvinem", "Pod Děvínem"), ("u stareho", "U Starého židovského hřbitova"),
            ("krizova","Křížová"), ("  Na KonvaRce", "Na Konvářce"), ("SPRAva", "Správa sociálního zabezpečení") })
        {
            directory.Find(query);
            Check(directory.Results.Count > 0 && directory.Results[0].Name == name, query);
        }
        directory.Find("krizova");
        Check(directory.Results.Any(p => p.Kind == "Stop") &&
              directory.Results.Any(p => p.Kind == "Junction"), "Shared stop and street names");
        directory.Find("not a real street");
        Check(directory.Results.Count == 0, "No stale results");
        directory.Find("");
        Check(directory.Results.Count == 12, "Restore the district list");
        foreach (string bad in new[] { "", "places,2", "places,1\nOpenStreetMap\nStop\tout\t1\t10000",
                  "places,1\nOpenStreetMap\nStop\tfake\tNaN\t-210", "places,1\nOpenStreetMap" })
        {
            bool thrown = false;
            try { new DistrictDirectory(map, Data("Streets.txt"), bad); }
            catch (InvalidDataException) { thrown = true; }
            Check(thrown, "Invalid map resource accepted");
        }
        Console.WriteLine("PASS  Local search across 47 streets, 11 public places and the Dívčí hrady start");
        Strokes();
    }

    static void Strokes()
    {
        float a = -5, b = 10, c = 15, d = 0;
        Check(MapStroke.Clip(10, 10, ref a, ref b, ref c, ref d) && a == 0 && b == 7.5f &&
            c == 10 && d == 2.5f, "Diagonal clipping");
        a = -2; b = 5; c = -4; d = 7;
        Check(!MapStroke.Clip(10, 10, ref a, ref b, ref c, ref d), "Phantom border");
        a = float.NaN;
        Check(!MapStroke.Clip(10, 10, ref a, ref b, ref c, ref d), "Non-finite");
        var random = new Random(711);
        float Next() => (float)(random.NextDouble() * 4000 - 2000);
        for (int i = 0; i < 25000; ++i)
        {
            float x = Next(), y = Next(), u = Next(), v = Next();
            a = x; b = y; c = u; d = v;
            bool drawn = MapStroke.Clip(205, 122, ref a, ref b, ref c, ref d);
            bool reverse = MapStroke.Clip(205, 122, ref u, ref v, ref x, ref y);
            Check(drawn == reverse, "Direction dependence");
            if (!drawn) continue;
            Check(a >= 0 && a <= 205 && b >= 0 && b <= 122 && c >= 0 && c <= 205 && d >= 0 && d <= 122, "Leaked outside map");
            Check(Math.Abs(a - x) + Math.Abs(b - y) + Math.Abs(c - u) + Math.Abs(d - v) < .004, "Unstable clipping");
        }
        Console.WriteLine("PASS  25,000 minimap strokes in both directions");
    }
}
