using System;
using PragueDrive;

// Compiles the same C# file as the player. No Unity stubs.
static class Program
{
    static int Main()
    {
        Action[] tests = {
            FreeDriveBounds, FitCentresWholeMap, FitIsBoundedByTheTighterAxis, CornersAtFit, YInversion, RoundTripsAtManyAspects,
            ZoomKeepsPointerFixed, ZoomClampsToFitAndMax, ZoomAtCornerStaysClamped, DragMovesMapWithPointer, DragDirections,
            PanClampsToBounds, DragReversesAtClamp, CentreOnPlayer, CentreOnPlayerNearEdgeClamps, ResetRestoresFit, ResizeKeepsFitOrCentre,
            SameViewportKeepsDrag, OddViewportLetterboxes, WheelRoundTripRestoresFit,
            InvalidInputsIgnored, NoViewportRejects, BadBoundsThrow, NoAllocationsInSteadyState
        };
        int failed = 0;
        foreach (var test in tests)
        {
            try { test(); Console.WriteLine("PASS  " + test.Method.Name); }
            catch (Exception e) { ++failed; Console.Error.WriteLine("FAIL  " + test.Method.Name + "  " + e); }
        }
        Console.WriteLine($"{tests.Length - failed}/{tests.Length} map view checks passed");
        return failed == 0 ? 0 : 1;
    }

    static void Check(bool ok, string message) { if (!ok) throw new Exception(message); }
    static void Near(float actual, float wanted, float tol = .01f) =>
        Check(Math.Abs(actual - wanted) <= tol, $"Expected {wanted}, received {actual}");

    static MapCamera Make(float w = 800, float h = 600)
    {
        var c = MapCamera.ForFreeDriveMap();
        Check(c.SetViewport(w, h), "viewport");
        return c;
    }

    static void FreeDriveBounds()
    {
        var c = Make();
        Near(c.CentreX, (FreeDriveMap.West + FreeDriveMap.East) / 2);
        Near(c.CentreZ, (FreeDriveMap.South + FreeDriveMap.North) / 2);
    }

    static void FitCentresWholeMap()
    {
        var c = Make(768, 2352); // exactly the map size
        Near(c.PixelsPerMetre, 1, 1e-4f);
        Check(c.IsFitted, "fitted");
        Near(c.VisibleWest, FreeDriveMap.West); Near(c.VisibleNorth, FreeDriveMap.North);
    }

    static void FitIsBoundedByTheTighterAxis()
    {
        var c = Make(1000, 500); // map is tall: height limits
        Near(c.PixelsPerMetre, 500f / 2352, 1e-5f);
        Check(c.VisibleWest < FreeDriveMap.West && c.VisibleEast > FreeDriveMap.East, "side margins");
        Near(c.VisibleSouth, FreeDriveMap.South); Near(c.VisibleNorth, FreeDriveMap.North);
        c = Make(200, 3000); // width limits
        Near(c.PixelsPerMetre, 200f / 768, 1e-5f);
        Near(c.VisibleWest, FreeDriveMap.West); Near(c.VisibleEast, FreeDriveMap.East);
    }

    static void CornersAtFit()
    {
        var c = Make(768, 2352);
        float px, py;
        Check(c.WorldToScreen(FreeDriveMap.West, FreeDriveMap.North, out px, out py), "ok");
        Near(px, 0); Near(py, 0); // north-west is top-left
        c.WorldToScreen(FreeDriveMap.East, FreeDriveMap.South, out px, out py);
        Near(px, 768); Near(py, 2352); // south-east is bottom-right
        c.WorldToScreen(FreeDriveMap.East, FreeDriveMap.North, out px, out py);
        Near(px, 768); Near(py, 0);
        c.ScreenToWorld(0, 2352, out float x, out float z);
        Near(x, FreeDriveMap.West); Near(z, FreeDriveMap.South);
    }

    static void YInversion()
    {
        var c = Make();
        c.WorldToScreen(c.CentreX, c.CentreZ, out float cx, out float cy);
        Near(cx, 400); Near(cy, 300);
        c.WorldToScreen(c.CentreX, c.CentreZ + 100, out _, out float ny); // north of centre is higher on screen
        c.WorldToScreen(c.CentreX + 100, c.CentreZ, out float ex, out _); // east is right
        Check(ny < cy && ex > cx, "north up, east right");
        Near(cy - ny, 100 * c.PixelsPerMetre);
    }

    static void RoundTripsAtManyAspects()
    {
        var sizes = new[] { new[] { 800f, 600 }, new[] { 1920f, 1080 }, new[] { 300f, 3000 }, new[] { 3000f, 300 }, new[] { 1f, 1 }, new[] { 4096f, 4096 }, new[] { 640f, 480.5f } };
        foreach (var s in sizes)
        {
            var c = Make(s[0], s[1]);
            for (int i = 0; i < 4; ++i)
            {
                for (int k = 0; k <= 10; ++k)
                {
                    float x = FreeDriveMap.West + (FreeDriveMap.East - FreeDriveMap.West) * k / 10f;
                    float z = FreeDriveMap.South + (FreeDriveMap.North - FreeDriveMap.South) * k / 10f;
                    c.WorldToScreen(x, z, out float px, out float py);
                    c.ScreenToWorld(px, py, out float rx, out float rz);
                    float tol = .001f + .01f / c.PixelsPerMetre;
                    Near(rx, x, tol); Near(rz, z, tol);
                }
                c.ZoomAt(2, s[0] * .3f, s[1] * .6f);
            }
        }
    }

    static void ZoomKeepsPointerFixed()
    {
        var c = Make();
        c.ZoomAt(4, 400, 300); // zoom in first so edges do not clamp
        c.CenterOn(-50, -1000);
        float px = 250, py = 420;
        c.ScreenToWorld(px, py, out float x, out float z);
        Check(c.ZoomAt(1.5f, px, py), "zoom");
        c.WorldToScreen(x, z, out float qx, out float qy);
        Near(qx, px, .05f); Near(qy, py, .05f);
        Check(c.ZoomAt(1 / 1.5f, px, py), "zoom out");
        c.WorldToScreen(x, z, out qx, out qy);
        Near(qx, px, .05f); Near(qy, py, .05f);
        Check(c.ZoomStepsAt(2, px, py), "steps");
        c.WorldToScreen(x, z, out qx, out qy);
        Near(qx, px, .05f); Near(qy, py, .05f);
    }

    static void ZoomClampsToFitAndMax()
    {
        var c = Make();
        float fit = c.PixelsPerMetre;
        c.ZoomAt(0.01f, 10, 10);
        Near(c.PixelsPerMetre, fit, 1e-6f); Check(c.IsFitted, "stays fitted");
        c.ZoomAt(1e6f, 10, 10);
        Near(c.PixelsPerMetre, MapCamera.DefaultMaxPixelsPerMetre, 1e-5f);
        Check(!c.IsFitted, "not fitted when zoomed in");
        Check(c.SetMaxPixelsPerMetre(2), "max"); Near(c.PixelsPerMetre, 2, 1e-5f);
        Check(!c.SetMaxPixelsPerMetre(0) && !c.SetMaxPixelsPerMetre(float.NaN), "bad max");
        Near(c.MaxPixelsPerMetre, 2);
        Check(c.SetMaxPixelsPerMetre(fit / 2), "preferred maximum below fit");
        Check(c.ZoomAt(2, 10, 10) && c.IsFitted, "fit takes priority over the maximum");
        Near(c.PixelsPerMetre, fit, 1e-6f);
    }

    static void ZoomAtCornerStaysClamped()
    {
        var c = Make();
        c.ZoomAt(5, 0, 0);
        Check(c.VisibleWest >= FreeDriveMap.West - .01f && c.VisibleNorth <= FreeDriveMap.North + .01f, "inside");
        c.ZoomAt(5, 799, 599);
        Check(c.VisibleEast <= FreeDriveMap.East + .01f && c.VisibleSouth >= FreeDriveMap.South - .01f, "inside");
    }

    static void DragMovesMapWithPointer()
    {
        var c = Make();
        c.ZoomAt(6, 400, 300);
        c.ScreenToWorld(400, 300, out float gx, out float gz);
        Check(c.BeginDrag(400, 300) && c.IsDragging, "begin");
        Check(c.DragTo(450, 270), "drag");
        c.WorldToScreen(gx, gz, out float px, out float py);
        Near(px, 450, .05f); Near(py, 270, .05f); // grabbed point follows the pointer
        c.DragTo(300, 350);
        c.WorldToScreen(gx, gz, out px, out py);
        Near(px, 300, .05f); Near(py, 350, .05f);
        c.EndDrag();
        Check(!c.IsDragging && !c.DragTo(1, 1), "ended");
    }

    static void DragDirections()
    {
        var c = Make();
        c.ZoomAt(6, 400, 300);
        float x0 = c.CentreX, z0 = c.CentreZ;
        c.PanByPixels(60, 0); Check(c.CentreX < x0, "drag right shows more west");
        x0 = c.CentreX;
        c.PanByPixels(0, 60); Check(c.CentreZ > z0, "drag down shows more north");
        Near(c.CentreX, x0);
    }

    static void PanClampsToBounds()
    {
        var c = Make();
        c.ZoomAt(8, 400, 300);
        c.PanByPixels(1e7f, 1e7f);
        Near(c.VisibleWest, FreeDriveMap.West); Near(c.VisibleNorth, FreeDriveMap.North);
        c.PanByPixels(-1e7f, -1e7f);
        Near(c.VisibleEast, FreeDriveMap.East); Near(c.VisibleSouth, FreeDriveMap.South);
        c.CenterOn(1e9f, -1e9f);
        Near(c.VisibleEast, FreeDriveMap.East); Near(c.VisibleSouth, FreeDriveMap.South);
        // at fit the wide axis cannot move
        c.Reset();
        float x0 = c.CentreX; c.PanByPixels(100, 0); Near(c.CentreX, x0);
    }

    static void DragReversesAtClamp()
    {
        var c = Make();
        c.CenterOnPlayer(FreeDriveMap.West, -1000, 2);
        c.BeginDrag(400, 300);
        c.DragTo(470, 300);
        Near(c.VisibleWest, FreeDriveMap.West);
        c.DragTo(468, 300);
        Near(c.VisibleWest, FreeDriveMap.West + 1);
    }

    static void CentreOnPlayer()
    {
        var c = Make();
        Check(c.CenterOnPlayer(-100, -900, 1.5f), "centre");
        Near(c.PixelsPerMetre, 1.5f); Near(c.CentreX, -100); Near(c.CentreZ, -900);
        c.WorldToScreen(-100, -900, out float px, out float py);
        Near(px, 400); Near(py, 300);
        Check(c.CenterOnPlayer(-90, -800), "keep scale");
        Near(c.PixelsPerMetre, 1.5f);
    }

    static void CentreOnPlayerNearEdgeClamps()
    {
        var c = Make();
        c.CenterOnPlayer(FreeDriveMap.East, FreeDriveMap.South, 2);
        Near(c.VisibleEast, FreeDriveMap.East); Near(c.VisibleSouth, FreeDriveMap.South);
        c.WorldToScreen(FreeDriveMap.East, FreeDriveMap.South, out float px, out float py);
        Near(px, 800); Near(py, 600); // the player sits in the corner, still visible
    }

    static void ResetRestoresFit()
    {
        var c = Make();
        float fit = c.PixelsPerMetre, x = c.CentreX, z = c.CentreZ;
        c.ZoomAt(5, 100, 100); c.BeginDrag(1, 1); c.PanByPixels(30, 30);
        c.Reset();
        Near(c.PixelsPerMetre, fit, 1e-6f); Near(c.CentreX, x); Near(c.CentreZ, z);
        Check(c.IsFitted && !c.IsDragging, "reset state");
    }

    static void ResizeKeepsFitOrCentre()
    {
        var c = Make();
        c.SetViewport(400, 1200);
        Check(c.IsFitted, "stays fitted"); Near(c.PixelsPerMetre, Math.Min(400f / 768, 1200f / 2352), 1e-5f);
        c.CenterOnPlayer(-100, -900, 1);
        c.SetViewport(600, 768);
        Near(c.PixelsPerMetre, 1, 1e-5f); Near(c.CentreX, -100); Near(c.CentreZ, -900);
        c.SetViewport(900, 3000); // map minimum rises above the current scale: refit
        Check(c.IsFitted && c.MinPixelsPerMetre > 1, "larger minimum scale refits");
        Near(c.PixelsPerMetre, c.MinPixelsPerMetre, 1e-6f);
        Near(c.CentreX, (FreeDriveMap.West + FreeDriveMap.East) * .5f);
        Near(c.CentreZ, (FreeDriveMap.South + FreeDriveMap.North) * .5f);
    }

    static void SameViewportKeepsDrag()
    {
        var c = Make();
        Check(c.BeginDrag(400, 300), "begin at fit");
        Check(c.SetViewport(800, 600) && c.IsDragging, "same viewport keeps drag active");
        Check(c.DragTo(420, 320), "drag continues at fit");
        Check(c.SetViewport(801, 601) && !c.IsDragging, "resizing ends the drag");
    }

    static void OddViewportLetterboxes()
    {
        var c = Make(801, 601);
        c.WorldToScreen(FreeDriveMap.West, FreeDriveMap.North, out float left, out float top);
        c.WorldToScreen(FreeDriveMap.East, FreeDriveMap.South, out float right, out float bottom);
        float atlasWidth = 601f * 768 / 2352;
        Near(left, (801 - atlasWidth) * .5f, .001f);
        Near(right - left, atlasWidth, .001f);
        Near(801 - right, left, .001f);
        Near(top, 0, .001f);
        Near(bottom, 601, .001f);
        c.ScreenToWorld(left, bottom, out float west, out float south);
        Near(west, FreeDriveMap.West, .001f);
        Near(south, FreeDriveMap.South, .001f);
    }

    static void WheelRoundTripRestoresFit()
    {
        var c = Make(801, 601);
        float fit = c.MinPixelsPerMetre;
        c.ZoomStepsAt(1, 150, 95);
        Check(!c.IsFitted, "one step enters the browse view");
        c.ZoomStepsAt(-1, 150, 95);
        Check(c.IsFitted && c.PixelsPerMetre == fit, "opposite steps restore fit exactly");
        Near(c.CentreX, (FreeDriveMap.West + FreeDriveMap.East) * .5f);
        Near(c.CentreZ, (FreeDriveMap.South + FreeDriveMap.North) * .5f);
    }

    static void InvalidInputsIgnored()
    {
        var c = Make();
        c.ZoomAt(3, 100, 100);
        float s = c.PixelsPerMetre, x = c.CentreX, z = c.CentreZ;
        float nan = float.NaN, inf = float.PositiveInfinity;
        Check(!c.SetViewport(0, 100) && !c.SetViewport(100, 0) && !c.SetViewport(nan, 100) && !c.SetViewport(100, inf) && !c.SetViewport(-5, 100), "viewport");
        Check(!c.ZoomAt(nan, 1, 1) && !c.ZoomAt(inf, 1, 1) && !c.ZoomAt(0, 1, 1) && !c.ZoomAt(-2, 1, 1) && !c.ZoomAt(2, nan, 1) && !c.ZoomAt(2, 1, -inf), "zoom");
        Check(!c.ZoomStepsAt(nan, 1, 1) && !c.ZoomStepsAt(1000, 1, 1), "steps");
        Check(!c.PanByPixels(nan, 0) && !c.PanByPixels(0, inf), "pan");
        Check(!c.BeginDrag(nan, 0), "begin drag");
        c.BeginDrag(5, 5);
        Check(!c.DragTo(inf, 0), "drag");
        Check(!c.CenterOn(nan, 0) && !c.CenterOn(0, inf) && !c.CenterOnPlayer(0, 0, -1) && !c.CenterOnPlayer(0, 0, nan), "centre");
        Check(!c.WorldToScreen(nan, 0, out float px, out float py) && px == 0 && py == 0, "w2s");
        Check(!c.ScreenToWorld(0, inf, out float wx, out float wz) && wx == 0 && wz == 0, "s2w");
        Near(c.PixelsPerMetre, s, 1e-7f); Near(c.CentreX, x, 1e-4f); Near(c.CentreZ, z, 1e-4f);
        Check(float.IsFinite(c.PixelsPerMetre) && float.IsFinite(c.CentreX) && float.IsFinite(c.CentreZ), "finite");
    }

    static void NoViewportRejects()
    {
        var c = MapCamera.ForFreeDriveMap();
        Check(!c.HasViewport && c.MinPixelsPerMetre == 0, "no viewport");
        Check(!c.ZoomAt(2, 1, 1) && !c.PanByPixels(1, 1) && !c.CenterOn(0, 0) && !c.CenterOnPlayer(0, 0) && !c.BeginDrag(0, 0), "mutators");
        Check(!c.WorldToScreen(0, 0, out _, out _) && !c.ScreenToWorld(0, 0, out _, out _), "transforms");
        c.Fit(); // harmless
        Check(c.SetViewport(100, 100) && c.IsFitted, "later viewport");
    }

    static void BadBoundsThrow()
    {
        void Throws(Action a) { try { a(); } catch (ArgumentException) { return; } throw new Exception("expected ArgumentException"); }
        Throws(() => new MapCamera(1, 1, 0, 1));
        Throws(() => new MapCamera(0, 1, 2, 1));
        Throws(() => new MapCamera(float.NaN, 1, 0, 1));
        Throws(() => new MapCamera(0, float.PositiveInfinity, 0, 1));
        var small = new MapCamera(0, 10, 0, 10); small.SetViewport(100, 100);
        Near(small.PixelsPerMetre, 10, 1e-5f);
    }

    static void NoAllocationsInSteadyState()
    {
        var c = Make();
        float sink = 0;
        for (int i = 0; i < 100; ++i) Step(c, i, ref sink); // warm up the JIT
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < 20000; ++i) Step(c, i, ref sink);
        long used = GC.GetAllocatedBytesForCurrentThread() - before;
        Check(used == 0, $"allocated {used} bytes (sink {sink})");
    }

    static void Step(MapCamera c, int i, ref float sink)
    {
        float t = i * .37f;
        c.ZoomAt(i % 2 == 0 ? 1.1f : 0.9f, 400 + (i % 50), 300);
        c.BeginDrag(10, 10); c.DragTo(10 + i % 20, 12); c.EndDrag();
        c.PanByPixels(3, -2);
        c.CenterOnPlayer(-100 + i % 200, -500 - i % 700);
        c.WorldToScreen(t % 300, -t % 2000, out float px, out float py);
        c.ScreenToWorld(px, py, out float x, out float z);
        sink += x + z;
        if (i % 1000 == 999) c.Reset();
    }
}
