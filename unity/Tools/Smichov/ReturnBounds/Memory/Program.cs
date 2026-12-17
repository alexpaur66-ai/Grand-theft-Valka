// DistrictRoute memory and east-bound walk check for tasks 473–475.
// Compiles the production FootRoute, Walking and Simulation code of the
// checkout given by -p:Repo and reads its baked Ground.bytes.
using System;
using System.IO;
using System.Numerics;
using System.Reflection;
using PragueDrive;

static class Program
{
    static int failures;
    static void Check(bool ok, string what) { if (!ok) { failures++; Console.WriteLine("FAIL  " + what); } }
    const BindingFlags Any = BindingFlags.Instance | BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public;

    static long ArrayBytes(object route, out int arrays)
    {
        long total = 0; arrays = 0;
        foreach (var f in typeof(DistrictRoute).GetFields(Any))
        {
            if (f.IsStatic || !f.FieldType.IsArray) continue;
            var a = (Array)f.GetValue(route);
            if (a == null) continue;
            arrays++;
            var e = f.FieldType.GetElementType();
            int size = e == typeof(byte) ? 1 : e == typeof(Vector2) ? 8 : 4;
            total += (long)a.Length * size;
        }
        return total;
    }

    static int Field(object o, string name) => (int)typeof(DistrictRoute).GetField(name, Any).GetValue(o);

    static int Main()
    {
        int maxCells = (int)typeof(DistrictRoute).GetField("MaxCells", Any).GetRawConstantValue();
        float coarse = FootRoute.Spacing * 4;
        int width = (int)MathF.Ceiling((FreeDriveMap.East - FreeDriveMap.West) / coarse) + 1;
        int depth = (int)MathF.Ceiling((FreeDriveMap.North - FreeDriveMap.South) / coarse) + 1;
        long need = (long)width * depth;
        Console.WriteLine($"bound      west {FreeDriveMap.West} east {FreeDriveMap.East}; coarse spacing {coarse} m");
        Console.WriteLine($"cells      MaxCells {maxCells}; whole-district coarse grid {width} x {depth} = {need}; fits {need <= maxCells}");

        new DistrictRoute(); // JIT and type load outside the measurement
        long before = GC.GetAllocatedBytesForCurrentThread();
        var route = new DistrictRoute();
        long allocated = GC.GetAllocatedBytesForCurrentThread() - before;
        long arrays = ArrayBytes(route, out int arrayCount);
        long perCell = 0;
        foreach (var f in typeof(DistrictRoute).GetFields(Any))
            if (!f.IsStatic && f.FieldType.IsArray && f.GetValue(route) is Array a && a.Length == maxCells)
                perCell += f.FieldType.GetElementType() == typeof(byte) ? 1 : 4;
        Console.WriteLine($"memory     constructor allocates {allocated} B; {arrayCount} arrays hold {arrays} B; {perCell} B per cell -> {perCell * maxCells} B in cell arrays");

        var ground = new DistrictGround(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "Ground.bytes")));
        Console.WriteLine($"ground     {ground.Obstacles.Length} obstacles");
        var cases = new[] {
            ("inside old bound: Vrázova x 250 -> walker x 330", new Vector2(250f, -91.86f), new Vector2(330f, -80.74f)),
            ("across x 336: Vrázova x 300 -> walker on Svornosti x 350", new Vector2(300f, -84.88f), new Vector2(350.2f, -111.69f)),
        };
        foreach (var (name, carAt, start) in cases)
        {
            var car = new DriveModel();
            car.SetEnvironment(ground.Sample);
            car.SetObstacles(ground.Obstacles);
            car.Reset(carAt.X, carAt.Y, MathF.PI / 2);
            var walk = new WalkModel(ground);
            bool exited = walk.TryExit(car);
            if (!exited) { Console.WriteLine($"case       {name}: cannot leave the car at {carAt}"); continue; }
            walk.Arrive(car, start, 0);
            var groundAt = ground.Sample(start.X, start.Y);
            route.Plan(walk); // warm
            before = GC.GetAllocatedBytesForCurrentThread();
            var result = route.Plan(walk);
            long warm = GC.GetAllocatedBytesForCurrentThread() - before;
            Console.WriteLine($"case       {name}: walker at ({walk.X:F2}, {walk.Z:F2}); result {result}; points {route.Count}; " +
                              $"length {route.Length:F1} m; expanded {route.Expanded}; grid {Field(route, "width")} x {Field(route, "depth")}; " +
                              $"fine tried {route.FineTried}; warm allocation {warm} B");
            Check(warm == 0, name + " allocated on the warm path");
        }
        Console.WriteLine(failures == 0 ? "PASS  ReturnBounds memory" : $"FAIL  {failures} ReturnBounds memory checks");
        return failures == 0 ? 0 : 1;
    }
}
