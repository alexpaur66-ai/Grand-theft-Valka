using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace PragueDrive
{
    // Packet 5: walk up to any parked car, press E, break in for a moment and
    // drive it away. The parked copy disappears and the car you stepped out of
    // stays where you left it for the rest of the session. No police, and
    // nobody is pulled out of a moving car. See Checks/TakeParked/README.md.
    public sealed partial class PragueGame
    {
        /// <summary>Off-switch for taking parked cars. Default on.</summary>
        public static bool TakeParkedCars = true;

        TakeParkedFleet takeFleet;
        readonly List<Mesh> takeMeshes = new List<Mesh>();
        readonly HashSet<int> hiddenParked = new HashSet<int>();
        bool takeBroken;
        internal string TakeParkedHint { get; private set; } = "";
        internal float TakeParkedProgress => takeFleet?.Progress ?? 0;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootTakeParked()
        {
            if (!TakeParkedCars || ScriptedRun || SceneManager.GetActiveScene().name != "Prague") return;
            if (FindFirstObjectByType<TakeParkedRunner>()) return;
            new GameObject("Take parked cars").AddComponent<TakeParkedRunner>();
        }

        bool TakeFree => State == Mode.Driving && OnFoot && !InTransit && !Indoors && !seats.Active &&
                         !CanEnter && Interaction.Length == 0;

        internal void StepTakeParked(float dt)
        {
            TakeParkedHint = "";
            if (!TakeParkedCars || takeBroken || Progress < Steps || ground == null || walk == null) return;
            try
            {
                takeFleet ??= new TakeParkedFleet(ground.Obstacles);
                var near = TakeFree ? takeFleet.Nearest(walk.X, walk.Z) : null;
                if (takeFleet.Target != null)
                {
                    var open = takeFleet.Advance(dt, near);
                    if (open != null) TakeCar(open);
                    else if (takeFleet.Target != null && Notice.Length == 0)
                        TakeParkedHint = "Breaking into the " + ParkedBodies.Name(takeFleet.Target.Style) +
                                         "    /    Step away to stop";
                    return;
                }
                if (near == null) return;
                if (Notice.Length == 0 && Pressed(KeyCode.E))
                {
                    if (near.Left) TakeCar(near);
                    else takeFleet.Begin(near);
                    return;
                }
                if (Notice.Length > 0) return;
                TakeParkedHint = near.Left ? "E    Get back in " + near.Name
                    : "E    Break into the " + near.Name;
            }
            catch (Exception error)
            {
                // A fault here must never stop the drive. Switch the feature off.
                takeBroken = true;
                takeFleet?.Cancel();
                Debug.LogException(error);
            }
        }

        void TakeCar(TakeParkedFleet.Slot slot)
        {
            if (Car.BodySpeed > WalkModel.MaxExitSpeed || !TakeFree) return;
            CloseGt();
            var leftBox = Car.ContactBox;
            var leftBody = Car.Body;
            int leftPaint = gt.Paint;
            var shell = CloneCurrentCar();
            if (!slot.Left && !HideParked(slot))
            {
                if (shell) Destroy(shell);
                Show("This car will not open");
                return;
            }
            if (slot.Left && slot.Shell is GameObject old) DestroyShell(old);
            takeFleet.Take(slot);
            takeFleet.Leave(leftBox, leftBody, leftPaint, shell);
            Car.SetObstacles(takeFleet.Obstacles());
            WalkIndexPatch.Remove(walk, slot.Box);
            WalkIndexPatch.Add(walk, leftBox);

            // Sit in the taken car, as ResetTo does for a teleport, but keep
            // the traffic, residents and signals running where they are.
            EndReplay(interrupted: true, resumeAudio: false);
            ResetParkingStop();
            CancelWalkBack();
            Challenges.Invalidate(Car, teleported: true);
            walk.Reset();
            walkingDrag = false;
            var box = slot.Box;
            Car.Reset(box.X, box.Z, Mathf.Atan2(box.S, box.C) * Mathf.Rad2Deg);
            if (Car.Body != slot.Body) SwitchVehicle(false, slot.Body);
            if (slot.Left && slot.Paint >= 0) gt.SetPaint(slot.Paint);
            gt.SetOccupied(true);
            Presentation.Snap(Car);
            Guide.Reset();
            skids.Reset();
            Street = Map.Closest(Car.X, Car.Z);
            Guide.Update(Car.X, Car.Z, Car.Yaw, Car.Speed, Street);
            Pin.Update(Car.X, Car.Z, false);
            rig.Snap(Ride);
            signals = default;
            PlaceCar(false, false);
            RecordReplayReset();
            Follow(0);
            Mix();
            Show(CarName + "    /    " + (slot.Left ? "Back in your car" : "Taken from the kerb"));
        }

        // A static copy of the player's current car: same paint, no lights,
        // cameras, sounds or scripts, and its own copy of any mesh the live
        // car reshapes each frame (the contact shadow).
        GameObject CloneCurrentCar()
        {
            var root = transform.Find(Car.IsSaloon ? "City saloon/Saloon" : Car.IsCrossover ? "Crossover/Crossover" : "Vltava");
            if (!root) return null;
            var copy = Instantiate(root.gameObject, transform, true);
            copy.name = "Left " + CarName;
            foreach (var b in copy.GetComponentsInChildren<Behaviour>(true)) b.enabled = false;
            foreach (var f in copy.GetComponentsInChildren<MeshFilter>(true))
                if (f.sharedMesh && f.sharedMesh.isReadable)
                {
                    var mesh = Instantiate(f.sharedMesh);
                    takeMeshes.Add(mesh);
                    f.sharedMesh = mesh;
                }
            var from = root.GetComponentsInChildren<Renderer>(true);
            var to = copy.GetComponentsInChildren<Renderer>(true);
            var block = new MaterialPropertyBlock();
            for (int i = 0; i < from.Length && i < to.Length; i++)
            {
                if (!from[i].HasPropertyBlock()) continue;
                from[i].GetPropertyBlock(block);
                to[i].SetPropertyBlock(block);
            }
            copy.SetActive(true);
            return copy;
        }

        void DestroyShell(GameObject shell)
        {
            foreach (var f in shell.GetComponentsInChildren<MeshFilter>(true))
                if (takeMeshes.Remove(f.sharedMesh)) Destroy(f.sharedMesh);
            Destroy(shell);
        }

        // Rebuild the shared Fleet/Parked batches without the taken cars.
        // The library's meshes are not readable on the CPU, so decode the
        // pack again; this runs once per car, at the end of the break-in.
        bool HideParked(TakeParkedFleet.Slot slot)
        {
            var parkedRoot = transform.Find("Parked");
            var asset = Resources.Load<TextAsset>("Fleet/Parked");
            if (!parkedRoot || !asset) return false;
            var filters = parkedRoot.GetComponentsInChildren<MeshFilter>(true);
            var cars = new List<DriveObstacle>(takeFleet.Parked.Count);
            foreach (var s in takeFleet.Parked) cars.Add(s.Box);
            var hidden = new HashSet<int>(hiddenParked) { slot.Serial };
            var entries = new List<(MeshPack.Entry info, Vector3[] v, Vector3[] n, Vector2[] uv, Color32[] c, int[] i, int count)>();
            MeshPack.Read(asset.bytes, JsonUtility.FromJson<MeshPack.Manifest>, g =>
            {
                var owners = ParkedMask.Owners(g.Positions, g.Indices, cars);
                bool touched = false;
                foreach (int o in owners) if (o >= 0 && hidden.Contains(o) && !hiddenParked.Contains(o)) { touched = true; break; }
                if (!touched) { entries.Add((g.Info, null, null, null, null, null, 0)); return; }
                var keep = new int[g.Indices.Length];
                int count = ParkedMask.Keep(g.Indices, owners, hidden.Contains, keep);
                int nv = g.Info.nv;
                var v = new Vector3[nv];
                var n = new Vector3[nv];
                for (int k = 0; k < nv; k++)
                {
                    v[k] = new Vector3(g.Positions[3 * k], g.Positions[3 * k + 1], g.Positions[3 * k + 2]);
                    n[k] = new Vector3(g.Normals[3 * k], g.Normals[3 * k + 1], g.Normals[3 * k + 2]);
                }
                var uv = new Vector2[nv];
                if (!g.UVs.IsEmpty) for (int k = 0; k < nv; k++) uv[k] = new Vector2(g.UVs[2 * k], g.UVs[2 * k + 1]);
                var c = new Color32[nv];
                for (int k = 0; k < nv; k++)
                    c[k] = g.Colors.IsEmpty ? new Color32(255, 255, 255, 255)
                        : new Color32(g.Colors[4 * k], g.Colors[4 * k + 1], g.Colors[4 * k + 2], g.Colors[4 * k + 3]);
                entries.Add((g.Info, v, n, uv, c, keep, count));
            });
            // MeshLibrary.Load nests batches by part in first-seen order.
            var ordered = new List<int>(entries.Count);
            var parts = new List<string>();
            foreach (var e in entries) if (!parts.Contains(e.info.part)) parts.Add(e.info.part);
            foreach (var part in parts)
                for (int k = 0; k < entries.Count; k++)
                    if (entries[k].info.part == part) ordered.Add(k);
            if (ordered.Count != filters.Length) return false;
            for (int k = 0; k < filters.Length; k++)
            {
                var info = entries[ordered[k]].info;
                if (!filters[k].sharedMesh || filters[k].sharedMesh.name != info.name ||
                    filters[k].sharedMesh.vertexCount != info.nv) return false;
            }
            for (int k = 0; k < filters.Length; k++)
            {
                var e = entries[ordered[k]];
                if (e.i == null) continue;
                var mesh = new Mesh { name = e.info.name };
                if (e.info.nv > ushort.MaxValue) mesh.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
                mesh.SetVertices(e.v);
                mesh.SetNormals(e.n);
                mesh.SetUVs(0, e.uv);
                mesh.SetColors(e.c);
                mesh.SetIndices(e.i, 0, e.count, MeshTopology.Triangles, 0);
                mesh.UploadMeshData(true);
                var previous = filters[k].sharedMesh;
                filters[k].sharedMesh = mesh;
                // The first replacement leaves the library's mesh to the library.
                if (takeMeshes.Remove(previous)) Destroy(previous);
                takeMeshes.Add(mesh);
            }
            hiddenParked.Add(slot.Serial);
            return true;
        }

        internal void DisposeTakeParked()
        {
            foreach (var mesh in takeMeshes) if (mesh) Destroy(mesh);
            takeMeshes.Clear();
        }
    }
}
