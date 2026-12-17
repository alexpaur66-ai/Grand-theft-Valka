using System;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Text;
using UnityEngine;
using UnityEngine.Rendering;
using PragueDrive;
using Lens = PragueDrive.SaloonRearLens;

// Saloon interior mirror: lens values for the Python twin, and the live-view
// lifecycle through the installed CabinMirror (Unity shim from Checks/Cabin).
static class Program
{
    static int passed;

    static void Check(bool ok, string description)
    {
        if (!ok) throw new InvalidOperationException("FAIL  " + description);
        ++passed;
    }

    static GameObject Child(GameObject parent, string name)
    {
        var child = new GameObject(name);
        child.transform.SetParent(parent.transform, false);
        return child;
    }

    static bool Near(Vector3 a, System.Numerics.Vector3 b) =>
        Math.Abs(a.x - b.X) < 1e-6f && Math.Abs(a.y - b.Y) < 1e-6f && Math.Abs(a.z - b.Z) < 1e-6f;

    static void Advance(double elapsed)
    {
        ++Time.frameCount;
        Time.unscaledTimeAsDouble += elapsed;
    }

    static string V(System.Numerics.Vector3 v) => string.Format(CultureInfo.InvariantCulture, "[{0:R}, {1:R}, {2:R}]", v.X, v.Y, v.Z);

    static void Dump(string path)
    {
        var l = Lens.Lens;
        var c = l.CameraClipPlane;
        var glass = Lens.Glass();
        var sb = new StringBuilder();
        sb.Append("{\n");
        sb.AppendFormat(CultureInfo.InvariantCulture, " \"normal\": {0},\n \"virtual_eye\": {1},\n \"forward\": {2},\n", V(l.Normal), V(l.VirtualEye), V(l.Forward));
        sb.AppendFormat(CultureInfo.InvariantCulture, " \"horizontal_fov\": {0:R},\n \"vertical_fov\": {1:R},\n \"near\": {2:R},\n \"pixels\": [{3}, {4}],\n",
                        l.HorizontalFov, l.VerticalFov, l.Near, l.Width, l.Height);
        sb.AppendFormat(CultureInfo.InvariantCulture, " \"clip_plane\": [{0:R}, {1:R}, {2:R}, {3:R}],\n", c.X, c.Y, c.Z, c.W);
        sb.AppendFormat(CultureInfo.InvariantCulture, " \"glass_triangles\": {0},\n \"housing_triangles\": {1},\n",
                        glass.Indices.Count / 3, Lens.Housing().Indices.Count / 3);
        sb.Append(" \"glass_uv\": [");
        for (int i = 0; i < glass.Uvs.Count; i++)
            sb.AppendFormat(CultureInfo.InvariantCulture, "{0}[{1:R}, {2:R}]", i == 0 ? "" : ", ", glass.Uvs[i].X, glass.Uvs[i].Y);
        sb.Append("]\n}\n");
        File.WriteAllText(path, sb.ToString());
    }

    static void Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--dump")
        {
            Dump(args[1]);
            Console.WriteLine("lens written to " + args[1]);
            return;
        }
        var l = Lens.Lens;
        // Geometry: glass faces the eye, the eye reflects onto the virtual eye,
        // and every glass vertex maps inside the image.
        Check(System.Numerics.Vector3.Dot(l.Eye - l.Centre, l.Normal) > 0, "Glass faces the driver");
        var mid = (l.Eye + l.VirtualEye) / 2;
        Check(Math.Abs(System.Numerics.Vector3.Dot(mid - l.Centre, l.Normal)) < 1e-5f, "Virtual eye is the eye's reflection");
        var g = Lens.Glass();
        bool inside = true;
        foreach (var uv in g.Uvs) inside &= uv.X > 0 && uv.X < 1 && uv.Y > 0 && uv.Y < 1;
        Check(inside && g.Indices.Count == 96 * 3, "96 glass triangles, all UVs inside the image");
        Check(l.Width == 384 && l.Height % 2 == 0 && l.Near > 0, "Even image size, positive near plane");
        // Orientation: an object behind on the driver's left lands on the
        // glass vertex at the driver's left end (smaller x) through the UVs.
        var left = l.Uv(new System.Numerics.Vector3(-1.5f, .9f, -12f));
        var right = l.Uv(new System.Numerics.Vector3(1.5f, .9f, -12f));
        float uAtLeftEnd = g.Positions[0].X < g.Positions[PlanarMirrorLens.Columns].X ? g.Uvs[0].X : g.Uvs[PlanarMirrorLens.Columns].X;
        Check((left.X < .5f) == (uAtLeftEnd < .5f) && (right.X < .5f) != (left.X < .5f),
              "Image not flipped: left-behind shows on the glass's left end");

        var car = new GameObject("saloon");
        var body = Child(car, "body");
        var cabin = Child(body, "cabin");
        var paint = Child(body, "Paint").AddComponent<MeshRenderer>();
        var windows = Child(body, "Glass").AddComponent<MeshRenderer>();
        var trim = new Material(null);
        var mirrorFinish = new Material(null);
        var wall = new GameObject("garage wall").AddComponent<MeshRenderer>();
        windows.enabled = false;

        Check(SaloonRearMirror.Attach(null, windows, trim, mirrorFinish) == null, "Missing cabin disables only the mirror");
        var mirror = SaloonRearMirror.Attach(cabin.transform, windows, trim, mirrorFinish);
        var glass = mirror.transform.Find("glass").GetComponent<MeshRenderer>();
        var housing = mirror.transform.Find("housing").GetComponent<MeshRenderer>();
        Check(glass.sharedMaterial == mirrorFinish && housing.sharedMaterial == trim, "Static finishes from the #311 cabin materials");

        var main = new GameObject("Main camera").AddComponent<Camera>();
        main.cullingMask = 27;
        var otherTarget = new RenderTexture(4, 4, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        RenderTexture.active = otherTarget;
        int requests = 0;
        bool fail = false, interrupt = false;
        Camera rearCam = null;
        RenderTexture target = null;
        RenderPipeline.OnRender = (rear, request) =>
        {
            ++requests;
            rearCam = rear;
            target = request.destination;
            Check(windows.enabled && glass.forceRenderingOff && housing.forceRenderingOff,
                  "Back window visible in the capture and the mirror excludes itself");
            Check(!paint.forceRenderingOff && !wall.forceRenderingOff, "Capture keeps the car body and a garage wall");
            mirror.UpdateView(main, true, car.transform);
            rear.targetTexture = request.destination;
            RenderTexture.active = request.destination;
            if (interrupt)
            {
                var live = mirror.GetComponent<CabinMirror>();
                live.isActiveAndEnabled = false;
                typeof(CabinMirror).GetMethod("OnDisable", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(live, null);
                Check(target.IsCreated(), "Target kept alive inside a synchronous capture");
            }
            if (fail) throw new InvalidOperationException("injected render request failure");
        };

        Check(mirror.UpdateView(main, false, car.transform) && requests == 0 && !mirror.GetComponent<CabinMirror>(),
              "Off: no camera component, no target");
        GeometryUtility.OnScreen = false;
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 0 && !mirror.transform.Find("Rear camera"), "Off-screen glass never allocates a target");
        GeometryUtility.OnScreen = true;
        Advance(.1);
        Check(mirror.UpdateView(main, true, car.transform) && requests == 1, "One rear request, including nested calls");
        var t = rearCam.transform;
        Check(Near(t.position, l.VirtualEye) && Near(t.rotation.LookForward, l.Forward) && Near(t.rotation.LookUp, l.Up),
              "Camera at the saloon virtual eye, aimed through the glass");
        Check(rearCam.nearClipPlane == l.Near && rearCam.fieldOfView == l.VerticalFov && rearCam.farClipPlane == 110 &&
              rearCam.aspect == (float)l.Width / l.Height && target.width == l.Width && target.height == l.Height,
              "Saloon lens planes and dimensions");
        Check(rearCam.projectionMatrix.Clip.x == l.CameraClipPlane.X && rearCam.projectionMatrix.Clip.w == l.CameraClipPlane.W,
              "Oblique clip at the saloon glass");
        Check(glass.sharedMaterial != mirrorFinish && !windows.enabled && !glass.forceRenderingOff &&
              RenderTexture.active == otherTarget, "Renderer state restored after capture");
        Advance(.03);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 1, "Throttled to 15 Hz");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; ++i)
        {
            Advance(.1);
            mirror.UpdateView(main, true, car.transform);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before && requests == 101, "Warm requests allocate nothing");
        Advance(.1);
        Check(mirror.UpdateView(main, false, car.transform) && glass.sharedMaterial == mirrorFinish && !target.IsCreated(),
              "Inactive (replay, chase, pause, swap): static glass and released backing");
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 102 && target.IsCreated(), "Back in the seat: fresh target and image");
        interrupt = true;
        Advance(.1);
        Check(mirror.UpdateView(main, true, car.transform) && !target.IsCreated() && glass.sharedMaterial == mirrorFinish,
              "Interrupted capture restores the static glass, then releases");
        mirror.GetComponent<CabinMirror>().isActiveAndEnabled = true;
        interrupt = false;
        fail = true;
        Advance(.1);
        Check(!mirror.UpdateView(main, true, car.transform) && glass.sharedMaterial == mirrorFinish && !target.IsCreated() &&
              RenderTexture.active == otherTarget, "Failed capture falls back to the static glass");
        Console.WriteLine($"PASS  {passed} checks: saloon lens, orientation, static fallback, seat lifecycle, off-screen, throttle, interruption, failure, zero warm allocations");
    }
}
