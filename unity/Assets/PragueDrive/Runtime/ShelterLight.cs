using System;
using System.Globalization;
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

        internal ShelterLight(TextAsset resource)
        {
            if (resource)
            {
                string[] lines = resource.text.Trim().Split('\n');
                const string header = "x,z,yaw,frontHalfWidth,depth,ceiling,doorHalfWidth,doorHead,floorY,floorSlopeX,backLeft,backRight,backDepthLeft,backDepthRight";
                if (lines.Length != 2 || lines[0].Trim() != header)
                    throw new FormatException("CoveredLighting must describe a single enclosed cover.");
                string[] cells = lines[1].Trim().Split(',');
                if (cells.Length != 14) throw new FormatException("Expected 14 CoveredLighting coordinates.");
                float[] v = Array.ConvertAll(cells, cell => float.Parse(cell, CultureInfo.InvariantCulture));
                if (Array.Exists(v, value => float.IsNaN(value) || float.IsInfinity(value)) ||
                    v[3] <= v[6] || v[6] <= 0 || v[4] <= 0 || v[11] <= v[10] ||
                    v[5] <= v[7] || v[7] <= v[8] || v[12] <= 0 || v[13] <= 0 ||
                    Math.Max(v[12], v[13]) > v[4])
                    throw new FormatException("Invalid CoveredLighting spans or heights.");
                float yaw = Mathf.Deg2Rad * v[2];
                pose = new Vector4(v[0], v[1], Mathf.Sin(yaw), Mathf.Cos(yaw));
                box = new Vector4(v[3], v[4], v[5], 1);
                portal = new Vector4(v[6], v[7], v[8], v[9]);
                back = new Vector4(v[10], v[11], v[12], v[13]);
                configured = true;
            }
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
