using System;
using UnityEngine;
using UnityEngine.Rendering;
using Shape = PragueDrive.ReverseMirrorShape;

namespace PragueDrive
{
    // The crossover's interior mirror. The housing and glass are built once
    // from ReverseMirrorShape under the cockpit; the live view reuses the GT's
    // CabinMirror with a planar-reflection lens. With the live mirror off (or
    // unavailable) the glass keeps the cockpit's satin alloy, which shows the
    // street reflection probe: the low-cost fallback, as on the GT.
    sealed class CrossoverRearMirror
    {
        readonly GameObject cockpit;
        CabinMirror live;

        public CrossoverRearMirror(Transform cabin)
        {
            cockpit = cabin.gameObject;
            var ebonite = cabin.Find("ebonite")?.GetComponent<MeshRenderer>();
            var alloy = cabin.Find("alloy")?.GetComponent<MeshRenderer>();
            if (!ebonite || !alloy) throw new InvalidOperationException("Missing crossover cabin finishes.");
            var mount = new GameObject("rearMirror");
            mount.transform.SetParent(cabin, false);
            Add(mount.transform, "housing", Shape.Housing(), ebonite.sharedMaterial);
            Add(mount.transform, "glass", Shape.Glass(), alloy.sharedMaterial);
        }

        static Vector3 U(System.Numerics.Vector3 v) => new Vector3(v.X, v.Y, v.Z);

        static void Add(Transform parent, string name, Shape.Part part, Material material)
        {
            var mesh = new Mesh { name = "Crossover mirror " + name };
            var positions = new Vector3[part.Positions.Count];
            var normals = new Vector3[positions.Length];
            var uvs = new Vector2[positions.Length];
            for (int i = 0; i < positions.Length; i++)
            {
                positions[i] = U(part.Positions[i]);
                normals[i] = U(part.Normals[i]);
                uvs[i] = i < part.Uvs.Count ? new Vector2(part.Uvs[i].X, part.Uvs[i].Y) : Vector2.zero;
            }
            mesh.SetVertices(positions);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.SetTriangles(part.Indices, 0);
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            var child = new GameObject(name);
            child.transform.SetParent(parent, false);
            child.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = child.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
        }

        // Same contract as GtCabin.UpdateMirror: called once from LateUpdate.
        public bool Update(Camera main, bool enabled, Transform vehicle)
        {
            bool active = enabled && cockpit.activeInHierarchy && !Application.isBatchMode;
            if (active && !live)
            {
                live = cockpit.AddComponent<CabinMirror>();
                Shape.LensBasis(out var f, out _, out var up);
                live.Configure("rearMirror/glass", U(Shape.VirtualEye), Quaternion.LookRotation(U(f), U(up)),
                               Shape.HorizontalFov, Shape.Near, Shape.Width, Shape.Height);
            }
            if (live) live.UpdateGlass(main, active, vehicle);
            return !live || !live.Failed;
        }
    }
}
