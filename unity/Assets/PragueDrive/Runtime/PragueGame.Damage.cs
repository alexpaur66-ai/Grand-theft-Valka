using System;
using UnityEngine;

namespace PragueDrive
{
    // Body dents for the player car. Starts itself after the scene loads,
    // reads PragueGame.Car, and when the car hits something hard enough it
    // dents a runtime clone of the body paint mesh with DentModel (a port of
    // SoftMeshLight, see Tools/Damage/THIRD-PARTY.md). The shared mesh is
    // never touched. Dents are cleared when the car body changes (F5) or the
    // car jumps further in one frame than it can drive (respawn, teleport).
    // Not started in batch or Smoke runs. Set Enabled false to stop new dents.
    //
    // Not compiled in Unity. The part and mesh names below follow GtView.
    public sealed partial class PragueGame
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void BootDamage()
        {
            if (Application.isBatchMode) return;
            if (Array.IndexOf(Environment.GetCommandLineArgs(), PragueSmokeChecks.Flag) >= 0) return;
            if (UnityEngine.SceneManagement.SceneManager.GetActiveScene().name != "Prague") return;
            if (!FindFirstObjectByType<DamageDriver>())
                new GameObject("Body dents").AddComponent<DamageDriver>();
        }

        // Clear every dent. Safe to call from anywhere.
        internal static void RepairDents()
        {
            var driver = FindFirstObjectByType<DamageDriver>();
            if (driver) driver.Repair();
        }

        internal sealed class DamageDriver : MonoBehaviour
        {
            public bool Enabled = true;
            // A jump this long in one frame is a respawn, not driving (top speed is 24.5 m/s).
            const float JumpMetres = 15f;

            PragueGame game;
            bool started;
            VehicleBody body;
            float lastX, lastZ, lastImpact, velX, velZ;
            bool touchedBefore;

            MeshFilter filter;
            Mesh original, clone;
            DentModel model;
            Vector3[] positions, normals;

            void Update()
            {
                if (!game) game = FindFirstObjectByType<PragueGame>();
                if (!game) return;
                var car = game.Car;
                float dt = Time.deltaTime;
                if (!started || car.Body != body)
                {
                    Repair();
                    started = true;
                    body = car.Body;
                    Rebase(car);
                    return;
                }
                float dx = car.X - lastX, dz = car.Z - lastZ;
                lastX = car.X;
                lastZ = car.Z;
                if (dx * dx + dz * dz > Mathf.Max(JumpMetres, 40f * dt) * Mathf.Max(JumpMetres, 40f * dt))
                {
                    Repair();
                    Rebase(car);
                    return;
                }
                float impact = car.Impact;
                // TouchedObstacle is true only for walls, parked cars and traffic. A pedestrian
                // hit raises Impact too (Strike) but must not dent the body.
                bool touched = car.TouchedObstacle || touchedBefore;
                touchedBefore = car.TouchedObstacle;
                if (Enabled && impact > lastImpact + .02f && touched) Dent(impact);
                else if (impact < .02f && dt > 0)
                {
                    // Remember how the car was moving before any contact.
                    velX = dx / dt;
                    velZ = dz / dt;
                }
                lastImpact = impact;
            }

            void Rebase(DriveModel car)
            {
                lastX = car.X;
                lastZ = car.Z;
                lastImpact = car.Impact;
                velX = velZ = 0;
                touchedBefore = false;
            }

            void Dent(float impact)
            {
                if (model == null && !Build()) return;
                // Mesh space has +Z ahead and +X to the right of the car.
                Vector3 local = filter.transform.InverseTransformDirection(new Vector3(velX, 0, velZ));
                var b = original.bounds;
                if (!DentAim.Aim(local.x, local.z, b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z,
                        out float px, out float py, out float pz, out float dx, out float dy, out float dz))
                    return;
                if (model.Apply(px, py, pz, dx, dy, dz, impact) == 0) return;
                Upload();
            }

            bool Build()
            {
                Transform root = body == VehicleBody.Gt ? game.transform.Find("Vltava")
                    : body == VehicleBody.Crossover ? game.transform.Find("Crossover/Crossover")
                    : game.transform.Find("City saloon/Saloon");
                if (!root) return false;
                var paint = root.Find(body == VehicleBody.Gt ? "body/paint" : "body/Paint");
                var f = paint ? paint.GetComponent<MeshFilter>() : null;
                if (!f || !f.sharedMesh || !f.sharedMesh.isReadable) return false;
                filter = f;
                original = f.sharedMesh;
                clone = Instantiate(original);
                clone.name = original.name + " (dented)";
                var v = clone.vertices;
                var n = clone.normals;
                bool hasNormals = n != null && n.Length == v.Length;
                var flatPositions = new float[v.Length * 3];
                var flatNormals = hasNormals ? new float[v.Length * 3] : null;
                for (int i = 0; i < v.Length; i++)
                {
                    flatPositions[i * 3] = v[i].x; flatPositions[i * 3 + 1] = v[i].y; flatPositions[i * 3 + 2] = v[i].z;
                    if (!hasNormals) continue;
                    flatNormals[i * 3] = n[i].x; flatNormals[i * 3 + 1] = n[i].y; flatNormals[i * 3 + 2] = n[i].z;
                }
                model = new DentModel(flatPositions, flatNormals);
                positions = v;
                normals = hasNormals ? n : null;
                filter.sharedMesh = clone;
                return true;
            }

            // Reuses the arrays made in Build, so a hit allocates nothing managed.
            void Upload()
            {
                var p = model.Positions;
                for (int i = 0; i < positions.Length; i++) positions[i] = new Vector3(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]);
                clone.SetVertices(positions);
                if (normals != null)
                {
                    var q = model.Normals;
                    for (int i = 0; i < normals.Length; i++) normals[i] = new Vector3(q[i * 3], q[i * 3 + 1], q[i * 3 + 2]);
                    clone.SetNormals(normals);
                }
                clone.RecalculateBounds();
            }

            public void Repair()
            {
                if (filter && original) filter.sharedMesh = original;
                if (clone) Destroy(clone);
                filter = null;
                original = clone = null;
                model = null;
                positions = normals = null;
            }

            void OnDestroy() => Repair();
        }
    }
}
