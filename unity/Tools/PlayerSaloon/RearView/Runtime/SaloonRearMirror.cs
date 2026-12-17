using UnityEngine;
using UnityEngine.Rendering;

namespace PragueDrive
{
    // The saloon's interior mirror head (PR #311 case and glass, turned by
    // SaloonRearLens). Static finish by default; the optional live view
    // reuses CabinMirror's single-camera pass with the saloon lens. No
    // camera, target or component exists until the driver turns it on.
    sealed class SaloonRearMirror : MonoBehaviour
    {
        MeshRenderer glass, housing, windows;
        Mesh faceMesh, shellMesh;
        CabinMirror live;

        // cabin: the saloon cabin transform (body frame). trim and mirror:
        // the #311 cabin's Trim and Mirror materials. bodyWindows: the body
        // glazing renderer that the seat camera hides.
        internal static SaloonRearMirror Attach(Transform cabin, MeshRenderer bodyWindows, Material trim, Material mirror)
        {
            if (!cabin || !bodyWindows || !trim || !mirror) return null;
            var mount = new GameObject("saloonRearMirror");
            mount.transform.SetParent(cabin, false);
            var head = mount.AddComponent<SaloonRearMirror>();
            head.housing = head.Add("housing", SaloonRearLens.Housing(), trim, new Color32(43, 40, 38, 255), out head.shellMesh);
            head.glass = head.Add("glass", SaloonRearLens.Glass(), mirror, new Color32(154, 166, 173, 255), out head.faceMesh);
            head.windows = bodyWindows;
            return head;
        }

        MeshRenderer Add(string name, ReverseMirrorShape.Part part, Material material, Color32 tint, out Mesh mesh)
        {
            mesh = new Mesh { name = "Saloon mirror " + name };
            var positions = new Vector3[part.Positions.Count];
            var normals = new Vector3[positions.Length];
            var uvs = new Vector2[positions.Length];
            var colors = new Color32[positions.Length];
            for (int i = 0; i < positions.Length; i++)
            {
                var p = part.Positions[i];
                var n = part.Normals[i];
                positions[i] = new Vector3(p.X, p.Y, p.Z);
                normals[i] = new Vector3(n.X, n.Y, n.Z);
                if (i < part.Uvs.Count) uvs[i] = new Vector2(part.Uvs[i].X, part.Uvs[i].Y);
                colors[i] = tint;
            }
            mesh.SetVertices(positions);
            mesh.SetNormals(normals);
            mesh.SetUVs(0, uvs);
            mesh.colors32 = colors;
            mesh.SetTriangles(part.Indices, 0);
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            var child = new GameObject(name);
            child.transform.SetParent(transform, false);
            child.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = child.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = material;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            return renderer;
        }

        // Call once per LateUpdate from the seat view, like CrossoverRearMirror.
        internal bool UpdateView(Camera main, bool enabled, Transform vehicle)
        {
            bool active = enabled && gameObject.activeInHierarchy && !Application.isBatchMode;
            if (active && !live)
            {
                live = gameObject.AddComponent<CabinMirror>();
                live.ConfigureLens(glass, housing, windows, SaloonRearLens.Lens);
            }
            if (live) live.UpdateGlass(main, active, vehicle);
            return !live || !live.Failed;
        }

        void OnDestroy()
        {
            if (faceMesh) Destroy(faceMesh);
            if (shellMesh) Destroy(shellMesh);
        }
    }
}
