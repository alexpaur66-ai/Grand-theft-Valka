using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// The road baker writes the exact rendered surface triangles and walls.
    /// Each wheel gets the height at its own patch, including on an incline.
    /// The query has no heap allocations and never follows a prescribed lane.
    /// </summary>
    public sealed class DistrictGround
    {
        const float CellSize = 10f;
        readonly List<Triangle> triangles = new List<Triangle>();
        readonly Dictionary<long,List<int>> grid = new Dictionary<long,List<int>>();
        public DriveObstacle[] Obstacles { get; }
        public int TriangleCount => triangles.Count;

        static long Key(int x, int z) => ((long)x << 32) | unchecked((uint)z * 0x9e3779b9u);
        static int Cell(float p) => (int)Floor(p / CellSize);

        // Camera clearances and walking surfaces use the same XZ boxes as
        // PG01, with a final column identifying the vertical measurement.
        internal static (DriveObstacle, float)[] ReadRegions(string text, string field)
        {
            using var input = new StringReader(text);
            if (input.ReadLine()?.TrimStart('\ufeff') != "x,z,halfWidth,halfLength,yaw," + field)
                throw new InvalidDataException($"Expected {field} regions.");
            var result = new List<(DriveObstacle, float)>();
            string line;
            var v = new float[6];
            while ((line = input.ReadLine()) != null)
            {
                var fields = line.Split(',');
                if (fields.Length != v.Length) throw new InvalidDataException("Expected six region fields.");
                for (int i = 0; i < fields.Length; ++i)
                    if (!float.TryParse(fields[i], NumberStyles.Float, CultureInfo.InvariantCulture, out v[i]) ||
                        !(Abs(v[i]) <= 10000))
                        throw new InvalidDataException("Invalid region coordinate.");
                if (v[2] <= 0 || v[3] <= 0)
                    throw new InvalidDataException("Invalid region.");
                result.Add((new DriveObstacle(v[0], v[1], v[2], v[3], v[4]), v[5]));
            }
            if (result.Count == 0) throw new InvalidDataException($"Empty {field} regions.");
            return result.ToArray();
        }

        public DistrictGround(byte[] data)
        {
            using var input = new MemoryStream(data, false);
            using var unpack = new GZipStream(input, CompressionMode.Decompress);
            using var reader = new BinaryReader(new BufferedStream(unpack, 65536));
            if (reader.ReadUInt32() != 0x31304750) throw new InvalidDataException("Expected PG01 ground.");
            int groups = reader.ReadInt32(), count = reader.ReadInt32();
            if (groups < 1 || groups > 8192 || count < 0 || count > 100000)
                throw new InvalidDataException("Invalid ground inventory.");
            for (int i = 0; i < groups; ++i)
            {
                var kind = (DriveSurfaceKind)reader.ReadByte();
                int n = reader.ReadInt32();
                if (kind > DriveSurfaceKind.Gravel || n < 1 || n > 1000000 - triangles.Count)
                    throw new InvalidDataException("Invalid surface layer.");
                for (int j = 0; j < n; ++j)
                {
                    float x0 = Value(reader), y0 = Value(reader), z0 = Value(reader);
                    float x1 = Value(reader), y1 = Value(reader), z1 = Value(reader);
                    float x2 = Value(reader), y2 = Value(reader), z2 = Value(reader);
                    var t = new Triangle(kind,x0,y0,z0,x1,y1,z1,x2,y2,z2);
                    if (Abs(t.Area) < 1e-8f) continue;
                    int xlo = Cell(Min(x0,Min(x1,x2))), xhi = Cell(Max(x0,Max(x1,x2)));
                    int zlo = Cell(Min(z0,Min(z1,z2))), zhi = Cell(Max(z0,Max(z1,z2)));
                    if (xhi-xlo>4 || zhi-zlo>4) throw new InvalidDataException("Unsplit ground triangle.");
                    for (int x = xlo; x <= xhi; ++x)
                    for (int z = zlo; z <= zhi; ++z)
                    {
                        long key = Key(x,z);
                        if (!grid.TryGetValue(key, out var zone))
                            grid.Add(key, zone = new List<int>(12));
                        zone.Add(triangles.Count);
                    }
                    triangles.Add(t);
                }
            }
            if (triangles.Count == 0) throw new InvalidDataException("No surface triangles.");
            Obstacles = new DriveObstacle[count];
            for (int i = 0; i < count; ++i)
            {
                float x = Value(reader), z = Value(reader), a = Value(reader), b = Value(reader);
                if (a <= 0 || b <= 0 || a > 250 || b > 250)
                    throw new InvalidDataException("Invalid obstacle.");
                Obstacles[i] = new DriveObstacle(x,z,a,b,Value(reader));
            }
            if (reader.BaseStream.ReadByte() != -1) throw new InvalidDataException("Unexpected ground data.");
        }

        static float Value(BinaryReader reader)
        {
            float x = reader.ReadSingle();
            if (!(Abs(x) <= 10000)) throw new InvalidDataException("Invalid geographic value.");
            return x;
        }

        public bool Contains(float x, float z) => grid.ContainsKey(Key(Cell(x),Cell(z)));

        public DriveSurface Sample(float x, float z)
        {
            TrySample(x, z, out var surface);
            return surface;
        }

        // Parking needs real triangle coverage. The live sampler still gives
        // a continuous height through the tiny gaps between baked faces.
        internal bool TrySample(float x, float z, out DriveSurface result)
        {
            if (!grid.TryGetValue(Key(Cell(x),Cell(z)), out var cell))
            {
                result = new DriveSurface(0,DriveSurfaceKind.Grass);
                return false;
            }
            // Millimetre rounding at polygon seams may leave a subpixel gap.
            // In that case the closest face gives a continuous height.
            float best = float.NegativeInfinity;
            result = default;
            for (int i = 0; i < cell.Count; ++i)
            {
                var t = triangles[cell[i]];
                float dx = x-t.X, dz = z-t.Z;
                float u = (dx*t.Bz - dz*t.Bx) / t.Area;
                float v = (dz*t.Ax - dx*t.Az) / t.Area;
                float edge = Min(1-u-v, Min(u,v));
                if (edge < best) continue;
                result = new DriveSurface(t.Y + t.Ay*u + t.By*v, t.Surface);
                if (edge >= -.00002f) return true;
                best = edge;
            }
            return false;
        }

        readonly struct Triangle
        {
            public readonly DriveSurfaceKind Surface;
            public readonly float X,Y,Z,Ax,Ay,Az,Bx,By,Bz,Area;
            public Triangle(DriveSurfaceKind kind, float x,float y,float z,
                            float x1,float y1,float z1, float x2,float y2,float z2)
            {
                Surface=kind;
                X=x; Y=y; Z=z;
                Ax=x1-x; Ay=y1-y; Az=z1-z;
                Bx=x2-x; By=y2-y; Bz=z2-z;
                Area=Ax*Bz-Az*Bx;
            }
        }
    }
}
