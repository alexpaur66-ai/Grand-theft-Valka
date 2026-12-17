using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using PragueDrive;

// Offline check of the print locker state machine with the production
// WallPrintRack. Handles are plain objects; "destroyed" tracks release.
sealed class Paper { public readonly string Name; public bool Gone; public Paper(string n) { Name = n; } }

static class Program
{
    static int pass, fail;
    static void Check(bool ok, string what) { if (ok) pass++; else { fail++; Console.WriteLine("FAIL " + what); } }

    static int Main()
    {
        var json = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "locker.json"))).RootElement;
        int chosen = json.GetProperty("chosen_variant").GetInt32();
        var site = json.GetProperty("sites")[chosen];
        float ux = site.GetProperty("use")[0].GetSingle(), uz = site.GetProperty("use")[1].GetSingle();
        float centre = site.GetProperty("facing_yaw_centre_deg").GetSingle();
        float grid = json.GetProperty("grid_m").GetSingle(), radius = json.GetProperty("radius_m").GetSingle();

        // 1. Access geometry agrees with locker_site.py (same grid, facing the panel).
        int n = (int)Math.Round(radius / grid), inside = 0, accepted = 0;
        for (int i = -n; i <= n; i++)
            for (int j = -n; j <= n; j++)
            {
                float x = ux + i * grid, z = uz + j * grid;
                if ((x - ux) * (x - ux) + (z - uz) * (z - uz) > radius * radius) continue;
                inside++;
                if (PrintLocker<Paper>.InReach(x, z, site.GetProperty("yaw").GetSingle() + 180)) accepted++;
            }
        Console.WriteLine($"grid cells in radius {inside}, accepted facing the panel {accepted}");
        int expected = site.GetProperty("accepted_ignoring_obstacles").GetInt32();
        Console.WriteLine($"locker_site.py accepted (same grid, obstacles ignored) {expected}; clear of obstacles and accepted {site.GetProperty("accepted_positions").GetInt32()}");
        Check(Math.Abs(accepted - expected) <= expected / 400, "C# InReach (float32) agrees with locker_site.py (float64) within 0.25% of cells");
        Check(PrintLocker<Paper>.InReach(ux, uz, centre), "use point, facing");
        Check(PrintLocker<Paper>.InReach(ux, uz, centre + 55) && PrintLocker<Paper>.InReach(ux, uz, centre - 55), "±55° accepted");
        Check(!PrintLocker<Paper>.InReach(ux, uz, centre + 65) && !PrintLocker<Paper>.InReach(ux, uz, centre - 65), "±65° refused");
        Check(!PrintLocker<Paper>.InReach(ux, uz, centre + 180), "back to the panel refused");
        foreach (float world in new[] { 0f, 45f, 90f, 135f, 180f, -135f, -90f, -45f })
            Console.WriteLine($"  world heading {world,5}°: {(PrintLocker<Paper>.InReach(ux, uz, world) ? "accepted" : "refused")}");
        Check(!PrintLocker<Paper>.InReach(ux + 2, uz, centre) && !PrintLocker<Paper>.InReach(float.NaN, uz, centre), "far / NaN refused");
        // Behind the panel plane: mirror the use point through the panel.
        float px = PrintLockerSite.PanelX, pz = PrintLockerSite.PanelZ;
        Check(!PrintLocker<Paper>.InReach(2 * px - ux, 2 * pz - uz, centre + 180), "behind the cabinet refused");

        // 2. State machine with the production rack.
        var released = new List<Paper>();
        var held = new HashSet<Paper>();
        var rack = new WallPrintRack<Paper>(p => { });
        Paper latest = null;
        PrintLocker<Paper> locker = null;
        Action<Paper> release = p => { if (p != latest && !rack.Holds(p) && !locker.Holds(p)) { p.Gone = true; released.Add(p); } };
        rack = new WallPrintRack<Paper>(release);
        locker = new PrintLocker<Paper>(release, p => p != null && !p.Gone);
        Func<Paper, int, int, bool> offer = (p, w, h) => rack.Offer(p, w, h, PrintOrigin.ShopPrint);

        // Missing image.
        Check(locker.Prompt(true, false, pad: true).Contains("View for a photo"), "controller prompt without photo");
        Check(locker.Use(true, false, null, 0, 0, offer) == "Take a photo first", "use without photo");
        Check(locker.State == PrintLocker<Paper>.Mode.Empty, "still empty");
        // Out of reach does nothing.
        latest = new Paper("photo 1");
        Check(locker.Use(false, false, latest, 960, 540, offer) == "", "out of reach is silent");
        // Too large / invalid size is refused.
        Check(locker.Use(true, false, latest, 4000, 3000, offer).Contains("Take a photo"), "oversize refused");
        // Cancel by Esc.
        locker.Use(true, false, latest, 960, 540, offer);
        Check(locker.State == PrintLocker<Paper>.Mode.ConfirmPrint, "confirm print");
        Check(locker.Cancel() && locker.State == PrintLocker<Paper>.Mode.Empty && !latest.Gone, "Esc cancels, photo kept");
        // Cancel by walking away.
        locker.Use(true, false, latest, 960, 540, offer);
        locker.Step(false, 1f / 60);
        Check(locker.Prompt(false, true) == "" && locker.State == PrintLocker<Paper>.Mode.Empty, "walking away cancels with no HUD poll");
        // Print into the compartment.
        locker.Use(true, false, latest, 960, 540, offer);
        string r = locker.Use(true, false, latest, 960, 540, offer);
        Check(r.StartsWith("Preparing") && locker.Waiting == latest && !locker.Ready, "print waits for the slot");
        Check(locker.Use(true, false, latest, 960, 540, offer).StartsWith("Preparing") && rack.Offered == 0,
            "A rapid collect cannot take a print before the slot opens");
        locker.Step(true, 0);
        Check(locker.Open == 0 && locker.CoverOffset == 0 && locker.PaperFraction == 0, "pause keeps the slot closed");
        locker.Step(true, .3f);
        Check(locker.Ready && locker.CoverOffset == PrintLocker<Paper>.CoverTravel && locker.PaperFraction == 1,
            "the slot presents the print inside its measured travel");
        // A newer photo must not destroy the waiting print.
        var photo1 = latest;
        latest = new Paper("photo 2");
        release(photo1);
        Check(!photo1.Gone, "waiting print survives a newer photo");
        // Full slot: plain E collects, never overwrites. Shift+E asks first.
        r = locker.Use(true, true, latest, 960, 720, offer);
        Check(locker.State == PrintLocker<Paper>.Mode.ConfirmReplace && locker.Waiting == photo1, "replace asks first");
        Check(locker.Cancel() && locker.Waiting == photo1 && !latest.Gone, "keep it");
        locker.Use(true, true, latest, 960, 720, offer);
        r = locker.Use(true, false, latest, 960, 720, offer);
        Check(locker.Waiting == latest && photo1.Gone, "explicit replace releases the old print once");
        Check(released.FindAll(p => p == photo1).Count == 1, "released once");
        // Return to car: getting in and out leaves the compartment alone.
        Check(locker.Prompt(false, true) == "" && locker.Waiting == latest, "car trip keeps the waiting print");
        // Collect: handed to the home frames.
        r = locker.Use(true, false, latest, 960, 720, offer);
        Check(r.StartsWith("Print collected") && locker.State == PrintLocker<Paper>.Mode.Empty && rack.Offered == 1, "collected to rack");
        var print = latest;
        locker.Step(true, .3f);
        Check(locker.Open == 0, "the cover closes after collection");
        latest = new Paper("photo 3");
        release(print);
        Check(!print.Gone, "collected print held by rack");
        // Hill flat handoff.
        Check(rack.Begin("hill.sofa").StartsWith("E  Hang print 1 of 1") && rack.Candidate == print, "hill preview");
        Check(rack.Confirm().StartsWith("Your print") && rack.Hung("hill.sofa") == print, "hill hung");
        // City flat handoff of the same print.
        rack.Begin("city.hall");
        rack.Confirm();
        Check(rack.Hung("city.hall") == print && !print.Gone, "city hung, one handle");
        // Rack refuses while a home choice is open: print stays in the locker.
        locker.Use(true, false, latest, 960, 720, offer);
        locker.Use(true, false, latest, 960, 720, offer);
        locker.Step(true, .3f);
        rack.Begin("hill.sofa");
        r = locker.Use(true, false, latest, 960, 720, offer);
        Check(r.Contains("stays in the locker") && locker.Waiting == latest, "refused offer keeps print");
        rack.Cancel();
        // Waiting texture lost (e.g. device reset) is forgotten safely.
        var lost = locker.Waiting;
        lost.Gone = true;
        locker.Step(true, .3f);
        Check(locker.State == PrintLocker<Paper>.Mode.Empty && locker.Open == 0, "lost texture clears and closes the slot");
        // End of drive.
        latest = new Paper("photo 4");
        locker.Use(true, false, latest, 960, 720, offer);
        locker.Use(true, false, latest, 960, 720, offer);
        var last = latest; latest = null;
        locker.Clear(); rack.Clear();
        Check(last.Gone && print.Gone && locker.State == PrintLocker<Paper>.Mode.Empty, "clear releases");
        // No double release overall.
        var seen = new HashSet<Paper>();
        bool unique = true;
        foreach (var p in released) unique &= seen.Add(p);
        Check(unique, "every handle released at most once");

        foreach (int rate in new[] { 8000, 44100, 48000, 96000 })
        {
            var click = new float[PrintLocker<Paper>.ClickLength(rate)];
            PrintLocker<Paper>.RenderClick(click, rate);
            float peak = 0;
            foreach (float s in click) peak = Math.Max(peak, Math.Abs(s));
            Check(click[0] == 0 && click[^1] == 0 && peak > .02f && peak < .05f, $"{rate} Hz quiet click starts and ends smoothly");
        }

        // 3. Allocation: polling the prompt allocates nothing after warm-up.
        locker.Prompt(true, true);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100000; i++) { locker.Prompt(i % 2 == 0, true); PrintLocker<Paper>.InReach(ux, uz, centre); }
        long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
        Console.WriteLine($"allocated over 100,000 prompt polls: {bytes} B");
        Check(bytes == 0, "no allocation in polling");

        Console.WriteLine($"{pass} passed, {fail} failed");
        return fail == 0 ? 0 : 1;
    }
}
