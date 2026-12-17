using System;
using System.Collections.Generic;
using PragueDrive;
using UnityEngine;
using UnityEngine.Rendering;
using Shape = PragueDrive.ReverseMirrorShape;

// Drives the patched CabinMirror and CrossoverRearMirror through the URP stand-in.
// Run after hooks.diff: dotnet run -c Release --project unity/Tools/Cabin/ReverseView/fixture
static class Program
{
    static int failures;
    static void Check(bool ok, string what)
    {
        if (ok) return;
        failures++;
        Console.WriteLine("FAIL " + what);
    }

    static GameObject Child(GameObject parent, string name)
    {
        var child = new GameObject(name);
        child.transform.SetParent(parent.transform, false);
        return child;
    }

    static bool Near(Vector3 a, System.Numerics.Vector3 b) =>
        Math.Abs(a.x - b.X) < 1e-6f && Math.Abs(a.y - b.Y) < 1e-6f && Math.Abs(a.z - b.Z) < 1e-6f;

    static int Main()
    {
        // A crossover as MeshLibrary and CrossoverCabin leave it: body/cabin/{ebonite,alloy}.
        var car = new GameObject("crossover");
        var body = Child(car, "body");
        var paint = Child(body, "Paint").AddComponent<MeshRenderer>();
        var cabin = Child(body, "cabin");
        var ebonite = Child(cabin, "ebonite").AddComponent<MeshRenderer>();
        var alloy = Child(cabin, "alloy").AddComponent<MeshRenderer>();
        ebonite.sharedMaterial = new Material(new Shader()) { name = "ebonite" };
        alloy.sharedMaterial = new Material(new Shader()) { name = "alloy" };
        var street = Child(new GameObject("street"), "wall").AddComponent<MeshRenderer>();

        var mirror = new CrossoverRearMirror(cabin.transform);
        var glass = cabin.transform.Find("rearMirror/glass").GetComponent<MeshRenderer>();
        var housing = cabin.transform.Find("rearMirror/housing").GetComponent<MeshRenderer>();
        var glassMesh = cabin.transform.Find("rearMirror/glass").GetComponent<MeshFilter>().sharedMesh;
        Check(glass.sharedMaterial == alloy.sharedMaterial, "fallback glass uses the cockpit alloy");
        Check(housing.sharedMaterial == ebonite.sharedMaterial, "housing uses the cockpit ebonite");
        Check(glassMesh.Triangles.Length == Shape.Glass().Indices.Count && glassMesh.Uploaded, "glass mesh built and uploaded");
        Check(housing.shadowCastingMode == ShadowCastingMode.Off, "mirror casts no shadow");

        var main = new GameObject("Main camera").AddComponent<Camera>();
        main.cullingMask = 27;
        RenderTexture.active = new RenderTexture(4, 4, 16, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
        int requests = 0;
        Camera lens = null;
        RenderPipeline.OnRender = (rear, request) =>
        {
            requests++;
            lens = rear;
            Check(paint.forceRenderingOff && glass.forceRenderingOff && housing.forceRenderingOff &&
                  ebonite.forceRenderingOff, "crossover and its mirror hidden from the rear image");
            Check(!street.forceRenderingOff, "street stays visible");
            rear.targetTexture = request.destination;
        };

        // Off: nothing is created, nothing renders.
        Check(mirror.Update(main, false, car.transform) && requests == 0, "idle mirror renders nothing");
        // On: one request, lens at the reflected eye, glass shows the live image.
        Time.frameCount = 1; Time.unscaledTimeAsDouble = 1;
        Check(mirror.Update(main, true, car.transform), "live mirror reports success");
        Check(requests == 1, "one render request");
        var t = lens.transform;
        Check(Near(t.position, Shape.VirtualEye), "lens at the virtual eye");
        Shape.LensBasis(out var f, out _, out var up);
        Check(Near(t.rotation.LookForward, f) && Near(t.rotation.LookUp, up), "lens looks through the glass");
        Check(Math.Abs(lens.nearClipPlane - Shape.Near) < 1e-6f && lens.farClipPlane == 110, "lens planes");
        float aspect = (float)Shape.Width / Shape.Height;
        Check(Math.Abs(lens.aspect - aspect) < 1e-6f, "image aspect");
        Check(Math.Abs(lens.fieldOfView - Camera.HorizontalToVerticalFieldOfView(Shape.HorizontalFov, aspect)) < 1e-5f, "field of view");
        Check(lens.cullingMask == 27, "main camera layers");
        Check(glass.sharedMaterial != alloy.sharedMaterial, "glass shows the live image");
        Check(!paint.forceRenderingOff && !glass.forceRenderingOff, "crossover restored after the capture");
        // Throttled to 15 Hz like the GT.
        Time.frameCount = 2; Time.unscaledTimeAsDouble = 1.03;
        mirror.Update(main, true, car.transform);
        Check(requests == 1, "throttled between captures");
        Time.frameCount = 3; Time.unscaledTimeAsDouble = 1.08;
        mirror.Update(main, true, car.transform);
        Check(requests == 2, "next capture after 1/15 s");
        // Leaving the seat restores the alloy fallback.
        Time.frameCount = 4;
        Check(mirror.Update(main, false, car.transform), "switch off");
        Check(glass.sharedMaterial == alloy.sharedMaterial && requests == 2, "fallback restored, no render");
        // A failed request falls back for good and reports it once.
        RenderPipeline.OnRender = (rear, request) => throw new InvalidOperationException("injected");
        Time.frameCount = 5; Time.unscaledTimeAsDouble = 2;
        Check(!mirror.Update(main, true, car.transform), "failure reported");
        Check(glass.sharedMaterial == alloy.sharedMaterial, "fallback after failure");
        Check(!paint.forceRenderingOff, "crossover restored after a failed capture");

        // The GT's mirror keeps today's lens when not configured.
        var gt = new GameObject("gt");
        var cockpit = Child(gt, "cockpit");
        var chrome = Child(Child(cockpit, "rearGlass"), "chrome").AddComponent<MeshRenderer>();
        chrome.sharedMaterial = new Material(new Shader());
        var gtMirror = cockpit.AddComponent<CabinMirror>();
        Camera gtLens = null;
        RenderPipeline.OnRender = (rear, request) => { gtLens = rear; rear.targetTexture = request.destination; };
        Time.frameCount = 6; Time.unscaledTimeAsDouble = 3;
        gtMirror.UpdateGlass(main, true, gt.transform);
        Check(gtLens != null && gtLens.nearClipPlane == .08f && Math.Abs(gtLens.aspect - 384f / 102) < 1e-6f &&
              Math.Abs(gtLens.fieldOfView - Camera.HorizontalToVerticalFieldOfView(68f, 384f / 102)) < 1e-6f &&
              Near(gtLens.transform.position, new System.Numerics.Vector3(-.057f, 1.222f, .334f)), "GT lens unchanged");

        Console.WriteLine(failures == 0 ? "ReverseView fixture: all checks passed" : $"{failures} failures");
        return failures == 0 ? 0 : 1;
    }
}
