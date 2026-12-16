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
            found++;
            Check(m.part == part && m.mode == "solid" && m.texture == "" && m.hasColor, pack);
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

    static void Main()
    {
        CheckEnamel("Car/Vltava", "body");
        CheckEnamel("Cabin/Cockpit", "fixed");
        var body = new MeshRenderer();
        var bonnet = new MeshRenderer();
        var paint = new GtPaint(body, bonnet);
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
        Console.WriteLine("PASS  GT body and cockpit enamel, four finishes, paired overrides and return to copper");
    }
}
