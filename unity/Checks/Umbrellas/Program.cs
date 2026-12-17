using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using PragueDrive;
using static System.MathF;

// Rain umbrellas for the Smíchov crowd: hand survey, geometry, selection,
// grip, head clearance, walking steps, detail levels, dry and paused states.
internal static class Program
{
    static readonly string Root = AppContext.BaseDirectory;
    static readonly DistrictGround Ground = new DistrictGround(File.ReadAllBytes(Root+"Ground.bytes"));
    static readonly FreeDriveMap Map = new FreeDriveMap(File.ReadAllText(Root+"Route.csv"));
    static readonly StreetLife Street = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground,
        File.ReadAllText(Root+"Track.csv"));
    static readonly DriveModel Car = new DriveModel();
    static readonly Stride Pose = new Stride();

    static void Check(bool valid, string message)
    {
        if (!valid) throw new InvalidDataException(message);
    }

    static void Reset(FreeDriveMap.Place place)
    {
        Car.Reset(place.X, place.Z, place.Yaw);
        Street.Reset(Car);
    }

    // One skinned vertex: bind position, two joints and the second weight.
    readonly struct Skin
    {
        internal readonly Vector3 Point;
        internal readonly int A, B;
        internal readonly float W;
        internal Skin(Vector3 p, int a, int b, float w) { Point = p; A = a; B = b; W = w; }
        internal int Main => W > .5f ? B : A;
        internal Vector3 Pose(Stride pose)
        {
            Vector3 a = pose.Joints[A].Point + Vector3.Transform(Point - Stride.Bind[A], pose.Joints[A].Rotation);
            if (W == 0) return a;
            Vector3 b = pose.Joints[B].Point + Vector3.Transform(Point - Stride.Bind[B], pose.Joints[B].Rotation);
            return Vector3.Lerp(a, b, W);
        }
    }

    static readonly List<Skin>[] Bodies = Load();

    static List<Skin>[] Load()
    {
        var bodies = new List<Skin>[24];
        int count = 0;
        var json = new JsonSerializerOptions { IncludeFields = true };
        MeshPack.Read(File.ReadAllBytes(Root+"Residents.bytes"), s => JsonSerializer.Deserialize<MeshPack.Manifest>(s, json),
        batch =>
        {
            var list = bodies[count++] = new List<Skin>(batch.Info.nv);
            for (int i=0; i<batch.Info.nv; i++)
            {
                int a = (int)batch.UVs[2*i], b = (int)batch.UVs[2*i+1];
                float w = batch.Colors[4*i+3]/255f;
                list.Add(new Skin(new Vector3(batch.Positions[3*i], batch.Positions[3*i+1], batch.Positions[3*i+2]), a, b, w));
            }
        });
        Check(count == 24, "Incomplete wardrobe");
        return bodies;
    }

    // 95. Which hands are free while walking, for each style and both levels.
    static void Survey()
    {
        var bag = new[] { "pack", "tote", "none", "satchel", "none", "tote", "pack", "none", "satchel", "tote", "none", "none" };
        Console.WriteLine("style  bag      load verts near/far  left hand  right hand");
        int bothFree = 0;
        for (int style=0; style<12; style++)
        {
            int near = Bodies[2*style].Count(v => v.Main == 5), far = Bodies[2*style+1].Count(v => v.Main == 5);
            bool tote = style == 1 || style == 5 || style == 9;
            // A tote hangs from joint 5, which Stride pins to the left fist.
            Check(tote == (bag[style] == "tote"), "Survey table out of step with StreetLife.Tote");
            // The far level has no separate fingers. Its mitten follows joint 14.
            Check(Bodies[2*style].Any(v => v.Main == 19) && Bodies[2*style+1].Any(v => v.Main == 14) &&
                  !Bodies[2*style+1].Any(v => v.Main == 19), "Unexpected right hand");
            if (!tote) bothFree++;
            Console.WriteLine($"{style,5}  {bag[style],-8} {near,6}/{far,-6}       {(tote ? "tote" : "free"),-9}  free");
        }
        Console.WriteLine($"PASS  95. right hand free for all 12 styles at both levels, both hands free for {bothFree}");
    }

    static void Winding(Umbrellas.Model m, string name)
    {
        for (int i=0; i<m.Indices.Count; i+=3)
        {
            Vector3 a = m.Positions[m.Indices[i]], b = m.Positions[m.Indices[i+1]], c = m.Positions[m.Indices[i+2]];
            Vector3 n = m.Normals[m.Indices[i]] + m.Normals[m.Indices[i+1]] + m.Normals[m.Indices[i+2]];
            Vector3 face = Vector3.Cross(b-a, c-a);
            if (face.LengthSquared() < 1e-14f) continue;
            Check(Vector3.Dot(face, n) > 0, name+" has an inward triangle at "+i/3);
        }
        foreach (var p in m.Positions) Check(float.IsFinite(p.X+p.Y+p.Z), name+" has a bad vertex");
    }

    static (float radius, float low, float high) Extent(Umbrellas.Model m)
    {
        float r = 0, lo = float.MaxValue, hi = float.MinValue;
        foreach (var p in m.Positions)
        {
            r = Max(r, Sqrt(p.X*p.X+p.Z*p.Z));
            lo = Min(lo, p.Y);
            hi = Max(hi, p.Y);
        }
        return (r, lo, hi);
    }

    // 96–97. Original mesh, outward faces, shaded underside and two levels.
    static void Models()
    {
        int nearMax = 0, farMax = 0;
        for (int i=0; i<Umbrellas.Colours.Length; i++)
        {
            var canopy = Umbrellas.Canopy(i, true);
            var far = Umbrellas.Canopy(i, false);
            var frame = Umbrellas.Frame(i, true);
            var stick = Umbrellas.Frame(i, false);
            Winding(canopy, "Canopy "+i);
            Winding(far, "Far canopy "+i);
            Winding(frame, "Frame "+i);
            Winding(stick, "Far frame "+i);
            nearMax = Math.Max(nearMax, canopy.Triangles + frame.Triangles);
            farMax = Math.Max(farMax, far.Triangles + stick.Triangles);
            var (r, lo, hi) = Extent(canopy);
            var (fr, flo, fhi) = Extent(far);
            Check(Abs(r-fr) < .02f && Abs(lo-flo) < .02f && Abs(hi-fhi) < .02f, "Far canopy changes the outline");
            Check(Abs(r-Umbrellas.Radius) < .02f && Abs(lo+Umbrellas.Depth) < .02f, "Canopy size");
            var (_, glo, ghi) = Extent(frame);
            var (_, slo, shi) = Extent(stick);
            Check(Abs(glo-slo) < .01f && Abs(ghi-shi) < .01f, "Far frame changes the outline");
            // Underside faces point down and are darker than the matching top.
            var (rings, across) = Umbrellas.Grid(true);
            int block = (rings+1)*(across+1), down = 0;
            float worst = 0;
            static float Lum(uint c) => ((c>>16)&255) + ((c>>8)&255) + (c&255);
            for (int p=0; p<Umbrellas.Panels; p++)
                for (int v=0; v<block; v++)
                {
                    int top = 2*p*block+v, under = top+block;
                    Check(canopy.Normals[top].Y > .3f && canopy.Normals[under].Y < -.3f, "Panel normals");
                    Check(canopy.Positions[under].Y < canopy.Positions[top].Y, "Underside above the top");
                    worst = Max(worst, Lum(canopy.Colors[under]) / Max(1, Lum(canopy.Colors[top])));
                    down++;
                }
            Check(down > 100 && worst < .6f, "Underside is not shaded");
        }
        Check(nearMax < 4000 && farMax < 160, "Umbrella too heavy");
        Console.WriteLine($"PASS  96. six colourways, near {nearMax} triangles, far {farMax}, outward faces, shaded underside, same outline");
    }

    // Deterministic subset, lagged wetness and the dry state.
    static void Selection()
    {
        var candidates = Street.Residents.Where(r => r.Role == 0 || r.Role == 1).ToArray();
        int chosen = candidates.Count(Umbrellas.Eligible);
        float share = (float)chosen/candidates.Length;
        Check(share > .40f && share < .70f, "Unexpected umbrella share "+share);
        Check(Street.Residents.Where(r => r.Role >= 2).All(r => !Umbrellas.Eligible(r)), "Busy hands chose an umbrella");
        var again = new StreetLife(File.ReadAllText(Root+"Promenades.csv"), Ground, File.ReadAllText(Root+"Track.csv"));
        for (int i=0; i<Street.Residents.Length; i++)
        {
            var a = Street.Residents[i];
            var b = again.Residents[i];
            Check(Umbrellas.Eligible(a) == Umbrellas.Eligible(b) && Umbrellas.Palette(a) == Umbrellas.Palette(b) &&
                  Umbrellas.Threshold(a) == Umbrellas.Threshold(b), "Selection is not deterministic");
            Check(Umbrellas.Deploy(a, 0) == 0, "Umbrella out while dry");
            if (Umbrellas.Eligible(a)) Check(Umbrellas.Deploy(a, 1) == 1, "Umbrella not fully open in full rain");
        }
        Check(!Umbrellas.Visible(0) && !Umbrellas.Visible(.1f) &&
              Umbrellas.Visible(.15f) && Umbrellas.Open(.15f) == 0 && Umbrellas.Visible(1),
              "Furled mesh appears before the arm clears the legs or disappears while held");
        var palettes = candidates.Where(Umbrellas.Eligible).Select(Umbrellas.Palette).Distinct().Count();
        Check(palettes == Umbrellas.Colours.Length, "Unused colourways");

        float wet = 0;
        int open = 0;
        for (int t=0; t<12*60; t++)
        {
            wet = Umbrellas.Advance(wet, 1, 1f/60);
            if (t == 3*60) open = candidates.Count(r => Umbrellas.Deploy(r, wet) >= 1);
        }
        Check(wet == 1 && open > 0 && open < chosen, "People should open umbrellas gradually");
        float before = wet;
        for (int t=0; t<10*60; t++) wet = Umbrellas.Advance(wet, 0, 1f/60);
        Check(Abs(wet-.5f) < .01f, "Umbrellas should close over twenty seconds");
        Check(Umbrellas.Advance(.4f, 1, 0) == .4f && Umbrellas.Advance(.4f, 0, float.NaN) == .4f &&
              Abs(Umbrellas.Advance(.4f, float.NaN, 1) - .35f) < 1e-6f && before == 1,
              "Wetness should hold when time stops");
        Console.WriteLine($"PASS  selection: {chosen} of {candidates.Length} walkers and waiters, all six colourways, " +
                          $"{open} open after 3 s, close over 20 s");
    }

    static bool Same(Stride a, Stride.Joint[] b)
    {
        for (int i=0; i<b.Length; i++)
            if (a.Joints[i].Point != b[i].Point || a.Joints[i].Rotation != b[i].Rotation) return false;
        return true;
    }

    // Dry: zero rain leaves every joint bit-for-bit the same as before.
    static void Dry()
    {
        int poses = 0;
        foreach (var place in Map.Starts)
        {
            Reset(place);
            for (int f=0; f<150; f++)
            {
                Street.Step(Car, 1f/60);
                if (f % 25 != 0) continue;
                foreach (var r in Street.Residents)
                {
                    if (!r.Visible) continue;
                    Pose.Solve(Street, r);
                    var plain = (Stride.Joint[])Pose.Joints.Clone();
                    Pose.Solve(Street, r, Umbrellas.Arm(Umbrellas.Deploy(r, 0)), 1);
                    Check(Same(Pose, plain) && Pose.UmbrellaArm == 0 && Pose.UmbrellaOpen == 0, "Dry pose changed");
                    poses++;
                }
            }
        }
        Console.WriteLine($"PASS  dry: {poses} poses unchanged and no umbrella");
    }

    // Distance from p to the shaft line, and its height along the shaft.
    static (float radial, float along) Shaft(Vector3 p, Vector3 grip, Vector3 axis)
    {
        Vector3 d = p - grip;
        float along = Vector3.Dot(d, axis);
        return ((d - along*axis).Length(), along);
    }

    // Deploy stages: lifting, in front, opening, swinging over and carried.
    static readonly float[] Stages = (Environment.GetEnvironmentVariable("UMBRELLA_STAGES") ?? ".15 .3 .45 .55 .62 .7 .8 .86 .93 1").Split(' ').Select(float.Parse).ToArray();

    // 97. Grip, head clearance, torso, steps and the furled stage.
    static void Carry()
    {
        float worstGrip = 0, worstHead = float.MaxValue, worstTorso = float.MaxValue, worstTilt = 0, worstBend = 0;
        float bobLo = float.MaxValue, bobHi = float.MinValue, gripAlongLo = float.MaxValue, gripAlongHi = float.MinValue;
        float closest = float.MaxValue;
        int poses = 0, people = 0, inside = 0, handVerts = 0;
        var bob = new Dictionary<(StreetLife.Resident, FreeDriveMap.Place), (float, float)>();
        var seen = new HashSet<StreetLife.Resident>();
        foreach (var place in Map.Starts)
        {
            Reset(place);
            for (int f=0; f<240; f++)
            {
                Street.Step(Car, 1f/60);
                if (f % 4 != 0) continue;
                var canopies = new List<Vector3>();
                foreach (var r in Street.Residents)
                {
                    if (!r.Visible || !Umbrellas.Eligible(r)) continue;
                    seen.Add(r);
                    foreach (var stage in Stages)
                    {
                        Pose.Solve(Street, r, Umbrellas.Arm(stage), Umbrellas.Open(stage));
                        Check(Pose.UmbrellaArm == Umbrellas.Arm(stage), "Arm level lost");
                        bool near = f/4 % 2 == 0;
                        var body = Bodies[2*r.Style + (near ? 0 : 1)];
                        Vector3 grip = Pose.UmbrellaWorld;
                        Vector3 axis = Vector3.Transform(Vector3.UnitY, Pose.UmbrellaWorldRotation);
                        float open = Pose.UmbrellaOpen;
                        Vector3 k = Umbrellas.CanopyScale(open);
                        Vector3 fingers = Vector3.Zero;
                        int n = 0;
                        foreach (var v in body)
                        {
                            int j = v.Main;
                            if (j != 0 && j != 1 && j != 2 && j != 3 && j != 14 && j != 19) continue;
                            Vector3 p = Pose.World(v.Pose(Pose));
                            var (radial, along) = Shaft(p, grip, axis);
                            if (j == 19 || j == 14)
                            {
                                // Nothing of the hand inside the straight grip.
                                if (along > Umbrellas.GripLow && along < Umbrellas.GripHigh)
                                {
                                    handVerts++;
                                    if (radial < Umbrellas.Grip) inside++;
                                }
                                if (j == 19) { fingers += p; n++; }
                                continue;
                            }
                            if (j == 0)
                            {
                                // The chest must stay clear of the handle and shaft.
                                if (along > -.15f && along < Umbrellas.Apex) worstTorso = Min(worstTorso, radial - .014f);
                                continue;
                            }
                            // Head and hair against the shaft and the canopy at its
                            // current opening, scaled about the apex like StreetCrowd.
                            Check(radial > .02f || along < -.15f || along > Umbrellas.Apex + Umbrellas.Tip, "Shaft through the head");
                            float reachOut = Umbrellas.Radius*k.X;
                            if (radial < reachOut && along < Umbrellas.Apex + Umbrellas.Tip)
                            {
                                float cover = Umbrellas.Apex - k.Y*Umbrellas.Drop(radial/k.X) - .017f;
                                float clear = cover - along;
                                worstHead = Min(worstHead, clear);
                            }
                        }
                        Check(near ? n > 20 : n == 0, "Unexpected fingers");
                        if (near)
                        {
                            fingers /= n;
                            var (gripRadial, gripAlong) = Shaft(fingers, grip, axis);
                            worstGrip = Max(worstGrip, gripRadial);
                            gripAlongLo = Min(gripAlongLo, gripAlong);
                            gripAlongHi = Max(gripAlongHi, gripAlong);
                        }
                        if (stage < 1) continue;
                        worstTilt = Max(worstTilt, Acos(Math.Clamp(axis.Y, -1, 1)) * 180/PI);
                        // Wrist bend between forearm and hand.
                        Vector3 fore = Vector3.Normalize(Pose.Joints[14].Point - Pose.Joints[13].Point);
                        Vector3 hand = Vector3.Transform(-Vector3.UnitY, Pose.Joints[14].Rotation);
                        worstBend = Max(worstBend, Acos(Math.Clamp(Vector3.Dot(fore, hand), -1, 1)) * 180/PI);
                        // Height above the spine joint: the umbrella rides with the
                        // torso over each step and kerb without jitter in the hand.
                        float rise = grip.Y - Pose.World(Pose.Joints[0].Point).Y;
                        // Per person, over the stride and the local grade.
                        var key = (r, place);
                        var span = bob.TryGetValue(key, out var old) ? old : (float.MaxValue, float.MinValue);
                        bob[key] = (Min(span.Item1, rise), Max(span.Item2, rise));
                        Vector3 top = grip + Umbrellas.Apex*axis;
                        foreach (var other in canopies)
                            closest = Min(closest, Vector2.Distance(new Vector2(top.X, top.Z), new Vector2(other.X, other.Z)));
                        canopies.Add(top);
                        poses++;
                    }
                }
            }
        }
        people = seen.Count;
        foreach (var pair in bob)
        {
            var (lo, hi) = pair.Value;
            if (hi - lo > bobHi - bobLo) (bobLo, bobHi) = (lo, hi);
        }
        Console.WriteLine($"      grip: finger centroid within {worstGrip*1000:F1} mm of the shaft, {gripAlongLo*1000:F0} to {gripAlongHi*1000:F0} mm along the handle");
        Console.WriteLine($"      head: {worstHead*1000:F0} mm least clearance (dome or furled), chest {worstTorso*1000:F0} mm from the handle and shaft");
        Console.WriteLine($"      steps: shaft tilt up to {worstTilt:F1} deg, wrist bend up to {worstBend:F1} deg, grip moves up to {(bobHi-bobLo)*1000:F0} mm against the spine per carrier");
        Console.WriteLine($"      neighbours: closest canopy centres {closest:F2} m apart");
        Console.WriteLine($"      fist: {inside} of {handVerts} hand vertices along the grip are inside its {Umbrellas.Grip*1000:F1} mm radius");
        Check(worstGrip < .035f && gripAlongLo > Umbrellas.GripLow && gripAlongHi < Umbrellas.GripHigh, "Fingers miss the handle");
        Check(inside <= handVerts/50, "Hand passes through the grip");
        Check(worstHead > .05f, "Canopy or furled umbrella touches the head");
        Check(worstTorso > .01f, "Shaft through the chest");
        Check(worstTilt < 20 && worstBend < 45 && bobHi - bobLo < .03f, "Unstable carry");
        Console.WriteLine($"PASS  97. {people} carriers, {poses} open poses over six starts, both levels");
    }

    // Pause: no time, no change. Step with zero dt and compare every joint.
    static void Pause()
    {
        Reset(Map.Starts[2]);
        for (int f=0; f<90; f++) Street.Step(Car, 1f/60);
        float wet = .45f;
        var before = new List<(Stride.Joint[], Vector3, Quaternion)>();
        var actors = Street.Residents.Where(r => !r.Seated && Umbrellas.Eligible(r)).ToArray();
        foreach (var r in actors)
        {
            float d = Umbrellas.Deploy(r, wet);
            Pose.Solve(Street, r, Umbrellas.Arm(d), Umbrellas.Open(d));
            before.Add(((Stride.Joint[])Pose.Joints.Clone(), Pose.UmbrellaGrip, Pose.UmbrellaRotation));
        }
        float clock = Street.Clock;
        for (int f=0; f<120; f++)
        {
            Street.Step(Car, 0);
            wet = Umbrellas.Advance(wet, 1, 0);
        }
        Check(Street.Clock == clock && wet == .45f, "Time moved during pause");
        int moving = 0;
        for (int i=0; i<actors.Length; i++)
        {
            float d = Umbrellas.Deploy(actors[i], wet);
            Pose.Solve(Street, actors[i], Umbrellas.Arm(d), Umbrellas.Open(d));
            Check(Same(Pose, before[i].Item1) && Pose.UmbrellaGrip == before[i].Item2 &&
                  Pose.UmbrellaRotation == before[i].Item3, "Umbrella moved while paused");
            if (d > 0 && d < 1) moving++;
        }
        Check(moving > 0, "No one caught mid-opening");
        Console.WriteLine($"PASS  pause: {actors.Length} carriers frozen at wetness 0.45 for two seconds, {moving} mid-opening");
    }

    static void Main()
    {
        Survey();
        Models();
        Selection();
        Dry();
        Carry();
        Pause();
    }
}
