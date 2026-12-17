using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.Rendering;
using Object = UnityEngine.Object;

namespace PragueDrive
{
    // The caller owns the returned hierarchy. This library owns its shared
    // meshes and materials and should be disposed after the last instance.
    public sealed class MeshLibrary : IDisposable
    {
        sealed class Batch
        {
            public Mesh Mesh;
            public Material Material;
            public string Part;
            public bool Cast;
        }

        readonly Dictionary<string, List<Batch>> packs = new Dictionary<string, List<Batch>>();
        readonly Dictionary<(string, string, float, float, bool, int), Material> materials =
            new Dictionary<(string, string, float, float, bool, int), Material>();
        readonly List<Mesh> movingShadows = new List<Mesh>();
        readonly Shader surface;
        const int RoadContactFinish = 16, TramSaloonFinish = 17;
        readonly Texture2D city, street, roadContact;
        bool disposed;
        internal MeshPack.Consumer ObserveFixtures { get; set; }

        public MeshLibrary()
        {
            city = Resources.Load<Texture2D>("Shaders/Reflections");
            street = Resources.Load<Texture2D>("Shaders/StreetMask");
            roadContact = Resources.Load<Texture2D>("Smichov/ContactDetail");
            surface = Resources.Load<Shader>("Shaders/PragueSurface");
            if (surface == null) surface = Shader.Find("Prague Drive/Surface");
            if (surface == null) throw new InvalidOperationException("Missing the Prague Drive surface shader.");
        }

        public GameObject Load(string key, Transform parent, Action<string, MeshRenderer> onBatch = null)
        {
            if (disposed) throw new ObjectDisposedException(nameof(MeshLibrary));
            if (!packs.TryGetValue(key, out var batches))
            {
                batches = Decode(key);
                packs.Add(key, batches);
            }
            var root = Child(Path.GetFileName(key), parent);
            var parts = new Dictionary<string, Transform>();
            try
            {
                foreach (var batch in batches)
                {
                    if (!parts.TryGetValue(batch.Part, out Transform part))
                    {
                        part = Child(batch.Part, root.transform).transform;
                        parts.Add(batch.Part, part);
                    }
                    var child = Child(batch.Mesh.name, part);
                    var mesh = batch.Mesh;
                    if (batch.Part == "shadow")
                    {
                        // Each GT can conform its contact patch to a different slope.
                        mesh = Object.Instantiate(mesh);
                        mesh.MarkDynamic();
                        movingShadows.Add(mesh);
                    }
                    child.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var renderer = child.AddComponent<MeshRenderer>();
                    renderer.sharedMaterial = batch.Material;
                    renderer.receiveShadows = batch.Cast;
                    renderer.shadowCastingMode = batch.Cast ? ShadowCastingMode.On : ShadowCastingMode.Off;
                    onBatch?.Invoke(batch.Part, renderer);
                }
                return root;
            }
            catch
            {
                Object.Destroy(root);
                throw;
            }
        }

        static GameObject Child(string name, Transform parent)
        {
            var child = new GameObject(name);
            child.transform.SetParent(parent, false);
            return child;
        }

        List<Batch> Decode(string key)
        {
            var asset = Resources.Load<TextAsset>(key);
            if (asset == null) throw new FileNotFoundException($"Missing mesh pack Resources/{key}.bytes.");
            var batches = new List<Batch>();
            var upload = new UploadBuffer();
            try
            {
                MeshPack.Read(asset.bytes, JsonUtility.FromJson<MeshPack.Manifest>, geometry =>
                {
                    var item = geometry.Info;
                    if (MeshPack.IsFixtureBatch(key, item)) ObserveFixtures?.Invoke(geometry);
                    var batch = new Batch
                    {
                        Material = Finish(key, item),
                        Part = item.part,
                        Cast = item.mode == "solid" || item.mode == "cutout",
                        Mesh = new Mesh { name = item.name }
                    };
                    batches.Add(batch);
                    upload.Copy(geometry, batch.Mesh);
                });
                return batches;
            }
            catch
            {
                foreach (var batch in batches) Object.Destroy(batch.Mesh);
                throw;
            }
        }

        // Keep the physical finish separate from the tint. Headlights, wheels
        // and body panels can all share the same swatch without reflecting alike.
        int SurfaceKind(string pack, MeshPack.Entry item) => item.texture switch
        {
            "Car/Lenses" => 3,
            "Smichov/Asphalt" when roadContact && pack == "Smichov/Street" && item.name != "asphalt Pod Děvínem garage"
                => RoadContactFinish,
            "Smichov/Asphalt" or "Smichov/Footway" => 4,
            "Smichov/Setts" => 5,
            "Smichov/Mosaic" => 6,
            "Smichov/TactilePaving" => 6,
            "Smichov/Verge" => 7,
            "Smichov/LeafCanopy" => 8,
            "Architecture/AndelGlass" => 9,
            "Smichov/FacadeBays" => 10,
            "Smichov/FacadeLime" => 11,
            "Architecture/AndelShops" => 13,
            "Smichov/Paint" when item.name == "Andel zebra" => 15,
            _ when pack == "Transit/Tram" && item.mode == "solid" &&
                item.name is "Saloon floor and ceiling" or "Driver and passengers" or "Seated riders"
                => TramSaloonFinish,
            _ => item.name switch { "paint" => 1, "chrome" => 2, "glass" => 12, "flat" => 14, _ => 0 }
        };

        Material Finish(string pack, MeshPack.Entry item)
        {
            int kind = SurfaceKind(pack, item);
            // Tools/Architecture/WindowLife: the Ženské domovy sashes get their own material.
            bool life = kind == 10 && pack == "Smichov/Domovy";
            var key = (item.texture, item.mode, item.smoothness, item.metallic, item.doubleSided, life ? -10 : kind);
            if (materials.TryGetValue(key, out var existing)) return existing;
            var map = item.texture.Length == 0 ? Texture2D.whiteTexture : Resources.Load<Texture2D>(item.texture);
            if (map == null) throw new FileNotFoundException($"Missing texture Resources/{item.texture} for {item.name}.");
            bool glass = item.mode == "glass", cutout = item.mode == "cutout";
            var mat = new Material(surface) { name = "Prague Drive " + item.name };
            materials.Add(key, mat);
            mat.SetTexture("_BaseMap", map);
            mat.SetFloat("_Finish", kind);
            if (life) mat.SetFloat("_WindowLife", 1);
            if (kind == 8) mat.EnableKeyword("PRAGUE_BREEZE");
            if (city) mat.SetTexture("_CityMap", city);
            if (street) mat.SetTexture("_StreetMask", street);
            if (kind == RoadContactFinish) mat.SetTexture("_ContactDetail", roadContact);
            mat.SetColor("_BaseColor", Color.white);
            mat.SetFloat("_Smoothness", item.smoothness);
            mat.SetFloat("_Metallic", item.metallic);
            mat.SetFloat("_Cull", item.doubleSided ? (int)CullMode.Off : (int)CullMode.Back);
            mat.SetFloat("_Mode", cutout ? 1 : glass ? 2 : item.mode == "unlit" ? 3 : 0);
            mat.SetFloat("_Contact", item.texture == "Car/Contact" ? 1 : 0);
            mat.SetFloat("_SrcBlend", glass ? (int)BlendMode.SrcAlpha : (int)BlendMode.One);
            mat.SetFloat("_DstBlend", glass ? (int)BlendMode.OneMinusSrcAlpha : (int)BlendMode.Zero);
            mat.SetFloat("_ZWrite", glass ? 0 : 1);
            mat.SetOverrideTag("RenderType", glass ? "Transparent" : cutout ? "TransparentCutout" : "Opaque");
            mat.renderQueue = (int)(glass ? RenderQueue.Transparent : cutout ? RenderQueue.AlphaTest : RenderQueue.Geometry);
            return mat;
        }

        // Unity copies these arrays into each mesh. Reuse scratch space across
        // all draw calls in a district and free CPU copies after GPU upload.
        sealed class UploadBuffer
        {
            Vector3[] vectors = Array.Empty<Vector3>();
            Vector2[] uv = Array.Empty<Vector2>();
            Color32[] colors = Array.Empty<Color32>();
            int[] indices = Array.Empty<int>();

            public void Copy(MeshPack.Geometry data, Mesh mesh)
            {
                int n = data.Info.nv, count = data.Info.ni;
                if (vectors.Length < n)
                {
                    int capacity = Math.Max(n, vectors.Length * 2);
                    vectors = new Vector3[capacity];
                    uv = new Vector2[capacity];
                    colors = new Color32[capacity];
                }
                if (indices.Length < count) indices = new int[Math.Max(count, indices.Length * 2)];
                if (n > ushort.MaxValue) mesh.indexFormat = IndexFormat.UInt32;
                MemoryMarshal.Cast<float, Vector3>(data.Positions).CopyTo(vectors);
                mesh.SetVertices(vectors, 0, n);
                MemoryMarshal.Cast<float, Vector3>(data.Normals).CopyTo(vectors);
                mesh.SetNormals(vectors, 0, n);
                if (data.UVs.IsEmpty) Array.Clear(uv, 0, n);
                else MemoryMarshal.Cast<float, Vector2>(data.UVs).CopyTo(uv);
                mesh.SetUVs(0, uv, 0, n);
                if (data.Colors.IsEmpty) Array.Fill(colors, new Color32(255, 255, 255, 255), 0, n);
                else MemoryMarshal.Cast<byte, Color32>(data.Colors).CopyTo(colors);
                mesh.SetColors(colors, 0, n);
                data.Indices.CopyTo(indices);
                mesh.SetIndices(indices, 0, count, MeshTopology.Triangles, 0);
                if (data.Info.texture == "Smichov/LeafCanopy")
                {
                    // Keep tips inside the culling box at full bend (36 mm).
                    var bounds = mesh.bounds;
                    bounds.Expand(new Vector3(.08f, 0, .08f));
                    mesh.bounds = bounds;
                }
                // The tram binds this shared skin once after loading its coach.
                if (data.Info.part != "shadow" && data.Info.part != "passengers")
                    mesh.UploadMeshData(true);
            }
        }

        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            foreach (var pack in packs.Values)
                foreach (var batch in pack) Object.Destroy(batch.Mesh);
            foreach (var mesh in movingShadows) Object.Destroy(mesh);
            foreach (var mat in materials.Values) Object.Destroy(mat);
            packs.Clear();
            materials.Clear();
            movingShadows.Clear();
        }
    }
}
