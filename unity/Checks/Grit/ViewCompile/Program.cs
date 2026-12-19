using System;
using System.IO;
using System.Linq;
using PragueDrive;
using UnityEngine;

// Builds the view against the stub, toggles it and disposes it.
internal static class Program
{
    static int Main()
    {
        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        var parent = new GameObject("World").transform;
        var view = new GritView(parent, ground, new Shader());
        if (!view.Visible) throw new Exception("Layer should start visible");
        view.Visible = false;
        if (view.Visible) throw new Exception("Visible = false did not hide the layer");
        view.Visible = true;
        view.SetDecalLight(.5f);
        view.Dispose();
        view.Dispose();
        Console.WriteLine($"PASS GritView compiles against the UnityEngine stub: {view.Placement.GroundCount} ground, {view.Placement.BinCount} bins, {view.Placement.WallCount} wall pieces.");
        return 0;
    }
}
