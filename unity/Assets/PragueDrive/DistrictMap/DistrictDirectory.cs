using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Numerics;

namespace PragueDrive
{
    /// <summary>Local search over street centre lines, public stops, junctions and landmark arrivals.</summary>
    internal sealed class DistrictDirectory
    {
        internal static readonly Vector2 SouthCourtGate = new(-59.35f, -418.78f);

        internal readonly struct Spot
        {
            internal readonly string Name, Kind;
            internal readonly float X, Z;
            internal Spot(string name, string kind, float x, float z)
            {
                Name = name; Kind = kind; X = x; Z = z;
            }
        }

        internal readonly struct FlatDestination
        {
            internal readonly Spot Door, Road;
            internal readonly string Label, WalkNote, DriveNote;
            readonly string key, alias;

            internal FlatDestination(string area, string label, Vector2 entrance, Vector2 parking,
                string walkNote, string driveNote, string kind = "Flat", string searchAlias = null)
            {
                string name = area + " · " + label;
                Door = new Spot(name, kind, entrance.X, entrance.Y);
                Road = new Spot(name, kind, parking.X, parking.Y);
                Label = label;
                WalkNote = walkNote;
                DriveNote = driveNote;
                key = FlatKey(name);
                alias = FlatKey(searchAlias ?? area + " byt");
            }

            internal Spot Target(bool onFoot) => onFoot ? Door : Road;

            internal int Match(string query) => Math.Min((int)StreetSearch.Classify(key, query),
                (int)StreetSearch.Classify(alias, query));
        }

        readonly FreeDriveMap map;
        readonly StreetSearch streets;
        readonly StreetSearch.Result[] matches = new StreetSearch.Result[StreetSearch.MaxLimit];
        readonly List<(Spot spot, string key, string alias)> points = new();
        readonly List<Spot> suggestions = new();
        readonly List<Spot> walkingStops = new();
        readonly List<Spot> results = new();
        internal IReadOnlyList<Spot> Results { get; }
        internal IReadOnlyList<FlatDestination> Flats { get; private set; } = Array.Empty<FlatDestination>();
        internal IReadOnlyList<FlatDestination> Entrances { get; private set; } = Array.Empty<FlatDestination>();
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
            var parking = Point("Ženské domovy parking", "Road arrival", SouthCourtGate.X, SouthCourtGate.Y, "Parkoviště");

            // Keep the search tie-break order. Only blank browsing promotes
            // the four road arrivals to the first page after Anděl and the hill.
            int afterAndel = suggestions.FindIndex(p => p.Kind == "Stop" && p.Name == "Anděl") + 1;
            points.Insert(afterAndel, hillStart);
            points.AddRange(new[] { terminal, domovy, south, parking });
            // Keep the pin beyond the hairpin so a westbound driver sees the whole turn.
            points.Add(Point("Kesnerka hairpin", "Scenic drive", -19.648f, -1258.127f, "zatáčka"));
            suggestions.InsertRange(afterAndel, new[] {
                hillStart.spot, domovy.spot, south.spot, terminal.spot, parking.spot
            });
            AddSearchPoint(HillGarage.Name, "Garage", HillGarage.Mouth, "garáž");
            Find("");
        }

        static (Spot spot, string key, string alias) Point(string name, string kind, float x, float z, string alias = null) =>
            (new Spot(name, kind, x, z), PointKey(name), alias == null ? null : PointKey(alias));

        // The middle dot shown between a category and a place is optional
        // in a query. Typing "photo andel" finds "Photo · Anděl shops".
        static string PointKey(string text) => StreetSearch.Fold(text?.Replace('·', ' '));

        internal void AddWalkStop(string name, string kind, Vector2 feet, string alias)
            => walkingStops.Add(AddSearchPoint(name, kind, feet, alias));

        internal Spot AddSearchPoint(string name, string kind, Vector2 at, string alias)
        {
            if (!(FreeDriveMap.EdgeDistance(at.X, at.Y) >= 0))
                throw new ArgumentOutOfRangeException(nameof(at));
            var p = Point(name, kind, at.X, at.Y, alias);
            points.Add(p);
            return p.spot;
        }

        // Door points are pedestrian landings from FlatPlan, never a façade or an interior position.
        internal void SetFlatApproaches(Vector2 hill, Vector2 city)
        {
            if (!(FreeDriveMap.EdgeDistance(hill.X, hill.Y) >= 0) ||
                !(FreeDriveMap.EdgeDistance(city.X, city.Y) >= 0))
                throw new ArgumentOutOfRangeException(nameof(hill), "Apartment entrances must be inside the district.");
            // These are the parked poses used by the FootTraffic approach checks.
            Flats = Array.AsReadOnly(new[]
            {
                new FlatDestination("Na Konvářce", "Garden flat", hill, new Vector2(21.80f, -2068.60f),
                    "Walk through the white arch to the red door.", "Stop by the east kerb and cross to the bank."),
                new FlatDestination("Anděl", "Photographer’s flat", city, new Vector2(-18.70f, 5.75f),
                    "Find the arched door on the north pavement.", "Stop by the north kerb and walk to the arch.")
            });
            Entrances = Flats;
            Find("");
        }

        internal void SetPrintShopApproach(Vector2 landing)
        {
            if (!(FreeDriveMap.EdgeDistance(landing.X, landing.Y) >= 0) || Flats.Count != 2)
                throw new ArgumentException("Register the Anděl parking approach before Fotografie.", nameof(landing));
            var parking = Flats[1].Road;
            var shop = new FlatDestination("Anděl", "Fotografie", landing, new Vector2(parking.X, parking.Z),
                "Find the black Fotografie sign and press E at the door.",
                "Stop by the north kerb and walk around the corner to Fotografie.", "Shop", "print shop");
            Entrances = Array.AsReadOnly(new[] { Flats[0], Flats[1], shop });
            Find("");
        }

        // The fictional café on Plzeňská 232/4 shares the Anděl parking approach.
        internal void SetCafeApproach(Vector2 landing)
        {
            if (!(FreeDriveMap.EdgeDistance(landing.X, landing.Y) >= 0) || Flats.Count != 2)
                throw new ArgumentException("Register the Anděl parking approach before the café.", nameof(landing));
            var parking = Flats[1].Road;
            var cafe = new FlatDestination("Plzeňská", "Kavárna", landing, new Vector2(parking.X, parking.Z),
                "Walk to the west end of the glazed ground floor and press E at the door.",
                "Stop by the north kerb at Anděl and walk west along Plzeňská to the café.", "Café", "cafe coffee");
            var entrances = new List<FlatDestination>(Entrances);
            entrances.RemoveAll(e => e.Door.Kind == "Café");
            entrances.Add(cafe);
            Entrances = entrances.AsReadOnly();
            Find("");
        }

        // Flat names have punctuation in the label that the search field need not require.
        static string FlatKey(string text) => StreetSearch.Fold(
            (text ?? "").Replace('·', ' ').Replace("’", "").Replace("'", ""));

        internal bool TryEntrance(string name, out FlatDestination destination)
        {
            for (int i = 0; i < Entrances.Count; ++i)
            {
                if (Entrances[i].Door.Name != name) continue;
                destination = Entrances[i];
                return true;
            }
            destination = default;
            return false;
        }

        internal void RetargetWalkStop(DrivePin pin)
        {
            const string near = "Near ";
            if (!pin.Active || !pin.Snapped || !pin.Name.StartsWith(near, StringComparison.Ordinal)) return;
            string name = pin.Name.Substring(near.Length);
            foreach (var stop in walkingStops)
            {
                if (stop.Name != name) continue;
                pin.Set(stop.X, stop.Z, stop.Name, false);
                return;
            }
        }

        internal void RetargetFlat(DrivePin pin, bool onFoot)
        {
            if (!pin.Active || !TryEntrance(pin.Name, out var flat)) return;
            var point = flat.Target(onFoot);
            if (point.X != pin.X || point.Z != pin.Z) pin.Set(point.X, point.Z, point.Name, false);
        }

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
            string key = PointKey(text);
            if (key.Length == 0)
            {
                results.AddRange(suggestions);
                foreach (var place in Entrances) results.Add(place.Target(onFoot));
                results.AddRange(walkingStops);
                return;
            }
            int count = streets.Search(text, matches);
            string flatKey = FlatKey(text);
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
                if (flatKey.Length != 0)
                    foreach (var place in Entrances)
                        if (place.Match(flatKey) == priority) results.Add(place.Target(onFoot));
            }
        }
    }
}
