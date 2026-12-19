using PragueDrive.LookBack;

namespace PragueDrive
{
    /// <summary>
    /// A small pool of <see cref="KnockdownRagdoll"/> bodies for the street
    /// crowd. StreetCrowd calls <see cref="Apply"/> for each visible resident
    /// after solving their pose; when it returns true, draw <see cref="Frame"/>
    /// instead of the Stride pose. No allocation after construction.
    /// </summary>
    internal sealed class RagdollCrowd
    {
        /// <summary>Off-switch. Off draws the rigid topple as before.</summary>
        public bool On = true;
        internal const int DefaultCapacity = 8;
        internal readonly ResidentFrame Frame = new ResidentFrame(Stride.Bind.Length);
        readonly KnockdownRagdoll[] bodies;
        readonly int[] owner;
        readonly System.Numerics.Vector3[] standing = new System.Numerics.Vector3[KnockdownRagdoll.Count];
        readonly System.Numerics.Vector3[] toppled = new System.Numerics.Vector3[KnockdownRagdoll.Count];

        internal RagdollCrowd(int residents, int capacity = DefaultCapacity)
        {
            owner = new int[residents];
            for (int i = 0; i < residents; i++) owner[i] = -1;
            bodies = new KnockdownRagdoll[capacity];
            for (int i = 0; i < capacity; i++) bodies[i] = new KnockdownRagdoll();
        }

        internal int InUse
        {
            get
            {
                int n = 0;
                foreach (var body in bodies) if (body.Active) n++;
                return n;
            }
        }

        internal KnockdownRagdoll Body(int resident) => owner[resident] >= 0 ? bodies[owner[resident]] : null;

        /// <summary>
        /// pose holds the resident's solved standing pose. For a knocked
        /// resident this also topples it, as Stride.Topple did before, so the
        /// contact shadow and replay keep working. Returns true when the
        /// ragdoll draws this resident this frame (see Frame).
        /// </summary>
        internal bool Apply(int index, StreetLife.Resident person, Stride pose, DistrictGround ground, float dt)
        {
            int slot = owner[index];
            if (!On)
            {
                if (slot >= 0) Free(slot);
                if (person.Knocked) pose.Topple(person);
                return false;
            }
            KnockdownRagdoll body;
            if (person.Knocked)
            {
                KnockdownRagdoll.Read(pose, standing);
                var standOrigin = pose.Origin;
                pose.Topple(person);
                KnockdownRagdoll.Read(pose, toppled);
                if (slot < 0)
                {
                    slot = Claim(index);
                    if (slot < 0) return false;
                    body = bodies[slot];
                    body.Begin(index, person, pose, ground);
                    body.Advance(person, standing, toppled, standOrigin, person.Facing, ground, 0);
                }
                else
                {
                    body = bodies[slot];
                    body.Advance(person, standing, toppled, standOrigin, person.Facing, ground, dt);
                }
                body.Write(Frame, pose);
                return true;
            }
            if (slot < 0) return false;
            body = bodies[slot];
            KnockdownRagdoll.Read(pose, standing);
            if (!body.Advance(person, standing, standing, pose.Origin, person.Facing, ground, dt))
            {
                Free(slot);
                return false;
            }
            body.Write(Frame, pose);
            return true;
        }

        /// <summary>The resident left view: drop their body.</summary>
        internal void Forget(int index)
        {
            if (index < owner.Length && owner[index] >= 0) Free(owner[index]);
        }

        internal void Clear()
        {
            for (int i = 0; i < bodies.Length; i++) if (bodies[i].Active) Free(i);
        }

        void Free(int slot)
        {
            var body = bodies[slot];
            if (body.Resident >= 0) owner[body.Resident] = -1;
            body.Release();
        }

        // A free body. When all are in use the newcomer keeps the rigid
        // topple; stealing a body would make two residents trade it back and forth.
        int Claim(int index)
        {
            for (int i = 0; i < bodies.Length; i++)
            {
                if (bodies[i].Active) continue;
                owner[index] = i;
                return i;
            }
            return -1;
        }
    }
}
