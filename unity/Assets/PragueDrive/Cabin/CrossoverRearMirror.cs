using UnityEngine;
using UnityEngine.Rendering;
using Shape = PragueDrive.ReverseMirrorShape;

namespace PragueDrive
{
    // The physical mirror is visible from either side of the windscreen.
    // The optional camera replaces only the cabin-facing glass finish.
    sealed class CrossoverRearMirror : MonoBehaviour
    {
        MeshRenderer glass, housing, windows;
        Mesh faceMesh, shellMesh;
        CabinMirror live;

        internal static CrossoverRearMirror Attach(Transform cabin, MeshRenderer bodyWindows)
        {
            var ebonite = cabin.Find("ebonite")?.GetComponent<MeshRenderer>();
            var alloy = cabin.Find("alloy")?.GetComponent<MeshRenderer>();
            if (!bodyWindows || !ebonite || !alloy) return null;

            var mount = new GameObject("rearMirror");
            mount.transform.SetParent(cabin, false);
            var mirror = mount.AddComponent<CrossoverRearMirror>();
            // The cockpit packs their finish colours per vertex. Supply the
            // same dark polymer and satin silver ranges on the new meshes.
            mirror.housing = mirror.Add("housing", Shape.Housing(), ebonite.sharedMaterial,
                                       new Color32(40, 44, 49, 255), out mirror.shellMesh);
            mirror.glass = mirror.Add("glass", Shape.Glass(), alloy.sharedMaterial,
                                     new Color32(143, 151, 157, 255), out mirror.faceMesh);
            mirror.windows = bodyWindows;
            return mirror;
        }

        MeshRenderer Add(string name, Shape.Part part, Material material, Color32 tint, out Mesh mesh)
        {
            mesh = new Mesh { name = "Crossover mirror " + name };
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

        internal bool UpdateView(Camera main, bool enabled, Transform vehicle)
        {
            bool active = enabled && gameObject.activeInHierarchy && !Application.isBatchMode;
            if (active && !live)
            {
                live = gameObject.AddComponent<CabinMirror>();
                live.ConfigureCrossover(glass, housing, windows);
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
