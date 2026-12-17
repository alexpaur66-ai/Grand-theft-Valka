using System;
using UnityEngine;

namespace PragueDrive
{
    // The enclosed bay is explicitly opted in. A camera overhang by itself
    // does not describe side walls or which direction is open to the street.
    internal sealed class ShelterLight : IDisposable
    {
        const float NearDistance = 100f;
        static readonly int PoseKey = Shader.PropertyToID("_PragueCoverPose");
        static readonly int BoxKey = Shader.PropertyToID("_PragueCoverBox");
        static readonly int PortalKey = Shader.PropertyToID("_PragueCoverPortal");
        static readonly int BackKey = Shader.PropertyToID("_PragueCoverBack");
        static ShelterLight owner;
        readonly Vector4 pose, box, portal, back;
        readonly bool configured;
        bool active;

        internal ShelterLight(CoveredBay bay)
        {
            configured = bay.Configured;
            pose = new Vector4(bay.X, bay.Z, bay.S, bay.C);
            box = new Vector4(bay.FrontHalfWidth, bay.Depth, bay.Ceiling, configured ? 1 : 0);
            portal = new Vector4(bay.DoorHalfWidth, bay.DoorHead, bay.Floor, bay.FloorSlope);
            back = new Vector4(bay.BackLeft, bay.BackRight, bay.BackDepthLeft, bay.BackDepthRight);
            owner = this;
            Clear();
        }

        internal void Update(Vector3 eye)
        {
            if (!configured || owner != this) return;
            float x = eye.x - pose.x, z = eye.z - pose.y;
            bool near = x * x + z * z <= NearDistance * NearDistance;
            if (near == active) return;
            active = near;
            if (!active) { Clear(); return; }
            Shader.SetGlobalVector(PoseKey, pose);
            Shader.SetGlobalVector(PortalKey, portal);
            Shader.SetGlobalVector(BackKey, back);
            Shader.SetGlobalVector(BoxKey, box);
        }

        static void Clear()
        {
            Shader.SetGlobalVector(BoxKey, Vector4.zero);
            Shader.SetGlobalVector(PoseKey, Vector4.zero);
            Shader.SetGlobalVector(PortalKey, Vector4.zero);
            Shader.SetGlobalVector(BackKey, Vector4.zero);
        }

        internal void Suspend()
        {
            if (owner != this) return;
            active = false;
            Clear();
        }

        public void Dispose()
        {
            if (owner != this) return;
            owner = null;
            Clear();
        }
    }
}
