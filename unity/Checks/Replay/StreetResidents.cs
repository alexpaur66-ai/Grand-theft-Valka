using System;
using System.Numerics;
using PragueDrive.LookBack;

static class StreetResidents
{
    static void Require(bool ok, string message)
    {
        if (!ok) throw new InvalidOperationException(message);
    }

    static ResidentFrame[] Frames(StreetLifeTape tape)
    {
        var frames = new ResidentFrame[tape.Slots];
        for (int i = 0; i < frames.Length; i++) frames[i] = new ResidentFrame(tape.JointCount);
        return frames;
    }

    static void Person(StreetLifeTape tape, int id, Vector3 position, int batch = 10, bool umbrella = false,
                       Quaternion rotation = default, float distance = 10)
    {
        tape.Stage(id, distance, batch, umbrella ? 3 : 2, umbrella, umbrella ? 1 : 0,
            position, rotation, new Vector3(.93f, 1.01f, 1.02f), new Vector3(.55f, 1.3f, .12f), Quaternion.Identity);
        tape.StageJoint(id, 0, new Vector3(.1f, 1.8f, .14f), rotation);
        tape.StageJoint(id, 1, new Vector3(.4f, .01f, -.12f), Quaternion.Identity);
    }

    internal static void PoseAndAppearance()
    {
        var tape = new StreetLifeTape(3, 4, 2);
        var frames = Frames(tape);
        var root = new Vector3(15, 1.4f, -26);
        var rotation = Quaternion.CreateFromAxisAngle(Vector3.UnitY, 1.3f);
        Person(tape, 2, root, rotation: rotation);
        tape.Commit(0);
        tape.BeginStage();
        Person(tape, 2, root + new Vector3(.16f, .04f, .04f), batch: 11, umbrella: true,
            rotation: Quaternion.Negate(rotation));
        Person(tape, 1, new Vector3(8, 1, -16), batch: 12, umbrella: true);
        tape.Commit(.1);

        Require(tape.TrySample(.049, frames), "Interpolated resident pose missing");
        var f = frames[0];
        Require(f.Visible && f.Resident == 2 && !f.CarryUmbrella && f.Batch == 10 && f.UmbrellaStyle == 2 &&
            !frames[1].Visible, "A new mesh, umbrella or resident appeared before its frame");
        Require(Vector3.Distance(f.Origin, root + .49f * new Vector3(.16f, .04f, .04f)) < .0001f &&
            Math.Abs(Quaternion.Dot(f.Rotation, rotation)) > .99999f &&
            Vector3.Distance(f.Points[0], new Vector3(.1f, 1.8f, .14f)) < .0001f,
            "Body or joints did not interpolate with the shortest quaternion path");
        Require(tape.TrySample(.1, frames) && f.Visible && f.Resident == 2 && f.CarryUmbrella && f.Batch == 11 &&
            f.UmbrellaStyle == 3 && f.Open == 1 && frames[1].Visible && frames[1].Resident == 1,
            "Recorded clothes and umbrella did not reach their own residents");
        var grip = new Vector3(.55f, 1.3f, .12f) * new Vector3(.93f, 1.01f, 1.02f);
        Require(Vector3.Distance(f.UmbrellaWorld, f.Origin + Vector3.Transform(grip, rotation)) < .0002f &&
            Math.Abs(Quaternion.Dot(f.UmbrellaWorldRotation, f.Rotation)) > .99999f,
            "The rigid canopy drifted off the scaled resident grip");
    }

    internal static void CutsAndClear()
    {
        var tape = new StreetLifeTape(2, 3, 2);
        var frames = Frames(tape);
        Person(tape, 0, Vector3.Zero);
        tape.Commit(0);
        tape.BeginStage();
        Person(tape, 0, new Vector3(.1f, 0, 0));
        tape.Commit(.1);
        tape.TrySample(.09, frames);
        var f = frames[0];
        ushort earlier = f.Epoch;

        tape.BeginStage();
        Person(tape, 0, new Vector3(.1f, 3, 0), umbrella: true);
        Person(tape, 1, new Vector3(15, float.NaN, 2));
        tape.Commit(.1, discontinuity: true);
        Require(tape.TrySample(.099, frames) && f.Visible && f.Epoch == earlier && f.Origin.Y == 0,
            "A same-time cut lost its old side or blended with the new pose");
        Require(tape.TrySample(.1, frames) && f.Visible && f.Epoch != earlier && f.Origin.Y == 3 &&
            f.CarryUmbrella && !frames[1].Visible, "A teleport or invalid resident leaked across epochs");

        tape.BeginStage();
        Person(tape, 0, new Vector3(.1f, 6, 0));
        earlier = f.Epoch;
        tape.Commit(.18);
        Require(tape.TrySample(.179, frames) && f.Epoch == earlier && f.Origin.Y == 3 &&
            tape.TrySample(.18, frames) && f.Epoch != earlier && f.Origin.Y == 6,
            "A jump between floors must cut even if the X and Z positions match");

        tape.BeginStage();
        tape.Commit(.21);
        Require(tape.TrySample(.21, frames) && !f.Visible, "A departed resident survived in the old slot");
        tape.Clear();
        Require(tape.Count == 0 && !tape.TrySample(.1, frames),
            "Old poses remain accessible after a seat, paint or body clear");
        tape.Commit(0);
        Require(tape.TrySample(0, frames) && !f.Visible, "A clear reused a prior staged resident");
    }

    internal static void BoundedCrowd()
    {
        const int localResidents = 62;
        var tape = new StreetLifeTape(64, 66, 2);
        var frames = Frames(tape);
        // Changing the last few visible residents every 144 Hz frame used
        // to force an extra ring sample and erase the start of a 10 s clip.
        void Draw(int frame)
        {
            tape.BeginStage();
            for (int r = 0; r < localResidents; r++)
                Person(tape, r, new Vector3(r, 0, frame / 240f), distance: r);
            Person(tape, localResidents + frame % 4, new Vector3(70, 0, frame / 240f), distance: 200);
            tape.Commit(frame / 144.0);
            tape.TrySample(tape.Newest, frames);
        }

        Draw(0);
        Draw(1);
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 2; i <= 2400; i++) Draw(i);
        Require(GC.GetAllocatedBytesForCurrentThread() == before, "Resident capture or sampling allocated at steady state");
        Require(tape.Newest - tape.Oldest >= 11.99 && tape.Count <= tape.Capacity,
            "Crowd churn shortened the recorded clip");
        ushort epoch = frames[0].Epoch;
        Require(tape.TrySample(tape.Newest - 10, frames) && frames[0].Epoch == epoch && frames[0].Resident == 0,
            "A nearby resident lost identity after crowd churn or a backward seek");
        ulong known = 0;
        int count = 0;
        foreach (var f in frames)
        {
            if (!f.Visible) continue;
            ++count;
            if (f.Resident < localResidents) known |= 1UL << f.Resident;
        }
        Require(known == (1UL << localResidents) - 1 && count == localResidents + 1,
            "Residents disappeared or appeared twice when the nearest actors changed");
    }
}
