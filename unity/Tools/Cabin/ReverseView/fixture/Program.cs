using System;
using System.Reflection;
using PragueDrive;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Shape = PragueDrive.ReverseMirrorShape;

static class Program
{
    static void Check(bool ok, string description)
    {
        if (!ok) throw new InvalidOperationException(description);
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

    static void Main()
    {
        var car = new GameObject("crossover");
        var body = Child(car, "body");
        var cabin = Child(body, "cabin");
        var paint = Child(body, "Paint").AddComponent<MeshRenderer>();
        var windows = Child(body, "Glass").AddComponent<MeshRenderer>();
        var ebonite = Child(cabin, "ebonite").AddComponent<MeshRenderer>();
        var alloy = Child(cabin, "alloy").AddComponent<MeshRenderer>();
        var wall = new GameObject("street wall").AddComponent<MeshRenderer>();
        var wetPane = Child(body, "wet screen").AddComponent<MeshRenderer>();
        ebonite.sharedMaterial = new Material(new Shader());
        alloy.sharedMaterial = new Material(new Shader());
        windows.enabled = false;
        Check(!CrossoverRearMirror.Attach(Child(body, "old cabin").transform, windows), "Missing trim disables only the mirror");
        var mirror = CrossoverRearMirror.Attach(cabin.transform, windows);
        var glass = mirror.transform.Find("glass").GetComponent<MeshRenderer>();
        var housing = mirror.transform.Find("housing").GetComponent<MeshRenderer>();
        var mesh = mirror.transform.Find("glass").GetComponent<MeshFilter>().sharedMesh;
        var shell = housing.GetComponent<MeshFilter>().sharedMesh;
        Check(glass.sharedMaterial == alloy.sharedMaterial && housing.sharedMaterial == ebonite.sharedMaterial &&
              mesh.Triangles.Length == 96 * 3 && mesh.Uploaded && mesh.colors32[0].r > 100 && shell.colors32[0].r < 50 &&
              housing.shadowCastingMode == ShadowCastingMode.Off && glass.shadowCastingMode == ShadowCastingMode.Off,
              "Mirror geometry, static finishes and shadow flags");

        var main = new GameObject("Main camera").AddComponent<Camera>();
        main.cullingMask = 27;
        var otherTarget = new RenderTexture(4, 4, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        RenderTexture.active = otherTarget;
        int requests = 0;
        bool fail = false, interrupt = false;
        Camera lens = null;
        RenderTexture target = null;
        RenderPipeline.OnRender = (rear, request) =>
        {
            ++requests;
            lens = rear;
            target = request.destination;
            Check(windows.enabled && glass.forceRenderingOff && housing.forceRenderingOff,
                  "Rear tint is visible and the mirror excludes itself");
            Check(!paint.forceRenderingOff && !ebonite.forceRenderingOff && !wall.forceRenderingOff &&
                  wetPane.enabled && !wetPane.forceRenderingOff, "Capture changed the cabin, external rain or city");
            mirror.UpdateView(main, true, car.transform);
            rear.targetTexture = request.destination;
            RenderTexture.active = request.destination;
            if (interrupt)
            {
                var live = mirror.GetComponent<CabinMirror>();
                live.isActiveAndEnabled = false;
                typeof(CabinMirror).GetMethod("OnDisable", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(live, null);
                Check(target.IsCreated(), "The target was released inside a synchronous capture");
            }
            if (fail) throw new InvalidOperationException("injected render request failure");
        };

        Check(mirror.UpdateView(main, false, car.transform) && requests == 0 && !mirror.GetComponent<CabinMirror>(),
              "The static mirror needs no camera component");
        GeometryUtility.OnScreen = false;
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 0 && !mirror.transform.Find("Rear camera"), "An off-screen mirror never allocates a target");
        GeometryUtility.OnScreen = true;
        main.targetTexture = otherTarget;
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 0, "Existing target cameras must skip the mirror");
        main.targetTexture = null;
        Advance(.1);
        Check(mirror.UpdateView(main, true, car.transform) && requests == 1, "One rear request, including nested calls");
        var t = lens.transform;
        Shape.LensBasis(out var forward, out _, out var up);
        Check(Near(t.position, Shape.VirtualEye) && Near(t.rotation.LookForward, forward) && Near(t.rotation.LookUp, up),
              "Lens at the virtual eye and aimed through the mirror");
        float aspect = (float)Shape.Width / Shape.Height;
        Check(lens.nearClipPlane == Shape.Near && lens.farClipPlane == 110 &&
              lens.fieldOfView == Shape.VerticalFov && lens.aspect == aspect &&
              target.width == Shape.Width && target.height == Shape.Height, "Lens planes and dimensions");
        Check(lens.projectionMatrix.Clip.z == Shape.CameraClipPlane.Z &&
              lens.projectionMatrix.Clip.w == Shape.CameraClipPlane.W, "Mirror clip plane applied to the camera");
        var options = lens.GetComponent<UniversalAdditionalCameraData>();
        Check(lens.cullingMask == main.cullingMask && !lens.enabled && !lens.allowHDR && !lens.allowMSAA &&
              !options.renderShadows && !options.renderPostProcessing && lens.targetTexture == null,
              "The pass uses the active camera layers and skips extra render effects");
        Check(glass.sharedMaterial != alloy.sharedMaterial && !windows.enabled && !glass.forceRenderingOff &&
              RenderTexture.active == otherTarget, "The main renderer state was restored");

        Advance(.03);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 1, "Throttled between captures");
        Advance(.05);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 2, "The next capture follows the interval");
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 100; ++i)
        {
            Advance(.1);
            mirror.UpdateView(main, true, car.transform);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == before && requests == 102, "Warm mirror requests allocate nothing");

        // A jump between captures cannot leave the old street on the glass.
        t.position = new Vector3(17, 0, 20);
        mirror.transform.position = new Vector3(17, 0, 20);
        Advance(.01);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 102 && glass.sharedMaterial == alloy.sharedMaterial, "Throttling left a stale location on the glass");
        main.cullingMask = 2;
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 102, "A culled glass layer started a rear capture");
        main.cullingMask = 27;
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 103 && target.IsCreated(), "The mirror refreshes on returning to view");

        Advance(.1);
        Check(mirror.UpdateView(main, false, car.transform) && glass.sharedMaterial == alloy.sharedMaterial &&
              !target.IsCreated() && requests == 103, "Replay, chase, pause or swap returns to alloy and releases backing");
        Advance(.1);
        mirror.UpdateView(main, true, car.transform);
        Check(requests == 104 && target.IsCreated(), "Returning to the seat recreates the target with a fresh image");

        interrupt = true;
        Advance(.1);
        Check(mirror.UpdateView(main, true, car.transform) && requests == 105 && !target.IsCreated() &&
              glass.sharedMaterial == alloy.sharedMaterial, "Capture interruption releases only after restore");
        mirror.GetComponent<CabinMirror>().isActiveAndEnabled = true;
        interrupt = false;

        housing.forceRenderingOff = true;
        fail = true;
        Advance(.1);
        Check(!mirror.UpdateView(main, true, car.transform) && glass.sharedMaterial == alloy.sharedMaterial,
              "A failed capture falls back to alloy");
        Check(!windows.enabled && housing.forceRenderingOff && !glass.forceRenderingOff &&
              !target.IsCreated() && RenderTexture.active == otherTarget && !wall.forceRenderingOff,
              "Failure preserves existing renderer flags, target and unrelated scene objects");
        Console.WriteLine("PASS  Crossover lens, clip, shadows, seat lifecycle, off-screen, bounded requests, restore and allocations");
    }
}
