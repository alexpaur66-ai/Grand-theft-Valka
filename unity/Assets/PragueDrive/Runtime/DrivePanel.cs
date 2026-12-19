using System;
using System.Globalization;
using UnityEngine;

namespace PragueDrive
{
    /// <summary>The same north-up atlas serves the local map and the district overview.</summary>
    sealed partial class DrivePanel
    {
        static readonly Color Ink = new Color32(13, 24, 31, 244);
        static readonly Color Dim = new Color32(9, 19, 27, 202);
        static readonly Color Slate = new Color32(35, 51, 61, 248);
        static readonly Color Border = new Color32(91, 115, 125, 160);
        static readonly Color Cream = new Color32(255, 249, 232, 255);
        static readonly Color Steel = new Color32(173, 195, 200, 255);
        static readonly Color Gold = new Color32(255, 175, 71, 255);
        static readonly Color Mint = new Color32(116, 235, 202, 255);
        static readonly Color Hot = new Color32(251, 102, 64, 255);
        const float AreaW = FreeDriveMap.East - FreeDriveMap.West;
        const float AreaH = FreeDriveMap.North - FreeDriveMap.South;
        const string Attribution = "© OpenStreetMap contributors";
        const string TerrainCredit = "ČÚZK, 2026";
        const string Copyright = "https://www.openstreetmap.org/copyright";
        const string DataUrl = "https://github.com/alexpaur66-ai/Grand-theft-Valka/tree/main/unity/Tools";
        static readonly string[] Gears = { "R", "1", "2", "3", "4" };
        static readonly string[] Locations = {
            "Plzeňská  /  tram stop", "The avenue", "Below the climb",
            "First residential bend", "Dívčí hrady", "Start downhill"
        };
        static readonly string[] Bindings = {
            "W    S", "Accelerate, brake or hold to reverse",
            "A    D", "Steer left or right",
            "SHIFT", "Hold for low-speed manoeuvres",
            "SPACE", "Handbrake",
            "C    B", "Switch view or hold to look back",
            "MOUSE", "Drag to look or orbit, scroll to zoom",
            "Q    E    H", "Left signal, right signal or hazards",
            "G    L", "Horn or headlamps",
            "X    R", "Return to the road or restart at Anděl",
            "F", "Get out when stopped",
            "U", "Photo mode",
            "F9", "Replay the last 10 seconds",
            "[    ]", "Cycle driving feel, cycle chase-camera feel",
            "T    N", "Valka Radio on or off, next track",
            "J", "Toggle turn hints",
            "P    M    ESC", "Open or close the map"
        };

        static readonly string[] WalkingKeys = {
            "W   S", "Walk forward or back",
            "A   D", "Step left or right",
            "MOUSE", "Drag to look around",
            "ARROWS", "Walk and turn",
            "SHIFT", "Hold to run",
            "F", "Get in at either door",
            "E", "Use a door, seat, tram or object",
            "U", "Photo mode",
            "X    R", "Recover the car or restart at Anděl",
            "1  –  6", "Drive from a different start",
            "TAB    V", "Hide instruments or mute",
            "K    Y", "Cinematic lens or cycle weather",
            "P    M    ESC", "Open or close the map"
        };

        static readonly string[] FlatKeys = {
            "W A S D", "Walk around the flat",
            "MOUSE", "Drag to look around",
            "ARROWS", "Walk and turn",
            "E", "Use a lamp, picture frame or door",
            "SHIFT+E", "Choose a Fotografie print at the frame",
            "L", "Switch ceiling lights",
            "T", "Cycle print choices or toggle the stereo",
            "N", "Next stereo track",
            "U", "Compose a photo and freeze time",
            "SPACE", "Save a photo in a desktop build",
            "TAB    V", "Hide instruments or mute",
            "K    Y", "Cinematic lens or cycle weather",
            "X    R", "Recover the car or restart at Anděl",
            "1  –  6", "Drive from a different start",
            "P    M    ESC", "Map, or Esc to cancel a print choice"
        };

        static readonly string[] PrintShopKeys = {
            "W A S D", "Walk around Fotografie",
            "MOUSE", "Drag to look around",
            "ARROWS", "Walk and turn",
            "E", "Use counter, light table, display or door",
            "T", "Next photo while choosing a print",
            "L", "Switch ceiling lights",
            "U", "Compose a photo and freeze time",
            "SPACE", "Save a photo in a desktop build",
            "TAB    V", "Hide instruments or mute",
            "K    Y", "Cinematic lens or cycle weather",
            "X    R", "Recover the car or restart at Anděl",
            "1  –  6", "Drive from a different start",
            "P    M    ESC", "Map, or Esc to cancel a print choice"
        };

        static readonly string[] CafeKeys = {
            "W A S D", "Walk around the café",
            "MOUSE", "Drag to look around",
            "ARROWS", "Walk and turn",
            "E", "Order at the till, pick up, use a table or the door",
            "T", "Next item on the menu while ordering",
            "L", "Switch ceiling lights",
            "U", "Compose a photo and freeze time",
            "SPACE", "Save a photo in a desktop build",
            "TAB    V", "Hide instruments or mute",
            "K    Y", "Cinematic lens or cycle weather",
            "X    R", "Recover the car or restart at Anděl",
            "1  –  6", "Drive from a different start",
            "P    M    ESC", "Map, or Esc to stop ordering"
        };

        static readonly string[] ExtraKeys = {
            "1  –  6", "Drive from a different start",
            "U", "Compose a photo and freeze time",
            "SPACE", "Save a photo in a desktop build",
            "K    Y", "Cinematic lens or cycle weather",
            "TAB    V", "Hide instruments or mute",
            "T    N", "Radio on or off, next track",
            "I    O", "Live mirror   /   GT gloves",
            "Z", "Change paint while stopped",
            "F5", "Cycle through three cars at rest",
            "P    M    ESC", "Open or close the map"
        };

        readonly Font regular = Resources.Load<Font>("Hud/Barlow-Medium");
        readonly Font compact = Resources.Load<Font>("Hud/BarlowCondensed-SemiBold");
        readonly Font display = Resources.Load<Font>("Hud/BarlowCondensed-BoldItalic");
        readonly GUIStyle type = new GUIStyle { clipping = TextClipping.Clip, richText = false };
        Texture2D map, pointer;
        bool extraKeys;
        float width, height;
        string readout;
        int lastSpeed = -1;

        public void LoadMap()
        {
            map = Resources.Load<Texture2D>("Hud/District");
            pointer = Resources.Load<Texture2D>("Hud/Pointer");
            if (!map || !pointer || !regular || !compact || !display)
                throw new InvalidOperationException("Missing a district map, pointer or dashboard font.");
        }

        static void Box(float x, float y, float w, float h, Color color, float radius = 0)
        {
            if (Event.current.type != EventType.Repaint || w <= 0 || h <= 0) return;
            GUI.DrawTexture(new Rect(x, y, w, h), Texture2D.whiteTexture,
                ScaleMode.StretchToFill, true, 0, color, 0, radius);
        }

        void Text(float x, float y, float w, float h, string value, int size, Color color,
                  Font font = null, TextAnchor align = TextAnchor.MiddleLeft)
        {
            if (Event.current.type != EventType.Repaint) return;
            type.font = font ? font : regular;
            type.fontSize = size;
            type.alignment = align;
            type.normal.textColor = color;
            GUI.Label(new Rect(x, y, w, h), value, type);
        }

        bool Action(float x, float y, float w, float h, string caption, bool primary = false)
        {
            var rect = new Rect(x, y, w, h);
            bool hover = rect.Contains(Event.current.mousePosition);
            Box(x, y, w, h, primary ? (hover ? Cream : Gold) : (hover ? Border : Slate), 5);
            Text(x, y, w, h, caption, 18, primary ? Ink : Cream, compact, TextAnchor.MiddleCenter);
            return GUI.Button(rect, GUIContent.none, GUIStyle.none);
        }

        void Loading(PragueGame game)
        {
            Box(0, 0, width, height, new Color32(12, 23, 31, 255));
            float x = width / 2 - 250, y = height / 2 - 92;
            Text(x, y, 500, 28, "SMÍCHOV     /     PRAHA  5", 18, Gold, compact);
            Text(x, y + 23, 500, 87, "PRAGUE DRIVE", 70, Cream, display);
            bool error = game.State == PragueGame.Mode.Error;
            Box(x, y + 124, 500, 4, Slate);
            Box(x, y + 124, error ? 500 : 500f * game.Progress / PragueGame.Steps, 4, error ? Hot : Mint);
            type.wordWrap = true;
            Text(x, y + 143, 500, 90, game.Status, 16, error ? Hot : Steel, regular, TextAnchor.UpperLeft);
            type.wordWrap = false;
            if (error && Action(x, y + 241, 115, 40, "EXIT")) game.Quit();
        }

        void Opening(PragueGame game)
        {
            bool remember = game.HasRememberedParking || game.ParkingNotice.Length != 0;
            bool resume = game.CanContinueParking;
            float x = 49, y = height - (remember ? 373 : 330);
            Box(x, y, 350, remember ? 315 : 272, Ink, 9);
            Box(x + 25, y + 27, 30, 4, Gold);
            Text(x + 65, y + 15, 240, 27, "PRAHA  5      /      FREE DRIVE", 16, Gold, compact);
            Text(x + 22, y + 40, 312, 76, "PRAGUE DRIVE", 56, Cream, display);
            string subtitle = resume ? game.ParkingStreet : "Anděl to Pod Děvínem";
            Text(x + 26, y + 114, 304, 29, subtitle, subtitle.Length > 25 ? 19 : 23, Cream, regular);
            Text(x + 26, y + 147, 137, 24, resume ? game.ParkingVehicleName : game.CarName, 16, Steel);
            Rect weather = new Rect(x + 168, y + 144, 156, 31);
            Text(weather.x, weather.y, weather.width, weather.height, "Y    " + game.Weather, 17,
                weather.Contains(Event.current.mousePosition) ? Cream : Gold, compact, TextAnchor.MiddleRight);
            if (GUI.Button(weather, GUIContent.none, GUIStyle.none)) game.ChangeWeather();
            Box(x + 26, y + 187, 298, 1, Border);
            string primary = resume ? (game.PadReady ? "A / ENTER   CONTINUE" : "ENTER   CONTINUE") : "ENTER     DRIVE";
            if (Action(x + 26, y + 204, 178, 46, primary, true)) game.ContinueFromTitle();
            if (Action(x + 214, y + 204, 110, 46, "M    MAP")) game.ToggleMap();
            if (resume && Action(x + 26, y + 264, 139, 32, game.PadReady ? "X / R   ANDĚL" : "R   ANDĚL")) game.Drive();
            if (game.HasRememberedParking && Action(x + (resume ? 175 : 26), y + 264, 149, 32,
                game.PadReady ? "LB / DEL   FORGET" : "DEL   FORGET")) game.ForgetParking();
            if (!game.HasRememberedParking && game.ParkingNotice.Length != 0)
                Text(x + 26, y + 264, 298, 32, game.ParkingNotice, 16, Steel, compact);
            if (game.HasRememberedParking && game.ParkingNotice.Length != 0)
                Text(x + 26, y + 297, 298, 16, game.ParkingNotice, 14, Steel, compact);
            Box(x, height - 44, 350, 28, Dim, 4);
            Text(x + 11, height - 44, 328, 28, Attribution + "  ·  ODbL  /  " + TerrainCredit, 13, Cream);
        }

        void DrawAtlas(PragueGame game, Rect area, bool full)
        {
            var car = game.Car;
            float w = full ? AreaW : 186, h = full ? AreaH : w * area.height / area.width;
            float x = Mathf.Clamp(game.PlayerX - w / 2, FreeDriveMap.West, FreeDriveMap.East - w);
            float z = Mathf.Clamp(game.PlayerZ - h / 2, FreeDriveMap.South, FreeDriveMap.North - h);
            Rect sample = new Rect((x - FreeDriveMap.West) / AreaW, (z - FreeDriveMap.South) / AreaH, w / AreaW, h / AreaH);
            GUI.DrawTextureWithTexCoords(area, map, sample, false);
            bool showPin = game.Pin.Active && !game.Challenges.HillDriving &&
                (full || game.OnFoot || !game.Challenges.ShowParking && !NearHillStart(game));
            if (showPin) PinPath(game.Pin, area, x, z + h, area.width / w);
            WalkBackPath(game, area, x, z + h, area.width / w);
            ChallengeGates(game, area, x, z + h, area.width / w, full);
            Vector2 ScreenPoint(float east, float north) => new Vector2(
                area.x + (east - x) / w * area.width, area.yMax - (north - z) / h * area.height);
            Vector2 exact = ScreenPoint(game.PlayerX, game.PlayerZ);
            // Leave room for the rotated tips of Hud/Pointer at the district edge.
            float inset = full ? 16 : 20;
            var pos = new Vector2(Mathf.Clamp(exact.x, area.x + inset, area.xMax - inset),
                                  Mathf.Clamp(exact.y, area.y + inset, area.yMax - inset));
            Vector2 parked = ScreenPoint(car.X, car.Z);
            float px = parked.x, py = parked.y;
            bool showCar = game.OnFoot && game.CarDistance >= 4;
            if (showCar)
            {
                // Keep a distant GT on the edge of the map, on its bearing.
                // Offset the pin at close range so it clears the player's arrow.
                float dx = px - exact.x, dy = py - exact.y;
                float separation = Mathf.Sqrt(dx * dx + dy * dy);
                float scale = Mathf.Max(1, 28 / separation);
                if (dx != 0) scale = Mathf.Min(scale, ((dx > 0 ? area.xMax - 12 : area.x + 12) - pos.x) / dx);
                if (dy != 0) scale = Mathf.Min(scale, ((dy > 0 ? area.yMax - 12 : area.y + 12) - pos.y) / dy);
                px = pos.x + dx * scale;
                py = pos.y + dy * scale;
                showCar = scale * separation >= 22;
            }
            bool Blocked(float x0, float y0)
            {
                float dx = x0 - pos.x, dy = y0 - pos.y;
                if (dx * dx + dy * dy < 27 * 27) return true;
                dx = x0 - px;
                dy = y0 - py;
                return showCar && dx * dx + dy * dy < 23 * 23;
            }
            if (full)
            {
                for (int i = 0; i < game.Map.Starts.Count; ++i)
                {
                    var p = game.Map.Starts[i];
                    var a = ScreenPoint(p.X, p.Z);
                    float side = i % 2 == 0 ? -29 : 29;
                    if (Blocked(a.x + side, a.y)) side = -side;
                    if (!Blocked(a.x + side, a.y))
                    {
                        Box(a.x + Mathf.Min(side, 0), a.y - 1, 29, 2, Gold);
                        a.x += side;
                    }
                    else
                    {
                        // The two markers occupy opposite sides of this start.
                        float offset = a.y > area.y + 45 ? -32 : 32;
                        Box(a.x - 1, a.y + Mathf.Min(0, offset), 2, 32, Gold);
                        a.y += offset;
                    }
                    Box(a.x - 11, a.y - 11, 22, 22, Gold, 11);
                    Text(a.x - 11, a.y - 12, 22, 23, (i + 1).ToString(), 17, Ink, compact, TextAnchor.MiddleCenter);
                }
            }
            bool pinOverCompass = false;
            if (showPin)
            {
                var point = ScreenPoint(game.Pin.X, game.Pin.Z);
                pinOverCompass = DrawPin(area, pos, point, !full, game.Pin.Arrived);
            }
            if (showCar)
            {
                Box(px - 10, py - 10, 20, 20, Mint, 10);
                Text(px - 10, py - 11, 20, 21, "P", 15, Ink, compact, TextAnchor.MiddleCenter);
            }
            Matrix4x4 original = GUI.matrix;
            GUIUtility.RotateAroundPivot(game.PlayerYaw, pos);
            float radius = full ? 12 : 15;
            GUI.DrawTexture(new Rect(pos.x - radius, pos.y - radius, radius * 2, radius * 2), pointer);
            GUI.matrix = original;
            if (pinOverCompass || Blocked(area.xMax - 18.5f, area.y + 18.5f)) return;
            Box(area.xMax - 29, area.y + 8, 21, 21, Ink, 10);
            Text(area.xMax - 29, area.y + 7, 21, 21, "N", 13, Cream, compact, TextAnchor.MiddleCenter);
        }

        void Pause(PragueGame game)
        {
            if (exploring) { Explorer(game); return; }
            Box(0, 0, width, height, Dim);
            float x = width / 2 - 543, y = height / 2 - 324;
            Box(x, y, 1086, 648, Ink, 12);
            Text(x + 35, y + 27, 308, 30, "FREE DRIVE    /    SIX STARTS", 16, Gold, compact);
            Text(x + 33, y + 52, 307, 63, "SMÍCHOV", 52, Cream, display);
            for (int i = 0; i < game.Map.Starts.Count; ++i)
            {
                float top = y + 132 + i * 63;
                Rect button = new Rect(x + 35, top, 308, 57);
                bool hover = button.Contains(Event.current.mousePosition);
                Box(button.x, button.y, button.width, button.height, hover ? Border : Slate, 5);
                Text(x + 46, top, 35, 56, (i + 1).ToString(), 29, Gold, display, TextAnchor.MiddleCenter);
                Text(x + 95, top + 2, 224, 28, PragueGame.Destinations[i], 22, Cream, compact);
                Text(x + 95, top + 29, 224, 21, Locations[i], 14, Steel);
                if (GUI.Button(button, GUIContent.none, GUIStyle.none)) game.Travel(i);
            }
            if (Action(x + 35, y + 528, 164, 48, game.OnFoot ? "ENTER    RESUME" : "ENTER    DRIVE", true)) game.Drive();
            if (Action(x + 207, y + 528, 136, 48, "X   RECOVER")) game.Recover();
            if (Action(x + 35, y + 586, 164, 38, game.Muted ? "V   SOUND OFF" : "V   SOUND ON")) game.ToggleSound();
            if (Action(x + 207, y + 586, 136, 38, "EXIT GAME")) game.Quit();

            float mapLeft = x + 395;
            var overview = new Rect(mapLeft, y + 24, 555 * AreaW / AreaH, 555);
            DrawAtlas(game, overview, true);
            if (GUI.Button(overview, GUIContent.none, GUIStyle.none) ||
                Action(mapLeft, y + 586, overview.width, 38, "TAB    EXPLORE")) OpenExplorer(game);
            Box(x + 638, y + 32, 1, 586, Border);
            float b = x + 677;
            if (Mixing) Mixer(game, b, y);
            else KeyList(game, b, y);
            Stats(game, b, y);
            Text(x + 677, y + 628, 374, 18, "BUILD  " + BuildStamp.Label, 12, Steel, compact, TextAnchor.MiddleRight);
        }

        void KeyList(PragueGame game, float b, float y)
        {
            if (Action(b + 157, y + 27, 92, 38, "F2    MIX")) OpenMix(false);
            if (Action(b + 257, y + 27, 112, 38, extraKeys ? "BACK" : "MORE KEYS")) extraKeys = !extraKeys;
            bool xboxKeys = extraKeys && game.PadEnabled;
            var controls = xboxKeys ? PadKeys(game) : extraKeys ? ExtraKeys : game.InPrintShop ? PrintShopKeys : game.InCafe ? CafeKeys : game.Indoors ? FlatKeys
                : game.OnTram ? TramKeys : game.OnFoot ? WalkingKeys : Bindings;
            string title = xboxKeys ? "XBOX CONTROLS" : extraKeys ? "EXTRAS" : game.InPrintShop ? "FOTOGRAFIE" : game.InCafe ? "KAVÁRNA" : game.Indoors ? "AT HOME"
                : game.OnTram ? "ON TRAM" : game.OnFoot ? "ON FOOT"
                : game.Car.IsSaloon ? "CITY SALOON" : game.Car.IsCrossover ? "CROSSOVER" : "DRIVING THE GT";
            Text(b, y + 30, 153, 32, title, 21, Mint, compact);
            float rowHeight = Mathf.Min(26, 700f / controls.Length);
            bool parkingActions = !extraKeys && (game.ParkingActionAvailable || game.HasRememberedParking || game.ParkingNotice.Length != 0);
            if (parkingActions) rowHeight = Mathf.Min(rowHeight, 570f / controls.Length);
            for (int i = 0; i < controls.Length; i += 2)
            {
                float row = y + 68 + i / 2 * rowHeight;
                Text(b, row, 95, 30, controls[i], 16, Gold, compact);
                Text(b + 96, row, 280, 30, controls[i + 1], 15, Cream);
            }
            if (extraKeys && WindowsXboxInput.Supported)
            {
                if (Action(b, y + 335, 369, 38, "F8     XBOX     /     " + game.ControllerLabel))
                    game.ToggleController();
                Text(b, y + 375, 372, 24, "A resume    ·    X recover    ·    Menu map", 15, Steel, compact);
                if (game.WalkBackAvailable)
                    Text(b, y + 396, 372, 24, "Y plan or clear the walk back", 15, Steel, compact);
            }
            if (parkingActions)
            {
                if (game.ParkingActionAvailable && Action(b, y + 365, 211, 33,
                    game.PadReady ? "RB / T   REMEMBER PARKING" : "T   REMEMBER PARKING")) game.RememberParking();
                if (game.HasRememberedParking && Action(b + (game.ParkingActionAvailable ? 220 : 0), y + 365, 149, 33,
                    game.PadReady ? "LB / DEL   FORGET" : "DEL   FORGET")) game.ForgetParking();
                if (game.ParkingNotice.Length != 0) Text(b, y + 402, 370, 23, game.ParkingNotice, 16, Mint, compact);
            }
        }

        void Stats(PragueGame game, float b, float y)
        {
            Box(b, y + 431, 371, 1, Border);
            var stats = game.FrameTimes;
            string rate = game.SpeedFps > 0 ? $"    ·    {game.SpeedFps:0} fps" : "";
            Text(b, y + 440, 373, 29, $"{game.Trip / 1000f:0.00} km driven" + rate, 18, Cream, compact);
            if (stats.Count > 0)
                Text(b, y + 466, 373, 23,
                    $"Median {stats.MedianMs:0.0} ms   ·   P95 {stats.P95Ms:0.0} ms   ·   {stats.PercentOver33Ms:0.#}% over 33 ms", 15, Steel, compact);
            Text(b, y + 490, 223, 26, "3.2 km    ·    Approx. 92 m climb", 15, Steel, compact);
            Text(b, y + 514, 223, 25, game.RainUnavailable ? "Rain unavailable. Press F3 to retry."
                : game.Indoors ? "E    Leave at the entrance"
                : game.WalkBackAvailable ? (game.PadEnabled ? "Y / HOME    Walk back to car" : "HOME    Walk back to the car")
                : game.OnFoot ? "P    Parked car marker"
                : "Follow gold or explore freely.", 15, Steel, compact);
            if (Action(b + 233, y + 495, 136, 39, game.Raining ? "F3   RAIN ON" : "F3   RAIN OFF"))
                game.ToggleRain();
            Text(b, y + 546, 373, 25, Attribution + " via Protomaps    /    " + TerrainCredit, 14, Steel, compact);
            if (Action(b, y + 582, 194, 38, "MAP CREDITS")) Application.OpenURL(Copyright);
            if (Action(b + 203, y + 582, 166, 38, "OPEN DATA")) Application.OpenURL(DataUrl);
        }

        void Instruments(PragueGame game)
        {
            if (game.DeskSheet is CityContactSheet<Texture2D> deskSheet)
            {
                ContactSheet(deskSheet, game.DeskProof, game.PadEnabled);
                return;
            }
            if (game.InspectedPrint is Texture2D paper && paper)
            {
                PrintInspection(paper);
                return;
            }
            if (game.HideHud) return;
            if (game.Indoors)
            {
                Home(game);
                return;
            }
            var car = game.Car;
            float left = 28, top = height - 211;
            Box(left, top, 215, 183, Ink, 6);
            DrawAtlas(game, new Rect(left + 5, top + 5, 205, 122), false);
            float cueX = game.InSeat ? left + 222 : left;
            float cueY = game.InSeat ? height - 85 : top - 63;
            if (game.OnTram) TramCard(game, left, top - 78);
            else if (game.ReturnWalk is WalkBackGuide guide) WalkBackCard(guide, left, top - 107);
            else if (game.Pin.Active)
            {
                if (game.Challenges.HillDriving) TurnHint(game.Guide.Cue, cueX, cueY);
                else if (game.OnFoot || !game.Challenges.ShowParking) PinCard(game, cueX, game.OnFoot ? top - 107 : cueY);
            }
            else TurnHint(game.Guide.Cue, cueX, cueY);
            ChallengeHud(game);
            string street = game.Guide.Street;
            Text(left + 11, top + 126, 196, 32, street, street.Length > 17 ? 17 : 23, Cream, compact);
            Text(left + 11, top + 157, 202, 20, Attribution + "  /  " + TerrainCredit, 12, Steel, compact);
            if (game.OnFoot && !game.OnTram) Parking(game, left, top - 44);
            else if (!game.OnFoot && !game.InSeat) Speedometer(game, car);
            else if (game.InSeat && car.Body != VehicleBody.Gt) SeatIndicators(game, car);
            var radio = game.Radio;
            if (!game.OnTram && radio && radio.Powered && !game.Muted && game.CarDistance < 16)
            {
                Box(left, 28, 247, 62, Dim, 6);
                Text(left + 14, 33, 135, 19, "VALKA RADIO", 15, Gold, compact);
                if (!game.OnFoot && radio.TrackNumber > 0)
                    Text(left + 153, 33, 80, 19, "N   NEXT", 14, Steel, compact, TextAnchor.MiddleRight);
                Text(left + 14, 51, 222, 30, radio.Title, 20, Cream, compact);
                if (radio.Duration > 0)
                    Box(left + 14, 83, 219 * Mathf.Clamp01(radio.Elapsed / radio.Duration), 2, Mint);
            }
            string hint = game.Notice;
            float edge = FreeDriveMap.EdgeDistance(game.PlayerX, game.PlayerZ);
            if (game.OnFoot)
            {
                if (game.Interaction.Length != 0) hint = game.Interaction;
                else if (hint.Length == 0 && game.Pin.Active && game.Pin.Metres < 30 &&
                         game.Places.TryEntrance(game.Pin.Name, out var home)) hint = home.WalkNote;
                if (hint.Length == 0 && edge < FreeDriveMap.DrivingRecoveryInset)
                    hint = "District edge    /    Turn back or press X to recover";
            }
            else if (edge < 42) hint = "Edge of the district     /     X    Return to the road";
            else if (hint.Length == 0 && game.Pin.Name == HillGarage.Name && game.GarageHint is string garageHint)
                hint = garageHint;
            else if (hint.Length == 0 && game.SignalHint is string lightHint)
                hint = lightHint;
            else if (hint.Length == 0 && !game.Challenges.HillDriving && !game.Challenges.ShowParking)
            {
                if (game.Manoeuvring)
                    hint = "Shift    /    W   15 km/h forward     ·     S   8 km/h reverse";
                else if (car.BodySpeed <= WalkModel.MaxExitSpeed)
                    hint = "W   Drive      F   Get out      C   Camera      F5   Swap car      M   Map";
                else if (game.DriveTime < 10)
                    hint = "W  S   Drive / brake       A  D   Steer       C   Camera       M   Map";
            }
            if (hint.Length != 0)
            {
                float hintY = game.InSeat ? 30 : height - 69;
                Box(width / 2 - 245, hintY, 490, 40, Dim, 6);
                Text(width / 2 - 245, hintY - 1, 490, 40, hint, 16, Cream, regular, TextAnchor.MiddleCenter);
            }
        }

        void Home(PragueGame game)
        {
            float left = 28, y = height - 99;
            Box(left, y, 254, 71, Ink, 6);
            Box(left, y + 9, 3, 53, Mint);
            Text(left + 15, y + 5, 226, 31, game.AtHome, 22, Cream, compact);
            Text(left + 15, y + 34, 226, 28, game.ChoosingPrint ? (game.PadReady ? "RB   Next print     B   Cancel" : "T   Next print     Esc   Cancel")
                : game.InPrintShop ? "L   Lights     E   Interact     U   Photo"
                : game.InCafe ? "Wallet " + Wallet.Format(game.Crowns) + "     E   Order"
                : "L   Lights     T   Stereo     U   Photo", 15, Steel, regular);
            if (game.Receiver && game.Receiver.Powered && !game.Muted)
            {
                Box(left, y - 43, 254, 36, Dim, 6);
                Text(left + 14, y - 43, 228, 36, game.Receiver.Title, 17, Gold, compact);
            }
            string hint = !game.ChoosingPrint && game.Notice.Length > 0 ? game.Notice : game.Interaction;
            if (hint.Length == 0) return;
            Box(width / 2 - 245, 28, 490, 40, Dim, 6);
            Text(width / 2 - 245, 27, 490, 40, hint, 16, Cream, regular, TextAnchor.MiddleCenter);
        }

        void PrintInspection(Texture2D paper)
        {
            if (Event.current.type != EventType.Repaint) return;
            float scale = Mathf.Min(width * .66f / paper.width, height * .64f / paper.height);
            float w = paper.width * scale, h = paper.height * scale;
            var picture = new Rect((width - w) * .5f, (height - h - 24) * .5f, w, h);
            Box(0, 0, width, height, Dim);
            Box(picture.x - 15, picture.y - 15, w + 30, h + 66, Ink, 6);
            GUI.DrawTexture(picture, paper, ScaleMode.ScaleToFit, false);
            Text(picture.x, picture.yMax + 8, w, 30, "E or Esc    Close the print", 18, Cream, regular, TextAnchor.MiddleCenter);
        }

        int lastCarMetres = -1;
        string carDistance;
        void Parking(PragueGame game, float x, float y)
        {
            if (Event.current.type != EventType.Repaint) return;
            Box(x, y, 215, 38, Ink, 6);
            bool beside = game.CanEnter;
            Box(x + 8, y + 7, 24, 24, Mint, beside ? 4 : 12);
            Text(x + 8, y + 6, 24, 24, beside ? "F" : "P", 18, Ink, compact, TextAnchor.MiddleCenter);
            if (beside) Text(x + 42, y, 166, 36, game.Car.IsSaloon ? "GET IN SALOON" : game.Car.IsCrossover ? "GET IN CROSSOVER" : "GET IN THE GT", 17, Cream, compact);
            else
            {
                int metres = Mathf.RoundToInt(game.CarDistance);
                if (metres != lastCarMetres)
                {
                    lastCarMetres = metres;
                    carDistance = metres.ToString(CultureInfo.InvariantCulture) + " m";
                }
                Text(x + 42, y, 93, 36, game.Car.IsSaloon ? "SALOON" : game.Car.IsCrossover ? "CROSSOVER" : "VLTAVA GT", 17, Cream, compact);
                Text(x + 132, y, 71, 36, carDistance, 17, Mint, compact, TextAnchor.MiddleRight);
            }
        }

        int lastMetres = -1;
        string distance;
        void TurnHint(TurnCue cue, float x, float y)
        {
            if (!cue.Visible || Event.current.type != EventType.Repaint) return;
            int metres = Mathf.CeilToInt(cue.Metres / 5f) * 5;
            bool here = metres <= 10;
            if (lastMetres != metres)
            {
                distance = here ? "NOW" : metres.ToString(CultureInfo.InvariantCulture) + " m";
                lastMetres = metres;
            }
            string action = cue.Kind switch
            {
                CueKind.Left => "LEFT",
                CueKind.Right => "RIGHT",
                CueKind.End => "ROUTE END",
                _ => "AHEAD"
            };
            Box(x, y, 215, 57, Ink, 6);
            Box(x, y + 6, 3, 45, here ? Mint : Gold, 1);
            Text(x + 12, y + 2, 113, 23, action, 17, here ? Mint : Gold, compact);
            Text(x + 129, y + 2, 73, 23, distance, 17, Cream, compact, TextAnchor.MiddleRight);
            Text(x + 12, y + 21, 192, 31, cue.Street, 21, Cream, compact);
        }

        // The two physical gauges show speed and rpm. Keep the remaining
        // indications together in the corner, clear of the steering wheel.
        void SeatIndicators(PragueGame game, DriveModel car)
        {
            float x = width - 236, y = height - 66;
            Box(x, y, 208, 38, Ink, 6);
            Text(x + 6, y, 23, 38, "<", 24, game.LeftBlink ? Mint : Slate, compact, TextAnchor.MiddleCenter);
            Text(x + 30, y, 28, 38, Gears[Mathf.Max(0, car.Gear)], 24, Gold, compact, TextAnchor.MiddleCenter);
            Text(x + 67, y, 52, 38, "BRAKE", 16, car.Braking ? Hot : Steel, compact);
            Text(x + 125, y, 52, 38, "LIGHTS", 16, game.Lights ? Mint : Steel, compact);
            Text(x + 179, y, 23, 38, ">", 24, game.RightBlink ? Mint : Slate, compact, TextAnchor.MiddleCenter);
        }

        void Speedometer(PragueGame game, DriveModel car)
        {
            float x = width - 228, y = height - 159;
            Box(x, y, 200, 131, Ink, 6);
            int speed = Mathf.RoundToInt(car.Kph);
            if (speed != lastSpeed)
            {
                lastSpeed = speed;
                readout = speed.ToString(CultureInfo.InvariantCulture);
            }
            Text(x + 11, y + 5, 92, 76, readout, 60, Cream, display, TextAnchor.MiddleCenter);
            Text(x + 111, y + 39, 43, 28, "KM/H", 16, Steel, compact);
            Box(x + 155, y + 22, 32, 43, Slate, 4);
            Text(x + 155, y + 20, 32, 44, Gears[Mathf.Max(0, car.Gear)], 27, Gold, compact, TextAnchor.MiddleCenter);
            for (int i = 0; i < 22; i++)
            {
                bool active = car.Rpm > (i + .5f) * 300;
                Box(x + 13 + i * 8, y + 83, 6, 9, active ? (i < 18 ? Mint : Hot) : Slate);
            }
            Text(x + 13, y + 98, 118, 25, car.Braking ? "BRAKE" : car.IsSaloon ? "SALOON" : car.IsCrossover ? "CROSSOVER" : "VLTAVA  GT", 15, car.Braking ? Hot : Steel, compact);
            Text(x + 102, y + 96, 85, 28, game.Lights ? "LIGHTS" : "", 14, Mint, compact, TextAnchor.MiddleRight);
            if (game.LeftBlink) Text(x + 5, y - 37, 76, 31, "<  LEFT", 22, Mint, compact);
            if (game.RightBlink) Text(x + 126, y - 37, 74, 31, "RIGHT  >", 22, Mint, compact);
        }

        public void Draw(PragueGame game)
        {
            if (game.State != PragueGame.Mode.Map) extraKeys = false;
            if (game.State != PragueGame.Mode.Replay) replayDragging = false;
            Matrix4x4 previous = GUI.matrix;
            float scale = Mathf.Min(Screen.width / 1220f, Screen.height / 730f);
            if (scale <= 0) return;
            width = Screen.width / scale;
            height = Screen.height / scale;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            try
            {
                switch (game.State)
                {
                    case PragueGame.Mode.Loading:
                    case PragueGame.Mode.Error: Loading(game); break;
                    case PragueGame.Mode.Ready: Opening(game); break;
                    case PragueGame.Mode.Driving: Instruments(game); break;
                    case PragueGame.Mode.Replay: ReplayDeck(game); break;
                    case PragueGame.Mode.Map: Pause(game); break;
                }
            }
            finally { GUI.matrix = previous; }
        }
    }
}
