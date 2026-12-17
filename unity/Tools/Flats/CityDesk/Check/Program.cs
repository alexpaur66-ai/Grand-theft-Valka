// Contact-sheet desk check (tasks 500–502). Uses the PhotoLoop Unity shim and
// the production FlatView with install.py applied to a scratch checkout.
using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using UnityEngine;
using static System.MathF;

static class Program
{
    const int Hz = 60;
    const float Dt = 1f / Hz;
    static string resources;
    static DistrictGround ground;
    static string steps;
    static int passed;

    static void Check(bool ok, string subject) { if (!ok) throw new Exception("FAIL  " + subject); passed++; }
    static void Pass(string line) => Console.WriteLine("PASS  " + line);
    static Vector2 At(WalkModel w) => new(w.X, w.Z);
    static string PathIn(string name) => Path.Combine(resources, name);
    static Texture2D Tex(int w, int h) => new Texture2D(w, h, TextureFormat.RGBA32, false, false);

    static void Go(WalkModel walk, Vector2 target, Action step = null)
    {
        for (int i = 0; i < 15 * Hz; i++)
        {
            var d = target - At(walk);
            if (d.Length() < .04f)
            {
                for (int k = 0; k < Hz / 5; ++k) { walk.Step(Dt, 0, 0, false, 0, 0); step?.Invoke(); }
                return;
            }
            float yaw = Atan2(d.X, d.Y) * 180 / PI;
            walk.Step(Dt, Min(1, d.Length() * 3), 0, false, IEEERemainder(yaw - walk.Yaw, 360), 0);
            step?.Invoke();
        }
        throw new Exception($"FAIL  Blocked at {At(walk)} approaching {target}");
    }

    static void PureSheet()
    {
        var s = new CityContactSheet<Texture2D>();
        s.Begin();
        Check(s.Open().StartsWith("Proof sheet") && s.Proof && s.Shown == 0, "empty sheet shows the proof");
        Check(s.Close() && !s.Reading && !s.Close(), "close once");

        var land = Tex(960, 540); var port = Tex(540, 960); var square = Tex(720, 720);
        s.Begin();
        Check(s.Add(land, 960, 540, SheetSource.Latest) && !s.Add(land, 960, 540, SheetSource.Kept), "duplicate skipped");
        Check(!s.Add(Tex(15, 15), 15, 15, SheetSource.Kept) && !s.Add(Tex(961, 10), 961, 10, SheetSource.Kept)
              && !s.Add(null, 960, 540, SheetSource.Kept) && !s.Add(square, 720, 720, SheetSource.None), "invalid prints refused");
        s.Add(port, 540, 960, SheetSource.Kept);
        s.Add(square, 720, 720, SheetSource.ShopPrint);
        Check(s.Open() == "Contact sheet: 3 prints" && !s.Proof, "three prints message");
        var a = s.Cell(0); var b = s.Cell(1); var c = s.Cell(2);
        Check(!a.Portrait && Abs(a.Width - .09f) < 1e-6f && Abs(a.Width / a.Height - 960f / 540) < 1e-4f, "landscape keeps 16:9");
        Check(b.Portrait && Abs(b.Height - .09f) < 1e-6f && Abs(b.Width / b.Height - 540f / 960) < 1e-4f, "portrait stays upright at 9:16");
        Check(!c.Portrait && Abs(c.Width - c.Height) < 1e-6f, "square stays square");
        var r0 = s.Rect01(0); var r1 = s.Rect01(1);
        Check(r0.X + r0.W * .5f < .5f && r1.X + r1.W * .5f > .5f && r0.Y < .4f, "slot 0 top-left, slot 1 top-right as read");
        Pass($"aspect and orientation: 16:9 {a.Width:F4}x{a.Height:F4} m, 9:16 {b.Width:F4}x{b.Height:F4} m, 1:1");

        // Full sheet: eight distinct prints, newest six shown, bounded storage.
        var many = new Texture2D[8];
        s.Begin();
        for (int i = 0; i < many.Length; i++) { many[i] = Tex(960, 640); s.Add(many[i], 960, 640, SheetSource.ShopPrint); }
        Check(s.Shown == 6 && s.Offered == 8 && s.Open() == "Contact sheet: newest 6 of 8 prints" && s[5] == many[5] && !s.Holds(many[6]),
              "full sheet keeps the newest six");
        for (int i = 0; i < 6; i++)
            for (int j = i + 1; j < 6; j++)
            {
                var p = s.Rect01(i); var q = s.Rect01(j);
                Check(p.X + p.W <= q.X || q.X + q.W <= p.X || p.Y + p.H <= q.Y || q.Y + q.H <= p.Y, $"cells {i} and {j} overlap");
            }
        for (int i = 0; i < 6; i++)
        {
            var p = s.Rect01(i);
            Check(p.X >= 0 && p.Y >= 0 && p.X + p.W <= 1 && p.Y + p.H <= 1, "cell inside the paper");
        }
        // A shown texture released by its owner closes the sheet at once.
        UnityEngine.Object.Destroy(many[3]);
        Check(s.Step(true, t => t) && !s.Reading && s.Shown == 0, "released print closes the sheet");
        s.Begin(); s.Add(land, 960, 540, SheetSource.Latest); s.Open();
        Check(!s.Step(true, t => t) && s.Reading, "reading continues at the desk");
        Check(s.Step(false, t => t) && !s.Reading, "walking away closes the sheet");
        Pass("0/1/3/full sheets, duplicates, invalid sizes, release and walk-away");

        // Read-only accessors added by install.py.
        var released = 0;
        var rack = new WallPrintRack<Texture2D>(_ => released++);
        var shop1 = Tex(960, 640); var shop2 = Tex(640, 960);
        rack.Offer(shop1, 960, 640, PrintOrigin.ShopPrint); rack.Offer(shop2, 640, 960, PrintOrigin.ShopSample);
        Check(rack.OfferAt(0, out var h0, out int w0, out int hh0) && h0 == shop2 && w0 == 640 && hh0 == 960 &&
              rack.OfferAt(1, out var h1, out _, out _) && h1 == shop1 && !rack.OfferAt(2, out var none, out _, out _) && none == null &&
              !rack.OfferAt(-1, out _, out _, out _) && released == 0, "WallPrintRack.OfferAt is newest first and read-only");
        var desk = new PrintShopDesk<Texture2D>(null);
        desk.Keep(land); desk.Keep(port);
        Check(desk.RecentAt(0) == port && desk.RecentAt(1) == land && desk.RecentAt(2) == null && desk.RecentAt(-1) == null,
              "PrintShopDesk.RecentAt is newest first");
        Pass("installed read-only accessors on WallPrintRack and PrintShopDesk");

        long before = GC.GetAllocatedBytesForCurrentThread();
        Func<Texture2D, bool> alive = t => t;
        s.Begin(); for (int i = 0; i < 6; i++) s.Add(many[i == 3 ? 7 : i], 960, 640, SheetSource.ShopPrint); s.Open();
        before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100000; i++) { s.Step(true, alive); s.Rect01(i % 6); s.Cell(i % 6); }
        long used = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(used == 0, $"sheet step allocated {used} B");
        Pass("0 B allocated over 100,000 reading steps");
    }

    static void InFlat()
    {
        var car = new DriveModel();
        car.SetEnvironment(ground.Sample);
        car.SetObstacles(ground.Obstacles);
        var outside = new WalkModel(ground, walkSteps: steps);
        var view = new FlatView(new MeshLibrary(), new Camera(), new Transform());
        var audio = new DriveSound();
        var city = new FlatPlan("City", File.ReadAllText(PathIn("Flats/CityPlan.csv")));
        var hill = new FlatPlan("Hill", File.ReadAllText(PathIn("Flats/HillPlan.csv")));
        Check(city.Places.ContainsKey("desk") && !hill.Places.ContainsKey("desk"), "desk point only in the Anděl plan");

        void Enter()
        {
            outside.Reset();
            car.Reset(-18.7f, 5.75f, 82.75f);
            Check(outside.TryExit(car), "car exit at Anděl");
            Go(outside, new(-18.1f, 9.2f)); Go(outside, new(-16.75f, 13.5f)); Go(outside, city.At(0, -.65f));
            Check(view.Use(outside, car, audio, false).Contains("photographer"), "entered the Anděl flat");
        }
        string E() => view.Use(outside, car, audio, false);
        void WalkTo(float x, float z) => Go(view.Person, view.Inside.At(x, z), () => view.Step(Dt));
        void ToDesk()
        {
            WalkTo(2.24f, 6.9f); WalkTo(1.93f, 4.42f); WalkTo(.6f, 4.2f); WalkTo(.6f, 2.4f);
            WalkTo(-1.9f, 2.4f); WalkTo(-1.9f, 1.5f);
            Check(view.Prompt(outside).Contains("reading lamp"), "reading lamp keeps E beside the lamp: " + view.Prompt(outside));
            WalkTo(-1.9f, 2.4f); WalkTo(-3.2f, 2.4f); WalkTo(CityDeskLayout.StandX, CityDeskLayout.StandZ);
        }

        Enter();
        ToDesk();
        Check(view.Prompt(outside) == "E    Look over the contact sheet" &&
              view.Prompt(outside, true) == "A  Look over the contact sheet", "desk prompt, keyboard and controller");
        Check(E().StartsWith("Proof sheet") && view.DeskSheet != null && view.DeskSheet.Proof, "no prints: original proof sheet");
        Check(view.Prompt(outside) == "E or Esc  Back to the room" && E() == "Back to the room" && view.DeskSheet == null, "E returns");
        Pass("walked from the hall to the desk; lamp prompt beside the lamp, proof sheet with no prints");

        // One print: the latest exposure (also kept by the shop desk).
        var shot = Tex(1920, 1080);
        view.KeepPhoto(shot);
        Check(E() == "Contact sheet: 1 print" && view.DeskSheet.Shown == 1 && view.DeskSheet[0].width == 960 &&
              view.DeskSheet[0].height == 540, "one print, reduced like the wall frames");
        Check(view.CloseDeskSheet() && view.DeskSheet == null, "Esc closes");
        var tall = Tex(1080, 1920);
        view.KeepPhoto(tall);
        E();
        var sheet = view.DeskSheet;
        Check(sheet.Shown == 2 && sheet.Cell(0).Portrait && !sheet.Cell(1).Portrait && sheet.SourceAt(0) == SheetSource.Kept,
              "newest portrait first, upright");
        // Photo mode and pause use ClosePrintInteraction.
        Check(view.ClosePrintInteraction() && view.DeskSheet == null, "photo mode/pause closes the sheet");
        E();
        WalkTo(-3.2f, 2.4f);
        Check(view.DeskSheet != null, "still within reach at the bookcase corner");
        WalkTo(-1.9f, 2.4f);
        Check(view.DeskSheet == null, "walking away closes the sheet");
        WalkTo(-3.2f, 2.4f); WalkTo(CityDeskLayout.StandX, CityDeskLayout.StandZ);
        E();
        view.Exit();
        Check(view.DeskSheet == null && view.Inside == null, "leaving the flat closes the sheet");
        Pass("1 and 2 prints, portrait orientation, Esc, photo mode, walk-away and exit");

        // The reading lamp and the hall frame still work from their own spots.
        Enter();
        WalkTo(2.24f, 6.9f); WalkTo(1.93f, 4.42f); WalkTo(.6f, 4.2f); WalkTo(.6f, 2.4f); WalkTo(-1.9f, 2.4f); WalkTo(-1.9f, 1.5f);
        string first = E(), second = E();
        Check(first.StartsWith("Reading lamp") && second.StartsWith("Reading lamp") && first != second,
              $"lamp toggles beside the desk ({first} / {second})");
        WalkTo(-1.9f, 2.4f); WalkTo(.6f, 2.4f); WalkTo(.6f, 4.2f); WalkTo(1.93f, 4.42f); WalkTo(2.24f, 6.9f); WalkTo(1.647f, 6.794f);
        Check(view.Prompt(outside).Contains("Frame latest"), "hall frame unchanged: " + view.Prompt(outside));
        view.Exit();
        Check(!CityContactSheet<Texture2D>.Owns(city, hill), "desk never owns E in the garden flat");
        Pass("reading lamp, hall frame and garden flat unaffected");

        view.Dispose();
        Check(view.DeskSheet == null, "dispose clears");
    }

    static void Main()
    {
        resources = Path.Combine(AppContext.BaseDirectory, "Resources");
        Resources.Root = resources;
        ground = new DistrictGround(File.ReadAllBytes(PathIn("Smichov/Ground.bytes")));
        steps = File.ReadAllText(PathIn("Smichov/WalkSteps.csv"));
        PureSheet();
        InFlat();
        Console.WriteLine($"PASS  all {passed} checks");
    }
}
