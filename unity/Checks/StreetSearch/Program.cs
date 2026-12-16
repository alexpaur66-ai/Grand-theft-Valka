using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using PragueDrive;

// Compiles the same C# file as the player. No Unity stubs and no network.
static class Program
{
    static StreetSearch search;
    static string table;
    static readonly Dictionary<string, List<(double x, double z)[]>> lines = new Dictionary<string, List<(double, double)[]>>();

    const string Header = "streetnames,1\ncredit,© OpenStreetMap contributors, ODbL 1.0\nunit,1\n";

    static int Main()
    {
        CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
        Console.OutputEncoding = Encoding.UTF8;
        table = File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "Streets.txt"), Encoding.UTF8);
        search = new StreetSearch(table);
        LoadLines(table);
        Console.WriteLine($"{search.Count} searchable streets");

        Action[] tests = {
            FoldRules, PodDevinemWithAndWithoutDiacritics, PlzenskaWithAndWithoutDiacritics, NamesWithSpaces,
            EveryStreetFindsItself, ExactBeforePrefixBeforeWord, Bounded, UnicodeQueryBoundary, StableOrder, BlankAndUnknown,
            PointIsOnLongestRun, ExtentCoversEveryLine, TryGetUsesCorrectSpelling, BufferOverload,
            ChainsJoinedLines, LoopAndTJunction, RejectsMalformedTables,
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e.Message); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} street search checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }

    // Independent parse of the table rows, for geometry checks.
    static void LoadLines(string text)
    {
        var names = new List<string> { null };
        float unit = 1;
        foreach (var line in text.Split('\n'))
        {
            string l = line.TrimEnd('\r');
            if (l.StartsWith("unit,")) unit = float.Parse(l.Substring(5), CultureInfo.InvariantCulture);
            else if (l.StartsWith("name,")) names.Add(l.Substring(5));
            else if (l.StartsWith("line,"))
            {
                var c = l.Substring(5).Split(',').Select(int.Parse).ToArray();
                var pts = new (double, double)[(c.Length - 2) / 2];
                long x = c[2], z = c[3];
                pts[0] = (x * (double)unit, z * (double)unit);
                for (int i = 1; i < pts.Length; i++)
                {
                    x += c[2 + 2 * i]; z += c[3 + 2 * i];
                    pts[i] = (x * (double)unit, z * (double)unit);
                }
                if (c[0] == 0) continue;
                if (!lines.TryGetValue(names[c[0]], out var list)) lines[names[c[0]]] = list = new List<(double, double)[]>();
                list.Add(pts);
            }
        }
    }

    static double Length((double x, double z)[] p)
    {
        double s = 0;
        for (int i = 1; i < p.Length; i++) s += Math.Sqrt(Math.Pow(p[i].x - p[i - 1].x, 2) + Math.Pow(p[i].z - p[i - 1].z, 2));
        return s;
    }

    static double DistanceToLine((double x, double z)[] p, double x, double z)
    {
        double best = double.MaxValue;
        for (int i = 1; i < p.Length; i++)
        {
            double dx = p[i].x - p[i - 1].x, dz = p[i].z - p[i - 1].z;
            double t = Math.Clamp(((x - p[i - 1].x) * dx + (z - p[i - 1].z) * dz) / (dx * dx + dz * dz), 0, 1);
            best = Math.Min(best, Math.Sqrt(Math.Pow(x - p[i - 1].x - t * dx, 2) + Math.Pow(z - p[i - 1].z - t * dz, 2)));
        }
        return best;
    }

    static void FoldRules()
    {
        Check(StreetSearch.Fold("Pod Děvínem") == "pod devinem", "diacritics");
        Check(StreetSearch.Fold("  PLZEŇSKÁ ") == "plzenska", "case and trim");
        Check(StreetSearch.Fold("K  Závěrce\t") == "k zaverce", "whitespace runs");
        Check(StreetSearch.Fold("Dévín") == "devin", "combining marks");
        Check(StreetSearch.Fold(null) == "" && StreetSearch.Fold("   ") == "", "blank");
        Check(StreetSearch.Fold("Růžová Čř") == "ruzova cr", "other Czech letters");
    }

    static void PodDevinemWithAndWithoutDiacritics()
    {
        foreach (var q in new[] { "Pod Děvínem", "pod devinem", "POD DEVINEM", "pod děvínem", "  pod   devinem " })
        {
            var r = search.Search(q);
            Check(r.Count > 0 && r[0].Name == "Pod Děvínem" && r[0].Kind == StreetSearch.MatchKind.Exact, "exact " + q);
        }
        var partial = search.Search("pod dev");
        Check(partial.Count == 1 && partial[0].Name == "Pod Děvínem", "partial pod dev");
        var word = search.Search("devinem");
        Check(word.Count > 0 && word[0].Name == "Pod Děvínem" && word[0].Kind == StreetSearch.MatchKind.WordPrefix, "later word");
        Check(search.Search("dev").Any(r => r.Name == "Děvínská") && search.Search("dev").Any(r => r.Name == "Pod Děvínem"), "dev finds both");
    }

    static void PlzenskaWithAndWithoutDiacritics()
    {
        foreach (var q in new[] { "Plzeňská", "plzenska", "plzen", "PLZ", "plzeň" })
        {
            var r = search.Search(q);
            Check(r.Count > 0 && r[0].Name == "Plzeňská", "finds " + q);
        }
        Check(search.Search("plzenska")[0].Kind == StreetSearch.MatchKind.Exact, "exact kind");
        Check(search.Search("plz")[0].Kind == StreetSearch.MatchKind.Prefix, "prefix kind");
        Check(search.Search("plzenska")[0].Name.Contains('ň'), "spelling preserved");
    }

    static void NamesWithSpaces()
    {
        Check(search.Search("franty kocourka")[0].Name == "Franty Kocourka", "full");
        Check(search.Search("Franty   Kocourka")[0].Name == "Franty Kocourka", "extra spaces");
        Check(search.Search("franty ko")[0].Name == "Franty Kocourka", "partial with space");
        Check(search.Search("kocourka")[0].Kind == StreetSearch.MatchKind.WordPrefix, "second word");
        Check(search.Search("karla englise")[0].Name == "Karla Engliše", "no diacritics, space");
        Check(search.Search("k zaverce")[0].Name == "K Závěrce", "one-letter word");
        Check(search.Search("ocourk").Any(r => r.Name == "Franty Kocourka" && r.Kind == StreetSearch.MatchKind.Contains), "inside");
    }

    static void EveryStreetFindsItself()
    {
        foreach (var name in lines.Keys)
        {
            var r = search.Search(name, 50);
            Check(r.Count > 0 && r[0].Name == name || r.Any(x => x.Name == name && x.Kind == StreetSearch.MatchKind.Exact), name);
            var plain = search.Search(StreetSearch.Fold(name), 50);
            Check(plain.Any(x => x.Name == name), "plain " + name);
        }
        Check(search.Count == lines.Count, $"count {search.Count} vs {lines.Count}");
    }

    static void ExactBeforePrefixBeforeWord()
    {
        const string t = Header + "name,Dub\nname,Dubová\nname,Pod Dubem\nname,Starý Dub Nový\nname,Zadub\n" +
            "line,1,0,0,0,10,0\nline,2,0,0,20,10,0\nline,3,0,0,40,10,0\nline,4,0,0,60,10,0\nline,5,0,0,80,10,0\n";
        var s = new StreetSearch(t);
        var r = s.Search("dub");
        var names = r.Select(x => x.Name).ToArray();
        Check(names.SequenceEqual(new[] { "Dub", "Dubová", "Pod Dubem", "Starý Dub Nový", "Zadub" }), string.Join("|", names));
        Check(r.Select(x => x.Kind).SequenceEqual(new[] {
            StreetSearch.MatchKind.Exact, StreetSearch.MatchKind.Prefix, StreetSearch.MatchKind.WordPrefix,
            StreetSearch.MatchKind.WordPrefix, StreetSearch.MatchKind.Contains }), "kinds");
        // Real data: a prefix outranks a word match.
        var real = search.Search("pod");
        Check(real.Count > 1 && real.All(x => x.Name.StartsWith("Pod")), "pod prefix first");
    }

    static void Bounded()
    {
        Check(search.Search("a").Count <= StreetSearch.DefaultLimit, "default limit");
        Check(search.Search("a", 3).Count == 3, "limit 3");
        Check(search.Search("a", 1000).Count <= StreetSearch.MaxLimit, "max limit");
        Check(search.Search("a", 0).Count == 0 && search.Search("a", -5).Count == 0, "zero and negative");
        Check(search.Search(new string('a', 10000)).Count == 0, "very long query");
        var top = search.Search("a", 3).Select(r => r.Name);
        Check(top.SequenceEqual(search.Search("a", 8).Take(3).Select(r => r.Name)), "limit is a prefix of the full list");
    }

    static void UnicodeQueryBoundary()
    {
        string padded = new string(' ', StreetSearch.MaxQueryLength - "Plzenska".Length - 1) + "Plzenska";
        var results = search.Search(padded + "\U0001f697");
        Check(results.Count > 0 && results[0].Name == "Plzeňská", "the limit skips a split emoji");
        Check(search.Search("Plzenska\ud800").Count == 0, "a malformed UTF-16 query gives no matches");
        Check(search.Search("pod\u2009de\u030cvi\u0301nem")[0].Name == "Pod Děvínem", "decomposed Czech spelling and thin space");
    }

    static void StableOrder()
    {
        var a = search.Search("o", 50).Select(r => r.Name).ToArray();
        var b = new StreetSearch(table).Search("o", 50).Select(r => r.Name).ToArray();
        Check(a.SequenceEqual(b) && a.Length > 5, "same on rebuild");
        Check(search.Search("O", 50).Select(r => r.Name).SequenceEqual(a), "case-insensitive");
        var prefix = search.Search("p", 50).Where(r => r.Kind == StreetSearch.MatchKind.Prefix).Select(r => StreetSearch.Fold(r.Name)).ToArray();
        Check(prefix.SequenceEqual(prefix.OrderBy(x => x, StringComparer.Ordinal)), "alphabetical within class");
    }

    static void BlankAndUnknown()
    {
        Check(search.Search(null).Count == 0 && search.Search("").Count == 0 && search.Search("   ").Count == 0, "blank");
        Check(search.Search("zzzzqx").Count == 0, "no match");
        Check(search.Search("pod%").Count == 0 && search.Search("\0").Count == 0, "odd characters");
    }

    static void PointIsOnLongestRun()
    {
        foreach (var kv in lines)
        {
            Check(search.TryGet(kv.Key, out var r), kv.Key);
            double near = kv.Value.Min(p => DistanceToLine(p, r.X, r.Z));
            Check(near < 0.01, $"{kv.Key} point {near:0.000} m off the street");
            double longestRow = kv.Value.Max(Length);
            Check(r.LengthMetres + 0.01 >= longestRow, $"{kv.Key} run {r.LengthMetres} shorter than one line {longestRow}");
            double total = kv.Value.Sum(Length);
            Check(r.LengthMetres <= total + 0.01, $"{kv.Key} run longer than street");
        }
        // Pod Děvínem: the point lies on a line that is at least half of the run.
        search.TryGet("Pod Děvínem", out var d);
        Check(d.LengthMetres > 20 && d.X != 0 && d.Z != 0, "Pod Děvínem has a real run");
        search.TryGet("Plzeňská", out var p);
        Check(p.LengthMetres > 20, "Plzeňská has a real run");
        Console.WriteLine($"      Pod Děvínem ({d.X:0.0}, {d.Z:0.0}) run {d.LengthMetres:0} m; Plzeňská ({p.X:0.0}, {p.Z:0.0}) run {p.LengthMetres:0} m");
    }

    static void ExtentCoversEveryLine()
    {
        foreach (var kv in lines)
        {
            search.TryGet(kv.Key, out var r);
            double x0 = kv.Value.Min(l => l.Min(q => q.x)), x1 = kv.Value.Max(l => l.Max(q => q.x));
            double z0 = kv.Value.Min(l => l.Min(q => q.z)), z1 = kv.Value.Max(l => l.Max(q => q.z));
            Check(Math.Abs(r.MinX - x0) < 0.01 && Math.Abs(r.MaxX - x1) < 0.01 && Math.Abs(r.MinZ - z0) < 0.01 && Math.Abs(r.MaxZ - z1) < 0.01, kv.Key + " extent");
            Check(r.X >= r.MinX - 0.01 && r.X <= r.MaxX + 0.01 && r.Z >= r.MinZ - 0.01 && r.Z <= r.MaxZ + 0.01, kv.Key + " point inside extent");
            Check(r.ExtentWidth >= 0 && r.ExtentDepth >= 0, "sizes");
        }
    }

    static void TryGetUsesCorrectSpelling()
    {
        Check(search.TryGet("Pod Děvínem", out var r) && r.Name == "Pod Děvínem", "exact spelling");
        Check(!search.TryGet("Pod Devinem", out _) && !search.TryGet(null, out _) && !search.TryGet("", out _), "other spellings");
    }

    static void BufferOverload()
    {
        var buf = new StreetSearch.Result[4];
        int n = search.Search("pod", buf);
        Check(n == Math.Min(4, search.Search("pod", 50).Count), "count");
        Check(buf.Take(n).Select(r => r.Name).SequenceEqual(search.Search("pod", 4).Select(r => r.Name)), "same results");
        Check(search.Search("pod", new StreetSearch.Result[0]) == 0, "empty buffer");
        try { search.Search("pod", (StreetSearch.Result[])null); Check(false, "null buffer"); } catch (ArgumentNullException) { }
        // No per-search allocation beyond the query fold: bounded.
        search.Search("pod", buf);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; i++) search.Search("pod", buf);
        long per = (GC.GetAllocatedBytesForCurrentThread() - before) / 100;
        Check(per < 4096, $"{per} bytes per search");
    }

    static void ChainsJoinedLines()
    {
        // Three 40 m pieces of "Dlouhá" meet end to end (120 m, one street); "Krátká" has one 100 m line.
        const string t = Header + "name,Dlouhá\nname,Krátká\n" +
            "line,1,0,0,0,40,0\n" +            // (0,0)-(40,0)
            "line,1,0,80,0,-40,0\n" +          // (80,0)-(40,0), reversed direction
            "line,1,0,80,0,40,0\n" +           // (80,0)-(120,0)
            "line,2,0,0,500,100,0\n";
        var s = new StreetSearch(t);
        s.TryGet("Dlouhá", out var d);
        Check(Math.Abs(d.LengthMetres - 120) < 0.01, "joined length " + d.LengthMetres);
        Check(Math.Abs(d.X - 60) < 0.01 && Math.Abs(d.Z) < 0.01, $"midpoint {d.X},{d.Z}");
        Check(d.MinX == 0 && d.MaxX == 120, "extent");
        s.TryGet("Krátká", out var k);
        Check(Math.Abs(k.X - 50) < 0.01 && Math.Abs(k.Z - 500) < 0.01, "single line midpoint");
        // Two separate pieces: the longer one wins, extent still covers both.
        const string t2 = Header + "name,Dělená\nline,1,0,0,0,30,0\nline,1,0,1000,1000,100,0\n";
        var s2 = new StreetSearch(t2);
        s2.TryGet("Dělená", out var e);
        Check(Math.Abs(e.X - 1050) < 0.01 && Math.Abs(e.Z - 1000) < 0.01 && Math.Abs(e.LengthMetres - 100) < 0.01, "longest piece");
        Check(e.MinX == 0 && e.MaxX == 1100, "extent covers both pieces");
    }

    static void LoopAndTJunction()
    {
        // A closed loop of two lines, and a T junction that must not be chained through.
        const string t = Header + "name,Okružní\nname,Odbočka\n" +
            "line,1,0,0,0,50,0,0,50\nline,1,0,50,50,-50,0,0,-50\n" +
            "line,2,0,0,200,100,0\nline,2,0,100,200,100,0\nline,2,0,100,200,0,300\n";
        var s = new StreetSearch(t);
        s.TryGet("Okružní", out var o);
        Check(Math.Abs(o.LengthMetres - 200) < 0.01, "loop length " + o.LengthMetres);
        s.TryGet("Odbočka", out var b);
        // Three lines meet at (100,200): no chaining there, so the longest run is 100 or 300 m
        // (the branch of 300 m) rather than a sum through the junction.
        Check(Math.Abs(b.LengthMetres - 300) < 0.01, "T junction length " + b.LengthMetres);
        Check(Math.Abs(b.X - 100) < 0.01 && Math.Abs(b.Z - 350) < 0.01, $"T midpoint {b.X},{b.Z}");
    }

    static void RejectsMalformedTables()
    {
        void Throws(string text, string label)
        {
            try { new StreetSearch(text); }
            catch (InvalidDataException) { return; }
            throw new Exception("accepted " + label);
        }
        try { new StreetSearch(null); throw new Exception("accepted null"); } catch (ArgumentNullException) { }
        Throws("", "empty");
        Throws("streetnames,2\n", "header");
        Throws(Header + "name,A\n", "no lines");
        Throws("streetnames,1\nunit,1\nname,A\nline,1,0,0,0,1,1\n", "no credit");
        Throws(Header + "name,A\nline,2,0,0,0,1,1\n", "unknown name");
        Throws(Header + "name,A\nline,1,0,0,0,0,0\n", "repeated point");
        Throws(Header + "name,A\nline,1,0,0,0\n", "short line");
        Throws(Header + "bogus,1\n", "unknown row");
        Throws(Header + "name,A\nline,1,0,0,x,1,1\n", "bad number");
        Throws(Header + "name,\n", "empty name");
        Throws("streetnames,1\ncredit,© OpenStreetMap contributors, ODbL 1.0\nname,A\nline,1,0,0,0,1,1\n", "missing unit");
    }
}
