using System;
using UnityEngine;

namespace PragueDrive
{
    // Runs the street-event director inside the game: feeds it time, the
    // player and the camera, and draws its actors. Started by
    // PragueGame.StartStreetEvents; skips Smoke and batch runs. Events pause
    // (and stay on screen) in the map and photo modes, and end at once when
    // the player goes indoors, onto a tram or into a replay.
    // Not compiled or run in Unity from the cloud.
    internal sealed class StreetEventRunner : MonoBehaviour
    {
        // Off switch. Default on.
        public bool Enabled = true;
        // Show a short note each time an event starts, with the direction and
        // distance, so a tester can find and count them. Design setting.
        public static bool Announce = true;

        PragueGame game;
        StreetEventDirector director;
        StreetEventView view;
        float clock, noteUntil;
        string note = "";

        void Update()
        {
            if (!Enabled) { Shut(); return; }
            if (!game)
            {
                game = FindFirstObjectByType<PragueGame>();
                if (!game) return;
            }
            if (director == null)
            {
                if (!game.EventsBuilt) return;
                Build();
                if (director == null) { Enabled = false; return; }
            }
            if (game.EventsPaused) return;
            float dt = Mathf.Min(.1f, Time.unscaledDeltaTime);
            clock += dt;
            bool live = game.EventsLive;
            var look = View();
            switch (director.Step(dt, live, look))
            {
                case StreetEventDirector.Outcome.Started:
                    Debug.Log("Street event " + director.Started + ": " + StreetEventRules.Name(director.Current.Kind) +
                              " at " + director.Current.Spot.X.ToString("0") + ", " + director.Current.Spot.Z.ToString("0"));
                    if (Announce) Say(look);
                    break;
                case StreetEventDirector.Outcome.Ended:
                    view?.Clear();
                    break;
            }
            if (director.Current != null) view?.Sync(director.Actors, clock);
        }

        void Build()
        {
            var shader = Resources.Load<Shader>("Shaders/PragueSurface");
            if (!shader || game.EventsMap == null || game.EventsGround == null) return;
            try
            {
                director = new StreetEventDirector(game.EventsMap, game.EventsGround, Environment.TickCount);
                view = new StreetEventView(game.transform, game.EventsGround, shader, game.EventsArt);
            }
            catch (Exception e)
            {
                Debug.LogWarning("Street events unavailable: " + e.Message);
                director = null;
            }
        }

        EventView View()
        {
            float px = game.PlayerX, pz = game.PlayerZ;
            var cam = Camera.main;
            if (!cam) return new EventView(px, pz, px, pz, game.PlayerYaw, StreetEventRules.HalfView);
            Vector3 at = cam.transform.position, forward = cam.transform.forward;
            float yaw = Mathf.Atan2(forward.x, forward.z) * Mathf.Rad2Deg;
            // Half the horizontal field of view plus a margin for turning.
            float half = Mathf.Atan(Mathf.Tan(cam.fieldOfView * .5f * Mathf.Deg2Rad) * cam.aspect) * Mathf.Rad2Deg + 12f;
            return new EventView(px, pz, at.x, at.z, yaw, half);
        }

        void Say(in EventView look)
        {
            var spot = director.Current.Spot;
            float dx = spot.X - look.CamX, dz = spot.Z - look.CamZ;
            float off = Mathf.DeltaAngle(look.CamYaw, Mathf.Atan2(dx, dz) * Mathf.Rad2Deg);
            string where = Mathf.Abs(off) < 45 ? "ahead" : Mathf.Abs(off) > 135 ? "behind" : off > 0 ? "to the right" : "to the left";
            note = "Street event " + director.Started + "   /   " + StreetEventRules.Name(director.Current.Kind) + "   /   " +
                   Mathf.RoundToInt(Mathf.Sqrt(dx * dx + dz * dz) / 10f) * 10 + " m " + where;
            noteUntil = clock + 8f;
        }

        void Shut()
        {
            if (director == null) return;
            director.End();
            view?.Clear();
        }

        void OnGUI()
        {
            if (!Enabled || !Announce || !game || game.HideHud || clock > noteUntil || note.Length == 0) return;
            int size = Mathf.Max(12, Mathf.RoundToInt(Screen.height / 60f));
            var style = new GUIStyle(GUI.skin.label) { fontSize = size, alignment = TextAnchor.LowerLeft, richText = false };
            var box = new Rect(24, Screen.height - size * 2.4f - 24, 760, size * 1.6f);
            style.normal.textColor = new Color(0, 0, 0, .8f);
            GUI.Label(new Rect(box.x + 1.5f, box.y + 1.5f, box.width, box.height), note, style);
            style.normal.textColor = new Color(.82f, .90f, .96f, 1);
            GUI.Label(box, note, style);
        }

        void OnDestroy()
        {
            view?.Dispose();
        }
    }
}
