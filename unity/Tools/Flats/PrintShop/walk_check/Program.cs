using System; using System.IO; using System.Numerics; using static System.MathF;
namespace PragueDrive {
static class P {
  static int fails;
  static void Main(string[] args) {
    var plan = new FlatPlan("PrintShop", File.ReadAllText(args[0]));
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
    Environment.Exit(fails);
  }
  static void Go(FlatPlan plan, Vector2 to) {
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
