using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

namespace PragueDrive
{
    /// <summary>Local search over street centre lines, public stops, junctions and landmark arrivals.</summary>
    internal sealed class DistrictDirectory
    {
        internal readonly struct Spot
        {
            internal readonly string Name, Kind;
            internal readonly float X, Z;
            internal Spot(string name, string kind, float x, float z)
            {
                Name = name; Kind = kind; X = x; Z = z;
            }
        }

        readonly FreeDriveMap map;
        readonly StreetSearch streets;
        readonly StreetSearch.Result[] matches = new StreetSearch.Result[StreetSearch.MaxLimit];
        readonly List<(Spot spot, string key, string alias)> points = new();
        readonly List<Spot> suggestions = new();
        readonly List<Spot> results = new();
        internal IReadOnlyList<Spot> Results { get; }
        internal int StreetCount => streets.Count;

        internal DistrictDirectory(FreeDriveMap map, string streetTable, string places)
        {
            this.map = map;
            streets = new StreetSearch(streetTable);
            Results = results.AsReadOnly();
            using var reader = new StringReader(places);
            if (reader.ReadLine()?.TrimStart('\ufeff') != "places,1" ||
                reader.ReadLine()?.Contains("OpenStreetMap") != true)
                throw new InvalidDataException("Missing map directory header or attribution.");
            while (reader.ReadLine() is string row)
            {
                if (string.IsNullOrEmpty(row)) continue;
                string[] f = row.Split('\t');
                if (f.Length != 4 || string.IsNullOrWhiteSpace(f[1]) ||
                    !float.TryParse(f[2], NumberStyles.Float, CultureInfo.InvariantCulture, out float x) ||
                    !float.TryParse(f[3], NumberStyles.Float, CultureInfo.InvariantCulture, out float z) ||
                    !(FreeDriveMap.EdgeDistance(x, z) >= 0) ||
                    !(f[0] == "Stop" || f[0] == "Junction" || f[0] == "Route end"))
                    throw new InvalidDataException("Invalid public stop or junction in district directory.");
                var point = Point(f[1], f[0], x, z);
                points.Add(point);
                suggestions.Add(point.spot);
            }
            if (points.Count == 0) throw new InvalidDataException("Empty map directory.");
            // This is the existing fifth drive start, not a specific building.
            var hill = map.Starts[4];
            var hillStart = Point("Dívčí hrady", "Hill start", hill.X, hill.Z);

            // Road arrivals from mapped entrances and streets (OpenStreetMap contributors, ODbL 1.0).
            // Na Knížecí: terminal.json metro entrance 17592571411495, onto Za Ženskými domovy.
            var terminal = Point("Na Knížecí", "Road arrival", 22.984543f, -413.69806f);
            // Ženské domovy: main entrance node 3808331000, onto Ostrovského by path 377460101.
            var domovy = Point("Ženské domovy", "Road arrival", -82.955695f, -342.868696f, "Ženské domy");
            // Na Konvářce beyond Pod Děvínem, roads.json way 35184408235286.
            var south = Point("Na Konvářce south", "Road arrival", 26.29f, -2080.08f, "Na Konvářce jih");
            // South drive, raised gate node 338726882 (DomovyEdge/sources.json).
            var parking = Point("Ženské domovy parking", "Road arrival", -59.35f, -418.78f, "Parkoviště");

            // Keep the search tie-break order. Only blank browsing promotes
            // the four road arrivals to the first page after Anděl and the hill.
            int afterAndel = suggestions.FindIndex(p => p.Kind == "Stop" && p.Name == "Anděl") + 1;
            points.Insert(afterAndel, hillStart);
            points.AddRange(new[] { terminal, domovy, south, parking });
            suggestions.InsertRange(afterAndel, new[] {
                hillStart.spot, domovy.spot, south.spot, terminal.spot, parking.spot
            });
            Find("");
        }

        static (Spot spot, string key, string alias) Point(string name, string kind, float x, float z, string alias = null) =>
            (new Spot(name, kind, x, z), StreetSearch.Fold(name), alias == null ? null : StreetSearch.Fold(alias));

        Spot StreetPoint(StreetSearch.Result street, bool onFoot)
        {
            string name = street.Name;
            if (street.Pedestrian) return new Spot(name, "On foot", street.X, street.Z);

            // These streets' longest runs have midpoints outside the supported drive.
            // Use two interior gold stations and an existing point on the Karla Engliše
            // detour. Never infer a street from its proximity to a different road.
            if (!onFoot)
            {
                if (name == "Stroupežnického") return new Spot(name, "Street", -73, -85);
                if (name == "Plzeňská" || name == "Radlická")
                {
                    var p = map.At(name == "Plzeňská" ? 125 : 740);
                    if (p.Name == name) return new Spot(name, "Street", p.X, p.Z);
                }
            }
            return new Spot(name, "Street", street.X, street.Z);
        }

        internal void Find(string text, bool onFoot = false)
        {
            results.Clear();
            string key = StreetSearch.Fold(text);
            if (key.Length == 0)
            {
                results.AddRange(suggestions);
                return;
            }
            int count = streets.Search(text, matches);
            // Show exact matches ahead of partial names across both sources.
            for (int priority = 0; priority <= 3; ++priority)
            {
                for (int i = 0; i < count; ++i)
                {
                    var s = matches[i];
                    if ((int)s.Kind == priority)
                        results.Add(StreetPoint(s, onFoot));
                }
                foreach (var p in points)
                {
                    var match = p.alias == key ? StreetSearch.MatchKind.Exact : StreetSearch.Classify(p.key, key);
                    if ((int)match == priority) results.Add(p.spot);
                }
            }
        }
    }
}
