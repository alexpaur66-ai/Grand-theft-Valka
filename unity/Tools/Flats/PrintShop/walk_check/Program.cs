using System; using System.IO; using System.Numerics; using static System.MathF;
namespace PragueDrive {
static class P {
  internal static int fails;
  internal static void Check(bool ok, string what) { Console.WriteLine($"{(ok?"PASS":"FAIL")}  {what}"); if (!ok) fails++; }
  static void Main(string[] args) {
    string Resource(string name) => Path.Combine(AppContext.BaseDirectory, name);
    var plan = new FlatPlan("PrintShop", File.ReadAllText(Resource("PrintShopPlan.csv")));
    var routes = new (string, Vector2[])[] {
      ("counter", new[]{ new Vector2(0,3.6f), new Vector2(1f,3.95f)}),
      ("cameras", new[]{ new Vector2(0,2.7f), new Vector2(1.45f,2.75f)}),
      ("print",   new[]{ new Vector2(0,3.55f), new Vector2(-1.85f,3.55f)}),
      ("lamp",    new[]{ new Vector2(0,3.6f), new Vector2(-1.2f,4.3f), new Vector2(-1.55f,4.75f)}),
    };
    foreach (var (name, pts) in routes) {
      plan.Walker.Arrive(new DriveModel(), plan.Arrival, plan.ArrivalYaw);
      foreach (var lp in pts) Go(plan, plan.At(lp.X, lp.Y));
      Console.WriteLine($"{(plan.Near(name)?"PASS":"FAIL")}  reach {name} after {plan.Walker.Distance:F2} m on foot");
      if (!plan.Near(name)) fails++;
      // and back out to the door
      Go(plan, plan.At(0, 2.5f)); Go(plan, plan.At(0, .6f));
      bool exit = plan.Near("exit", 1.19f);
      Console.WriteLine($"{(exit?"PASS":"FAIL")}  back to exit from {name}");
      if (!exit) fails++;
    }
    // Walls hold: push straight at the left wall and the counter for 5 s.
    plan.Walker.Arrive(new DriveModel(), plan.Arrival, plan.ArrivalYaw);
    for (int i=0;i<300;i++) plan.Walker.Step(1/60f, 0, -1, true, 0, 0);
    var leg = new Vector2(plan.Walker.X, plan.Walker.Z) - plan.Door;
    float across = -(leg.Y*plan.Outward.X - leg.X*plan.Outward.Y);
    Console.WriteLine($"{(across > -2.3f+.27f ? "PASS":"FAIL")}  sprint into right side stops at local x {across:F3}");
    if (!(across > -2.3f+.27f)) fails++;
    Check(plan.AtDoor(-1.966f, .676f, 34.374f), "street landing (-1.966, 0.676, 34.374) is at this door");
    Desk.Run(plan, Resource("DeskSource.txt"));
    PrintShopDistrict.Run();
    if (args.Length == 2 && args[0] == "--sample-rgba") File.WriteAllBytes(args[1], PrintShopSample.Pixels());
    Environment.Exit(fails);
  }
  internal static void Go(FlatPlan plan, Vector2 to) {
    var w = plan.Walker;
    for (int i = 0; i < 900; i++) {
      var d = to - new Vector2(w.X, w.Z);
      if (d.Length() < .08f) return;
      float want = Atan2(d.X, d.Y) * 180 / PI;
      w.Step(1/60f, Min(1, d.Length()*2), 0, false, (float)Math.IEEERemainder(want - w.Yaw, 360), 0);
    }
    Console.WriteLine($"  stuck going to {to} at {w.X:F2},{w.Z:F2}");
  }
}}

namespace PragueDrive {
sealed class Shot { internal readonly string Name; internal Shot(string n) => Name = n; public override string ToString() => Name; }
static class Desk {
  static void Check(bool ok, string what) => P.Check(ok, what);
  internal static void Run(FlatPlan plan, string source) {
    var released = new System.Collections.Generic.Dictionary<Shot,int>();
    PrintShopDesk<Shot> desk = null;
    bool noHeldRelease = true;
    desk = new PrintShopDesk<Shot>(s =>
    {
      noHeldRelease &= !desk.Holds(s);
      released[s] = (released.TryGetValue(s, out int n) ? n : 0) + 1;
    });
    // Take a fifth picture in photo mode while previewing the oldest of four.
    var selected = new Shot("oldest");
    Shot frame = selected;
    bool framedSample = false, releasedAfterRefresh = false;
    PrintShopDesk<Shot> full = null;
    full = new PrintShopDesk<Shot>(photo =>
    {
      if (photo == selected) releasedAfterRefresh = frame == null && framedSample && !full.Holds(photo);
    }, () => { frame = full.Showing; framedSample = full.ShowingSample; });
    full.Keep(selected);
    for (int i = 1; i < PrintShopDesk<Shot>.Capacity; i++) full.Keep(new Shot("photo" + i));
    full.Use();
    for (int i = 1; i < PrintShopDesk<Shot>.Capacity; i++) full.Next();
    Check(full.Showing == selected, "oldest photo is on the wall before the fifth shot");
    full.Keep(new Shot("fifth"));
    Check(releasedAfterRefresh && full.ShowingSample && full.Prompt(true, false).Contains("sample"),
          "evicting the preview mounts the sample before releasing the texture");
    full.Use();
    Check(full.SampleHung && full.ShowingSample, "confirming after eviction prints what the frame shows");
    full.Clear();

    // Walk to the counter on the real plan.
    plan.Walker.Arrive(new DriveModel(), plan.Arrival, plan.ArrivalYaw);
    P.Go(plan, plan.At(0, 3.6f)); P.Go(plan, plan.At(1f, 3.95f));
    bool at = plan.Near("counter");
    Check(at && desk.Prompt(at, false) == "E    Ask for a sample print", "empty album: counter offers a sample print");
    desk.Use();
    Check(desk.State == PrintShopDesk<Shot>.Mode.Choosing && desk.ShowingSample && desk.Showing == null, "empty album: choosing previews the sample");
    desk.Next();
    Check(desk.ShowingSample, "empty album: Next stays on the sample");
    desk.Use();
    Check(desk.SampleHung && desk.Hung == null && desk.State == PrintShopDesk<Shot>.Mode.Browsing, "empty album: sample print hangs");
    var a = new Shot("a"); var b = new Shot("b"); var c = new Shot("c");
    desk.Keep(a); desk.Keep(b); desk.Keep(c);
    Check(desk.Prompt(true, false) == "E    Order a print of a recent photo", "with photos: counter offers a print");
    desk.Use();
    var seen = new System.Collections.Generic.List<string>();
    for (int i = 0; i < 5; i++) { seen.Add(desk.ShowingSample ? "sample" : desk.Showing.Name); desk.Next(); }
    Check(string.Join(",", seen) == "c,b,a,sample,c", "choice cycles newest first, then the sample, then wraps: " + string.Join(",", seen));
    desk.Cancel();
    Check(desk.SampleHung && desk.Showing == null && desk.ShowingSample, "cancel restores the hung sample");
    desk.Use(); desk.Next();
    var e = new Shot("e"); desk.Keep(e);
    Check(desk.Showing == b, "a photo taken while choosing keeps the same candidate");
    desk.Use();
    Check(desk.Hung == b && !desk.SampleHung, "chosen photo hangs");
    // Walk-out: start choosing, walk to the door with the real walker.
    desk.Use(); desk.Next();
    var w = plan.Walker; var door = plan.At(0, .6f); int frames = 0;
    for (; frames < 900; frames++) {
      var d = door - new Vector2(w.X, w.Z);
      if (d.Length() < .08f) break;
      w.Step(1/60f, Min(1, d.Length()*2), 0, false, (float)Math.IEEERemainder(Atan2(d.X, d.Y)*180/PI - w.Yaw, 360), 0);
      desk.Step(plan.Near("counter"));
    }
    Check(desk.State == PrintShopDesk<Shot>.Mode.Browsing && desk.Hung == b && plan.Near("exit", 1.19f),
          "walking out ends the choice and keeps the hung print");
    // Capacity: four kept, evicted handles released once, the hung one only when replaced.
    var more = new[]{ new Shot("f"), new Shot("g"), new Shot("h"), new Shot("i") };
    foreach (var s in more) desk.Keep(s);
    Check(desk.Count == PrintShopDesk<Shot>.Capacity && !released.ContainsKey(b) && desk.Hung == b,
          "hung print outlives eviction from the recent list");
    Check(released.Count == 3 && released[a] == 1 && released[c] == 1 && released[e] == 1, "evicted photos released once");
    desk.Use(); desk.Use();
    Check(desk.Hung == more[3] && released.TryGetValue(b, out int nb) && nb == 1, "replacing an evicted hung print releases it once");
    bool l0 = desk.LightTable; desk.ToggleLight(); bool l1 = desk.LightTable; desk.ToggleLight();
    Check(l0 && !l1 && desk.LightTable && desk.Prompt(false, true) == "E    Switch off the light table", "light table toggles");
    desk.Clear();
    bool once = true; foreach (var kv in released) once &= kv.Value == 1;
    Check(once && released.Count == 8 && desk.Count == 0 && desk.Hung == null && noHeldRelease,
          "end of drive releases every handle exactly once, after relinquishing ownership");
    // No files, saves, network or engine calls in the logic.
    string code = File.ReadAllText(source);
    foreach (var bad in new[]{"System.IO","File.","Directory","PlayerPrefs","persistentDataPath","UnityEngine","Http","WebRequest","Socket"})
      Check(!code.Contains(bad), "desk source has no " + bad);
    var px = PrintShopSample.Pixels(); var again = PrintShopSample.Pixels();
    var sha = System.Security.Cryptography.SHA256.HashData(px);
    bool opaque = true; var colours = new System.Collections.Generic.HashSet<int>();
    for (int i = 0; i < px.Length; i += 4) { opaque &= px[i+3] == 255; colours.Add(px[i] << 16 | px[i+1] << 8 | px[i+2]); }
    Check(px.Length == 480*320*4 && opaque && colours.Count > 50 && System.Linq.Enumerable.SequenceEqual(px, again),
          $"sample print 480x320 opaque, {colours.Count} colours, sha256 {Convert.ToHexString(sha)[..16]}");
  }
}}
