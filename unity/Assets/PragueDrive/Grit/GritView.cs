using System;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    /// <summary>
    /// Draws the street grit around Anděl (see <see cref="StreetGrit"/>): one mesh per 48 m cell,
    /// so frustum culling works, with four submeshes. Pavement decals and soft wall stains use the
    /// shader's contact-decal blend like the crowd's footfalls. Litter and bins are solid, lit and
    /// cast shadows. Graffiti and posters are lit cutouts. Visual only: there is no collision.
    /// </summary>
    internal sealed class GritView : IDisposable
    {
        readonly GameObject root;
        readonly Texture2D groundArt, wallArt;
        readonly Material decals, solids, wallHard, wallSoft;
        readonly Mesh[] meshes;
        bool disposed;

        internal StreetGrit Placement { get; }

        internal GritView(Transform parent, DistrictGround ground, Shader surface)
        {
            if (ground == null) throw new ArgumentNullException(nameof(ground));
            if (surface == null) throw new ArgumentNullException(nameof(surface));
            root = new GameObject("Street grit");
            root.transform.SetParent(parent, false);
            try
            {
                Placement = new StreetGrit(ground);
                var cells = GritGeometry.Build(Placement, ground);
                groundArt = Atlas(GritAtlas.PaintGround(), GritAtlas.GroundSize, GritAtlas.GroundSize, "Grit ground");
                wallArt = Atlas(GritAtlas.PaintWall(), GritAtlas.WallWidth, GritAtlas.WallHeight, "Grit walls");

                decals = Blended(surface, groundArt, "Grit decals");
                wallSoft = Blended(surface, wallArt, "Grit wall grime");
                solids = new Material(surface) { name = "Grit litter and bins" };
                solids.SetTexture("_BaseMap", Texture2D.whiteTexture);
                solids.SetFloat("_Smoothness", .2f);
                solids.SetFloat("_Cull", (int)CullMode.Off);
                wallHard = new Material(surface) { name = "Graffiti and posters" };
                wallHard.SetTexture("_BaseMap", wallArt);
                wallHard.SetFloat("_Mode", 1);
                wallHard.SetFloat("_Smoothness", .1f);
                wallHard.SetFloat("_Cull", (int)CullMode.Off);
                // Submesh order of GritGeometry: decals, solids, hard wall, soft wall.
                var materials = new[] { decals, solids, wallHard, wallSoft };

                meshes = new Mesh[cells.Length];
                for (int i = 0; i < cells.Length; i++)
                {
                    var data = cells[i];
                    var mesh = Upload(data, "Grit " + data.CellX + "," + data.CellZ);
                    meshes[i] = mesh;
                    var cell = new GameObject("Grit " + data.CellX + "," + data.CellZ);
                    cell.transform.SetParent(root.transform, false);
                    cell.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var renderer = cell.AddComponent<MeshRenderer>();
                    renderer.sharedMaterials = materials;
                    // Decals and wall stains discard in the shadow pass, so only litter and bins cast.
                    renderer.shadowCastingMode = ShadowCastingMode.On;
                    renderer.receiveShadows = true;
                }
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        /// <summary>Show or hide the whole layer.</summary>
        internal bool Visible
        {
            get => root != null && root.activeSelf;
            set { if (root != null) root.SetActive(value); }
        }

        /// <summary>
        /// Brightness of the unlit decals, 1 in daylight. Blended decals ignore scene light, so a
        /// caller may lower this at dusk and night, or the dark stains would read lighter than the
        /// pavement around them.
        /// </summary>
        internal void SetDecalLight(float level)
        {
            var tint = new Color(level, level, level, 1f);
            if (decals) decals.SetColor("_BaseColor", tint);
            if (wallSoft) wallSoft.SetColor("_BaseColor", tint);
        }

        static Texture2D Atlas(byte[] rgba, int width, int height, string name)
        {
            // sRGB, with mipmaps so distant stains and posters do not shimmer.
            var texture = new Texture2D(width, height, TextureFormat.RGBA32, true, false) { name = name };
            texture.wrapMode = TextureWrapMode.Clamp;
            texture.filterMode = FilterMode.Trilinear;
            texture.anisoLevel = 4;
            texture.SetPixelData(rgba, 0);
            texture.Apply(true, true);
            return texture;
        }

        // The same transparent contact material the crowd uses for footfalls.
        static Material Blended(Shader surface, Texture2D art, string name)
        {
            var m = new Material(surface) { name = name };
            m.SetTexture("_BaseMap", art);
            m.SetFloat("_Mode", 2);
            m.SetFloat("_Contact", 1);
            m.SetFloat("_Cull", (int)CullMode.Off);
            m.SetFloat("_SrcBlend", (int)BlendMode.SrcAlpha);
            m.SetFloat("_DstBlend", (int)BlendMode.OneMinusSrcAlpha);
            m.SetFloat("_ZWrite", 0);
            m.SetOverrideTag("RenderType", "Transparent");
            m.renderQueue = (int)RenderQueue.Transparent;
            return m;
        }

        static Mesh Upload(GritMesh data, string name)
        {
            int n = data.Positions.Count;
            var positions = new Vector3[n];
            var normals = new Vector3[n];
            var uv = new Vector2[n];
            var colors = new Color32[n];
            for (int i = 0; i < n; i++)
            {
                var p = data.Positions[i]; var q = data.Normals[i]; var t = data.UV[i]; uint c = data.Colors[i];
                positions[i] = new Vector3(p.X, p.Y, p.Z);
                normals[i] = new Vector3(q.X, q.Y, q.Z);
                uv[i] = new Vector2(t.X, t.Y);
                colors[i] = new Color32((byte)c, (byte)(c >> 8), (byte)(c >> 16), (byte)(c >> 24));
            }
            var mesh = new Mesh { name = name, indexFormat = IndexFormat.UInt32 };
            mesh.vertices = positions;
            mesh.normals = normals;
            mesh.uv = uv;
            mesh.colors32 = colors;
            mesh.subMeshCount = data.Indices.Length;
            for (int s = 0; s < data.Indices.Length; s++) mesh.SetTriangles(data.Indices[s].ToArray(), s);
            mesh.RecalculateBounds();
            mesh.UploadMeshData(true);
            return mesh;
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            if (root) Object.Destroy(root);
            if (meshes != null) foreach (var mesh in meshes) if (mesh) Object.Destroy(mesh);
            foreach (var m in new[] { decals, solids, wallHard, wallSoft }) if (m) Object.Destroy(m);
            if (groundArt) Object.Destroy(groundArt);
            if (wallArt) Object.Destroy(wallArt);
        }
    }
}
