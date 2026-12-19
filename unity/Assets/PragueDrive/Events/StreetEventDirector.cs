using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    // Where the player and the camera are, for the rules that keep events out of sight.
    internal readonly struct EventView
    {
        internal readonly float PlayerX, PlayerZ, CamX, CamZ, CamYaw, HalfView;
        internal EventView(float playerX, float playerZ, float camX, float camZ, float camYaw, float halfView)
        {
            PlayerX = playerX; PlayerZ = playerZ; CamX = camX; CamZ = camZ; CamYaw = camYaw;
            HalfView = Max(StreetEventRules.HalfView, halfView);
        }
    }

    // Starts one small event every few minutes somewhere near the player, out
    // of sight, and ends it by itself. At most one event is active. Without
    // Unity: the game feeds it time, a live flag and the view, and draws
    // Actors. See StreetEventRules for every number.
    internal sealed class StreetEventDirector
    {
        internal enum Outcome { None, Started, Ended }

        readonly FreeDriveMap map;
        readonly DistrictGround ground;
        readonly Random rng;
        readonly List<(float X, float Z)> recent = new List<(float, float)>();
        float countdown = StreetEventRules.FirstDelay, age;
        StreetEventKind? last;

        // Off switch. Default on.
        internal bool Enabled { get; set; } = true;
        internal StreetEvent Current { get; private set; }
        internal float Age => age;
        internal readonly List<ActorPose> Actors = new List<ActorPose>();
        internal int Started { get; private set; }
        internal int Finished { get; private set; }
        internal readonly int[] ByKind = new int[Enum.GetValues(typeof(StreetEventKind)).Length];
        internal float Countdown => countdown;

        internal StreetEventDirector(FreeDriveMap map, DistrictGround ground, int seed)
        {
            this.map = map ?? throw new ArgumentNullException(nameof(map));
            this.ground = ground ?? throw new ArgumentNullException(nameof(ground));
            rng = new Random(seed);
        }

        internal Outcome Step(float dt, bool live, in EventView view)
        {
            if (Current != null)
            {
                if (!live || !Enabled) return Finish(StreetEventRules.PauseDelay);
                age += dt;
                Current.Fill(Min(age, Current.Duration), Actors);
                float away = Distance(view.PlayerX, view.PlayerZ, Current.Spot.X, Current.Spot.Z);
                if (away > StreetEventRules.GoneDistance) return Finish(NextInterval());
                bool over = age >= Current.Duration;
                if (age >= StreetEventRules.MaxAlive || (over && AllVanishable(view))) return Finish(NextInterval());
                return Outcome.None;
            }
            if (!live || !Enabled) return Outcome.None;
            countdown -= dt;
            if (countdown > 0) return Outcome.None;
            if (!Start(view))
            {
                countdown = StreetEventRules.RetryDelay;
                return Outcome.None;
            }
            return Outcome.Started;
        }

        // Stop the active event now (a leave, a replay, a switch-off).
        internal void End()
        {
            if (Current != null) Finish(StreetEventRules.PauseDelay);
        }

        Outcome Finish(float wait)
        {
            Current = null;
            Actors.Clear();
            Finished++;
            countdown = wait;
            return Outcome.Ended;
        }

        float NextInterval() =>
            StreetEventRules.IntervalMin + (float)rng.NextDouble() * (StreetEventRules.IntervalMax - StreetEventRules.IntervalMin);

        bool AllVanishable(in EventView view)
        {
            foreach (var pose in Actors)
                if (!StreetEventRules.Vanishable(view.CamX, view.CamZ, view.CamYaw, view.HalfView, pose.X, pose.Z))
                    return false;
            return true;
        }

        static float Distance(float ax, float az, float bx, float bz)
        {
            float dx = ax - bx, dz = az - bz;
            return Sqrt(dx * dx + dz * dz);
        }

        // Kinds in a random order weighted by their weight, never the same twice in a row.
        List<StreetEventKind> Order()
        {
            var keys = new List<(float Key, StreetEventKind Kind)>();
            foreach (StreetEventKind kind in Enum.GetValues(typeof(StreetEventKind)))
            {
                if (last == kind) continue;
                keys.Add((Pow((float)rng.NextDouble(), 1f / StreetEventRules.Weight(kind)), kind));
            }
            keys.Sort((a, b) => b.Key.CompareTo(a.Key));
            var order = new List<StreetEventKind>();
            foreach (var key in keys) order.Add(key.Kind);
            return order;
        }

        bool Start(in EventView view)
        {
            foreach (var kind in Order())
            {
                if (!StreetEventSpots.TryPick(kind, map, ground, view, recent, rng, out var ev)) continue;
                Current = ev;
                age = 0;
                last = kind;
                Started++;
                ByKind[(int)kind]++;
                recent.Add((ev.Spot.X, ev.Spot.Z));
                if (recent.Count > StreetEventRules.SpacingMemory) recent.RemoveAt(0);
                ev.Fill(0, Actors);
                return true;
            }
            return false;
        }
    }
}
