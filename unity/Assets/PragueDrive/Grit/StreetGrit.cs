using System;
using System.Collections.Generic;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// What the grit layer can put down. Decals lie flat a few millimetres above the pavement,
    /// litter and bins are small solid meshes, wall pieces are quads on building faces.
    /// </summary>
    internal enum GritKind : byte
    {
        // Flat ground decals (drawn alpha-blended, no shadows).
        Stain, Gum, Spill, Wet, Butts, Dust, Flyer,
        // Solid litter and dumped items on the ground.
        Can, Cup, TakeawayBox, Paper, Bag, Bottle, Mattress, CardboardBox,
        Bin,
        // Wall pieces with a hard (cutout) edge, then the two soft ones (blended).
        Tag, Bubble, Piece, Poster, TornPoster, Sticker, WallStain, Drip
    }

    /// <summary>
    /// One thing in the layer. Ground pieces: <see cref="Position"/> is the centre on the
    /// ground (Y is the ground height there; heaped bags sit higher), Size is the footprint
    /// (X across, Y along the forward axis). Bins: Size is (radius, height). Wall pieces:
    /// Position is the centre of the quad 2 cm off the face, Size is (width, height) and
    /// <see cref="Normal"/> points out of the wall. Yaw is clockwise from +Z, like
    /// <see cref="DriveObstacle"/>: forward = (sin, 0, cos), right = (cos, 0, -sin). A wall
    /// piece's forward is the way a viewer faces to look at it. <see cref="Base"/> is the
    /// ground height at the foot of the piece.
    /// </summary>
    internal readonly struct GritPiece
    {
        internal readonly GritKind Kind;
        internal readonly byte Variant;
        internal readonly Vector3 Position;
        internal readonly float Yaw;
        internal readonly Vector2 Size;
        internal readonly Vector3 Normal;
        internal readonly float Base;

        internal GritPiece(GritKind kind, int variant, Vector3 position, float yaw, Vector2 size, Vector3 normal, float baseY)
        {
            Kind = kind; Variant = (byte)variant; Position = position; Yaw = yaw;
            Size = size; Normal = normal; Base = baseY;
        }
    }

    /// <summary>
    /// Deterministic placement of pavement grime, litter, overflowing bins, graffiti and
    /// posters around Anděl. Pure logic over <see cref="DistrictGround"/>; the Unity side
    /// is <see cref="GritView"/>. Everything is visual only: nothing here is collision.
    ///
    /// Why it looks like a street rather than confetti: things are drawn from weighted pools
    /// (kerbs and crossings, wall bases and corners, furniture, open pavement) and then
    /// clustered, and every piece is validated against the real ground and obstacle boxes.
    /// </summary>
    internal sealed class StreetGrit
    {
        // Anděl, game metres (+X east, +Z north).
        internal const float CenterX = -30f, CenterZ = -8f;
        internal const float FullRadius = 110f, FadeRadius = 240f;
        // Budgets for what is built (and drawn).
        internal const int MaxGround = 2500, MaxBins = 40, MaxWall = 160;
        // How many of each kind to try for at full density; pools weigh them by Intensity.
        const int TargetBins = 38, TargetNooks = 20, TargetWallClusters = 48;
        const int TargetStains = 420, TargetGumClusters = 45, TargetSpills = 120, TargetWet = 220;
        const int TargetButtClusters = 70, TargetDust = 170, TargetKerbLitter = 105;
        const int TargetWallLitter = 110, TargetOpenLitter = 70, TargetFlyers = 60;
        // Pieces may sit on pavement only when near a street (building interiors read as
        // Sidewalk, as walls are thin boxes): an Asphalt/Cobble sample within this range with
        // a straight, wall-free line to it. Interiors a wall away from the street fail.
        internal const float StreetReach = 6f;
        const float GridStep = 1.25f, ObstacleCell = 8f, RegionHalf = FadeRadius + 30f;
        const float DecalLift = .006f;

        internal GritPiece[] Ground { get; private set; }
        internal GritPiece[] Bins { get; private set; }
        internal GritPiece[] Walls { get; private set; }
        internal int GroundCount => Ground.Length;
        internal int BinCount => Bins.Length;
        internal int WallCount => Walls.Length;
        internal static float GroundLift => DecalLift;

        internal static bool IsDecal(GritKind k) => k <= GritKind.Flyer;
        internal static bool IsWall(GritKind k) => k >= GritKind.Tag;
        internal static bool IsSoftWall(GritKind k) => k >= GritKind.WallStain;

        /// <summary>1 within 110 m of Anděl, a smooth fade to 0 at 240 m, 0 beyond.</summary>
        internal static float Intensity(float x, float z)
        {
            float d = Sqrt((x - CenterX) * (x - CenterX) + (z - CenterZ) * (z - CenterZ));
            if (d <= FullRadius) return 1f;
            if (d >= FadeRadius) return 0f;
            float t = (FadeRadius - d) / (FadeRadius - FullRadius);
            return t * t * (3f - 2f * t);
        }

        /// <summary>How many artwork variants a kind has in its atlas.</summary>
        internal static int Variants(GritKind k)
        {
            switch (k)
            {
                case GritKind.Stain: return 6;
                case GritKind.Gum: case GritKind.Spill: case GritKind.Wet: case GritKind.Butts:
                case GritKind.Dust: case GritKind.Flyer: return 4;
                case GritKind.Can: case GritKind.Cup: case GritKind.TakeawayBox: case GritKind.Paper:
                case GritKind.Bag: case GritKind.Bottle: return 4;
                case GritKind.Mattress: case GritKind.CardboardBox: return 2;
                case GritKind.Bin: return 3;
                case GritKind.Tag: return 5;
                case GritKind.Bubble: return 4;
                case GritKind.Piece: return 3;
                case GritKind.Poster: return 6;
                case GritKind.TornPoster: case GritKind.Sticker: case GritKind.WallStain: case GritKind.Drip: return 3;
            }
            return 1;
        }

        /// <summary>Width over height of the artwork. Texture and quad agree, so nothing stretches.</summary>
        internal static float Aspect(GritKind k, int variant)
        {
            switch (k)
            {
                case GritKind.Tag: return 2.2f + .25f * (variant % 3);
                case GritKind.Bubble: return 1.5f + .12f * variant;
                case GritKind.Piece: return 2.3f + .2f * variant;
                case GritKind.Poster: return .64f + .04f * (variant % 3);
                case GritKind.TornPoster: return .72f;
                case GritKind.Sticker: return 1f;
                case GritKind.WallStain: return 1.5f;
                case GritKind.Drip: return .22f;
                case GritKind.Dust: return 3.5f;
            }
            return 1f;
        }

        // ---- Random numbers: a Weyl sequence through the murmur3 finaliser. ----
        sealed class Rng
        {
            uint s;
            internal Rng(uint seed) { s = seed * 2654435761u + 0x9E3779B9u; }
            internal uint Next()
            {
                s += 0x9E3779B9u;
                uint z = s;
                z = (z ^ (z >> 16)) * 0x85EBCA6Bu;
                z = (z ^ (z >> 13)) * 0xC2B2AE35u;
                return z ^ (z >> 16);
            }
            internal float F() => (Next() >> 8) * (1f / 16777216f);
            internal float R(float a, float b) => a + (b - a) * F();
            internal int I(int n) => (int)(Next() % (uint)n);
            internal bool Chance(float p) => F() < p;
            // Bell-shaped, about unit deviation.
            internal float G() => (F() + F() + F() - 1.5f) * 2f;
        }

        sealed class Pool<T>
        {
            readonly List<T> items = new List<T>();
            readonly List<float> cumulative = new List<float>();
            float total;
            internal int Count => items.Count;
            internal void Add(T item, float weight)
            {
                if (!(weight > 0)) return;
                total += weight;
                items.Add(item);
                cumulative.Add(total);
            }
            internal bool Pick(Rng rng, out T item)
            {
                if (items.Count == 0) { item = default; return false; }
                float t = rng.F() * total;
                int lo = 0, hi = items.Count - 1;
                while (lo < hi)
                {
                    int mid = (lo + hi) >> 1;
                    if (cumulative[mid] < t) lo = mid + 1; else hi = mid;
                }
                item = items[lo];
                return true;
            }
        }

        // A point of walkable pavement near a street.
        readonly struct Spot
        {
            internal readonly float X, Z, Dist;
            internal Spot(float x, float z, float dist) { X = x; Z = z; Dist = dist; }
        }

        // The gutter edge of a pavement, with the direction towards the road.
        readonly struct Kerb
        {
            internal readonly float X, Z, Dx, Dz, Width;
            internal readonly bool Crossing;
            internal Kerb(float x, float z, float dx, float dz, float width, bool crossing)
            { X = x; Z = z; Dx = dx; Dz = dz; Width = width; Crossing = crossing; }
        }

        // A spot along one face of a wall box with pavement in front of it.
        sealed class Face
        {
            internal int Wall;
            internal float Nx, Nz, Tx, Tz;     // outward normal and along-wall tangent
            internal float V, HalfLength;      // along-wall coordinate and the wall's half length
            internal float Fx, Fz;             // the point on the face plane
            internal float Depth;              // pavement in front, metres
            internal float EndDistance;        // to the nearest end of the wall box
            internal float Yaw => Atan2(-Nx, -Nz);
        }

        readonly struct Slot
        {
            internal readonly int Wall, Side;
            internal readonly float V0, V1, Y0, Y1;
            internal Slot(int wall, int side, float v0, float v1, float y0, float y1)
            { Wall = wall; Side = side; V0 = v0; V1 = v1; Y0 = y0; Y1 = y1; }
        }

        readonly DistrictGround ground;
        readonly DriveObstacle[] obstacles;
        readonly Dictionary<long, List<int>> grid = new Dictionary<long, List<int>>();
        readonly List<GritPiece> ground_ = new List<GritPiece>(), bins_ = new List<GritPiece>(), walls_ = new List<GritPiece>();
        readonly List<Slot> slots = new List<Slot>();
        readonly Pool<Spot> open = new Pool<Spot>();
        readonly Pool<Kerb> kerbs = new Pool<Kerb>();
        readonly Pool<Face> faces = new Pool<Face>(), longFaces = new Pool<Face>(), nooks = new Pool<Face>();
        Rng rng;
        readonly List<Vector2> binSpots = new List<Vector2>();
        int wallLayer;

        internal StreetGrit(DistrictGround ground, uint seed = 0xA17DE1u)
        {
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));
            rng = new Rng(seed);
            // Only boxes that can touch the layer's disc matter.
            var list = new List<DriveObstacle>();
            foreach (var o in ground.Obstacles)
            {
                float r = o.HalfWidth + o.HalfLength;
                if (Abs(o.X - CenterX) < RegionHalf + r && Abs(o.Z - CenterZ) < RegionHalf + r) list.Add(o);
            }
            obstacles = list.ToArray();
            for (int i = 0; i < obstacles.Length; i++)
            {
                var o = obstacles[i];
                float ex = Abs(o.C) * o.HalfWidth + Abs(o.S) * o.HalfLength, ez = Abs(o.S) * o.HalfWidth + Abs(o.C) * o.HalfLength;
                for (int cx = Cell(o.X - ex); cx <= Cell(o.X + ex); cx++)
                for (int cz = Cell(o.Z - ez); cz <= Cell(o.Z + ez); cz++)
                {
                    long key = Key(cx, cz);
                    if (!grid.TryGetValue(key, out var cell)) grid.Add(key, cell = new List<int>(4));
                    cell.Add(i);
                }
            }
            Survey();
            PlaceBins();
            PlaceNooks();
            PlaceWallClusters();
            PlaceKerbLitter();
            PlaceWallBase();
            PlaceFurniture();
            PlaceOpenPavement();
            PlaceCityBins();
            Ground = ground_.ToArray();
            Bins = bins_.ToArray();
            Walls = walls_.ToArray();
        }

        // ---- Obstacle and ground queries ----
        static int Cell(float p) => (int)Floor(p / ObstacleCell);
        static long Key(int x, int z) => ((long)x << 32) | unchecked((uint)z);
        static bool IsWallBox(in DriveObstacle o) => o.HalfWidth < .3f && o.HalfLength > 1.5f;

        bool PointBlocked(float x, float z, float margin, int ignore = -1)
        {
            if (!grid.TryGetValue(Key(Cell(x), Cell(z)), out var cell)) return false;
            for (int k = 0; k < cell.Count; k++)
            {
                int i = cell[k];
                if (i == ignore) continue;
                var o = obstacles[i];
                float dx = x - o.X, dz = z - o.Z;
                if (Abs(dx * o.C - dz * o.S) < o.HalfWidth + margin && Abs(dx * o.S + dz * o.C) < o.HalfLength + margin) return true;
            }
            return false;
        }

        bool BoxBlocked(float cx, float cz, float halfWidth, float halfLength, float yaw, int ignore = -1)
        {
            var box = new DriveObstacle(cx, cz, halfWidth, halfLength, yaw * (180f / PI));
            float r = halfWidth + halfLength;
            for (int gx = Cell(cx - r); gx <= Cell(cx + r); gx++)
            for (int gz = Cell(cz - r); gz <= Cell(cz + r); gz++)
            {
                if (!grid.TryGetValue(Key(gx, gz), out var cell)) continue;
                for (int k = 0; k < cell.Count; k++)
                    if (cell[k] != ignore && DriveObstacle.Overlap(box, obstacles[cell[k]], 0f)) return true;
            }
            return false;
        }

        // Pavement a piece may lie on: Sidewalk, or sometimes Cobble and Gravel. Never Asphalt.
        bool Pave(float x, float z, bool soft, out float h)
        {
            h = 0;
            if (!ground.Contains(x, z)) return false;
            var s = ground.Sample(x, z);
            h = s.Height;
            var k = s.Kind;
            return k == DriveSurfaceKind.Sidewalk || (soft && (k == DriveSurfaceKind.Cobble || k == DriveSurfaceKind.Gravel));
        }

        bool Road(float x, float z)
        {
            if (!ground.Contains(x, z)) return false;
            var k = ground.Sample(x, z).Kind;
            return k == DriveSurfaceKind.Asphalt || k == DriveSurfaceKind.Cobble;
        }

        bool LineBlocked(float x0, float z0, float x1, float z1)
        {
            float len = Sqrt((x1 - x0) * (x1 - x0) + (z1 - z0) * (z1 - z0));
            int n = (int)Ceiling(len / .5f);
            for (int i = 1; i < n; i++)
            {
                float t = i / (float)n;
                if (PointBlocked(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, 0f)) return true;
            }
            return false;
        }

        /// <summary>The nearest road sample in rings out to <see cref="StreetReach"/> with nothing solid between.</summary>
        bool NearStreet(float x, float z, out float dist, out float dx, out float dz)
        {
            const int Rays = 12;
            for (int ring = 0; ring < 5; ring++)
            {
                float r = ring == 0 ? 1f : ring == 1 ? 2f : ring == 2 ? 3.5f : ring == 3 ? 5f : StreetReach;
                for (int k = 0; k < Rays; k++)
                {
                    float a = (k + (ring & 1) * .5f) * (2f * PI / Rays), ca = Cos(a), sa = Sin(a);
                    float px = x + r * ca, pz = z + r * sa;
                    if (!Road(px, pz) || LineBlocked(x, z, px, pz)) continue;
                    dist = r; dx = ca; dz = sa;
                    return true;
                }
            }
            dist = dx = dz = 0;
            return false;
        }

        bool NearStreet(float x, float z) => NearStreet(x, z, out _, out _, out _);

        /// <summary>
        /// A flat footprint of w x l (X across, Y along forward) is valid when every sample on it is
        /// pavement at a similar height, no obstacle box overlaps it and the spot is near a street.
        /// </summary>
        bool Footprint(float cx, float cz, float yaw, float w, float l, bool soft, float margin, out float h)
        {
            h = 0;
            float sn = Sin(yaw), cs = Cos(yaw);
            int nx = Math.Min(4, 1 + (int)Ceiling(w / .7f)), nz = Math.Min(4, 1 + (int)Ceiling(l / .7f));
            float lo = float.MaxValue, hi = float.MinValue;
            for (int i = 0; i < nx; i++)
            for (int j = 0; j < nz; j++)
            {
                float u = (i / (nx - 1f) - .5f) * w, v = (j / (nz - 1f) - .5f) * l;
                if (!Pave(cx + u * cs + v * sn, cz - u * sn + v * cs, soft, out float hh)) return false;
                lo = Min(lo, hh); hi = Max(hi, hh);
            }
            if (!Pave(cx, cz, soft, out h)) return false;
            if (hi - lo > Max(.05f, .08f * Max(w, l))) return false;
            if (BoxBlocked(cx, cz, w * .5f + margin, l * .5f + margin, yaw)) return false;
            return NearStreet(cx, cz);
        }

        // ---- Survey: kerbs, open pavement, wall faces ----
        void Survey()
        {
            for (float x = CenterX - FadeRadius; x <= CenterX + FadeRadius; x += GridStep)
            for (float z = CenterZ - FadeRadius; z <= CenterZ + FadeRadius; z += GridStep)
            {
                float intensity = Intensity(x, z);
                if (intensity <= 0 || !Pave(x, z, false, out _) || PointBlocked(x, z, .15f)) continue;
                if (!NearStreet(x, z, out float dist, out float dx, out float dz)) continue;
                open.Add(new Spot(x, z, dist), intensity * (dist <= 2f ? 2.2f : dist <= 3.5f ? 1.3f : .6f));
                if (dist > 2f) continue;
                // March to the gutter edge, then ask how wide the pavement is and whether it is a crossing.
                float ex = x, ez = z;
                for (int i = 0; i < 24 && Pave(ex + dx * .1f, ez + dz * .1f, false, out _) && !PointBlocked(ex + dx * .1f, ez + dz * .1f, 0); i++)
                { ex += dx * .1f; ez += dz * .1f; }
                if (!Road(ex + dx * .25f, ez + dz * .25f)) continue;
                float width = 0;
                while (width < 6f && Pave(ex - dx * (width + .5f), ez - dz * (width + .5f), false, out _)
                       && !PointBlocked(ex - dx * (width + .5f), ez - dz * (width + .5f), .05f)) width += .5f;
                bool crossing = false;
                for (int s = 2; s < 30; s++)
                {
                    float px = ex + dx * s, pz = ez + dz * s;
                    if (Road(px, pz)) continue;
                    crossing = s > 3 && Pave(px, pz, false, out _);
                    break;
                }
                kerbs.Add(new Kerb(ex, ez, dx, dz, width, crossing), intensity * (crossing ? 2.6f : 1f));
            }

            for (int w = 0; w < obstacles.Length; w++)
            {
                var o = obstacles[w];
                if (!IsWallBox(o)) continue;
                for (int side = -1; side <= 1; side += 2)
                {
                    float nx = side * o.C, nz = -side * o.S, tx = o.S, tz = o.C;
                    for (float v = -o.HalfLength + .4f; v <= o.HalfLength - .4f; v += .75f)
                    {
                        float fx = o.X + tx * v + nx * o.HalfWidth, fz = o.Z + tz * v + nz * o.HalfWidth;
                        float intensity = Intensity(fx, fz);
                        if (intensity <= 0) continue;
                        float depth = 0;
                        foreach (float q in new[] { .4f, .8f, 1.2f, 1.8f, 2.6f, 3.5f })
                        {
                            float px = fx + nx * q, pz = fz + nz * q;
                            if (!Pave(px, pz, false, out _) || PointBlocked(px, pz, .02f, w)) break;
                            depth = q;
                        }
                        if (depth < .8f || !NearStreet(fx + nx * .8f, fz + nz * .8f)) continue;
                        var face = new Face
                        {
                            Wall = w, Nx = nx, Nz = nz, Tx = tx, Tz = tz, V = v, HalfLength = o.HalfLength,
                            Fx = fx, Fz = fz, Depth = depth, EndDistance = o.HalfLength - Abs(v)
                        };
                        // Litter and drifts gather where the wall ends, at corners and in nooks.
                        float corner = face.EndDistance < 1.6f ? 3f : 1f;
                        faces.Add(face, intensity * corner * (depth >= 2f ? 1f : .7f));
                        if (o.HalfLength >= 2.5f && depth >= 1.2f) longFaces.Add(face, intensity * (face.EndDistance < 2.4f ? 1.8f : 1f));
                        if (depth >= 1.2f && PointBlocked(fx + nx * .9f, fz + nz * .9f, .9f, w)) nooks.Add(face, intensity);
                    }
                }
            }
        }

        // ---- Adding pieces ----
        bool Full => ground_.Count >= MaxGround;

        bool AddGround(GritKind kind, int variant, float x, float z, float yaw, float w, float l, float margin = .03f)
        {
            if (Full || Intensity(x, z) <= 0) return false;
            bool soft = rng.F() < .2f;
            if (!Footprint(x, z, yaw, w, l, soft, margin, out float h)) return false;
            ground_.Add(new GritPiece(kind, variant, new Vector3(x, h, z), yaw, new Vector2(w, l), Vector3.UnitY, h));
            return true;
        }

        void Litter(float x, float z, float yaw)
        {
            float t = rng.F();
            if (t < .17f) AddGround(GritKind.Can, rng.I(4), x, z, yaw, .07f, .12f);
            else if (t < .34f) AddGround(GritKind.Cup, rng.I(4), x, z, yaw, .08f, .11f);
            else if (t < .43f) AddGround(GritKind.TakeawayBox, rng.I(4), x, z, yaw, rng.R(.2f, .26f), rng.R(.16f, .22f));
            else if (t < .70f) { float s = rng.R(.08f, .17f); AddGround(GritKind.Paper, rng.I(4), x, z, yaw, s, s); }
            else if (t < .80f) { float s = rng.R(.22f, .4f); AddGround(GritKind.Bag, rng.I(4), x, z, yaw, s, s * rng.R(.8f, 1.2f)); }
            else if (t < .92f) AddGround(GritKind.Bottle, rng.I(4), x, z, yaw, .07f, rng.R(.2f, .26f));
            else AddGround(GritKind.Flyer, rng.I(4), x, z, yaw, rng.R(.14f, .2f), rng.R(.2f, .28f));
        }

        void LitterCluster(float x, float z, int n, float sigma, float yawBias = float.NaN)
        {
            for (int i = 0; i < n; i++)
            {
                float yaw = float.IsNaN(yawBias) ? rng.R(0, 2 * PI) : yawBias + rng.R(-.5f, .5f) + (rng.Chance(.5f) ? 0 : PI);
                Litter(x + rng.G() * sigma, z + rng.G() * sigma, yaw);
            }
        }

        // ---- Bins ----
        void PlaceBins()
        {
            for (int attempt = 0; attempt < 900 && bins_.Count < TargetBins && bins_.Count < MaxBins; attempt++)
            {
                bool wall = rng.Chance(.65f);
                float bx, bz, yaw, wallNx = 0, wallNz = 0;
                if (wall)
                {
                    if (!faces.Pick(rng, out var f) || f.Depth < 1.8f) continue;
                    bx = f.Fx + f.Nx * .36f; bz = f.Fz + f.Nz * .36f; yaw = f.Yaw; wallNx = f.Nx; wallNz = f.Nz;
                }
                else
                {
                    if (!kerbs.Pick(rng, out var k) || k.Width < 3f) continue;
                    bx = k.X - k.Dx * .6f; bz = k.Z - k.Dz * .6f; yaw = Atan2(k.Dx, k.Dz);
                }
                float intensity = Intensity(bx, bz);
                if (!rng.Chance(intensity * Sqrt(intensity))) continue;
                bool spaced = true;
                foreach (var b in binSpots)
                    if ((b.X - bx) * (b.X - bx) + (b.Y - bz) * (b.Y - bz) < 20f * 20f) { spaced = false; break; }
                if (!spaced) continue;
                if (!Footprint(bx, bz, yaw, .72f, .72f, false, 0f, out float h)) continue;
                binSpots.Add(new Vector2(bx, bz));
                int variant = rng.I(3);
                float radius = variant == 2 ? .34f : .30f, height = variant == 1 ? 1.05f : .95f;
                bins_.Add(new GritPiece(GritKind.Bin, variant, new Vector3(bx, h, bz), yaw, new Vector2(radius, height), Vector3.UnitY, h));
                Overflow(bx, bz, h, height, yaw, wallNx, wallNz);
            }
        }

        // ---- City bins ----
        // Real IPR stands go in last and draw from their own generator, so adding or moving a stand
        // never shifts the random placement of everything else.
        void PlaceCityBins()
        {
            var main = rng;
            rng = new Rng(0xB1C17u);
            foreach (var st in CityBins.Stands)
            {
                if (bins_.Count >= MaxBins) break;
                float yaw = 0f;
                if (kerbs.Pick(rng, out var kk)) yaw = Atan2(kk.Dx, kk.Dz);
                // The published point can sit a little off the pavement: take the nearest pavement spot within 3 m.
                float sx = st.X, sz = st.Z, ch = 0;
                bool ok = false;
                for (int ring = 0; ring <= 6 && !ok; ring++)
                for (int k = 0; k < (ring == 0 ? 1 : 8 * ring) && !ok; k++)
                {
                    float ang = ring == 0 ? 0 : k * 2 * PI / (8 * ring);
                    sx = st.X + Cos(ang) * ring * .5f; sz = st.Z + Sin(ang) * ring * .5f;
                    ok = Footprint(sx, sz, yaw, .72f, .72f, false, 0f, out ch);
                }
                if (!ok) continue;
                binSpots.Add(new Vector2(sx, sz));
                int cv = rng.I(3);
                float cr = cv == 2 ? .34f : .30f, chh = cv == 1 ? 1.05f : .95f;
                bins_.Add(new GritPiece(GritKind.Bin, cv, new Vector3(sx, ch, sz), yaw, new Vector2(cr, chh), Vector3.UnitY, ch));
                Overflow(sx, sz, ch, chh, yaw, 0f, 0f);
            }
            rng = main;
        }

        void Overflow(float bx, float bz, float h, float height, float yaw, float wallNx, float wallNz)
        {
            // Dark soaked stain under the bin and a sticky spill beside it.
            AddGround(GritKind.Stain, rng.I(6), bx + rng.G() * .1f, bz + rng.G() * .1f, rng.R(0, 2 * PI), rng.R(1.4f, 2.2f), rng.R(1.2f, 1.8f), 0f);
            AddGround(GritKind.Spill, rng.I(4), bx + rng.G() * .6f, bz + rng.G() * .6f, rng.R(0, 2 * PI), rng.R(.6f, 1.1f), rng.R(.6f, 1.1f));
            bool overflowing = rng.Chance(.75f);
            int heap = overflowing ? 2 + rng.I(3) : 0;
            for (int i = 0; i < heap && !Full; i++)
            {
                float s = rng.R(.34f, .46f);
                var p = new Vector3(bx + rng.G() * .08f, h + height + s * .22f + i * .1f * (i > 1 ? 1 : 0), bz + rng.G() * .08f);
                ground_.Add(new GritPiece(GritKind.Bag, rng.I(4), p, rng.R(0, 2 * PI), new Vector2(s, s), Vector3.UnitY, h));
            }
            if (overflowing && !Full)
            {
                // A bag slumped against the side, half off the rim.
                float a = rng.R(0, 2 * PI), s = rng.R(.3f, .4f);
                ground_.Add(new GritPiece(GritKind.Bag, rng.I(4),
                    new Vector3(bx + Cos(a) * .3f, h + height - .1f, bz + Sin(a) * .3f), a, new Vector2(s, s), Vector3.UnitY, h));
            }
            int foot = overflowing ? 8 + rng.I(5) : 3 + rng.I(3);
            for (int i = 0; i < foot; i++)
            {
                float a = rng.R(0, 2 * PI), r = rng.R(.5f, 1.7f);
                float x = bx + Cos(a) * r, z = bz + Sin(a) * r;
                // Wall-side bins collect litter along the base of the wall.
                if (wallNx != 0 || wallNz != 0)
                    if ((x - bx) * wallNx + (z - bz) * wallNz < -.1f) continue;
                if (rng.Chance(.3f)) AddGround(GritKind.Bag, rng.I(4), x, z, a, rng.R(.26f, .42f), rng.R(.26f, .4f));
                else Litter(x, z, rng.R(0, 2 * PI));
            }
            for (int i = rng.I(2) + 1; i > 0; i--)
                AddGround(GritKind.Butts, rng.I(4), bx + rng.G() * .8f, bz + rng.G() * .8f, rng.R(0, 2 * PI), rng.R(.3f, .5f), rng.R(.3f, .5f));
        }

        // ---- Dumped things in nooks ----
        void PlaceNooks()
        {
            for (int n = 0, tries = 0; n < TargetNooks && tries < 200; tries++)
            {
                if (!nooks.Pick(rng, out var f)) return;
                float yaw = f.Yaw;
                float x = f.Fx + f.Nx * .7f, z = f.Fz + f.Nz * .7f;
                int before = ground_.Count;
                if (rng.Chance(.35f)) AddGround(GritKind.Mattress, rng.I(2), x, z, yaw + (rng.Chance(.5f) ? PI * .5f : 0), .9f, 1.9f, 0f);
                else
                {
                    int stack = 2 + rng.I(3);
                    for (int i = 0; i < stack; i++)
                        AddGround(GritKind.CardboardBox, rng.I(2), x + f.Tx * rng.G() * .5f + f.Nx * i * .2f, z + f.Tz * rng.G() * .5f + f.Nz * i * .2f,
                                  yaw + rng.R(-.4f, .4f), rng.R(.45f, .85f), rng.R(.4f, .7f), 0f);
                }
                if (ground_.Count == before) continue;
                n++;
                AddGround(GritKind.Stain, rng.I(6), x, z, rng.R(0, 2 * PI), rng.R(1.2f, 2f), rng.R(1.2f, 1.8f), 0f);
                LitterCluster(x, z, 5 + rng.I(4), .7f);
            }
        }

        // ---- Graffiti and posters ----
        // Placement of one quad on a wall face. v is along the wall, bottom is metres above ground.
        bool TryWall(Face f, GritKind kind, int variant, float v, float bottom, float height, bool layered = false)
        {
            if (walls_.Count >= MaxWall) return false;
            float width = height * Aspect(kind, variant), top = bottom + height;
            if (bottom < .2f || top > 2.6f) return false;
            // Tall pieces need a long wall: short boxes may be fences or kiosks.
            float wallLength = f.HalfLength * 2f;
            if (top > 1.5f && wallLength < 8f) return false;
            if (Abs(v) + width * .5f > f.HalfLength - .12f) return false;
            float cx = f.Fx + f.Tx * (v - f.V), cz = f.Fz + f.Tz * (v - f.V);
            foreach (float u in new[] { -.5f, -.25f, 0f, .25f, .5f })
            {
                float px = cx + f.Tx * u * width + f.Nx * .5f, pz = cz + f.Tz * u * width + f.Nz * .5f;
                if (!Pave(px, pz, false, out _) || PointBlocked(px, pz, .02f, f.Wall)) return false;
            }
            if (!Pave(cx + f.Nx * .6f, cz + f.Nz * .6f, false, out float baseHeight)) return false;
            // Nothing solid (a bin, a corner post) within half a metre in front of it.
            var o = obstacles[f.Wall];
            if (BoxBlocked(cx + f.Nx * .35f, cz + f.Nz * .35f, .3f, width * .5f, Atan2(o.S, o.C), f.Wall)) return false;
            int side = Dot(f.Nx, f.Nz, o) > 0 ? 1 : -1;
            if (!layered && !IsSoftWall(kind) && kind != GritKind.TornPoster)
                foreach (var s in slots)
                    if (s.Wall == f.Wall && s.Side == side && v - width * .5f < s.V1 && v + width * .5f > s.V0 && bottom < s.Y1 && top > s.Y0) return false;
            slots.Add(new Slot(f.Wall, side, v - width * .5f, v + width * .5f, bottom, top));
            float off = .02f + .0015f * (wallLayer++ % 5);
            var pos = new Vector3(cx + f.Nx * off, baseHeight + bottom + height * .5f, cz + f.Nz * off);
            walls_.Add(new GritPiece(kind, variant, pos, f.Yaw, new Vector2(width, height), new Vector3(f.Nx, 0, f.Nz), baseHeight));
            return true;
        }

        static float Dot(float nx, float nz, in DriveObstacle o) => nx * o.C - nz * o.S;

        void PlaceWallClusters()
        {
            for (int c = 0, tries = 0; c < TargetWallClusters && tries < 400 && walls_.Count < MaxWall; tries++)
            {
                if (!longFaces.Pick(rng, out var f)) return;
                int before = walls_.Count;
                float roll = rng.F();
                float span = rng.R(2f, 5f);
                if (roll < .42f)
                {
                    // A graffiti cluster: one large piece, tags around it, stickers, drips under the paint.
                    float v = f.V;
                    bool piece = rng.Chance(.55f);
                    if (piece) TryWall(f, GritKind.Piece, rng.I(3), v, rng.R(.5f, .9f), rng.R(1f, 1.5f));
                    else if (TryWall(f, GritKind.Bubble, rng.I(4), v, rng.R(.6f, 1f), rng.R(.8f, 1.2f)))
                    {
                        var b = walls_[walls_.Count - 1];
                        TryWall(f, GritKind.Drip, rng.I(3), v + rng.R(-.4f, .4f), Max(.3f, b.Position.Y - b.Base - b.Size.Y * .5f - .8f), .8f, true);
                    }
                    for (int i = rng.I(3) + 1; i > 0; i--)
                        TryWall(f, GritKind.Tag, rng.I(5), v + rng.R(-span, span), rng.R(.9f, 1.8f), rng.R(.35f, .65f));
                    for (int i = rng.I(3); i > 0; i--)
                        TryWall(f, GritKind.Sticker, rng.I(3), v + rng.R(-span, span), rng.R(1f, 2f), rng.R(.1f, .2f));
                    TryWall(f, GritKind.WallStain, rng.I(3), v + rng.R(-1, 1), .2f, rng.R(.5f, .9f), true);
                }
                else if (roll < .72f)
                {
                    // Posters on a wall band, pasted over each other, one torn, grime below.
                    float v = f.V;
                    int count = 1 + rng.I(3);
                    float x = v - (count - 1) * .4f;
                    for (int i = 0; i < count; i++, x += rng.R(.7f, 1f))
                        TryWall(f, GritKind.Poster, rng.I(6), x, rng.R(1f, 1.5f), rng.R(.8f, 1.2f));
                    for (int i = rng.I(2) + 1; i > 0; i--)
                        TryWall(f, GritKind.TornPoster, rng.I(3), v + rng.R(-1.2f, 1.2f), rng.R(.6f, 1.3f), rng.R(1.1f, 1.5f), true);
                    TryWall(f, GritKind.WallStain, rng.I(3), v, .2f, rng.R(.5f, .8f), true);
                    for (int i = rng.I(3); i > 0; i--)
                        TryWall(f, GritKind.Tag, rng.I(5), v + rng.R(-span, span), rng.R(1f, 1.6f), rng.R(.3f, .5f));
                }
                else if (roll < .92f)
                {
                    // Wall grime: damp, soot and water streaks, with the odd tag.
                    float v = f.V;
                    for (int i = 1 + rng.I(2); i > 0; i--)
                        TryWall(f, GritKind.WallStain, rng.I(3), v + rng.R(-span, span), .2f, rng.R(.6f, 1.2f), true);
                    for (int i = 1 + rng.I(3); i > 0; i--)
                        TryWall(f, GritKind.Drip, rng.I(3), v + rng.R(-span, span), rng.R(.3f, .7f), rng.R(.9f, 1.6f), true);
                    TryWall(f, GritKind.Tag, rng.I(5), v + rng.R(-1, 1), rng.R(1f, 1.5f), rng.R(.35f, .55f));
                }
                else
                {
                    // Tags on a corner or the end of a wall, tight together.
                    float v = f.V;
                    for (int i = 2 + rng.I(3); i > 0; i--)
                        TryWall(f, rng.Chance(.7f) ? GritKind.Tag : GritKind.Bubble, rng.I(4), v + rng.R(-2, 2), rng.R(.6f, 1.7f), rng.R(.45f, .8f));
                }
                if (walls_.Count > before) c++;
            }
        }

        // ---- Kerbs, wall bases, furniture, open pavement ----
        void PlaceKerbLitter()
        {
            for (int n = 0; n < TargetKerbLitter; n++)
            {
                if (!kerbs.Pick(rng, out var k)) return;
                float tx = -k.Dz, tz = k.Dx;
                // Along the gutter, a hand's width off the edge, plus a leaf-blown scatter.
                float x = k.X - k.Dx * rng.R(.12f, .55f) + tx * rng.R(-.6f, .6f), z = k.Z - k.Dz * rng.R(.12f, .55f) + tz * rng.R(-.6f, .6f);
                LitterCluster(x, z, k.Crossing ? 3 + rng.I(4) : 2 + rng.I(3), .5f, Atan2(tx, tz));
            }
            for (int n = 0; n < TargetButtClusters; n++)
            {
                if (!kerbs.Pick(rng, out var k)) return;
                // People wait at crossings and flick butts into the gutter.
                float x = k.X - k.Dx * rng.R(.3f, 1.2f) + rng.G() * .4f, z = k.Z - k.Dz * rng.R(.3f, 1.2f) + rng.G() * .4f;
                AddGround(GritKind.Butts, rng.I(4), x, z, rng.R(0, 2 * PI), rng.R(.25f, .5f), rng.R(.25f, .5f));
            }
            for (int n = 0; n < TargetGumClusters; n++)
            {
                if (!kerbs.Pick(rng, out var k)) return;
                GumCluster(k.X - k.Dx * rng.R(.5f, 1.8f), k.Z - k.Dz * rng.R(.5f, 1.8f), k.Crossing ? 7 : 4);
            }
        }

        void GumCluster(float x, float z, int n)
        {
            n = 1 + rng.I(n);
            for (int i = 0; i < n; i++)
            {
                float s = rng.R(.06f, .11f);
                AddGround(GritKind.Gum, rng.I(4), x + rng.G() * .6f, z + rng.G() * .6f, rng.R(0, 2 * PI), s, s * rng.R(.85f, 1.15f), 0f);
            }
        }

        void PlaceWallBase()
        {
            for (int n = 0; n < TargetDust; n++)
            {
                if (!faces.Pick(rng, out var f)) return;
                float depth = rng.R(.3f, .6f), len = rng.R(1f, 3f);
                float d = depth * .5f + .02f;
                AddGround(GritKind.Dust, rng.I(4), f.Fx + f.Nx * d, f.Fz + f.Nz * d, f.Yaw, len, depth, 0f);
            }
            for (int n = 0; n < TargetWallLitter; n++)
            {
                if (!faces.Pick(rng, out var f)) return;
                float x = f.Fx + f.Nx * rng.R(.2f, .8f), z = f.Fz + f.Nz * rng.R(.2f, .8f);
                // Corners and nooks collect more, as wind pushes litter into them.
                int count = f.EndDistance < 1.6f ? 3 + rng.I(4) : 1 + rng.I(3);
                LitterCluster(x, z, count, .45f, Atan2(f.Tx, f.Tz));
                if (rng.Chance(.3f)) AddGround(GritKind.Butts, rng.I(4), x + f.Tx * rng.G() * .5f, z + f.Tz * rng.G() * .5f, rng.R(0, 2 * PI), .35f, .35f);
            }
        }

        void PlaceFurniture()
        {
            // Benches, shelters and kiosks (the broad boxes) and posts: people wait, smoke and drop things there.
            foreach (var o in obstacles)
            {
                float intensity = Intensity(o.X, o.Z);
                if (intensity <= 0) continue;
                if (o.HalfWidth >= .3f)
                {
                    int count = 5 + rng.I(5);
                    for (int i = 0; i < count; i++)
                    {
                        float a = rng.R(0, 2 * PI), r = rng.R(.3f, 1f) + o.HalfWidth + o.HalfLength * .5f;
                        if (!rng.Chance(intensity)) continue;
                        if (rng.Chance(.25f)) AddGround(GritKind.Butts, rng.I(4), o.X + Cos(a) * r, o.Z + Sin(a) * r, a, .35f, .35f);
                        else Litter(o.X + Cos(a) * r, o.Z + Sin(a) * r, rng.R(0, 2 * PI));
                    }
                }
                else if (o.HalfLength <= 1.5f && o.HalfLength >= .3f && rng.Chance(.08f * intensity))
                {
                    float a = rng.R(0, 2 * PI);
                    AddGround(rng.Chance(.5f) ? GritKind.Butts : GritKind.Gum, rng.I(4), o.X + Cos(a) * .7f, o.Z + Sin(a) * .7f, a, .3f, .3f);
                }
            }
        }

        void PlaceOpenPavement()
        {
            for (int n = 0; n < TargetStains && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                AddGround(GritKind.Stain, rng.I(6), Jitter(s.X), Jitter(s.Z), rng.R(0, 2 * PI), rng.R(.6f, 2f), rng.R(.5f, 1.5f), 0f);
            }
            for (int n = 0; n < TargetWet && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                AddGround(GritKind.Wet, rng.I(4), Jitter(s.X), Jitter(s.Z), rng.R(0, 2 * PI), rng.R(.9f, 2.4f), rng.R(.7f, 1.8f), 0f);
            }
            for (int n = 0; n < TargetSpills && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                AddGround(GritKind.Spill, rng.I(4), Jitter(s.X), Jitter(s.Z), rng.R(0, 2 * PI), rng.R(.4f, 1.1f), rng.R(.4f, 1.1f));
            }
            for (int n = 0; n < TargetGumClusters && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                GumCluster(Jitter(s.X), Jitter(s.Z), 6);
            }
            for (int n = 0; n < TargetOpenLitter && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                LitterCluster(Jitter(s.X), Jitter(s.Z), 1 + rng.I(3), .7f);
            }
            for (int n = 0; n < TargetFlyers && !Full; n++)
            {
                if (!open.Pick(rng, out var s)) return;
                float x = Jitter(s.X), z = Jitter(s.Z);
                for (int i = rng.I(3); i >= 0; i--)
                    AddGround(GritKind.Flyer, rng.I(4), x + rng.G() * .5f, z + rng.G() * .5f, rng.R(0, 2 * PI), rng.R(.14f, .2f), rng.R(.2f, .28f));
            }
        }

        float Jitter(float p) => p + rng.R(-.6f, .6f);
    }
}
