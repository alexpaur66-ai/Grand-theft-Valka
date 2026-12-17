using System;
using System.Numerics;

namespace PragueDrive.LookBack
{
    /// <summary>One recorded resident as drawn at a replay time. Caller-owned and reused.</summary>
    public sealed class ResidentFrame
    {
        /// <summary>False while the slot holds nobody (no body, no umbrella).</summary>
        public bool Visible;
        /// <summary>StreetLife.Residents index: the stable identity of the person.</summary>
        public int Resident = -1;
        /// <summary>Changes whenever the slot changes person, leaves the stage or jumps.</summary>
        public ushort Epoch;
        /// <summary>Wardrobe mesh index (style and level of detail) as drawn live.</summary>
        public byte Batch;
        /// <summary>Umbrella mesh index (2 × palette + level) as drawn live.</summary>
        public byte UmbrellaStyle;
        public bool CarryUmbrella;
        public float Open;
        public Vector3 Origin, Scale, UmbrellaGrip;
        public Quaternion Rotation, UmbrellaRotation;
        public readonly Vector3[] Points;
        public readonly Quaternion[] Rotations;

        public ResidentFrame(int joints)
        {
            Points = new Vector3[joints];
            Rotations = new Quaternion[joints];
        }

        public Vector3 World(Vector3 local) => Origin + Vector3.Transform(local * Scale, Rotation);
        public Vector3 UmbrellaWorld => World(UmbrellaGrip);
        public Quaternion UmbrellaWorldRotation => Rotation * UmbrellaRotation;
    }

    /// <summary>
    /// A bounded history of the residents around the driven car beside
    /// <see cref="LookBackTape"/> and <see cref="StreetMotionTape"/>. While driving,
    /// the crowd stages the final drawn pose of every visible resident
    /// (<see cref="BeginStage"/>, <see cref="Stage"/>, <see cref="StageJoint"/>), and
    /// <see cref="Commit"/> keeps the nearest few under the LookBackTape time of
    /// that frame. Each slot holds one person by StreetLife index until they fall
    /// clearly behind the others, so identities stay stable. A slot is never
    /// blended across a change of person, a hide, a jump longer than a walker can
    /// cover, or a recording gap: the earlier pose is held. Poses are stored as
    /// fixed-point body-frame joints, so playback needs no live crowd state.
    /// Fixed memory, no allocation after construction, never touches the crowd.
    /// </summary>
    public sealed class StreetLifeTape
    {
        // Fixed-point steps. Body-frame points span about ±1.7 m; 0.1 mm keeps
        // the hand on the umbrella shaft. Quaternion components use the full range.
        const float PointScale = 10000, UnitScale = 32767;
        const float MaxWalkSpeed = 6, JumpSlack = .25f;
        // If capacity is reached, keep a holder until they are 10 % further than the K-th nearest.
        const float KeepRatioSquared = 1.21f;
        const int MetaBytes = 4;
        const int Slack = 32;

        /// <summary>Id 4, epoch 2, meta 4, origin 12 bytes per recorded slot.</summary>
        public const int HeaderBytes = 22, FixedShorts = 14;
        public int JointCount { get; }
        public int Slots { get; }
        public int Residents { get; }
        public double WindowSeconds { get; }
        public int Capacity => times.Length;
        public int Count => count;
        /// <summary>A recording gap longer than this is never interpolated.</summary>
        public float MaxGapSeconds { get; set; } = .5f;
        /// <summary>Bytes held by ring buffers and staging (fixed at construction).</summary>
        public long Bytes { get; }
        /// <summary>Per recorded slot sample.</summary>
        public int SlotBytes => HeaderBytes + 2 * shortsPerSlot;
        /// <summary>Values clamped by the fixed-point range since construction (expected 0).</summary>
        public long Saturated { get; private set; }

        readonly int shortsPerSlot;
        readonly double[] times;
        readonly bool[] sceneCut;
        // Ring, per frame × slot.
        readonly int[] id;
        readonly ushort[] epoch;
        readonly byte[] meta;      // batch, umbrella style, open, carry umbrella
        readonly float[] origin;   // x, y, z
        readonly short[] packed;   // rotation 4, scale 3, grip 3, umbrella 4, joints 7 each
        // Staging, per resident (overwritten every drawn frame).
        readonly bool[] stagedVisible;
        readonly float[] stagedDistance;
        readonly byte[] stagedMeta;
        readonly float[] stagedOrigin;
        readonly short[] stagedPacked;
        // Current slot holders and their last committed state.
        readonly int[] holder;
        readonly ushort[] slotEpoch;
        readonly float[] lastOrigin;
        readonly bool[] lastVisible;
        readonly int[] nearest, lastHolder;
        readonly bool[] cutSlot;
        readonly bool[] taken;

        readonly double minInterval;
        double lastTime = double.NaN;
        int head, count;
        bool hasLast;

        public StreetLifeTape(int slots, int residents, int joints, double windowSeconds = 12, double maxRateHz = 30)
        {
            if (slots < 1 || slots > 64) throw new ArgumentOutOfRangeException(nameof(slots));
            if (residents < 0 || residents > 4096) throw new ArgumentOutOfRangeException(nameof(residents));
            if (joints < 1 || joints > 64) throw new ArgumentOutOfRangeException(nameof(joints));
            if (!(windowSeconds >= 1 && windowSeconds <= 60)) throw new ArgumentOutOfRangeException(nameof(windowSeconds));
            if (!(maxRateHz >= 10 && maxRateHz <= 240)) throw new ArgumentOutOfRangeException(nameof(maxRateHz));
            Slots = slots;
            Residents = residents;
            JointCount = joints;
            WindowSeconds = windowSeconds;
            minInterval = .98 / maxRateHz;
            shortsPerSlot = FixedShorts + 7 * joints;
            int capacity = (int)Math.Ceiling(windowSeconds * maxRateHz) + 3 + Slack;
            times = new double[capacity];
            sceneCut = new bool[capacity];
            id = new int[capacity * slots];
            epoch = new ushort[capacity * slots];
            meta = new byte[capacity * slots * MetaBytes];
            origin = new float[capacity * slots * 3];
            packed = new short[capacity * slots * shortsPerSlot];
            stagedVisible = new bool[residents];
            stagedDistance = new float[residents];
            stagedMeta = new byte[residents * MetaBytes];
            stagedOrigin = new float[residents * 3];
            stagedPacked = new short[residents * shortsPerSlot];
            holder = new int[slots];
            slotEpoch = new ushort[slots];
            lastOrigin = new float[slots * 3];
            lastVisible = new bool[slots];
            nearest = new int[slots];
            lastHolder = new int[slots];
            cutSlot = new bool[slots];
            taken = new bool[residents];
            for (int s = 0; s < slots; s++) holder[s] = lastHolder[s] = -1;
            // Payload bytes of every array above (object headers not counted).
            Bytes = times.Length * 8L + sceneCut.Length + id.Length * 4L + epoch.Length * 2L + meta.Length
                + origin.Length * 4L + packed.Length * 2L
                + stagedVisible.Length + stagedDistance.Length * 4L + stagedMeta.Length + stagedOrigin.Length * 4L
                + stagedPacked.Length * 2L + holder.Length * 4L + slotEpoch.Length * 2L + lastOrigin.Length * 4L
                + lastVisible.Length + nearest.Length * 4L + lastHolder.Length * 4L + cutSlot.Length + taken.Length;
        }

        public double Newest => count == 0 ? 0 : times[Index(count - 1)];
        public double Oldest => count == 0 ? 0 : Math.Max(times[Index(0)], Newest - WindowSeconds);

        /// <summary>Forget everything: scene change, getting out, body or paint swap.</summary>
        public void Clear()
        {
            head = count = 0;
            hasLast = false;
            lastTime = double.NaN;
            for (int s = 0; s < Slots; s++)
            {
                holder[s] = lastHolder[s] = -1;
                lastVisible[s] = false;
                ++slotEpoch[s]; // nothing before the clear can pair with after
            }
            Array.Clear(stagedVisible, 0, stagedVisible.Length);
        }

        /// <summary>Start a drawn crowd frame: nobody is staged until drawn again.</summary>
        public void BeginStage() => Array.Clear(stagedVisible, 0, stagedVisible.Length);

        /// <summary>Stage the drawn pose header of resident <paramref name="index"/>.</summary>
        public void Stage(int index, float distanceSquared, int batch, int umbrellaStyle, bool carryUmbrella, float open,
            Vector3 position, Quaternion rotation, Vector3 scale, Vector3 grip, Quaternion umbrella)
        {
            if ((uint)index >= (uint)Residents) return;
            if (!Finite(position) || !Finite(scale) || scale.X <= 0 || scale.Y <= 0 || scale.Z <= 0 ||
                !float.IsFinite(distanceSquared) || distanceSquared < 0 || (uint)batch > byte.MaxValue)
            {
                stagedVisible[index] = false;
                return;
            }
            stagedVisible[index] = true;
            stagedDistance[index] = distanceSquared;
            int m = index * MetaBytes;
            stagedMeta[m] = (byte)batch;
            stagedMeta[m + 1] = (uint)umbrellaStyle <= byte.MaxValue ? (byte)umbrellaStyle : byte.MaxValue;
            stagedMeta[m + 2] = Unit8(open);
            stagedMeta[m + 3] = carryUmbrella && Finite(grip) ? (byte)1 : (byte)0;
            int o = index * 3;
            stagedOrigin[o] = position.X; stagedOrigin[o + 1] = position.Y; stagedOrigin[o + 2] = position.Z;
            int p = index * shortsPerSlot;
            PutQ(stagedPacked, p, rotation);
            PutV(stagedPacked, p + 4, scale);
            PutV(stagedPacked, p + 7, grip);
            PutQ(stagedPacked, p + 10, umbrella);
        }

        /// <summary>Stage one body-frame joint of a resident staged this frame.</summary>
        public void StageJoint(int index, int joint, Vector3 point, Quaternion rotation)
        {
            if ((uint)index >= (uint)Residents || (uint)joint >= (uint)JointCount) return;
            if (!stagedVisible[index]) return;
            if (!Finite(point)) { stagedVisible[index] = false; return; }
            int p = index * shortsPerSlot + FixedShorts + 7 * joint;
            PutV(stagedPacked, p, point);
            PutQ(stagedPacked, p + 3, rotation);
        }

        /// <summary>
        /// Keep the staged frame under tape time <paramref name="time"/> (the LookBackTape
        /// time of the frame just recorded, never decreasing).
        /// </summary>
        public bool Commit(double time, bool discontinuity = false)
        {
            if (double.IsNaN(time) || double.IsInfinity(time)) return false;
            if (count > 0 && time < Newest) return false;
            double seconds = hasLast ? time - lastTime : double.PositiveInfinity;
            bool cutAll = discontinuity || seconds > MaxGapSeconds;
            bool preserve = cutAll;

            // K nearest staged residents, ties broken by index (deterministic).
            int found = 0;
            for (int r = 0; r < Residents; r++)
            {
                if (!stagedVisible[r]) continue;
                float d = stagedDistance[r];
                int at = found < Slots ? found++ : Slots;
                while (at > 0 && Closer(d, r, nearest[at - 1])) { if (at < Slots) nearest[at] = nearest[at - 1]; at--; }
                if (at < Slots) nearest[at] = r;
            }
            float keep = found < Slots ? float.PositiveInfinity : stagedDistance[nearest[Slots - 1]] * KeepRatioSquared;

            // Holders stay while visible and not clearly behind; free the rest.
            for (int s = 0; s < Slots; s++)
            {
                int h = holder[s];
                if (h >= 0 && (!stagedVisible[h] || stagedDistance[h] > keep)) holder[s] = -1;
                else if (h >= 0) taken[h] = true;
            }
            for (int k = 0; k < found; k++)
            {
                int r = nearest[k];
                if (taken[r]) continue;
                for (int s = 0; s < Slots; s++)
                    if (holder[s] < 0) { holder[s] = r; taken[r] = true; break; }
            }

            // Advance epochs even when an ordinary pose will be thinned. A
            // disappearance between retained frames must still break interpolation.
            double reach = MaxWalkSpeed * Math.Min(seconds, 1e6) + JumpSlack;
            for (int s = 0; s < Slots; s++)
            {
                int h = holder[s];
                bool cutHere;
                if (h >= 0)
                {
                    int o = h * 3, lo = s * 3;
                    float dx = stagedOrigin[o] - lastOrigin[lo], dy = stagedOrigin[o + 1] - lastOrigin[lo + 1];
                    float dz = stagedOrigin[o + 2] - lastOrigin[lo + 2];
                    cutHere = cutAll || !lastVisible[s] || lastHolder[s] != h || !(dx * dx + dy * dy + dz * dz <= reach * reach);
                }
                else cutHere = cutAll || lastVisible[s];
                cutSlot[s] = cutHere;
                preserve |= cutHere;
            }

            bool sameTime = count > 0 && time == Newest;
            // Preserve both sides of a scene cut. Local visibility changes
            // follow the regular cadence so crowd churn cannot shrink the window.
            bool replace = sameTime
                ? !preserve || (count >= 2 && times[Index(count - 2)] == time)
                : !cutAll && count >= 2 && !sceneCut[Index(count - 1)]
                  && Newest - times[Index(count - 2)] < minInterval;
            bool wasCut = replace && sceneCut[Index(count - 1)];
            if (!replace)
            {
                if (count == times.Length) { head = (head + 1) % times.Length; --count; }
                ++count;
            }
            int frame = Index(count - 1);
            times[frame] = time;
            sceneCut[frame] = cutAll || wasCut;

            for (int s = 0; s < Slots; s++)
            {
                int h = holder[s];
                int i = frame * Slots + s;
                if (cutSlot[s]) ++slotEpoch[s];
                if (h >= 0)
                {
                    id[i] = h;
                    Array.Copy(stagedMeta, h * MetaBytes, meta, i * MetaBytes, MetaBytes);
                    Array.Copy(stagedOrigin, h * 3, origin, i * 3, 3);
                    Array.Copy(stagedPacked, h * shortsPerSlot, packed, i * shortsPerSlot, shortsPerSlot);
                    Array.Copy(stagedOrigin, h * 3, lastOrigin, s * 3, 3);
                }
                else id[i] = -1;
                epoch[i] = slotEpoch[s];
                lastVisible[s] = h >= 0;
                lastHolder[s] = h;
            }
            for (int k = 0; k < found; k++) taken[nearest[k]] = false;
            for (int s = 0; s < Slots; s++) if (holder[s] >= 0) taken[holder[s]] = false;
            lastTime = time;
            hasLast = true;
            return true;
        }

        /// <summary>
        /// The recorded residents at tape time <paramref name="time"/>. Returns false outside
        /// the window. Fills a caller-owned array of <see cref="Slots"/> frames.
        /// </summary>
        public bool TrySample(double time, ResidentFrame[] output)
        {
            if (count == 0 || double.IsNaN(time) || time < Oldest || time > Newest) return false;
            int low = 0, high = count - 1;
            while (low < high)
            {
                int mid = (low + high + 1) >> 1;
                if (times[Index(mid)] <= time) low = mid; else high = mid - 1;
            }
            int a = Index(low);
            int b = low == count - 1 ? a : Index(low + 1);
            double ta = times[a], tb = times[b];
            bool blend = b != a && tb - ta <= MaxGapSeconds && tb > ta;
            float u = blend ? (float)((time - ta) / (tb - ta)) : 0;
            for (int s = 0; s < Slots; s++)
            {
                int ia = a * Slots + s, ib = b * Slots + s;
                var f = output[s];
                f.Resident = id[ia];
                f.Visible = id[ia] >= 0;
                f.Epoch = epoch[ia];
                if (!f.Visible) continue;
                bool mix = blend && id[ib] == id[ia] && epoch[ib] == epoch[ia];
                Decode(ia, f, mix ? ib : ia, mix ? u : 0);
            }
            return true;
        }

        void Decode(int ia, ResidentFrame f, int ib, float u)
        {
            int ma = ia * MetaBytes, mb = ib * MetaBytes;
            f.Batch = meta[ma];
            f.UmbrellaStyle = meta[ma + 1];
            f.Open = Mix(meta[ma + 2], meta[mb + 2], u) / 255f;
            f.CarryUmbrella = meta[(u < .5f ? ma : mb) + 3] != 0;
            int oa = ia * 3, ob = ib * 3;
            f.Origin = new Vector3(Mix(origin[oa], origin[ob], u), Mix(origin[oa + 1], origin[ob + 1], u),
                Mix(origin[oa + 2], origin[ob + 2], u));
            int pa = ia * shortsPerSlot, pb = ib * shortsPerSlot;
            f.Rotation = GetQ(pa, pb, u);
            f.Scale = GetV(pa + 4, pb + 4, u);
            f.UmbrellaGrip = GetV(pa + 7, pb + 7, u);
            f.UmbrellaRotation = GetQ(pa + 10, pb + 10, u);
            for (int j = 0; j < JointCount; j++)
            {
                int ja = pa + FixedShorts + 7 * j, jb = pb + FixedShorts + 7 * j;
                f.Points[j] = GetV(ja, jb, u);
                f.Rotations[j] = GetQ(ja + 3, jb + 3, u);
            }
        }

        static float Mix(float a, float b, float u) => u == 0 ? a : a + (b - a) * u;

        Vector3 GetV(int a, int b, float u) => new Vector3(
            Mix(packed[a], packed[b], u) / PointScale,
            Mix(packed[a + 1], packed[b + 1], u) / PointScale,
            Mix(packed[a + 2], packed[b + 2], u) / PointScale);

        Quaternion GetQ(int a, int b, float u)
        {
            var p = new Quaternion(packed[a], packed[a + 1], packed[a + 2], packed[a + 3]);
            if (u != 0)
            {
                var q = new Quaternion(packed[b], packed[b + 1], packed[b + 2], packed[b + 3]);
                if (Quaternion.Dot(p, q) < 0) q = Quaternion.Negate(q);
                p = new Quaternion(Mix(p.X, q.X, u), Mix(p.Y, q.Y, u), Mix(p.Z, q.Z, u), Mix(p.W, q.W, u));
            }
            return p.LengthSquared() > 0 ? Quaternion.Normalize(p) : Quaternion.Identity;
        }

        bool Closer(float d, int r, int other) =>
            d < stagedDistance[other] || (d == stagedDistance[other] && r < other);

        void PutV(short[] to, int at, Vector3 v)
        {
            to[at] = Fix(v.X, PointScale);
            to[at + 1] = Fix(v.Y, PointScale);
            to[at + 2] = Fix(v.Z, PointScale);
        }

        void PutQ(short[] to, int at, Quaternion q)
        {
            float n = q.Length();
            if (!(n > 0) || float.IsInfinity(n)) q = Quaternion.Identity; else q = new Quaternion(q.X / n, q.Y / n, q.Z / n, q.W / n);
            to[at] = Fix(q.X, UnitScale);
            to[at + 1] = Fix(q.Y, UnitScale);
            to[at + 2] = Fix(q.Z, UnitScale);
            to[at + 3] = Fix(q.W, UnitScale);
        }

        short Fix(float v, float scale)
        {
            float s = MathF.Round(v * scale);
            if (!(s >= -32767 && s <= 32767)) { ++Saturated; s = float.IsNaN(s) ? 0 : Math.Clamp(s, -32767, 32767); }
            return (short)s;
        }

        static byte Unit8(float v) => (byte)MathF.Round(Math.Clamp(float.IsNaN(v) ? 0 : v, 0, 1) * 255);
        static bool Finite(Vector3 v) => float.IsFinite(v.X) && float.IsFinite(v.Y) && float.IsFinite(v.Z);
        int Index(int i) => (head + i) % times.Length;
    }
}
