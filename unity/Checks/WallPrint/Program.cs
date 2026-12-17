using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using PragueDrive;

static class Program
{
    const string Hill = "hill.sofa", City = "city.hall";
    static int checks;

    sealed class Paper
    {
        internal readonly int Width, Height;
        internal Paper(int width, int height) { Width = width; Height = height; }
    }

    sealed class Drive
    {
        internal readonly WallPrintRack<Paper> Rack;
        internal readonly PrintShopDesk<Paper> Desk;
        internal readonly Paper Sample = new Paper(PrintShopSample.Width, PrintShopSample.Height);
        internal readonly HashSet<Paper> Live = new HashSet<Paper>();
        internal Paper Latest;

        internal Drive()
        {
            Rack = new WallPrintRack<Paper>(ReleaseUnused);
            Desk = new PrintShopDesk<Paper>(ReleaseUnused);
            Live.Add(Sample);
        }

        internal Paper Capture(int w = 960, int h = 720)
        {
            var previous = Latest;
            Latest = new Paper(w, h);
            Live.Add(Latest);
            Desk.Keep(Latest);
            ReleaseUnused(previous);
            return Latest;
        }

        internal void Counter()
        {
            bool confirmed = Desk.State == PrintShopDesk<Paper>.Mode.Choosing;
            Desk.Use();
            if (!confirmed) return;
            var paper = Desk.SampleHung ? Sample : Desk.Hung;
            Check(Rack.Offer(paper, paper.Width, paper.Height,
                  Desk.SampleHung ? PrintOrigin.ShopSample : PrintOrigin.ShopPrint), "shop order becomes a home offer");
        }

        internal void MakePrint() { Counter(); Counter(); }

        internal void End()
        {
            Rack.Clear();
            Desk.Clear();
            Release(Sample);
            if (Latest != null) Release(Latest);
            Check(Live.Count == 0, "drive teardown releases all papers");
        }

        void ReleaseUnused(Paper paper)
        {
            if (paper != null && paper != Latest && paper != Sample && !Desk.Holds(paper) && !Rack.Holds(paper))
                Release(paper);
        }

        void Release(Paper paper) => Check(Live.Remove(paper), "paper is destroyed only once");
    }

    static void Check(bool pass, string description)
    {
        if (!pass) throw new InvalidOperationException(description);
        checks++;
    }

    static void Mounts()
    {
        using var json = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "slots.json")));
        var slots = json.RootElement.GetProperty("slots");
        Check(slots.GetArrayLength() == WallPrintRack<Paper>.Slots.Length, "two generated home mounts");
        foreach (var entry in slots.EnumerateArray())
        {
            string id = entry.GetProperty("id").GetString();
            int index = WallPrintRack<Paper>.SlotIndex(id);
            Check(index >= 0, "generated mount id is available");
            var slot = WallPrintRack<Paper>.Slots[index];
            Check(slot.Flat == entry.GetProperty("flat").GetString(), "mount belongs to the generated flat");
            Check(MathF.Abs(slot.Width - entry.GetProperty("width_m").GetSingle()) < .0001f &&
                MathF.Abs(slot.Height - entry.GetProperty("height_m").GetSingle()) < .0001f, "production mount matches baked width and height");
            Check(MathF.Abs(slot.Aspect - 1.5f) < .001f, "3:2 production picture mount");
            foreach (var (w, h) in new[] { (960, 720), (960, 540), (480, 320), (405, 720), (720, 720) })
            {
                var fit = WallPrintRack<Paper>.Fit(slot, w, h);
                var (u, v) = WallPrintFit.Tile(1.5f, w, h);
                Check(MathF.Abs(fit.TileU - u) < .0001f && MathF.Abs(fit.TileV - v) < .0001f,
                    "home and existing shop mounts use the same fit");
                Check(fit.ShownWidth <= slot.Width && fit.ShownHeight <= slot.Height &&
                    MathF.Abs(fit.ShownWidth / fit.ShownHeight - (float)w / h) < .0001f, "whole print fits at its original aspect");
                Check(MathF.Abs(fit.TileU * .5f + fit.OffsetU - .5f) < .0001f &&
                    MathF.Abs(fit.TileV * .5f + fit.OffsetV - .5f) < .0001f, "print is centred");
            }
        }
    }

    static void ControlsAndOrigins()
    {
        var drive = new Drive();
        var rack = drive.Rack;
        var sources = rack.Begin(Hill);
        Check(sources.Contains("Fotografie") && sources.Contains("locker") && !rack.Choosing,
            "empty chooser directs the player to both print pickup points");
        var first = drive.Capture();
        Check(rack.FrameLatest(Hill, first, first.Width, first.Height), "plain E frames latest at first flat");
        Check(rack.FrameLatest(City, first, first.Width, first.Height), "plain E frames latest at second flat");
        Check(rack.HungOrigin(Hill) == PrintOrigin.LatestPhoto && rack.Offered == 0, "framing latest doesn't make a shop offer");
        Check(rack.BytesHeld == WallPrintRack<Paper>.Cost(first.Width, first.Height), "shared latest still has one texture");

        drive.Counter();
        Check(rack.Offered == 0, "preview at the counter doesn't offer a print");
        drive.Desk.Step(false);
        Check(rack.Offered == 0, "walking away from an order doesn't offer a print");
        drive.Counter();
        drive.Desk.Next();
        drive.Counter();
        Check(rack.Offered == 1, "shop offers the sample on confirmation");
        Check(rack.Begin(Hill).Contains("Esc or walk away") && rack.Candidate == drive.Sample, "chooser previews the ordered sample");
        Check(rack.Hung(Hill) == first && !rack.FrameLatest(Hill, first, first.Width, first.Height), "preview leaves the committed frame alone");
        Check(rack.Cancel() && !rack.Choosing && rack.Candidate == null && rack.Hung(Hill) == first,
            "cancel restores the committed frame");
        Check(!rack.Cancel() && rack.ChoicePrompt.Length == 0, "cancelling an idle choice falls through to normal controls");
        rack.Begin(Hill);
        rack.Next();
        Check(rack.ChoicePrompt.Contains("linocut") && rack.Candidate == null, "T can show the original linocut");
        rack.Confirm();
        Check(rack.Hung(Hill) == null && rack.HungOrigin(Hill) == PrintOrigin.None && rack.Hung(City) == first,
            "confirming linocut clears only the chosen frame");
        rack.Begin(Hill);
        rack.Confirm();
        Check(rack.Hung(Hill) == drive.Sample && rack.HungOrigin(Hill) == PrintOrigin.ShopSample, "sample hangs at home");

        var portrait = drive.Capture(405, 720);
        drive.MakePrint();
        rack.Begin(City);
        Check(rack.Candidate == portrait, "newest ordered photo first");
        rack.Confirm();
        Check(rack.Hung(City) == portrait && rack.HungOrigin(City) == PrintOrigin.ShopPrint && rack.Hung(Hill) == drive.Sample,
            "portrait print is independent of sample in other flat");
        Check(!rack.Offer(portrait, 405, 720, PrintOrigin.LatestPhoto) &&
              !rack.Offer(portrait, 960, 960, PrintOrigin.ShopPrint) &&
              !rack.Offer(portrait, 16, 15, PrintOrigin.ShopPrint) &&
              !rack.Offer(null, 405, 720, PrintOrigin.ShopPrint), "reject invalid source, extent and handle");
        Check(!rack.FrameLatest("shop.wall", portrait, 405, 720) && !rack.Begin("shop.wall").Contains("Hang"),
            "home actions accept only the production home mount IDs");
        drive.End();
    }

    static void Retention()
    {
        var drive = new Drive();
        var rack = drive.Rack;
        drive.MakePrint(); // sample is shared with the shop and can be ordered repeatedly
        drive.MakePrint();
        Check(rack.Offered == 1, "repeat orders of the sample reuse its offer");
        var first = drive.Capture();
        drive.MakePrint();
        rack.Begin(Hill);
        rack.Confirm();
        rack.Begin(City);
        rack.Confirm();
        for (int i = 0; i < WallPrintRack<Paper>.Capacity; i++) { drive.Capture(); drive.MakePrint(); }
        for (int i = 0; i < PrintShopDesk<Paper>.Capacity; i++) drive.Capture();
        Check(rack.Hung(Hill) == first && rack.Hung(City) == first && !drive.Desk.Holds(first) && drive.Live.Contains(first),
            "an evicted print survives in both home frames");
        Check(rack.BytesHeld == WallPrintRack<Paper>.Budget - WallPrintRack<Paper>.Cost(960, 720),
            "a print on both walls is charged once after eviction");
        Check(rack.FrameLatest(Hill, drive.Latest, 960, 720), "plain E replaces an ordered print");
        Check(drive.Live.Contains(first) && rack.Hung(City) == first, "replacing one mount keeps the other");
        Check(rack.BytesHeld == WallPrintRack<Paper>.Budget, "four offers and two distinct hung photos fit the texture budget exactly");
        for (int i = 0; i < PrintShopDesk<Paper>.Capacity; i++) drive.Capture();
        Check(drive.Live.Count == PrintShopDesk<Paper>.Capacity + WallPrintRack<Paper>.Capacity + 2 + 1,
            "full drive keeps four recent photos, four offered photos, two hung photos and a sample");
        Check(rack.FrameLatest(City, drive.Latest, 960, 720) && !drive.Live.Contains(first), "release only after last home stops showing it");
        drive.End();
    }

    static void CaptureAfterPreview()
    {
        var drive = new Drive();
        var rack = drive.Rack;
        var oldest = drive.Capture();
        drive.MakePrint();
        for (int i = 1; i < PrintShopDesk<Paper>.Capacity; i++) drive.Capture();
        var framed = drive.Latest;
        drive.MakePrint(); // Replace the shop's copy so its recent list is the last desk owner of the oldest print.
        Check(rack.FrameLatest(Hill, framed, framed.Width, framed.Height), "frame the last capture before starting a preview");
        rack.Begin(Hill);
        rack.Next();
        Check(rack.Candidate == oldest && drive.Desk.Holds(oldest), "home previews the desk's oldest recent photo");
        Check(!rack.Offer(framed, framed.Width, framed.Height, PrintOrigin.ShopPrint) && rack.Candidate == oldest,
            "the shop offer list stays stable during a home preview");
        Check(rack.Cancel() && rack.Hung(Hill) == framed, "photo mode opens with the committed frame restored");
        drive.Capture();
        Check(!drive.Desk.Holds(oldest) && rack.Holds(oldest) && drive.Live.Contains(oldest),
            "a fifth exposure evicts the old desk entry and preserves the ordered print");
        Check(rack.Hung(Hill) == framed && !rack.Choosing, "the capture keeps the committed frame visible");
        rack.Begin(Hill);
        rack.Next();
        Check(rack.Candidate == oldest, "the old order is still available at home");
        drive.End();
    }

    static void Main()
    {
        Mounts();
        ControlsAndOrigins();
        Retention();
        CaptureAfterPreview();
        Console.WriteLine($"{checks} production wall-print checks passed.");
    }
}
