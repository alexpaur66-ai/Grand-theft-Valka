using System;
using System.Collections.Generic;
using System.Numerics;

namespace PragueDrive
{
    // The hidden-details photo hunt without Unity: the twenty rows, the
    // framing test, counting once, the pay at Fotografie and the switch.
    // Whether each detail is visible from a walkable point is proved by
    // Tools/Photo/Hunt/hunt.py --check on the baked meshes, not here.
    static class P
    {
        static int fails;

        static void Check(bool ok, string what)
        {
            Console.WriteLine($"{(ok ? "PASS" : "FAIL")}  {what}");
            if (!ok) fails++;
        }

        static void Main()
        {
            Table();
            Framing();
            Counting();
            Pay();
            Switch();
            Environment.Exit(fails);
        }

        const float Fov = 40, Aspect = 16f / 9;

        static Vector3 Aim(HuntSpot spot, Vector3 eye) => Vector3.Normalize(spot.Target - eye);

        static void Table()
        {
            var spots = PhotoHuntData.Spots;
            Check(spots.Length == 20, $"twenty details ({spots.Length})");
            var ids = new HashSet<string>();
            var titles = new HashSet<string>();
            bool fields = true, range = true, near = true, bounds = true, status = true;
            int seen = 0, estimated = 0;
            foreach (var s in spots)
            {
                ids.Add(s.Id); titles.Add(s.Title);
                fields &= s.Id.Length > 0 && s.Title.Length > 0 && s.Hint.Length > 0 && s.Source.Length > 20 && s.District.Length > 0;
                status &= s.Status == "seen" || s.Status == "estimated";
                if (s.Status == "seen") seen++; else estimated++;
                float d = (s.Stand - s.Target).Length();
                near &= d >= s.MinDistance && d <= s.MaxDistance;
                range &= s.MinDistance >= 1 && s.MaxDistance <= 60 && s.FaceTolerance > 0 && s.FaceTolerance < 120;
                // FreeDriveMap walker limits and the game's own extent.
                bounds &= s.Target.X > -432 && s.Target.X < 336 && s.Target.Z > -2160 && s.Target.Z < 192
                       && s.Stand.X > -432 && s.Stand.X < 336 && s.Stand.Z > -2160 && s.Stand.Z < 192
                       && s.Stand.Y < s.Target.Y + 3 && s.Stand.Y > s.Target.Y - 90;
            }
            Check(ids.Count == 20 && titles.Count == 20, "ids and titles are unique");
            Check(fields, "every row has an id, title, hint, district and a named source");
            Check(status, "status is only seen or estimated");
            Check(seen > 0 && estimated > 0, $"both labels used ({seen} seen, {estimated} estimated)");
            Check(range, "distance ranges and facing tolerances are sensible");
            Check(near, "each searched standing point lies inside its own distance range");
            Check(bounds, "targets and standing points are inside the walkable district");
        }

        static void Framing()
        {
            var hunt = new PhotoHunt(PhotoHuntData.Spots);
            bool all = true, wrongWay = true, behind = true, tooFar = true, tooClose = true, wide = true, blocked = true;
            foreach (var s in hunt.Spots)
            {
                var eye = s.Stand;
                all &= PhotoHunt.Frames(s, eye, Aim(s, eye), Fov, Aspect, null);
                behind &= !PhotoHunt.Frames(s, eye, -Aim(s, eye), Fov, Aspect, null);
                // 25 degrees off the middle is outside 80% of a 20 degree half field.
                var turned = Vector3.Transform(Aim(s, eye), Quaternion.CreateFromAxisAngle(Vector3.UnitY, 25 * MathF.PI / 180));
                wide &= !PhotoHunt.Frames(s, eye, turned, Fov, Aspect, null);
                // The far side of the detail from the facing line.
                var back = s.Target + (s.Target - eye);
                wrongWay &= !PhotoHunt.Frames(s, new Vector3(back.X, eye.Y, back.Z), Aim(s, new Vector3(back.X, eye.Y, back.Z)), Fov, Aspect, null);
                var far = s.Target + (eye - s.Target) * ((s.MaxDistance + 5) / (eye - s.Target).Length());
                tooFar &= !PhotoHunt.Frames(s, far, Aim(s, far), Fov, Aspect, null);
                if (s.MinDistance > 1.5f)
                {
                    var close = s.Target + (eye - s.Target) * ((s.MinDistance - 1f) / (eye - s.Target).Length());
                    tooClose &= !PhotoHunt.Frames(s, close, Aim(s, close), Fov, Aspect, null);
                }
                blocked &= !PhotoHunt.Frames(s, eye, Aim(s, eye), Fov, Aspect, (a, b) => false);
            }
            Check(all, "from its searched standing point, aimed at it, every detail frames");
            Check(behind, "looking away from a detail never counts");
            Check(wide, "a detail near the edge of the frame does not count");
            Check(wrongWay, "standing on the far side of the detail does not count");
            Check(tooFar, "too far away does not count");
            Check(tooClose, "too close does not count");
            Check(blocked, "a blocked line of sight does not count");
            var s0 = hunt.Spots[0];
            Vector3? seenEnd = null;
            PhotoHunt.Frames(s0, s0.Stand, Aim(s0, s0.Stand), Fov, Aspect, (a, b) => { seenEnd = b; return true; });
            Check(seenEnd.HasValue && (seenEnd.Value - s0.Target).Length() > .3f && (seenEnd.Value - s0.Target).Length() < 1f,
                "the line of sight stops just short of the wall the detail is on");
            Check(!PhotoHunt.Frames(s0, s0.Stand, Aim(s0, s0.Stand), Fov, 0, null) && !PhotoHunt.Frames(s0, s0.Stand, Vector3.Zero, Fov, Aspect, null),
                "a bad aspect or look vector is refused");
        }

        static void Counting()
        {
            var hunt = new PhotoHunt(PhotoHuntData.Spots);
            var s = hunt.Spots[3];
            var hit = hunt.Take(s.Stand, Aim(s, s.Stand), Fov, Aspect, null);
            Check(hit.HasValue && hit.Value.Index == 3 && hit.Value.New && hunt.Found == 1 && hunt.Has(3), "a framed photo counts the detail");
            Check(hunt.Toast(hit.Value).Contains("1 of 20") && hunt.Toast(hit.Value).Contains(s.Title), "the toast names it and the count");
            var again = hunt.Take(s.Stand, Aim(s, s.Stand), Fov, Aspect, null);
            Check(again.HasValue && !again.Value.New && hunt.Found == 1, "a second photo of it counts once");
            Check(hunt.Toast(again.Value).Contains("already"), "the repeat says so");
            var away = hunt.Take(s.Stand, -Aim(s, s.Stand), Fov, Aspect, null);
            Check(!away.HasValue && hunt.Found == 1, "a photo of something else counts nothing");
            Check(hunt.Saved == 1 << 3, "one bit per detail is saved");
            var other = new PhotoHunt(PhotoHuntData.Spots);
            other.Restore(hunt.Saved);
            Check(other.Found == 1 && other.Has(3) && !other.Has(2), "the saved bits come back");
            other.Restore(0);
            Check(other.Found == 0, "restoring nothing clears the finds");
        }

        static void Pay()
        {
            var hunt = new PhotoHunt(PhotoHuntData.Spots);
            var wallet = new Wallet();
            Check(hunt.Owed == 0 && hunt.Claim(wallet) == "" && wallet.Crowns == Wallet.Start, "nothing owed before the first find");
            for (int i = 0; i < 3; i++) hunt.Take(hunt.Spots[i].Stand, Aim(hunt.Spots[i], hunt.Spots[i].Stand), Fov, Aspect, null);
            Check(hunt.Owed == 3 * PhotoHunt.PerFind, $"three finds owe {3 * PhotoHunt.PerFind}");
            string text = hunt.Claim(wallet);
            Check(wallet.Crowns == Wallet.Start + 3 * PhotoHunt.PerFind && text.Contains("3 details"), "the shop pays them into the wallet");
            Check(hunt.Claim(wallet) == "" && wallet.Crowns == Wallet.Start + 3 * PhotoHunt.PerFind, "they are paid once");
            for (int i = 3; i < 19; i++) hunt.Take(hunt.Spots[i].Stand, Aim(hunt.Spots[i], hunt.Spots[i].Stand), Fov, Aspect, null);
            Check(hunt.Found == 19 && !hunt.Complete && hunt.Owed == 16 * PhotoHunt.PerFind, "nineteen finds owe no set bonus");
            hunt.Claim(wallet);
            var last = hunt.Spots[19];
            var hit = hunt.Take(last.Stand, Aim(last, last.Stand), Fov, Aspect, null);
            Check(hunt.Complete && hit.HasValue && hunt.Toast(hit.Value).Contains("20 of 20") && hunt.Toast(hit.Value).Contains("set bonus"), "the last find completes the set");
            int before = wallet.Crowns;
            Check(hunt.Owed == PhotoHunt.PerFind + PhotoHunt.SetBonus, "the set bonus is owed with the last find");
            string done = hunt.Claim(wallet);
            Check(wallet.Crowns == before + PhotoHunt.PerFind + PhotoHunt.SetBonus && done.Contains("all 20 found"), "the shop pays the set bonus");
            Check(hunt.Claim(wallet) == "" && hunt.Owed == 0, "the set bonus is paid once");
            bool threw = false;
            try { hunt.Claim(null); } catch (ArgumentNullException) { threw = true; }
            Check(threw, "a missing wallet is refused");
            var restored = new PhotoHunt(PhotoHuntData.Spots);
            restored.Restore(hunt.Saved);
            Check(restored.Complete && restored.Owed == 20 * PhotoHunt.PerFind + PhotoHunt.SetBonus, "a restored full set is owed again in a new session, as the wallet is");
        }

        static void Switch()
        {
            var hunt = new PhotoHunt(PhotoHuntData.Spots) { Enabled = false };
            var s = hunt.Spots[0];
            Check(!hunt.Take(s.Stand, Aim(s, s.Stand), Fov, Aspect, null).HasValue && hunt.Found == 0, "when off, no photo counts");
            hunt.Enabled = true;
            hunt.Take(s.Stand, Aim(s, s.Stand), Fov, Aspect, null);
            hunt.Enabled = false;
            var wallet = new Wallet();
            Check(hunt.Claim(wallet) == "" && wallet.Crowns == Wallet.Start, "when off, the shop pays nothing");
            bool bad = false;
            try { new PhotoHunt(Array.Empty<HuntSpot>()); } catch (ArgumentException) { bad = true; }
            Check(bad, "an empty table is refused");
        }
    }
}
