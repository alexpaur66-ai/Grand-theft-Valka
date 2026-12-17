using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using PragueDrive;

static class Program
{
    static int failed, passed;
    static void Check(bool ok, string what) { if (ok) passed++; else { failed++; Console.WriteLine("FAIL  " + what); } }

    sealed class Tex { public readonly string Name; public Tex(string n) => Name = n; public override string ToString() => Name; }

    static int Main()
    {
        Slots();
        Fits();
        Rack();
        Files();
        Allocations();
        Console.WriteLine($"{passed} passed, {failed} failed");
        return failed == 0 ? 0 : 1;
    }

    // C# slot table must match slots.json derived from the committed packs.
    static void Slots()
    {
        using var doc = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "slots.json")));
        var slots = doc.RootElement.GetProperty("slots").EnumerateArray().ToArray();
        Check(slots.Length == WallPrintRack<Tex>.Slots.Length, "slot count");
        for (int i = 0; i < slots.Length; i++)
        {
            var j = slots[i]; var c = WallPrintRack<Tex>.Slots[i];
            Check(j.GetProperty("id").GetString() == c.Id && j.GetProperty("flat").GetString() == c.Flat, "slot id " + c.Id);
            Check(Math.Abs(j.GetProperty("width_m").GetDouble() - c.Width) < 1e-4
                  && Math.Abs(j.GetProperty("height_m").GetDouble() - c.Height) < 1e-4, "slot size " + c.Id);
            Check(j.GetProperty("generator_max_drift_m").GetDouble() < 1e-3, "pack matches generator " + c.Id);
            Check(Math.Abs(j.GetProperty("drawn_normal_dot").GetDouble() - 1) < 1e-4, "mount faces room " + c.Id);
        }
        Check(WallPrintRack<Tex>.SlotIndex("hill.sofa") == 0 && WallPrintRack<Tex>.SlotIndex("city.hall") == 1, "known ids");
        foreach (var bad in new[] { null, "", "HILL.SOFA", "hill.sofa ", "../hill.sofa", "garage" })
            Check(WallPrintRack<Tex>.SlotIndex(bad) == -1, "unknown slot refused: " + bad);
    }

    // Whole image always visible, aspect kept, never larger than the mount.
    static void Fits()
    {
        var slot = WallPrintRack<Tex>.Slots[0];
        foreach (var (w, h) in new[] { (960, 540), (960, 720), (960, 640), (960, 411), (405, 720), (540, 960), (720, 720), (960, 32) })
        {
            var f = WallPrintRack<Tex>.Fit(slot, w, h);
            Check(f.ShownWidth <= slot.Width + 1e-6 && f.ShownHeight <= slot.Height + 1e-6, $"{w}x{h} inside mount");
            Check(Math.Abs(f.ShownWidth / f.ShownHeight - (double)w / h) < 1e-4, $"{w}x{h} aspect kept");
            Check(Math.Abs(f.ShownWidth - slot.Width) < 1e-6 || Math.Abs(f.ShownHeight - slot.Height) < 1e-6, $"{w}x{h} touches two edges");
            Check(Math.Abs(f.OffsetU + f.TileU * .5f - .5f) < 1e-6 && Math.Abs(f.OffsetV + f.TileV * .5f - .5f) < 1e-6, $"{w}x{h} centred");
        }
        var p = WallPrintRack<Tex>.Fit(slot, 405, 720);
        Console.WriteLine($"portrait 405x720 on the wall: {p.ShownWidth:0.000} x {p.ShownHeight:0.000} m");
        var l = WallPrintRack<Tex>.Fit(slot, 960, 540);
        Console.WriteLine($"16:9 960x540 on the wall: {l.ShownWidth:0.000} x {l.ShownHeight:0.000} m");
        foreach (var (w, h) in new[] { (1920, 1080), (1080, 1920), (8192, 270), (480, 270), (3440, 1440) })
        {
            var (pw, ph) = WallPrintFiles.PrintSize(w, h);
            Check(WallPrintRack<Tex>.Valid(pw, ph), $"album {w}x{h} -> print {pw}x{ph} valid");
            Check(Math.Abs((double)pw / ph - (double)w / h) / ((double)w / h) < .04, $"album {w}x{h} aspect within 4% after rounding");
        }
    }

    static void Rack()
    {
        var released = new List<Tex>();
        var rack = new WallPrintRack<Tex>(released.Add);
        Check(rack.Begin("hill.sofa").StartsWith("Order a print"), "nothing offered yet");
        Check(!rack.Choosing, "no choice without offers");
        Check(!rack.Offer(null, 960, 640, PrintOrigin.ShopPrint), "null refused");
        Check(!rack.Offer(new Tex("x"), 960, 640, PrintOrigin.None), "unknown origin refused");
        Check(!rack.Offer(new Tex("x"), 961, 640, PrintOrigin.ShopPrint), "too wide refused");
        Check(!rack.Offer(new Tex("x"), 15, 640, PrintOrigin.ShopPrint), "too small refused");
        Check(!rack.Offer(new Tex("x"), 960, 960, PrintOrigin.ShopPrint), "too many pixels refused");
        Check(rack.Begin("bathroom") == "Picture frame unavailable", "unknown slot");

        var a = new Tex("a"); var b = new Tex("b"); var portrait = new Tex("p");
        Check(rack.Offer(a, 960, 640, PrintOrigin.ShopPrint), "offer a");
        Check(rack.Offer(b, 480, 320, PrintOrigin.ShopSample), "offer sample");
        Check(rack.Offer(portrait, 405, 720, PrintOrigin.ShopPrint), "offer portrait");
        Check(rack.Offered == 3, "three offers");

        // Choose and confirm: newest first, so Next once picks b.
        rack.Begin("hill.sofa");
        Check(rack.Candidate == portrait, "newest first");
        rack.Next();
        Check(rack.Candidate == b, "next");
        rack.Confirm();
        Check(rack.Hung("hill.sofa") == b && rack.HungOrigin("hill.sofa") == PrintOrigin.ShopSample, "hung in Hill");
        Check(rack.Hung("city.hall") == null, "City untouched");

        // Cancel keeps what hangs.
        rack.Begin("hill.sofa"); rack.Cancel();
        Check(rack.Hung("hill.sofa") == b && !rack.Choosing, "cancel keeps print");

        // Portrait in City, fit preserved.
        rack.Begin("city.hall"); rack.Confirm();
        Check(rack.Hung("city.hall") == portrait, "portrait in City");
        Check(rack.TryFit("city.hall", out var fit) && fit.TileU > 1 && Math.Abs(fit.TileV - 1) < 1e-6, "portrait pillarboxed");

        // Same print in both frames.
        rack.Begin("city.hall"); rack.Next(); rack.Next(); rack.Confirm();
        Check(rack.Hung("city.hall") == a, "a in City");
        rack.Begin("hill.sofa"); rack.Next(); rack.Next(); rack.Confirm();
        Check(rack.Hung("hill.sofa") == a && rack.Hung("city.hall") == a, "one print in both flats");
        Check(released.Count == 0, "still offered, nothing released");

        // Push four new offers: old ones drop; hung a must survive.
        var fresh = Enumerable.Range(0, 4).Select(i => new Tex("n" + i)).ToArray();
        foreach (var t in fresh) rack.Offer(t, 960, 540, PrintOrigin.ShopPrint);
        Check(rack.Offered == 4, "capacity");
        Check(released.Contains(b) && released.Contains(portrait) && !released.Contains(a), "dropped offers released, hung kept");
        Check(rack.Holds(a) && !rack.Holds(b), "holds");
        Check(rack.BytesHeld <= WallPrintRack<Tex>.Budget, "memory bound");

        // Take down via the linocut option: last option.
        rack.Begin("hill.sofa");
        for (int i = 0; i < rack.Offered; i++) rack.Next();
        Check(rack.Candidate == null, "linocut option");
        rack.Confirm();
        Check(rack.Hung("hill.sofa") == null && !released.Contains(a), "a still in City");
        Check(rack.TakeDown("city.hall").Length > 0 && released.Count(t => t == a) == 1, "a released once when nothing shows it");

        // Re-offering an existing handle moves it to the front, no release.
        int before = released.Count;
        rack.Offer(fresh[0], 960, 540, PrintOrigin.ShopPrint);
        Check(released.Count == before && rack.Offered == 4, "re-offer no churn");

        rack.Begin("hill.sofa"); rack.Confirm();
        rack.Clear();
        Check(rack.Offered == 0 && rack.Hung("hill.sofa") == null, "cleared");
        foreach (var t in fresh) Check(released.Count(x => x == t) == 1, "released once: " + t);
        Check(released.Distinct().Count() == released.Count, "no double release");
    }

    static byte[] TinyPng(int w, int h)
    {
        var ms = new MemoryStream();
        ms.Write(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 });
        void Chunk(string type, byte[] data)
        {
            var len = BitConverter.GetBytes(data.Length); Array.Reverse(len); ms.Write(len);
            ms.Write(System.Text.Encoding.ASCII.GetBytes(type)); ms.Write(data); ms.Write(new byte[4]); // CRC unchecked here
        }
        var ihdr = new byte[13];
        ihdr[0] = (byte)(w >> 24); ihdr[1] = (byte)(w >> 16); ihdr[2] = (byte)(w >> 8); ihdr[3] = (byte)w;
        ihdr[4] = (byte)(h >> 24); ihdr[5] = (byte)(h >> 16); ihdr[6] = (byte)(h >> 8); ihdr[7] = (byte)h;
        ihdr[8] = 8; ihdr[9] = 6;
        Chunk("IHDR", ihdr);
        var raw = new MemoryStream();
        using (var z = new ZLibStream(raw, CompressionLevel.Fastest, true))
            for (int y = 0; y < Math.Min(h, 4); y++) z.Write(new byte[1 + 4 * Math.Min(w, 4)]);
        Chunk("IDAT", raw.ToArray());
        Chunk("IEND", Array.Empty<byte>());
        return ms.ToArray();
    }

    static string Hash(string dir) => string.Join("|", Directory.GetFiles(dir).OrderBy(f => f)
        .Select(f => Path.GetFileName(f) + ":" + Convert.ToHexString(SHA256.HashData(File.ReadAllBytes(f)))));

    static void Files()
    {
        string root = Path.Combine(Path.GetTempPath(), "wallprint-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            var saved = new HashSet<string>();
            var t = new DateTime(2026, 12, 17, 4, 30, 0, DateTimeKind.Utc);
            string good = PhotoAlbum.Save(root, t, TinyPng(1920, 1080)); saved.Add(good);
            string big = PhotoAlbum.Save(root, t, TinyPng(9000, 100)); saved.Add(big);
            string folder = Path.Combine(root, PhotoAlbum.Folder);
            Check(WallPrintFiles.PhotoAlbumFolder == PhotoAlbum.Folder, "same album folder");
            // A file the game did not create this run, though correctly named.
            string foreign = "Prague-20250101-000000-000Z.png";
            File.WriteAllBytes(Path.Combine(folder, foreign), TinyPng(800, 600));
            string notPng = "Prague-20261217-043001-000Z.png";
            File.WriteAllBytes(Path.Combine(folder, notPng), new byte[64]); saved.Add(notPng);
            string huge = "Prague-20261217-043002-000Z.png";
            using (var f = new FileStream(Path.Combine(folder, huge), FileMode.CreateNew)) f.SetLength(WallPrintFiles.MaxBytes + 1);
            saved.Add(huge);
            string gone = "Prague-20261217-043003-000Z.png"; saved.Add(gone);
            string truncated = "Prague-20261217-043004-000Z.png";
            File.WriteAllBytes(Path.Combine(folder, truncated), TinyPng(10, 10).Take(20).ToArray()); saved.Add(truncated);
            string linked = "Prague-20261217-043005-000Z.png";
            File.CreateSymbolicLink(Path.Combine(folder, linked), Path.Combine(folder, good)); saved.Add(linked);
            saved.Add("../Prague-20261217-043006-000Z.png");
            string before = Hash(folder);

            WallPrintFiles.Result R(string n) => WallPrintFiles.TryRead(root, n, saved, out _, out _, out _);
            Check(WallPrintFiles.TryRead(root, good, saved, out var png, out int w, out int h) == WallPrintFiles.Result.Ok
                  && w == 1920 && h == 1080 && png.Length > 33, "game photo opens");
            Check(R(big) == WallPrintFiles.Result.BadSize, "oversized dimensions");
            Check(R(foreign) == WallPrintFiles.Result.NotGameCreated, "not from this run");
            Check(R(notPng) == WallPrintFiles.Result.NotPng, "not a PNG");
            Check(R(huge) == WallPrintFiles.Result.TooLarge, "oversized file");
            Check(R(gone) == WallPrintFiles.Result.Missing, "missing file");
            Check(R(truncated) == WallPrintFiles.Result.NotPng, "truncated file");
            Check(R(linked) == WallPrintFiles.Result.Link, "symbolic link refused");
            Check(R("../Prague-20261217-043006-000Z.png") == WallPrintFiles.Result.BadName, "path traversal");
            Check(R("/etc/passwd") == WallPrintFiles.Result.BadName && R(null) == WallPrintFiles.Result.BadName, "arbitrary path");
            Check(R("photo.png") == WallPrintFiles.Result.BadName, "other name");
            Check(WallPrintFiles.TryRead("relative", good, saved, out _, out _, out _) == WallPrintFiles.Result.Missing, "relative root");
            Check(Hash(folder) == before, "album files unchanged and none removed");
        }
        finally { Directory.Delete(root, true); }
    }

    static void Allocations()
    {
        var rack = new WallPrintRack<Tex>(null);
        var a = new Tex("a");
        rack.Offer(a, 960, 640, PrintOrigin.ShopPrint);
        rack.Begin("hill.sofa"); rack.Confirm();
        rack.TryFit("hill.sofa", out _); rack.Holds(a); _ = rack.BytesHeld;
        long start = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 10000; i++)
        {
            rack.TryFit("hill.sofa", out _);
            rack.Holds(a);
            _ = rack.Hung("city.hall");
            _ = rack.BytesHeld;
            rack.Offer(a, 960, 640, PrintOrigin.ShopPrint);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() - start == 0, "steady per-frame queries allocate nothing");
    }
}
