using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;

// Offline checks for the garden-flat kettle runtime (no Unity): who gets E,
// reach from where a walker fits, boil timing at three frame rates, early
// cancel, pause, leave, cooling, steam and rocker poses against the Python
// geometry, the click and simmer sounds, and allocation.
static class Program
{
    static int failures;

    static void Check(bool ok, string what)
    {
        Console.WriteLine((ok ? "PASS  " : "FAIL  ") + what);
        if (!ok) failures++;
    }

    static float Db(float a) => 20 * MathF.Log10(a);

    static int Main()
    {
        string Read(string n) => File.ReadAllText(Path.Combine(AppContext.BaseDirectory, n));
        var hill = new FlatPlan("Hill", Read("HillPlan.csv"));
        var city = new FlatPlan("City", Read("CityPlan.csv"));
        var car = new DriveModel();
        var kettle = new HillKettle();
        var vent = new GardenVent();
        var anchors = JsonDocument.Parse(Read("anchors.json")).RootElement;
        float[] A(string key) => anchors.GetProperty(key).EnumerateArray().Select(e => e.GetSingle()).ToArray();

        bool At(FlatPlan plan, float x, float z)
        {
            plan.Walker.Arrive(car, plan.At(x, z), plan.Yaw);
            return kettle.Owns(plan);
        }

        // ---------------------------------------------------- constants
        var use = A("use");
        var sw = A("switch");
        var hinge = A("switch_hinge_yz");
        var steam = A("steam_root");
        Check(MathF.Abs(use[0] - HillKettle.UseX) < .001f && MathF.Abs(use[1] - HillKettle.UseZ) < .001f,
              "Use point matches kettle.py within 1 mm");
        Check(MathF.Abs(sw[1] - HillKettle.SwitchY) < .001f && MathF.Abs(hinge[0] - HillKettle.HingeY) < .001f
              && MathF.Abs(hinge[1] - HillKettle.HingeZ) < .001f, "Switch and rocker hinge match kettle.py within 1 mm");
        Check(MathF.Abs(steam[0] - HillKettle.SteamX) < .001f && MathF.Abs(steam[1] - HillKettle.SteamY) < .001f
              && MathF.Abs(steam[2] - HillKettle.SteamZ) < .001f, "Steam root matches kettle.py within 1 mm");

        // ---------------------------------------------------- who gets E
        float front = A("pantry_front_x")[0];
        float stand = front + .28f + .005f;
        Check(At(hill, stand, HillKettle.UseZ), $"Owns E at the nearest standing point in front of the counter ({stand:F3}, {HillKettle.UseZ})");
        Check(At(hill, stand + .25f, 6.55f), "Owns E from beside the cup");
        Check(!At(hill, stand + .60f, HillKettle.UseZ), "Out of reach 0.89 m from the switch");
        Check(!At(hill, -1.064f, 1.30f), "Turntable keeps E");
        Check(!At(hill, -4.48f, 1.10f), "Reading lamp keeps E");
        Check(!At(hill, 0f, .60f), "Not from the entrance stair");
        Check(!At(city, stand, HillKettle.UseZ) && !kettle.Owns(null), "Only in the garden flat");

        bool Standable(float x, float z)
        {
            var p = hill.At(x, z);
            foreach (var b in hill.Walls)
            {
                float dx = p.X - b.X, dz = p.Y - b.Z;
                if (MathF.Abs(dx * b.C - dz * b.S) <= b.HalfWidth + .28f &&
                    MathF.Abs(dx * b.S + dz * b.C) <= b.HalfLength + .28f) return false;
            }
            return true;
        }
        int owned = 0, ownedStand = 0, both = 0, nearOther = 0;
        float nearest = float.MaxValue;
        for (float x = -4.85f; x < 1.55f; x += .02f)
            for (float z = .25f; z < 7.75f; z += .02f)
            {
                hill.Walker.Arrive(car, hill.At(x, z), hill.Yaw);
                if (hill.Walker.GroundY <= hill.FloorY - .01f) continue;
                bool mine = kettle.Owns(hill), fits = Standable(x, z);
                if (mine) owned++;
                if (mine && fits)
                {
                    ownedStand++;
                    nearest = MathF.Min(nearest, MathF.Sqrt((x - HillKettle.UseX) * (x - HillKettle.UseX) + (z - HillKettle.UseZ) * (z - HillKettle.UseZ)));
                    foreach (var key in new[] { "lamp", "music", "print", "exit" })
                        if (hill.Near(key)) nearOther++;
                }
                if (mine && vent.Owns(hill)) both++;
            }
        Console.WriteLine($"      kettle owns {owned * .0004f:F2} m² of plan, {ownedStand * .0004f:F2} m² where a walker fits; nearest fitting centre {nearest:F3} m from the switch");
        Check(ownedStand > 0 && both == 0 && nearOther == 0,
              "A walker can stand and use it; never shares a cell with the vent, lamp, record player, frame or exit");

        // ---------------------------------------------------- boil at three rates
        foreach (int hz in new[] { 30, 60, 144 })
        {
            var k = new HillKettle();
            k.Toggle();
            float t = 0, dt = 1f / hz, boiledAt = -1;
            int on = 0, boiled = 0, other = 0;
            for (int i = 0; i < hz * 60; ++i)
            {
                var c = k.Step(dt);
                t += dt;
                if (c == HillKettle.Cue.On) on++;
                else if (c == HillKettle.Cue.Boiled) { boiled++; boiledAt = t; }
                else if (c != HillKettle.Cue.None) other++;
            }
            Check(on == 1 && boiled == 1 && other == 0 && !k.On && MathF.Abs(boiledAt - HillKettle.BoilSeconds) <= dt + 1e-3f,
                  $"{hz} Hz: one on-click, clicks itself off once at {boiledAt:F3} s, then off");
        }
        {
            var k = new HillKettle();
            k.Toggle();
            for (int i = 0; i < 60 * 40; ++i) k.Step(1f / 60);
            float atBoil = k.Steam;
            for (int i = 0; i < 60 * 5; ++i) k.Step(1f / 60);
            float afterFive = k.Steam;
            for (int i = 0; i < 60 * 300 - 60 * 5; ++i) k.Step(1f / 60);
            float water = k.Water, expect = HillKettle.Room + (HillKettle.Boil - HillKettle.Room) / MathF.E;
            Check(atBoil > .9f && afterFive > .45f && afterFive < .65f, $"Steam {atBoil:F2} at the click, {afterFive:F2} five seconds later");
            Check(MathF.Abs(water - expect) < .5f && k.Steam < .02f, $"Cools to {water:F1} °C after 300 s (expected {expect:F1}); steam gone ({k.Steam:F3})");
            Check(k.Prompt.Contains("Switch on"), "Prompt returns to switch on once cool");
        }

        // ---------------------------------------------------- early cancel, pause, leave
        {
            var k = new HillKettle();
            Check(k.Toggle() == "Kettle on" && k.Step(0) == HillKettle.Cue.None && k.Water == HillKettle.Room,
                  "Pause (zero step) holds the water and the pending click");
            Check(k.Step(1f / 60) == HillKettle.Cue.On, "The click plays on the next real step");
            for (int i = 0; i < 60 * 10; ++i) k.Step(1f / 60);
            float w = k.Water;
            Check(k.Toggle() == "Kettle off" && k.Step(1f / 60) == HillKettle.Cue.Off && !k.On && w > 35 && w < 39,
                  $"Early cancel at 10 s: off-click, water kept at {w:F1} °C");
            float r0 = k.Rocker;
            for (int i = 0; i < 6; ++i) k.Step(1f / 60);
            Check(r0 > 0 && k.Rocker == 0, "Rocker returns within 0.1 s");
            k.Toggle();
            for (int i = 0; i < 60 * 20; ++i) k.Step(1f / 60);
            Check(k.On && k.Simmer > .4f, $"Heating again: simmer {k.Simmer:F2}");
            k.Leave();
            Check(!k.On && k.Water == HillKettle.Room && k.Steam == 0 && k.Simmer == 0 && k.Step(1f / 60) == HillKettle.Cue.None,
                  "Leaving mid-boil switches off silently and resets to room temperature");
            var p = new HillKettle();
            p.Toggle();
            p.Step(1f / 60);
            float before = p.Water;
            for (int i = 0; i < 1000; ++i) p.Step(0);
            p.Step(float.NaN);
            p.Step(float.PositiveInfinity);
            p.Step(-1);
            Check(p.Water == before, "Pause, NaN, infinite and negative steps change nothing");
            p.Step(5);
            Check(MathF.Abs(p.Water - before - (HillKettle.Boil - HillKettle.Room) / HillKettle.BoilSeconds * .25f) < 1e-3f,
                  "A 5 s stall is cut to 0.25 s");
        }

        // ---------------------------------------------------- poses
        {
            var k = new HillKettle();
            k.SwitchPose(hill, out var q0, out var o0);
            Check(q0 == Quaternion.Identity && o0.Length() < 1e-3f, "Rocker at rest is the baked pose");
            k.Toggle();
            for (int i = 0; i < 12; ++i) k.Step(1f / 60);
            k.SwitchPose(hill, out var q, out var o);
            var hinge2 = hill.At(HillKettle.UseX, HillKettle.HingeZ);
            var pivot = new Vector3(hinge2.X, hill.FloorY + HillKettle.HingeY, hinge2.Y);
            var moved = Vector3.Transform(pivot, q) + o;
            float angle = 2 * MathF.Acos(Math.Clamp(q.W, -1, 1)) * 180 / MathF.PI;
            Check((moved - pivot).Length() < 2e-3f && MathF.Abs(angle - HillKettle.SwitchDegrees) < .05f,
                  $"Rocker turns {angle:F2}° about its own hinge (pivot moves {(moved - pivot).Length() * 1000:F2} mm in district metres)");
            bool shown = k.SteamPose(hill, out float s, out var so);
            Check(!shown && s < .4f, "No steam from cold water");
            var root2 = hill.At(HillKettle.SteamX, HillKettle.SteamZ);
            var root = new Vector3(root2.X, hill.FloorY + HillKettle.SteamY, root2.Y);
            for (int i = 0; i < 60 * 40; ++i) k.Step(1f / 60);
            shown = k.SteamPose(hill, out s, out so);
            Check(shown && (s * root + so - root).Length() < 2e-3f, $"Full steam scales {s:F2}× about the spout");
        }

        // ---------------------------------------------------- sound
        foreach (int rate in new[] { 44100, 48000 })
        {
            var buf = new float[HillKettle.CueLength(rate)];
            foreach (var (cue, peak) in new[] { (HillKettle.Cue.On, HillKettle.OnPeak), (HillKettle.Cue.Off, HillKettle.OffPeak),
                                                 (HillKettle.Cue.Boiled, HillKettle.BoiledPeak) })
            {
                HillKettle.Render(cue, buf, rate);
                float top = buf.Max(MathF.Abs), dc = MathF.Abs(buf.Average());
                int last = Array.FindLastIndex(buf, x => MathF.Abs(x) > top * 1e-3f);
                Check(MathF.Abs(top - peak) < 1e-6f && buf[0] == 0 && dc < 2e-4f && last < buf.Length - 1,
                      $"{rate} Hz {cue}: peak {Db(top):F1} dBFS, starts at zero, DC {dc:E1}, -60 dB after {last * 1000f / rate:F0} ms");
            }
            var loop = new float[HillKettle.LoopLength(rate)];
            HillKettle.RenderSimmer(loop, rate);
            float lp = loop.Max(MathF.Abs);
            var steps = new float[loop.Length - 1];
            for (int i = 1; i < loop.Length; ++i) steps[i - 1] = MathF.Abs(loop[i] - loop[i - 1]);
            float seam = MathF.Abs(loop[0] - loop[^1]), typical = steps.OrderBy(x => x).ElementAt(steps.Length / 2), worst = steps.Max();
            Check(MathF.Abs(lp - HillKettle.SimmerPeak) < 1e-6f && seam <= worst && MathF.Abs(loop.Average()) < 1e-4f,
                  $"{rate} Hz simmer loop: peak {Db(lp):F1} dBFS, seam step {seam:E2} vs median {typical:E2} and max {worst:E2}");
        }

        // ---------------------------------------------------- allocation
        {
            var k = new HillKettle();
            hill.Walker.Arrive(car, hill.At(stand, HillKettle.UseZ), hill.Yaw);
            k.Owns(hill); k.Step(1f / 60); k.SwitchPose(hill, out _, out _); k.SteamPose(hill, out _, out _);
            long before = GC.GetAllocatedBytesForCurrentThread();
            for (int i = 0; i < 100000; ++i)
            {
                if (k.Owns(hill) && i % 3000 == 0) k.Toggle();
                k.Step(1f / 144);
                k.SwitchPose(hill, out _, out _);
                k.SteamPose(hill, out _, out _);
                _ = k.Prompt;
            }
            long used = GC.GetAllocatedBytesForCurrentThread() - before;
            Check(used == 0, $"0 bytes over 100,000 frames of Owns, Toggle, Step, poses and prompt ({used} B)");
        }

        Console.WriteLine(failures == 0 ? "All kettle checks passed" : $"{failures} kettle check(s) failed");
        return failures == 0 ? 0 : 1;
    }
}
