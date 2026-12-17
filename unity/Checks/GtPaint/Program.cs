using System;
using System.IO;
using System.Text.Json;
using PragueDrive;
using UnityEngine;

static class Program
{
    static void Check(bool pass, string reason)
    {
        if (!pass) throw new InvalidDataException(reason);
    }

    static void CheckEnamel(string pack, string part)
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root != null && !Directory.Exists(Path.Combine(root.FullName, "Assets", "PragueDrive")))
            root = root.Parent;
        if (root == null) throw new DirectoryNotFoundException("Unity project");
        string file = Path.Combine(root.FullName, "Assets", "PragueDrive", "Resources", pack + ".bytes");
        var fields = new JsonSerializerOptions { IncludeFields = true };
        int found = 0;
        MeshPack.Read(File.ReadAllBytes(file), json => JsonSerializer.Deserialize<MeshPack.Manifest>(json, fields), mesh =>
        {
            var m = mesh.Info;
            if (m.name != "paint") return;
            // The GT doors carry their own enamel. GtView copies the body's finish to them.
            bool door = pack == "Car/Vltava" && (m.part == "doorL" || m.part == "doorR");
            if (!door) found++;
            Check((m.part == part || door) && m.mode == "solid" && m.texture == "" && m.hasColor, pack);
            var c = mesh.Colors;
            bool stock = false, shaded = false;
            for (int i = 0; i < c.Length; i += 4)
            {
                // A neutral vertex, lettering, or chrome here would turn bright blue.
                Check(c[i] >= 208 && c[i+1] >= 109 && c[i+1] <= 135 &&
                      c[i+2] >= 9 && c[i+2] <= 14 && c[i+3] == 255, pack + " enamel range");
                stock |= c[i] == 255 && c[i+1] == 135 && c[i+2] == 14;
                shaded |= c[i] < 255 && c[i+1] < 135 && c[i+2] < 14;
            }
            Check(stock && shaded, pack + " copper gradient");
        });
        Check(found == 1, pack + " needs a single paint renderer");
    }

    static void CheckPreferences()
    {
        const string defaults = "100,100,100,100,100,0,0,0";
        Check(default(DrivePreferences).Encode() == defaults, "First launch");
        var levels = default(MixLevels).With(MixBus.Master, 29).With(MixBus.Engine, 0)
            .With(MixBus.Road, 71).With(MixBus.Ambience, 1);
        for (int paint = 0; paint < GtPaint.Count; paint++)
        for (int flags = 0; flags < 4; flags++)
        {
            bool mute = (flags & 1) != 0, gloves = (flags & 2) != 0;
            string saved = new DrivePreferences(levels, mute, paint, gloves).Encode();
            Check(saved == $"29,0,71,1,100,{flags & 1},{paint},{flags >> 1}", "Record order");
            var copy = DrivePreferences.Decode(saved, GtPaint.Count);
            Check(copy.Paint == paint && copy.Gloves == gloves && copy.Muted == mute
                && copy.Encode() == saved, "Preferences round trip");
        }

        foreach (string value in new[] {
            null, "", "0.5,0.2", "1,2,3,4,5,1,2", "1,2,3,4,5,1,2,1,0",
            "1,NaN,3,4,5,1,2,1", "1,2,Infinity,4,5,1,2,1", "1,2,3.5,4,5,1,2,1",
            "-1,2,3,4,5,1,2,1", "1,2,3,4,101,1,2,1", "1,2,3,4,5,2,2,1",
            "1,2,3,4,5,1,-1,1", "1,2,3,4,5,1,4,1", "1,2,3,4,5,1,2,9"
        })
            Check(DrivePreferences.Decode(value, GtPaint.Count).Encode() == defaults, "Invalid record " + value);
        Console.WriteLine("PASS  Five mix levels, mute, paint, gloves and invalid local preferences");
    }

    static void Main()
    {
        CheckPreferences();
        CheckEnamel("Car/Vltava", "body");
        CheckEnamel("Cabin/Cockpit", "fixed");
        var body = new MeshRenderer();
        var bonnet = new MeshRenderer();
        var paint = new GtPaint(body, bonnet);
        paint.Select(0);
        Check(body.Writes == 0 && bonnet.Writes == 0, "Stock untouched");
        for (int i = 0; i < 2; i++)
        {
            void Expect(string name, float r, float g, float b)
            {
                Check(paint.Cycle() == name, "Paint order");
                Check(body.Tint?.Value == (r, g, b, 1f) && bonnet.Tint?.Value == body.Tint?.Value, name);
            }
            Expect("Petrol green", .019f, 1.05f, 41f);
            Expect("Burgundy", .325f, .15f, 15f);
            Expect("Ivory", .893f, 5.04f, 181f);
            Check(paint.Cycle() == "Copper" && !body.Tint.HasValue && !bonnet.Tint.HasValue, "Remove tint");
        }
        Check(body.Writes == 8 && bonnet.Writes == 8, "One update per renderer per selection");
        Check(paint.Select(2) == "Burgundy" && body.Writes == 9 && body.Tint?.Value == bonnet.Tint?.Value
            && paint.Cycle() == "Ivory", "Resume from saved finish");
        var other = new MeshRenderer();
        var cross = new GtPaint(other);
        Check(cross.Select(1) == "River blue" && other.Tint?.Value == (.028f, .226f, .39f, 1f) &&
              cross.Cycle() == "Chilli red" && cross.Cycle() == "Forest green" &&
              cross.Cycle() == "Porcelain" && !other.Tint.HasValue && paint.Index == 3,
              "Crossover paint must not alter the GT");
        var small = new MeshRenderer();
        var saloon = new GtPaint(small, saloon: true);
        Check(saloon.Index == 0 && saloon.Tinted && small.Tint?.Value == (.04666509f, .10702310f, .06662594f, 1f),
              "Saloon should start with pine enamel");
        Check(saloon.Cycle() == "Cream" && small.Tint?.Value == (.75294222f, .70110189f, .57758044f, 1f) &&
              saloon.Cycle() == "Pine" && saloon.Tinted && small.Writes == 3 && paint.Index == 3 && !other.Tint.HasValue,
              "Saloon finish must tint both colours independently of the other cars");
        Console.WriteLine("PASS  GT body and cockpit enamel, four finishes, paired overrides and return to copper");
    }
}
