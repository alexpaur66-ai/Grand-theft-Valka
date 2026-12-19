using System;
using UnityEngine;

namespace PragueDrive
{
    // Taxi odd job in the game: End goes on and off duty. A fare waves from the
    // pavement ahead; stop next to them and they get in. The destination street
    // goes on the map pin; stop near it and the fare is paid into the wallet.
    // Started by PragueGame.StartTaxi. Prices and radii: TaxiFare (design values).
    // Not compiled or run in Unity from the cloud.
    internal sealed class TaxiDuty : MonoBehaviour
    {
        // Off switch for the whole job. Default on.
        public bool Enabled = true;
        internal const KeyCode Toggle = KeyCode.End;

        PragueGame game;
        TaxiJob job;
        StreetSearch streets;
        Wayfinding roads;
        System.Random rng;
        Shader surface;
        Figure fare, leaving;
        float leavingSeconds, clock, hint, nextTry;
        string pinName;

        void Update()
        {
            if (!Enabled) { Show(false); return; }
            if (!game)
            {
                game = FindFirstObjectByType<PragueGame>();
                if (!game) return;
            }
            bool live = game.TaxiReady;
            if (job == null)
            {
                if (!live) return;
                Build();
                if (job == null) { Enabled = false; return; }
            }
            float dt = Mathf.Min(.1f, Time.unscaledDeltaTime);
            clock += dt;
            if (live) hint += dt;
            if (live && Input.GetKeyDown(Toggle)) SetDuty(!job.OnDuty);
            if (leaving != null) Leave(dt);
            if (!live || !job.OnDuty) return;

            var car = game.Car;
            switch (job.Step(dt, car.X, car.Z, car.Speed, true))
            {
                case TaxiJob.Event.Boarded:
                    if (!game.TaxiPin(job.DestX, job.DestZ, pinName = "Fare to " + job.DestName))
                        pinName = null;
                    fare?.Sit();
                    game.TaxiSay("Fare aboard   /   " + job.DestName + "   /   " + job.Fare + " Kč");
                    break;
                case TaxiJob.Event.Paid:
                    if (pinName != null) game.TaxiClearPin(pinName);
                    pinName = null;
                    StepOut(car);
                    game.TaxiSay("Fare paid   +" + job.Fare + " Kč   /   Wallet " + Wallet.Format(game.Crowns));
                    break;
                case TaxiJob.Event.Gone:
                    DropFare();
                    game.TaxiSay("The fare walked off");
                    break;
            }
            if (job.WantsFare && car.Kph > 5 && clock >= nextTry)
            {
                nextTry = clock + 1.5f;   // placing a fare scans the pavement, so not every frame
                Offer(car);
            }
        }

        void LateUpdate()
        {
            if (fare == null) return;
            bool visible = game && game.TaxiVisible && job != null && job.OnDuty;
            fare.Show(visible);
            if (!visible) return;
            if (job.State == TaxiJob.Phase.Riding) fare.Seat(game.Ride, game.Car, game.TaxiGround);
            else fare.Wave(clock);
        }

        void Build()
        {
            var table = Resources.Load<TextAsset>("Names/Streets");
            surface = Resources.Load<Shader>("Shaders/PragueSurface");
            if (!table || !surface) return;
            try
            {
                streets = new StreetSearch(table.text);
                roads = new Wayfinding(game.Map, game.TaxiGround);
            }
            catch (Exception e)
            {
                Debug.LogWarning("Taxi fares unavailable: " + e.Message);
                return;
            }
            rng = new System.Random(Environment.TickCount);
            job = new TaxiJob(game.TaxiPay);
        }

        void SetDuty(bool on)
        {
            if (on)
            {
                job.GoOnDuty();
                game.TaxiSay("Taxi on duty   /   Stop next to a waving fare");
                return;
            }
            DropFare();
            if (pinName != null) game.TaxiClearPin(pinName);
            pinName = null;
            job.GoOffDuty();
            game.TaxiSay("Taxi off duty");
        }

        void Offer(DriveModel car)
        {
            if (!TaxiHail.TryPick(game.Map, game.TaxiGround, car.X, car.Z, car.Yaw, rng, out var spot)) return;
            if (!TaxiDestinations.TryPick(streets, spot.X, spot.Z, rng,
                    (x, z) => roads.TrySnap(x, z, 15, out _, out _), out var to)) return;
            if (!job.Offer(spot.X, spot.Z, to.Name, to.X, to.Z)) return;
            fare?.Dispose();
            fare = new Figure(surface, rng.Next());
            float y = game.TaxiGround.Sample(spot.X, spot.Z).Height;
            fare.Stand(new Vector3(spot.X, y, spot.Z), spot.Yaw);
            game.TaxiSay("A fare is waving ahead   /   Stop next to them");
        }

        // The fare leaves the car on the right and walks off.
        void StepOut(DriveModel car)
        {
            if (fare == null) return;
            float yaw = car.Yaw * Mathf.Deg2Rad;
            float x = car.X + Mathf.Cos(yaw) * 2.6f, z = car.Z - Mathf.Sin(yaw) * 2.6f;
            var ground = game.TaxiGround;
            leaving = fare;
            fare = null;
            leavingSeconds = 0;
            leaving.Stand(new Vector3(x, ground.Sample(x, z).Height, z), car.Yaw + 90);
        }

        void Leave(float dt)
        {
            leavingSeconds += dt;
            leaving.Walk(dt);
            if (leavingSeconds > 6) { leaving.Dispose(); leaving = null; }
        }

        void DropFare()
        {
            fare?.Dispose();
            fare = null;
        }

        void Show(bool on) => fare?.Show(on);

        void OnDestroy()
        {
            fare?.Dispose();
            leaving?.Dispose();
        }

        void OnGUI()
        {
            if (!Enabled || !game || !game.TaxiReady || game.HideHud || job == null) return;
            string text = null;
            if (!job.OnDuty)
            {
                if (hint < 25) text = Toggle + "    Taxi duty";
            }
            else
            {
                var car = game.Car;
                float to = job.Target(car.X, car.Z);
                switch (job.State)
                {
                    case TaxiJob.Phase.Waving:
                        text = "TAXI   Fare waving ahead   " + Metres(to) + "   /   " + Toggle + "  off duty";
                        break;
                    case TaxiJob.Phase.Riding:
                        text = "TAXI   To " + job.DestName + "   " + Metres(to) + "   /   " + job.Fare + " Kč";
                        break;
                    default:
                        text = "TAXI   Looking for a fare   /   " + Toggle + "  off duty";
                        break;
                }
                text += "\nWallet " + Wallet.Format(game.Crowns) + "   /   " + job.Trips + " trips";
            }
            if (text == null) return;
            int size = Mathf.Max(13, Mathf.RoundToInt(Screen.height / 54f));
            var style = new GUIStyle(GUI.skin.label) { fontSize = size, alignment = TextAnchor.UpperRight, richText = false };
            var box = new Rect(Screen.width - 640 - 24, Screen.height - size * 4.2f - 24, 640, size * 3.4f);
            style.normal.textColor = new Color(0, 0, 0, .8f);
            GUI.Label(new Rect(box.x + 1.5f, box.y + 1.5f, box.width, box.height), text, style);
            style.normal.textColor = new Color(.96f, .86f, .42f, 1);
            GUI.Label(box, text, style);
        }

        static string Metres(float m) => m >= 1000 ? (m / 1000f).ToString("0.0") + " km" : Mathf.RoundToInt(m / 10f) * 10 + " m";

        // A plain passenger from primitives: no clip, no skinned mesh. Wardrobe
        // colours are cosmetic design choices.
        sealed class Figure : IDisposable
        {
            static readonly Color[] Shirts =
            {
                new Color(.72f, .22f, .20f), new Color(.20f, .35f, .62f), new Color(.82f, .70f, .22f),
                new Color(.28f, .52f, .34f), new Color(.82f, .82f, .80f), new Color(.45f, .27f, .50f),
            };
            readonly GameObject root;
            readonly Transform legs, torso, head, shoulder;
            readonly Material shirt, trousers, skin;
            bool seated;

            internal Figure(Shader surface, int seed)
            {
                shirt = Cloth(surface, Shirts[(seed & 0x7fffffff) % Shirts.Length]);
                trousers = Cloth(surface, new Color(.16f, .17f, .21f));
                skin = Cloth(surface, new Color(.76f, .58f, .46f));
                root = new GameObject("Taxi fare");
                legs = Part(PrimitiveType.Capsule, trousers, new Vector3(0, .42f, 0), new Vector3(.34f, .42f, .24f));
                torso = Part(PrimitiveType.Capsule, shirt, new Vector3(0, 1.1f, 0), new Vector3(.40f, .31f, .24f));
                head = Part(PrimitiveType.Sphere, skin, new Vector3(0, 1.56f, 0), new Vector3(.21f, .24f, .21f));
                shoulder = new GameObject("Shoulder").transform;
                shoulder.SetParent(root.transform, false);
                shoulder.localPosition = new Vector3(.27f, 1.34f, 0);
                var arm = GameObject.CreatePrimitive(PrimitiveType.Cube);
                Destroy(arm.GetComponent<Collider>());
                arm.GetComponent<Renderer>().sharedMaterial = shirt;
                arm.transform.SetParent(shoulder, false);
                arm.transform.localPosition = new Vector3(0, -.25f, 0);
                arm.transform.localScale = new Vector3(.09f, .52f, .09f);
            }

            static Material Cloth(Shader surface, Color colour)
            {
                var material = new Material(surface) { name = "Taxi fare cloth" };
                material.SetTexture("_BaseMap", Texture2D.whiteTexture);
                material.SetColor("_BaseColor", colour.linear);
                material.SetFloat("_Smoothness", .12f);
                return material;
            }

            Transform Part(PrimitiveType shape, Material material, Vector3 at, Vector3 scale)
            {
                var part = GameObject.CreatePrimitive(shape);
                Destroy(part.GetComponent<Collider>());
                part.GetComponent<Renderer>().sharedMaterial = material;
                part.transform.SetParent(root.transform, false);
                part.transform.localPosition = at;
                part.transform.localScale = scale;
                return part.transform;
            }

            internal void Show(bool on)
            {
                if (root && root.activeSelf != on) root.SetActive(on);
            }

            // Standing on the pavement, facing yaw (clockwise from north).
            internal void Stand(Vector3 feet, float yaw)
            {
                seated = false;
                legs.gameObject.SetActive(true);
                torso.localPosition = new Vector3(0, 1.1f, 0);
                head.localPosition = new Vector3(0, 1.56f, 0);
                shoulder.localPosition = new Vector3(.27f, 1.34f, 0);
                root.transform.SetPositionAndRotation(feet, Quaternion.Euler(0, yaw, 0));
                shoulder.localRotation = Quaternion.identity;
            }

            // Right arm up and swinging.
            internal void Wave(float seconds)
            {
                shoulder.localRotation = Quaternion.Euler(0, 0, 150 + 28 * Mathf.Sin(seconds * 10f));
            }

            internal void Walk(float dt)
            {
                root.transform.position += root.transform.forward * (1.3f * dt);
                shoulder.localRotation = Quaternion.identity;
            }

            internal void Sit()
            {
                seated = true;
                legs.gameObject.SetActive(false);
                torso.localPosition = new Vector3(0, .30f, 0);
                head.localPosition = new Vector3(0, .76f, 0);
                shoulder.localPosition = new Vector3(.27f, .54f, 0);
                shoulder.localRotation = Quaternion.Euler(0, 0, 8);
            }

            // Front passenger seat, on the right of the car. The offsets are
            // estimates from the car's wheel track and axle: check them on the PC.
            internal void Seat(in RidePose pose, DriveModel car, DistrictGround ground)
            {
                if (!seated) Sit();
                float side = car.HalfTrack * .52f, back = -.12f;
                float yaw = pose.Yaw * Mathf.Deg2Rad;
                float sin = Mathf.Sin(yaw), cos = Mathf.Cos(yaw);
                float x = (float)pose.X + side * cos + back * sin;
                float z = (float)pose.Z - side * sin + back * cos;
                root.transform.SetPositionAndRotation(new Vector3(x, pose.BodyHeight + .30f, z),
                    Quaternion.Euler(pose.Pitch, pose.Yaw, pose.Roll));
            }

            public void Dispose()
            {
                if (root) Destroy(root);
                if (shirt) Destroy(shirt);
                if (trousers) Destroy(trousers);
                if (skin) Destroy(skin);
            }
        }
    }
}
