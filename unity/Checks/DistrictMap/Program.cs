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
    static void Main(string[] args)
    {
        if (args.Length != 0 && (args.Length != 2 || args[0] != "--garage-ground"))
            throw new ArgumentException("Usage: DistrictMap [--garage-ground PATH]");
        var map = new FreeDriveMap(Data("Route.csv"));
        var directory = new DistrictDirectory(map, Data("Streets.txt"), Data("Places.txt"));
        Check(directory.StreetCount == 47 && directory.Results.Count == 16, "District coverage");
        var opening = directory.Results.ToArray();
        Check(opening[0].Kind == "Stop" && opening[1].Kind == "Hill start", "First stop and hill");
        Check(opening[1].X == map.Starts[4].X && opening[1].Z == map.Starts[4].Z, "Hill start pin");
        // DrivePanel.Explore draws six rows per page. Down once selects the
        // hill in the Windows smoke run, twice the courtyard, three times the bend.
        var pages = opening.Chunk(6).Select(page => page.Select(p => p.Name)).ToArray();
        Check(pages.Length == 3 && pages[0].SequenceEqual(new[] {
            "Anděl", "Dívčí hrady", "Ženské domovy", "Na Konvářce south", "Na Knížecí", "Ženské domovy parking"
        }), "First page of destinations");
        Check(pages[1].SequenceEqual(new[] {
            "Křížová", "Správa sociálního zabezpečení", "Pod Konvářkou", "Konvářka", "Kesnerka", "Plzeňská / Radlická"
        }) && pages[2].SequenceEqual(new[] {
            "Radlická / Křížová", "Křížová / Na Konvářce", "Na Konvářce / Pod Děvínem", "Pod Děvínem / K Závěrce"
        }), "Remaining stops, junctions and route end");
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
        Check(directory.Results.SequenceEqual(opening), "Restore the district list");
        directory.Find("   ", onFoot: true);
        Check(directory.Results.SequenceEqual(opening), "Same blank pages on foot");
        Landmarks(directory);
        foreach (string bad in new[] { "", "places,2", "places,1\nOpenStreetMap\nStop\tout\t1\t10000",
                  "places,1\nOpenStreetMap\nStop\tfake\tNaN\t-210", "places,1\nOpenStreetMap" })
        {
            bool thrown = false;
            try { new DistrictDirectory(map, Data("Streets.txt"), bad); }
            catch (InvalidDataException) { thrown = true; }
            Check(thrown, "Invalid map resource accepted");
        }
        Console.WriteLine("PASS  Local search across 47 streets and 16 starting suggestions");
        StreetTargets(map, directory);
        foreach (var word in new[] { "hairpin", "zatacka" })
        {
            directory.Find(word);
            Check(directory.Results.Count == 1 && directory.Results[0].Name == "Kesnerka hairpin",
                  $"Lost scenic drive for {word}");
        }
        FlatTargets(map, directory, opening);
        var seats = new StreetSeats(Data("Benches.csv"));
        Check(seats.Featured.Length == 3, "Missing a pictured bench");
        foreach (var stop in seats.Featured)
            directory.AddWalkStop(stop.name, "Bench", stop.feet, "lavička");
        foreach (string key in new[] { "bench", "lavička", "lavicka" })
        {
            directory.Find(key, true);
            Check(directory.Results.Count == 3, "Look up " + key);
            foreach (var p in directory.Results)
                Check(p.Kind == "Bench" && seats.Featured.Any(b => b.name == p.Name &&
                    b.feet.X == p.X && b.feet.Y == p.Z), "Pin must lead to leg space");
        }
        directory.Find("");
        Check(directory.Results.Count == 21 && directory.Results.Take(16).SequenceEqual(opening),
            "Browse order changed");
        Console.WriteLine("PASS  all three street seats searchable in English and Czech");
        var guide = new PhotoWalk(Data("PhotoStops.csv"));
        foreach (var mark in guide.Stops)
            directory.AddWalkStop(mark.Name, "Photo", new System.Numerics.Vector2(mark.Eye.X, mark.Eye.Z), "foto");
        foreach (string key in new[] { "photo", "foto" })
        foreach (bool onFoot in new[] { true, false })
        {
            directory.Find(key, onFoot);
            // "Photo" also matches the photographer's flat. Keep it available
            // after the marks, which match the beginning of the search term.
            Check(directory.Results.Count(r => r.Kind == "Photo") == 12, "Twelve photo marks for " + key);
            foreach (var row in directory.Results.Take(12))
            {
                var mark = guide.Find(row.Name);
                Check(row.Kind == "Photo" && mark.Eye.X == row.X && mark.Eye.Z == row.Z,
                    "Place the pin at the camera, away from the skyline subject");
            }
        }
        directory.Find("photo andel");
        Check(directory.Results.Count == 2, "Combined district and camera search");
        directory.Find("vysehrad");
        Check(directory.Results.Any(r => r.Name == guide.Stops[6].Name), "Search photo by subject");
        directory.Find("andel");
        Check(directory.Results[0].Name == "Anděl", "The main drive has priority over photo stops");
        foreach (var (query, index) in new[] {
            ("Na Konvářce houses", 8), ("na konvarce houses", 8),
            ("Konvářce stone wall", 9), ("konvarce stone wall", 9),
            ("Pod Děvínem garden", 10), ("pod devinem garden", 10), ("hill overlook", 11) })
        {
            directory.Find(query);
            Check(directory.Results.Count == 1 && directory.Results[0].Name == guide.Stops[index].Name,
                "Uphill view search: " + query);
        }
        Console.WriteLine("PASS  All twelve photo marks searchable by title and the English and Czech guide labels");
        WalkPins(map, directory);
        Strokes();
        HillGarageChecks.Run(map, directory, args.Length == 0 ? Path.Combine(AppContext.BaseDirectory, "Ground.bytes") : args[1]);
    }

    static void WalkPins(FreeDriveMap map, DistrictDirectory directory)
    {
        const string name = "Anděl tram";
        var platform = new System.Numerics.Vector2(-27.277f, -9.551f);
        directory.AddWalkStop(name, "Tram", platform, "tramvaj");
        directory.Find("tramvaj");
        Check(directory.Results.Any(r => r.Kind == "Tram" && r.Name == name), "Czech tram alias");
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var pin = new DrivePin(map, ground);
        pin.Set(platform.X, platform.Y, name, false);
        Check(pin.TryRoadAlternative(out float d) && d > 8 && d <= 15, "Expected Anděl road approach");
        directory.Find("");
        int retargeted = 0;
        var hillApproaches = new[] { "Photo · Konvářce stone wall", "Photo · Pod Děvínem garden", "Photo · Hill overlook" };
        var reachedApproaches = new System.Collections.Generic.HashSet<string>();
        foreach (var spot in directory.Results.Where(r => r.Kind is "Tram" or "Photo" or "Bench"))
        {
            pin.Set(spot.X, spot.Z, spot.Name, false);
            if (!pin.TryRoadAlternative(out _)) continue;
            Check(pin.Set(spot.X, spot.Z, "Near " + spot.Name, true) && pin.Snapped, "Missing road pin");
            if (hillApproaches.Contains(spot.Name))
            {
                var start = map.Starts[0];
                pin.Update(start.X, start.Z, false);
                Check(pin.Routed, "No road directions to " + spot.Name);
                reachedApproaches.Add(spot.Name);
            }
            directory.RetargetWalkStop(pin);
            Check(!pin.Snapped && pin.Name == spot.Name && pin.X == spot.X && pin.Z == spot.Z,
                  "Road pin missed the walking target " + spot.Name);
            ++retargeted;
        }
        Check(reachedApproaches.SetEquals(hillApproaches), "Missing uphill nearby-road option");
        Check(retargeted > 0, "No walking target with a road approach");
        pin.Set(platform.X, platform.Y, "Near Plzeňská", true);
        var previous = (pin.Name, pin.X, pin.Z);
        directory.RetargetWalkStop(pin);
        Check(previous == (pin.Name, pin.X, pin.Z) && pin.Snapped, "Moved a street pin");
        Console.WriteLine($"PASS  restore {retargeted} destinations when leaving the nearby road on foot");
    }

    static void Landmarks(DistrictDirectory directory)
    {
        var arrivals = directory.Results.Where(p => p.Kind == "Road arrival").ToArray();
        Check(arrivals.Select(p => p.Name).SequenceEqual(new[] {
            "Ženské domovy", "Na Konvářce south", "Na Knížecí", "Ženské domovy parking" }),
            "Expected four road arrivals in the starting suggestions");
        var (domovy, south, terminal, gate) = (arrivals[0], arrivals[1], arrivals[2], arrivals[3]);
        Check(terminal.X == 22.984543f && terminal.Z == -413.69806f, "Na Knížecí road point");
        Check(domovy.X == -82.955695f && domovy.Z == -342.868696f, "Ženské domovy road point");
        Check(south.X == 26.29f && south.Z == -2080.08f, "Na Konvářce south road point");
        Check(gate.X == -59.35f && gate.Z == -418.78f, "Ženské domovy south gate");
        foreach (bool onFoot in new[] { false, true })
        {
            foreach (var (query, expected) in new[] {
                ("Na Knížecí", terminal), ("Na Knizeci", terminal), (" NA   KNIZECI ", terminal),
                ("parking", gate), ("Parkoviště", gate), (" PARKOVISTE ", gate),
                ("Ženské domovy parking", gate), ("zenske domovy parking", gate),
                ("Ženské domy", domovy), ("  zenske   domy ", domovy),
                ("Na Konvářce south", south), ("na konvarce south", south),
                ("Na Konvářce jih", south), (" NA  KONVARCE  JIH ", south) })
            {
                directory.Find(query, onFoot);
                Check(directory.Results.Count == 1, "Missing or duplicate landmark for " + query);
                var spot = directory.Results[0];
                Check(spot.Name == expected.Name && spot.Kind == expected.Kind &&
                    spot.X == expected.X && spot.Z == expected.Z, "Wrong landmark for " + query);
            }
            foreach (string query in new[] { "Ženské domovy", "Zenske domovy" })
            {
                directory.Find(query, onFoot);
                Check(directory.Results.SequenceEqual(new[] { domovy, gate }),
                    "Keep the north entrance first and the parking gate second");
            }
            directory.Find("na k", onFoot);
            Check(directory.Results.Select(p => p.Name).SequenceEqual(new[] {
                "Na Konvářce", "Na Konvářce / Pod Děvínem", terminal.Name, south.Name, "Křížová / Na Konvářce" }),
                "First-page order must not affect tied search results");
            directory.Find("na konvarce", onFoot);
            Check(directory.Results.Select(p => p.Name).SequenceEqual(new[] {
                "Na Konvářce", "Na Konvářce / Pod Děvínem", south.Name, "Křížová / Na Konvářce" }),
                "Keep the original street first and both junctions searchable");
        }
        foreach (string query in new[] { "Za Ženskými domovy", "za zenskymi domovy" })
        {
            directory.Find(query);
            Check(directory.Results[0].Name == "Za Ženskými domovy" && directory.Results[0].Kind == "Street" &&
                directory.Results.All(p => p.Kind != "Road arrival"), "Landmark replaced " + query);
        }
    }

    static void StreetTargets(FreeDriveMap map, DistrictDirectory directory)
    {
        string table = Data("Streets.txt");
        var search = new StreetSearch(table);
        var names = new StreetNames(table);
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var pin = new DrivePin(map, ground);
        var walls = new SightLine(ground.Obstacles);
        void CheckAlternative(DistrictDirectory.Spot spot, int expected)
        {
            Check(pin.Set(spot.X, spot.Z, spot.Name, false), spot.Name);
            Check(pin.TryRoadAlternative(out float metres) == (expected > 0) &&
                MathF.Round(metres) == expected, "Unexpected road option for " + spot.Name);
            Check(pin.X == spot.X && pin.Z == spot.Z && !pin.Snapped, "Preview moved pin");
            if (expected == 0) return;
            Check(pin.Set(spot.X, spot.Z, "Near " + spot.Name, true) && pin.Snapped &&
                !pin.TryRoadAlternative(out _), "Missing nearby road for " + spot.Name);
            float dx = pin.X - spot.X, dz = pin.Z - spot.Z;
            Check(MathF.Abs(MathF.Sqrt(dx * dx + dz * dz) - metres) < .001f && metres <= 15 &&
                walls.Fraction(spot.X, spot.Z, pin.X, pin.Z) == 1, "Blocked or misplaced " + spot.Name);
            foreach (var start in map.Starts)
            {
                pin.Update(start.X, start.Z, false);
                Check(pin.Routed, "Unsupported approach to " + spot.Name);
            }
            Check(pin.Set(spot.X, spot.Z, spot.Name, false) && !pin.Snapped &&
                pin.X == spot.X && pin.Z == spot.Z, "Could not restore " + spot.Name);
        }
        directory.Find("");
        foreach (var stop in directory.Results.Where(p => p.Kind == "Stop"))
            CheckAlternative(stop, stop.Name switch { "Anděl" => 3, "Křížová" => 12, _ => 0 });

        int changed = 0;
        foreach (string name in names.Names.Skip(1))
        {
            Check(search.TryGet(name, out var raw), name);
            directory.Find(name, onFoot: true);
            var walk = directory.Results[0];
            Check(walk.Name == name && walk.X == raw.X && walk.Z == raw.Z, "Moved walking pin " + name);
            directory.Find(StreetSearch.Fold(name));
            var spot = directory.Results[0];
            Check(spot.Name == name && spot.Kind == (raw.Pedestrian ? "On foot" : "Street"), name);
            CheckAlternative(spot, name switch { "Bozděchova" => 11, "Kutvirtova" => 8, _ => 0 });
            if (name != "Plzeňská" && name != "Radlická" && name != "Stroupežnického")
            {
                Check(spot.X == raw.X && spot.Z == raw.Z, "Moved " + name);
                continue;
            }

            var road = names.Find(spot.X, spot.Z, float.NaN);
            Check(road.Name == name && !road.Pedestrian && road.Distance < .3f, "Wrong street " + name);
            Check(pin.Set(spot.X, spot.Z, name, false), name);
            foreach (var start in map.Starts)
            {
                pin.Update(start.X, start.Z, false);
                Check(pin.Routed && !pin.Snapped, $"No drive from {start.Name} to {name}");
            }
            pin.Update(spot.X, spot.Z, false);
            Check(pin.Arrived, name);
            changed++;
        }
        Check(changed == 3, "Missing driving targets");
        Console.WriteLine("PASS  Three same-street targets from all starts and 44 original street positions");
    }

    static void FlatTargets(FreeDriveMap map, DistrictDirectory directory, DistrictDirectory.Spot[] original)
    {
        var hill = new FlatPlan("Hill", Data("HillPlan.csv"));
        var city = new FlatPlan("City", Data("CityPlan.csv"));
        directory.SetFlatApproaches(hill.At(0, -.68f), city.At(0, -.65f));
        Check(directory.Results.Count == 18 && directory.Results.Take(16).SequenceEqual(original) &&
            directory.Results.Skip(16).All(p => p.Kind == "Flat"), "Apartments changed the original directory order");
        var names = new[] { "Na Konvářce · Garden flat", "Anděl · Photographer’s flat" };
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var pin = new DrivePin(map, ground);
        var walker = new WalkModel(ground, walkSteps: Data("WalkSteps.csv"));
        foreach (bool onFoot in new[] { false, true })
        {
            foreach (string query in new[] { "", " flat ", " BYT " })
            {
                directory.Find(query, onFoot);
                Check(directory.Results.Where(p => p.Kind == "Flat").Select(p => p.Name).SequenceEqual(names),
                    $"Missing or duplicate flat in '{query}'");
            }
            foreach (var (query, expected) in new[] {
                ("na konvarce byt", names[0]), ("garden flat", names[0]),
                ("andel byt", names[1]), ("andel photographer's flat", names[1]), (names[1], names[1])
            })
            {
                directory.Find(query, onFoot);
                Check(directory.Results.Count == 1 && directory.Results[0].Name == expected, query);
            }
            directory.Find("andel", onFoot);
            Check(directory.Results[0].Name == "Anděl" && directory.Results.Any(p => p.Name == names[1]),
                "The apartment must not displace Anděl's existing result");
        }
        foreach (var (plan, flat) in new[] { (hill, directory.Flats[0]), (city, directory.Flats[1]) })
        {
            var road = flat.Target(false);
            var door = flat.Target(true);
            Check(ground.Sample(road.X, road.Z).Kind is DriveSurfaceKind.Asphalt or DriveSurfaceKind.Cobble,
                "Flat's driving arrival is off the road");
            Check(pin.Set(road.X, road.Z, road.Name, false), road.Name);
            foreach (var start in map.Starts)
            {
                pin.Update(start.X, start.Z, false);
                Check(pin.Routed || pin.Arrived, $"No drive from {start.Name} to {road.Name}");
                if (pin.Routed)
                {
                    var end = pin.Line[^1];
                    float dx = end.X-road.X, dz = end.Z-road.Z;
                    Check(dx*dx + dz*dz <= 2.5f*2.5f, "Route ends away from the apartment's road arrival");
                }
            }
            walker.Arrive(new DriveModel(), new(door.X, door.Z), plan.Yaw);
            Check(walker.Surface == DriveSurfaceKind.Sidewalk && plan.AtDoor(door.X, walker.GroundY, door.Z),
                "Flat's walking pin misses the entrance landing");
            directory.RetargetFlat(pin, true);
            pin.Update(road.X, road.Z, true);
            Check(pin.Name == door.Name && pin.X == door.X && pin.Z == door.Z && !pin.Routed &&
                !pin.Arrived && pin.Metres > 10, "Getting out did not lead to the actual door");
            pin.Update(door.X + 3, door.Z, true, false);
            Check(!pin.Arrived && pin.Metres > 2.9f, "The pavement counts as the door");
            pin.Update(door.X, door.Z, true, plan.AtDoor(walker.X, walker.GroundY, walker.Z));
            Check(pin.Arrived, "The walking pin did not register arrival");
            directory.RetargetFlat(pin, false);
            Check(pin.Name == road.Name && pin.X == road.X && pin.Z == road.Z,
                "Getting back into the GT left the pin on the landing");
        }
        var startPin = map.Starts[4];
        pin.Set(startPin.X, startPin.Z, startPin.Name, false);
        directory.RetargetFlat(pin, true);
        Check(pin.X == startPin.X && pin.Z == startPin.Z && pin.Name == startPin.Name, "Moved an unrelated pin");
        Console.WriteLine("PASS  Flat search, six road approaches per flat, and door targets after exiting the GT");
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
