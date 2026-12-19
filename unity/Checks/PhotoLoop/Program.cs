using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using PragueDrive;
using UnityEngine;
using static System.MathF;

static partial class Program
{
    const int Hz = 60;
    const float Dt = 1f / Hz;
    static readonly DateTime Utc = new(2026,12,17,1,2,3,DateTimeKind.Utc);
    static readonly byte[] PixelPng = Convert.FromBase64String(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a0u0AAAAASUVORK5CYII=");
    static string resources, album;
    static DistrictGround ground;
    static string steps;
    static FlatPlan shop, city, hill;
    static Vector2[] rail;

    static void Check(bool ok, string subject) { if (!ok) throw new Exception(subject); }
    static Vector2 At(WalkModel walk) => new(walk.X, walk.Z);
    static string PathIn(string name) => Path.Combine(resources,name);
    static FlatPlan Plan(string key) => new(key,File.ReadAllText(PathIn("Flats/"+key+"Plan.csv")));
    static DriveModel Car()
    {
        var c = new DriveModel();
        c.SetEnvironment(ground.Sample);
        c.SetObstacles(ground.Obstacles);
        return c;
    }

    static void Go(WalkModel walk, Vector2 target, List<Vector2> trace = null, Action step = null)
    {
        for (int i = 0; i < 15*Hz; i++)
        {
            var d = target - At(walk);
            if (d.Length() < .04f)
            {
                for (int k = 0; k < Hz/5; ++k) { walk.Step(Dt,0,0,false,0,0); step?.Invoke(); }
                return;
            }
            float yaw = Atan2(d.X,d.Y) * 180 / PI;
            walk.Step(Dt, Min(1, d.Length()*3), 0, false, IEEERemainder(yaw-walk.Yaw,360), 0);
            trace?.Add(At(walk));
            step?.Invoke();
        }
        throw new Exception($"Blocked at {At(walk)} approaching {target}");
    }

    static int Crossings(IReadOnlyList<Vector2> trace)
    {
        static float Side(Vector2 p, Vector2 q, Vector2 at)
            => (q.X-p.X)*(at.Y-p.Y)-(q.Y-p.Y)*(at.X-p.X);
        int count = 0;
        for (int i = 1; i < trace.Count; ++i)
        {
            var a = trace[i-1]; var b = trace[i];
            if (a == b) continue;
            for (int j = 1; j < rail.Length; ++j)
            {
                var x = rail[j-1]; var y = rail[j];
                if (Side(a,b,x)*Side(a,b,y) < 0 && Side(x,y,a)*Side(x,y,b) < 0)
                {
                    ++count;
                    Console.WriteLine($"  Physical track crossing near X {(a.X+b.X)/2:F2}, Z {(a.Y+b.Y)/2:F2}");
                }
            }
        }
        return count;
    }

    static WalkModel ApproachShop(DriveModel car, bool south)
    {
        var walk = new WalkModel(ground,walkSteps:steps);
        var landing = shop.At(0,-.644f);
        car.Reset(south ? -28f : -18.7f, south ? -13.6f : 5.75f, 82.75f);
        Check(walk.TryExit(car),"No safe door at the staged parking pose");
        var trace = new List<Vector2> { At(walk) };
        if (south)
        {
            var probe = new WalkModel(ground,walkSteps:steps);
            Check(probe.TryExit(car),"Could not initialise the same parked pose for the route");
            probe.Arrive(car,landing,180);
            var route = new FootRoute();
            var result = route.Plan(probe);
            Check(result == FootRouteResult.Found,$"No legal south approach ({result})");
            for (int i = route.Count - 1; i >= 0; --i) Go(walk,route[i],trace);
        }
        else
        {
            foreach (var target in new[] { new Vector2(-18.1f,9.2f), new(-16.75f,13.5f),
                         new(-8.5f,16), new(-2.7f,16.9f), new(-2f,24), shop.At(0,-3.2f),landing })
                Go(walk,target,trace);
        }
        int crossings = Crossings(trace);
        Check(south ? crossings > 0 : crossings == 0,"The route did not come from its specified side");
        Check(shop.AtDoor(walk.X,walk.GroundY,walk.Z),"The physical route missed the door");
        Console.WriteLine($"PASS  {(south ? "South" : "North")} pavement to the real shop door, {crossings} service track crossing(s)");
        return walk;
    }

    static void ParkAtHome(DriveModel car, WalkModel outside, FlatPlan home)
    {
        outside.Reset();
        bool garden = home.Key == "Hill";
        car.Reset(garden ? 21.8f : -18.7f, garden ? -2068.6f : 5.75f,garden ? -31 : 82.75f);
        Check(outside.TryExit(car), $"No car exit near {home.Title}");
        if (garden)
        {
            Go(outside,new Vector2(14.60f,-2069.40f));
            foreach (string line in File.ReadLines(Path.GetFullPath(Path.Combine(resources,"../BankPath/route.csv"))).Skip(2))
            {
                var f = line.Split(',');
                Go(outside,new Vector2(float.Parse(f[1],System.Globalization.CultureInfo.InvariantCulture),
                    float.Parse(f[2],System.Globalization.CultureInfo.InvariantCulture)));
            }
        }
        else
        {
            Go(outside,new(-18.1f,9.2f));
            Go(outside,new(-16.75f,13.5f));
        }
        Go(outside,home.At(0,garden ? -.68f : -.65f));
    }

    static void ToHomeFrame(FlatView view)
    {
        if (view.Inside.Key == "Hill")
        {
            foreach (var p in new[] {(0f,1.1085f),(0f,1.3975f),(0f,1.6865f),(0f,1.9755f),
                (0f,2.90f),(-1.56f,2.921f),(-1.558f,4.441f),(-3.401f,4.44f),(-3.401f,3.732f)})
                Go(view.Person,view.Inside.At(p.Item1,p.Item2), step: () => view.Step(Dt));
        }
        else
        {
            Go(view.Person,view.Inside.At(2.67f,7.2f), step: () => view.Step(Dt));
            Go(view.Person,view.Inside.At(1.647f,6.794f), step: () => view.Step(Dt));
        }
        Check(view.Prompt(null).Contains("Pick a print"), "Reached the wrong home action");
    }

    static Texture2D Save(FlatView view, int number)
    {
        string name = PhotoAlbum.Save(album,Utc,PixelPng);
        Check(File.ReadAllBytes(Path.Combine(album,PhotoAlbum.Folder,name)).SequenceEqual(PixelPng), "Album did not keep the PNG");
        KeepCapture(view, new Texture2D(1920,1080,TextureFormat.RGBA32,false,false));
        var last = Texture2D.Created.Last();
        Check(last.width == 960 && last.height == 540 && last.name == "Prague print", "Unexpected reduced print dimensions");
        Check(Directory.GetFiles(Path.Combine(album,PhotoAlbum.Folder),"*.png").Length == number, "Capture replaced or imported the wrong file");
        return last;
    }

    static void KeepCapture(FlatView view, Texture2D original)
    {
        view.KeepPhoto(original);
        UnityEngine.Object.Destroy(original);
    }

    static void PausePreview(FlatView view)
    {
        Check(view.ClosePrintInteraction(), "Pause/photo did not find the active print preview");
    }

    static void MapPins(FlatView view)
    {
        var map = new FreeDriveMap(File.ReadAllText(PathIn("Smichov/Route.csv")));
        var directory = new DistrictDirectory(map, File.ReadAllText(PathIn("Names/Streets.txt")),
                                              File.ReadAllText(PathIn("Names/Places.txt")));
        view.RegisterMap(directory);
        directory.Find("fotografie");
        var road = directory.Results.Single(x => x.Kind == "Shop");
        var pin = new DrivePin(map,ground);
        Check(pin.Set(road.X,road.Z,road.Name,false) && road.Name == "Anděl · Fotografie",
            "Search selected the wrong place");
        directory.RetargetFlat(pin,true);
        Check(new Vector2(pin.X,pin.Z) == shop.At(0,-.644f) && pin.Name == road.Name,
            "The walking pin did not retarget to the shop landing");
        directory.RetargetFlat(pin,false);
        Check(new Vector2(pin.X,pin.Z) == new Vector2(road.X,road.Z) && pin.Name == road.Name,
            "The driving pin did not return to the signed approach");
        Console.WriteLine("PASS  Fotografie search, parked and walking pins, stable label");
    }

    static void Loop()
    {
        var c = Car();
        ApproachShop(c,true);
        var outside = ApproachShop(c,false);
        var art = new MeshLibrary();
        var lens = new Camera();
        var audio = new DriveSound();
        var view = new FlatView(art,lens,new Transform());
        MapPins(view);
        view.Sales.Enabled = false;   // the print-shop loop below is the original menu; the photo job has its own section
        string E(bool shift=false) => view.Use(outside,c,audio,shift);
        void CheckBedroom(bool wasOn)
        {
            view.Sync();
            Check((Shader.Lamp.w == 1) == wasOn,"Bedroom switch did not remember its session state");
            void WalkTo(float x, float z) => Go(view.Person, view.Inside.At(x,z), step:()=>view.Step(Dt));
            WalkTo(2.24f, 6.9f);
            WalkTo(1.93f, 4.42f);
            WalkTo(-.64f, 4.42f);
            Check(!view.Prompt(outside).Contains("bedside"),"Switch reached through the bedroom wall");
            WalkTo(-.56f, 5.91f);
            WalkTo(-1.33f, 5.86f);
            Check(view.Prompt(outside).Contains(wasOn ? "off the bedside" : "on the bedside"),
                "Missing action at the bedside switch");
            Check(E() == (wasOn ? "Bedside lamp off" : "Bedside lamp on"),"Wrong action in bedroom");
            view.Sync();
            Check(Shader.Lamp.w == (wasOn ? 0 : 1),"Lamp uniform ignored the switch");
            if (!wasOn)
                Check(Abs(Shader.Lamp.x + 19.4671f) < .001f && Abs(Shader.Lamp.y - 5.848f) < .001f &&
                      Abs(Shader.Lamp.z - 24.8384f) < .001f,"Light left its shade");
        }
        void GardenWindow()
        {
            void WalkTo(float x, float z) => Go(view.Person, view.Inside.At(x,z), step:()=>view.Step(Dt));
            WalkTo(-3.401f,4.44f);
            WalkTo(-1.56f,4.44f);
            WalkTo(-1.56f,2.25f);
            WalkTo(-3.10f,2.22f);
            WalkTo(-3.20f,1.30f);
            WalkTo(-3.33f,.79f);
            Check(view.Prompt(outside).Contains("Pull cord · Open the window") && view.RoomEnclosure == 1,
                "The cord is unreachable from the wall print");
            var source = AudioSource.Last;
            var cord = art.Window["cord"].transform.parent;
            var sash = art.Window["vent"].transform.parent;
            var muted = default(MixLevels).With(MixBus.Master,0);
            view.MixVent(.44f, muted, false);
            Check(E() == "Window opening", "Did not pull the cord");
            view.Step(Dt);
            Check(source.Cues == 0 && source.volume == 0,"Master mute leaked the release");
            view.MixVent(.44f,default(MixLevels).With(MixBus.Ambience,0),false);
            Check(source.volume == 0,"Ambience mute leaked into the garden");
            var mix = default(MixLevels).With(MixBus.Master,50).With(MixBus.Ambience,70);
            view.MixVent(.44f,mix,false);
            Check(Abs(source.volume - Pow(.44f * .5f * .7f,1.5f)) < .00001f,"Wrong latch fader curve");
            float before = cord.localPosition.y;
            view.MixVent(.44f,mix,true);
            view.Step(0);
            Check(source.paused && before == cord.localPosition.y,"Vent moved while paused");
            view.MixVent(.44f,mix,false);
            for (int i = 0; i < Hz; ++i) view.Step(Dt);
            Check(source.Cues == 1 && source.LastCue.name.EndsWith("Stay") &&
                  Abs(cord.localPosition.y + GardenVent.Travel) < .0001f && sash.localRotation.w < .99f &&
                  Abs(view.RoomEnclosure - GardenVent.OpenEnclosure) < .0001f,"Sash did not settle");
            Check(E() == "Window closing","Could not close the window");
            for (int i = 0; i < Hz; ++i) view.Step(Dt);
            Check(source.Cues == 2 && source.LastCue.name.EndsWith("Seat") && view.RoomEnclosure == 1 &&
                  cord.localPosition.y == 0,"Latch did not seat on closing");
            view.MixVent(0,mix,false);
            E();
            view.Step(Dt);
            Check(source.Cues == 2,"Global mute leaked a release cue");
        }

        void ToCounter()
        {
            Go(view.Person,view.Inside.At(0,3.6f),step:()=>view.Step(Dt));
            Go(view.Person,view.Inside.At(1,3.94f),step:()=>view.Step(Dt));
        }

        Check(view.Prompt(outside).Contains("Enter Fotografie") && E().Contains("Fotografie") && view.InShop,"Cannot enter shop");
        ToCounter();
        var shopFrame = art.Frames["Flats/PrintShop"];
        Check(E().Contains("No photos") && E().Contains("Print ready"), "No-photo session did not let me order the sample");
        var sample = shopFrame.Texture;
        Check(sample && sample.width == 480 && sample.height == 320,"The original sample did not hang");

        var first = Save(view,1);
        Check(E().Contains("Choose") && shopFrame.Texture == first, "Counter did not preview the newly saved photo");
        PausePreview(view);
        Check(shopFrame.Texture == sample && view.Prompt(outside).Contains("Order a print"),
            "A cancelled counter preview remained selected and on the wall");
        for (int pass = 0; pass < 2; ++pass)
        {
            E();
            Check(view.ChoosingPrint && view.Prompt(outside).Contains("Esc"), "Chooser lost live controls");
            Check(view.CancelPrintChoice() && !view.ChoosingPrint && shopFrame.Texture == sample,"Escape did not restore a committed shop print");
        }
        E();
        Go(view.Person,view.Inside.At(0,2.3f),step:()=>view.Step(Dt));
        Check(shopFrame.Texture == sample,"Walking away left the preview hung");
        ToCounter();
        Check(E().Contains("Choose") && E().Contains("Print ready") && shopFrame.Texture == first,"Could not order the first photo");
        var second = Save(view,2);
        E();
        Check(view.NextShopPhoto().Contains("Photo 2") && shopFrame.Texture == first,"T did not advance the counter selection");
        view.NextShopPhoto();
        Check(shopFrame.Texture == sample,"T did not reach the sample");
        view.NextShopPhoto();
        Check(shopFrame.Texture == second && E().Contains("Print ready"),"Could not order the second photo");
        Go(view.Person,view.Inside.At(0,3.6f),step:()=>view.Step(Dt));
        Go(view.Person,view.Inside.At(-1.25f,3.2f),step:()=>view.Step(Dt));
        Check(view.Prompt(outside).Contains("Inspect") && E().Contains("Close") && view.InspectedPrint == second,
            "The hung print could not be inspected behind the actual shop wall contacts");
        PausePreview(view);
        Check(view.InspectedPrint == null && shopFrame.Texture == second,"Pause disturbed the committed print or left inspection open");
        Go(view.Person,view.Inside.At(0,3.6f),step:()=>view.Step(Dt));
        Go(view.Person,view.Inside.At(0,.65f),step:()=>view.Step(Dt));
        Check(E().Contains("Back outside") && view.Inside == null,"Could not leave the shop at its door");

        // The photo job: switched on again, a framed photo of a listed view
        // is quoted, and the counter menu ends in "Sell photos".
        {
            int before = view.Wallet.Crowns;
            Check(view.NotePhoto("Anděl glass","Afternoon") == -1 && view.Sales.Waiting == 0,"Switched-off photo job recorded a photo");
            Check(view.TogglePhotoJob().StartsWith("Photo job on") && view.Sales.Enabled,"F11 did not switch the photo job on");
            Check(view.NotePhoto("Anděl glass","Afternoon") == 90 && view.NotePhoto("Anděl shops","Blue hour") == 110,"Photo job quotes are wrong");
            Check(E().Contains("Fotografie") && view.InShop,"Cannot re-enter the shop for the photo job");
            ToCounter();
            Check(view.Prompt(outside).Contains("sell photos"),"Counter prompt does not mention selling");
            Check(E().Contains("Choose"),"Counter did not open its menu with the job on");
            string stop = "";
            for (int i = 0; i < 6 && stop != "Sell photos"; i++) stop = view.NextShopPhoto();
            Check(stop == "Sell photos" && view.ChoosingPrint && view.Prompt(outside).Contains("Sell 2 photos for 200 Kč"),
                "T did not reach the sell choice with its total");
            Check(shopFrame.Texture == second,"Choosing to sell changed the print on the wall");
            string sold = E();
            Check(sold.Contains("Sold 2 photos") && view.Wallet.Crowns == before + 200 && !view.ChoosingPrint,"Selling did not pay into the Wallet");
            Check(shopFrame.Texture == second,"Selling changed the print on the wall");
            E();
            string again = "";
            for (int i = 0; i < 6 && again != "Sell photos"; i++) again = view.NextShopPhoto();
            Check(E().Contains("Fotografie only buys") && view.Wallet.Crowns == before + 200,"A second sale with nothing waiting paid out");
            Check(view.TogglePhotoJob() == "Photo job off" && !view.Prompt(outside).Contains("sell"),"Photo job did not switch off at the counter");
            view.Sales.Enabled = false;
            Go(view.Person,view.Inside.At(0,3.6f),step:()=>view.Step(Dt));
            Go(view.Person,view.Inside.At(0,.65f),step:()=>view.Step(Dt));
            Check(E().Contains("Back outside") && view.Inside == null,"Could not leave the shop after the photo job");
        }

        // Use the same view that ResetTo keeps alive through travel or R.
        var remembered = new Dictionary<string,Texture2D>();
        foreach (var home in new[] {city,hill})
        {
            ParkAtHome(c,outside,home);
            Check(E().Contains(home.Title) && view.Inside.Key == home.Key,"Could not enter a home");
            ToHomeFrame(view);
            Check(E(true).Contains("Hang print 1"),"Shift+E found no shop orders");
            var frame = art.Frames["Flats/"+home.Key];
            Check(frame.Texture == second,"Newest confirmed print was not the first choice");
            if (home.Key == "Hill") view.NextWallPrint();
            var wanted = home.Key == "Hill" ? first : second;
            Check(E().Contains("Your print") && frame.Texture == wanted,"Could not hang the chosen print");
            remembered.Add(home.Key,wanted);
            E(true);
            PausePreview(view);
            Check(frame.Texture == wanted,"Pause or photo mode replaced the home selection");
            if (home.Key == "City") CheckBedroom(false);
            else GardenWindow();
            view.Exit();
            Check(Shader.Lamp.w == 0 && view.RoomEnclosure == 1,"Room state escaped into the street");
        }

        // Return after enough saves to evict both originals from the recent
        // list. Both wall mounts and their ordered owners remain independent.
        for (int i = 3; i <= 7; ++i) Save(view,i);
        foreach (var home in new[] {hill,city})
        {
            ParkAtHome(c,outside,home);
            E();
            Check(art.Frames["Flats/"+home.Key].Texture == remembered[home.Key] && remembered[home.Key],
                "A hanging print was evicted or reset on travel");
            if (home.Key == "City") CheckBedroom(true);
            else
            {
                view.Sync();
                Check(Shader.Lamp.w == 0, "Bedroom light followed us to Na Konvářce");
                Check(Abs(view.RoomEnclosure - GardenVent.OpenEnclosure) < .0001f,
                    "Window did not remember the last pull across visits");
            }
            view.Exit();
        }
        view.Dispose();
        Check(AudioClip.Created.Count >= 3 && AudioClip.Created.All(clip => !clip),
            "Garden audio clips survived disposal");
        Console.WriteLine("PASS  Home lights, garden window, latch mix, muting and return visits");
        Check(Texture2D.Created.All(t=>t.Destroyed == 1),"Ending the session left a reduced texture or sample alive");
        Check(Directory.GetFiles(Path.Combine(album,PhotoAlbum.Folder),"*.png").Length == 7,"Ending the session touched PNG files");
        Console.WriteLine("PASS  sample, fresh PNGs, two independent orders, keyboard choice and cancellation, both real home frames, travel and release");
    }

    static void Controller()
    {
        WindowsXboxInput.State input = default;
        var pad = new WindowsXboxInput((uint _, out WindowsXboxInput.State state) => { state=input; return 0; });
        pad.Read(true,true,0);
        input.Buttons = XboxDriveButtons.Pause;
        Check(pad.Read(true,true,1).WasPressed(XboxDriveButtons.Pause),"Menu fails to open pause");
        pad.Reset();
        Check(!pad.Read(true,true,2).WasPressed(XboxDriveButtons.Pause) && pad.Status == XboxInputStatus.WaitingForNeutral,
              "A held Menu repeats on pause");
        input.Buttons = default;
        pad.Read(true,true,3);
        input.Buttons = XboxDriveButtons.Accept;
        Check(pad.Read(true,true,4).WasPressed(XboxDriveButtons.Accept),"A fails to resume from pause");
        Console.WriteLine("PASS  driving-controller Menu/A edges and neutral gate");
    }

    static void Main()
    {
        resources = Path.Combine(AppContext.BaseDirectory, "Resources");
        Resources.Root = resources;
        ground = new DistrictGround(File.ReadAllBytes(PathIn("Smichov/Ground.bytes")));
        steps = File.ReadAllText(PathIn("Smichov/WalkSteps.csv"));
        shop = Plan("PrintShop");
        city = Plan("City");
        hill = Plan("Hill");
        rail = File.ReadLines(PathIn("Transit/Track.csv")).Skip(1).Select(s => s.Split(','))
            .Select(f=>new Vector2(float.Parse(f[0],System.Globalization.CultureInfo.InvariantCulture),
                float.Parse(f[1],System.Globalization.CultureInfo.InvariantCulture))).Where(p=>p.Y>-100).ToArray();
        Controller();
        var owned = Directory.CreateTempSubdirectory("prague-print-loop-");
        try
        {
            album = owned.FullName;
            Loop();
            LockerLoop();
        }
        finally { owned.Delete(recursive: true); }
    }
}
