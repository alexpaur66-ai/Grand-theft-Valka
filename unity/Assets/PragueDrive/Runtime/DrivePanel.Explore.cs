using System;
using UnityEngine;

namespace PragueDrive
{
    // One destination, stored in world metres. Browsing only affects the camera
    // and pin. Fast travel remains a separate action on the six-start page.
    sealed partial class DrivePanel
    {
        const int Rows = 6;
        const float ViewW = 774, ViewH = 508;
        static readonly Color Aqua = new Color32(83, 238, 207, 255);
        static readonly Color Sea = new Color32(10, 27, 36, 255);
        readonly MapCamera view = MapCamera.ForFreeDriveMap();
        bool exploring, searching, dragged;
        internal bool Exploring => exploring;
        Vector2 down;
        string query = "";
        int selected, page, lastRange = -1;
        string rangeText, roadOption;

        internal void CancelMapInput()
        {
            view.EndDrag();
            movingFader = false;
            searching = dragged = false;
        }

        internal void CloseExplorer()
        {
            CancelMapInput();
            Mixing = false;
            exploring = false;
        }

        void OpenExplorer(PragueGame game)
        {
            CancelMapInput();
            Mixing = false;
            exploring = true;
            extraKeys = false;
            view.SetViewport(ViewW, ViewH);
            view.SetMaxPixelsPerMetre(3.2f);
            view.CenterOnPlayer(game.PlayerX, game.PlayerZ, 1.5f);
            Find(game, "");
        }

        void Find(PragueGame game, string value)
        {
            query = value;
            roadOption = null;
            selected = page = 0;
            game.Places.Find(value, game.OnFoot);
        }

        void Select(PragueGame game, int index)
        {
            var rows = game.Places.Results;
            if (index < 0 || index >= rows.Count) return;
            selected = index;
            page = index / Rows;
            SelectSpot(game, rows[index]);
        }

        void SelectSpot(PragueGame game, DistrictDirectory.Spot p)
        {
            CancelMapInput();
            Drop(game, p.X, p.Z, p.Name, false);
            if (!game.OnFoot && (p.Kind == "Stop" || p.Kind == "Street" || p.Kind == "Bench" || p.Kind == "Photo" || p.Kind == "Tram") &&
                game.Pin.TryRoadAlternative(out float metres))
                roadOption = $"PIN NEARBY ROAD   ·   {Mathf.RoundToInt(metres)} M";
            view.CenterOnPlayer(p.X, p.Z, 1.8f);
        }

        void Drop(PragueGame game, float x, float z, string name, bool snap)
        {
            roadOption = null;
            game.SelectDestination(x, z, name, snap);
        }

        internal bool ExploreKeys(PragueGame game, bool menu, bool padMenu, bool padAccept, bool padWalkBack = false)
        {
            if (PragueGame.Pressed(KeyCode.Tab))
            {
                if (exploring) CloseExplorer();
                else OpenExplorer(game);
                return true;
            }
            if (!exploring) return false;

            // Consume typing before global hotkeys (notably M, P, X and 1–6).
            if (Input.GetKeyDown(KeyCode.Escape))
            {
                if (searching) searching = false;
                else CloseExplorer();
                return true;
            }
            if (padMenu || (menu && !searching))
            {
                game.ToggleMap();
                return true;
            }
            bool enter = padAccept || PragueGame.Pressed(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter);
            int step = (PragueGame.Pressed(KeyCode.DownArrow) ? 1 : 0) - (Input.GetKeyDown(KeyCode.UpArrow) ? 1 : 0);
            if (step != 0 && game.Places.Results.Count > 0)
            {
                selected = Mathf.Clamp(selected + step, 0, game.Places.Results.Count - 1);
                page = selected / Rows;
                searching = true;
            }
            if (searching)
            {
                string next = query;
                foreach (char c in Input.inputString)
                {
                    if (c == '\b')
                    {
                        if (next.Length > 0) next = next.Substring(0, next.Length - 1);
                    }
                    else if (next.Length < 40 && (char.IsLetterOrDigit(c) || c == ' ' || c == '.' ||
                             c == '-' || c == '/' || c == '\'' || c == '’' ||
                             char.GetUnicodeCategory(c) == System.Globalization.UnicodeCategory.NonSpacingMark))
                        next += c;
                }
                if (next != query) Find(game, next);
                if (enter) Select(game, selected);
            }
            else if (enter) game.Drive();
            else if (Input.GetKeyDown(KeyCode.Slash)) searching = true;
            else if (Input.GetKeyDown(KeyCode.Delete)) game.ClearDestination();
            else if (game.WalkBackAvailable && (Input.GetKeyDown(KeyCode.Home) || padWalkBack)) game.ToggleWalkBack();
            return true;
        }

        void Gesture(PragueGame game, Rect rect)
        {
            Event e = Event.current;
            Vector2 cursor = e.mousePosition;
            float x = cursor.x - rect.x, y = cursor.y - rect.y;
            bool inside = rect.Contains(cursor);
            if (e.type == EventType.ScrollWheel && inside)
            {
                view.EndDrag();
                view.ZoomStepsAt(Mathf.Clamp(-e.delta.y, -3f, 3f), x, y);
                e.Use();
            }
            else if (e.type == EventType.MouseDown && inside && (e.button == 0 || e.button == 1))
            {
                CancelMapInput();
                if (e.button == 1) game.ClearDestination();
                else
                {
                    view.BeginDrag(x, y);
                    down = cursor;
                }
                e.Use();
            }
            else if (view.IsDragging && e.button == 0 &&
                     (e.type == EventType.MouseDrag || e.type == EventType.MouseUp))
            {
                float dx = cursor.x - down.x, dy = cursor.y - down.y;
                dragged |= dx * dx + dy * dy > 16;
                if (dragged) view.DragTo(x, y);
                if (e.type == EventType.MouseUp)
                {
                    view.EndDrag();
                    if (!dragged && inside && view.ScreenToWorld(x, y, out float east, out float north))
                    {
                        bool exact = Input.GetKey(KeyCode.LeftShift) || Input.GetKey(KeyCode.RightShift);
                        selected = -1;
                        if (exact || !PickParkedCar(game, x, y) && !SelectFlatMarker(game, x, y))
                            Drop(game, east, north, "Map pin", !exact);
                    }
                }
                e.Use();
            }
        }

        bool FlatMarker(DistrictDirectory.FlatDestination flat, out float x, out float y) =>
            view.WorldToScreen(flat.Door.X, flat.Door.Z, out x, out y) &&
            x >= 9 && x <= ViewW - 9 && y >= 9 && y <= ViewH - 9;

        bool SelectFlatMarker(PragueGame game, float x, float y)
        {
            foreach (var flat in game.Places.Entrances)
            {
                if (!FlatMarker(flat, out float px, out float py) ||
                    Mathf.Abs(x - px) > 9 || Mathf.Abs(y - py) > 9) continue;
                SelectSpot(game, flat.Target(game.OnFoot));
                return true;
            }
            return false;
        }

        static void PinPath(DrivePin pin, Rect rect, float west, float north, float scale)
        {
            if (!pin.Routed || Event.current.type != EventType.Repaint) return;
            var line = pin.Line;
            var original = GUI.matrix;
            try
            {
                for (int i = 1; i < line.Count; ++i)
                {
                    var a = line[i - 1]; var b = line[i];
                    float x = (a.X - west) * scale, y = (north - a.Z) * scale;
                    float u = (b.X - west) * scale, v = (north - b.Z) * scale;
                    if (!MapStroke.Clip(rect.width, rect.height, ref x, ref y, ref u, ref v)) continue;
                    float dx = u - x, dy = v - y;
                    var p = new Vector2(rect.x + x, rect.y + y);
                    GUI.matrix = original;
                    GUIUtility.RotateAroundPivot(Mathf.Atan2(dy, dx) * Mathf.Rad2Deg, p);
                    Box(p.x - .5f, p.y - 1.75f, Mathf.Sqrt(dx * dx + dy * dy) + 1, 3.5f, Aqua);
                }
            }
            finally { GUI.matrix = original; }
        }

        // Return whether the rendered pin needs the space reserved for the small compass.
        bool DrawPin(Rect area, Vector2 player, Vector2 point, bool edge, bool arrived)
        {
            if (Event.current.type != EventType.Repaint) return false;
            float dx = point.x - player.x, dy = point.y - player.y;
            bool outside = !area.Contains(point);
            if (outside && !edge) return false;
            if (outside)
            {
                float fraction = 1;
                if (dx != 0) fraction = Mathf.Min(fraction, ((dx > 0 ? area.xMax - 10 : area.x + 10) - player.x) / dx);
                if (dy != 0) fraction = Mathf.Min(fraction, ((dy > 0 ? area.yMax - 10 : area.y + 10) - player.y) / dy);
                point.x = player.x + fraction * dx;
                point.y = player.y + fraction * dy;
            }
            float px = Mathf.Clamp(point.x, area.x + 10, area.xMax - 10);
            float py = Mathf.Clamp(point.y, area.y + 10, area.yMax - 10);
            Color ring = arrived ? Mint : Aqua;
            Box(px - 10, py - 10, 20, 20, Sea, 10);
            Box(px - 8, py - 8, 16, 16, ring, 8);
            Box(px - 4, py - 4, 8, 8, Sea, 4);
            if (outside)
            {
                var original = GUI.matrix;
                GUIUtility.RotateAroundPivot(Mathf.Atan2(dy, dx) * Mathf.Rad2Deg, new Vector2(px, py));
                Box(px, py - 2, 10, 4, ring);
                GUI.matrix = original;
            }
            return px > area.xMax - 42 && py < area.y + 42;
        }

        string Range(DrivePin pin)
        {
            int metres = Mathf.CeilToInt(pin.Metres);
            if (metres != lastRange)
            {
                lastRange = metres;
                rangeText = metres >= 1000 ? $"{metres / 1000f:0.00} km" : $"{metres} m";
            }
            return rangeText;
        }

        void PinCard(PragueGame game, float x, float y)
        {
            if (Event.current.type != EventType.Repaint) return;
            var pin = game.Pin;
            Box(x, y, 215, 57, Ink, 6);
            Box(x, y + 6, 3, 45, Aqua, 1);
            var turn = pin.Routed && game.Guide.Enabled && game.Car.Speed >= -.05f
                ? PinTurns.Next(pin.Line, game.PlayerYaw) : default;
            string label = pin.Arrived ? "ARRIVED" : pin.Routed ? "ROUTE" : "DIRECT";
            if (turn.Visible)
                label = turn.Metres > 10 ? $"{turn.Label}  {5 * Mathf.CeilToInt(turn.Metres / 5)} m" : turn.Label;
            Text(x + 12, y + 2, 122, 23, label, 16, turn.Tight ? Gold : Aqua, compact);
            Text(x + 132, y + 2, 70, 23, Range(pin), 17, Cream, compact, TextAnchor.MiddleRight);
            Text(x + 12, y + 21, 193, 31, pin.Name, pin.Name.Length > 19 ? 14 : 21, Cream, compact);
        }

        void Explorer(PragueGame game)
        {
            float x = (width - 1160) / 2, y = (height - 670) / 2;
            Rect area = new Rect(x + 364, y + 82, ViewW, ViewH);
            Box(0, 0, width, height, Dim);
            Box(x, y, 1160, 670, Ink, 12);
            Text(x + 24, y + 12, 312, 54, "SMÍCHOV", 42, Cream, display);
            Text(x + 208, y + 23, 137, 33, "DISTRICT MAP", 18, Gold, compact, TextAnchor.MiddleRight);
            Box(x + 352, y + 22, 1, 626, Border);
            if (Action(x + 364, y + 21, 138, 42, "LOCATE ME"))
            {
                CancelMapInput();
                view.CenterOnPlayer(game.PlayerX, game.PlayerZ, 1.5f);
            }
            if (Action(x + 510, y + 21, 136, 42, "WHOLE MAP"))
            {
                CancelMapInput();
                view.Fit();
            }
            if (Action(x + 654, y + 21, 48, 42, "−")) view.ZoomStepsAt(-2, ViewW / 2, ViewH / 2);
            if (Action(x + 709, y + 21, 48, 42, "+")) view.ZoomStepsAt(2, ViewW / 2, ViewH / 2);
            if (Action(x + 825, y + 21, 129, 42, "TAB    BACK")) { CloseExplorer(); return; }
            if (Action(x + 962, y + 21, 176, 42, game.OnTram ? "RESUME RIDE" : game.OnFoot ? "RESUME WALK" : "DRIVE", true))
            {
                game.Drive();
                return;
            }
            Gesture(game, area);
            DirectoryPanel(game, x + 22, y);
            string walkBackAction = game.ReturnWalk != null
                ? game.PadEnabled ? "Y / HOME    CLEAR WALK ROUTE" : "HOME    CLEAR WALK ROUTE"
                : game.PadEnabled ? "Y / HOME    WALK BACK TO CAR" : "HOME    WALK BACK TO CAR";
            if (game.WalkBackAvailable && Action(area.x + 548, y + 596, 226, 29, walkBackAction))
            {
                CancelMapInput();
                game.ToggleWalkBack();
            }
            if (Event.current.type != EventType.Repaint) return;
            DistrictPicture(game, area);
            string mapInput = game.WalkBackAvailable
                ? "Click the green P to walk back    /    Right-click to clear"
                : "Click to set a pin near the road     /     Shift + click for exact position     /     Right-click to clear";
            Text(area.x, y + 597, game.WalkBackAvailable ? 538 : ViewW, 26, mapInput, 16, Cream, compact);
            Text(area.x, y + 625, ViewW, 24,
                "Drag to pan    ·    Scroll to zoom    ·    " + Attribution + "  /  ODbL    ·    " + TerrainCredit, 15, Steel, compact);
        }

        void DirectoryPanel(PragueGame game, float x, float y)
        {
            var entry = new Rect(x, y + 82, 271, 43);
            Box(x, entry.y, 271, 43, searching ? Border : Slate, 5);
            if (searching) Box(x, entry.y + 6, 3, 31, Aqua);
            string displayText = query.Length > 25 ? "…" + query.Substring(query.Length - 24) : query;
            if (displayText.Length == 0) displayText = searching ? "Type a destination" : "/   Find a destination";
            else if (searching) displayText += "  |";
            Text(x + 12, entry.y, 249, 43, displayText, 18, query.Length == 0 ? Steel : Cream, compact);
            if (GUI.Button(entry, GUIContent.none, GUIStyle.none)) searching = true;
            if (Action(x + 278, entry.y, 44, 43, "×"))
            {
                Find(game, "");
                searching = true;
            }
            var rows = game.Places.Results;
            int pages = Math.Max(1, (rows.Count + Rows - 1) / Rows);
            if (pages > 1)
            {
                Event e = Event.current;
                var list = new Rect(x, y + 133, 322, 362);
                if (e.type == EventType.ScrollWheel && e.delta.y != 0 && list.Contains(e.mousePosition))
                {
                    int nextPage = Mathf.Clamp(page + Math.Sign(e.delta.y), 0, pages - 1);
                    if (nextPage != page)
                    {
                        page = nextPage;
                        selected = page * Rows;
                    }
                    e.Use();
                }
                bool prev = Action(x + 237, y + 133, 39, 34, "<");
                bool next = Action(x + 283, y + 133, 39, 34, ">");
                if (prev || next)
                {
                    page = (page + (next ? 1 : pages - 1)) % pages;
                    selected = page * Rows;
                }
            }
            string heading = query.Length == 0 ? "PLACES" : "MATCHES";
            Text(x, y + 136, 229, 29, $"{heading}    {rows.Count}     /     PAGE {page+1} OF {pages}",
                15, Gold, compact);
            if (rows.Count == 0)
            {
                Text(x + 4, y + 190, 310, 32, "No local match", 23, Cream, compact);
                Text(x + 4, y + 225, 310, 25, "Try Andel or Pod Devinem.", 16, Steel);
            }
            for (int row = 0; row < Rows; ++row)
            {
                int i = page * Rows + row;
                if (i >= rows.Count) break;
                var spot = rows[i];
                var rect = new Rect(x, y + 175 + row * 52, 322, 47);
                bool focus = selected == i && (searching || (game.Pin.Active && spot.Name == game.Pin.Name));
                bool hover = rect.Contains(Event.current.mousePosition);
                Box(rect.x, rect.y, rect.width, rect.height, hover || focus ? Border : Slate, 5);
                if (focus) Box(x, rect.y + 5, 3, 37, Aqua);
                Text(x + 12, rect.y, 222, 47, spot.Name, spot.Name.Length >= 24 ? 16 : 19, Cream, compact);
                bool saved = spot.Kind == "Photo" && game.PhotoGuide.Find(spot.Name) is PhotoWalk.Stop stop &&
                    game.PhotoGuide.Collected(stop);
                Text(x + 235, rect.y, 76, 47, saved ? "Saved" : spot.Kind, 14, focus || saved ? Mint : Steel, compact, TextAnchor.MiddleRight);
                if (GUI.Button(rect, GUIContent.none, GUIStyle.none)) Select(game, i);
            }
            Box(x, y + 496, 322, 1, Border);
            if (game.ReturnWalk is WalkBackGuide guide)
            {
                WalkBackDirectory(guide, x, y);
                return;
            }
            var pin = game.Pin;
            if (!pin.Active)
            {
                Text(x, y + 506, 322, 32, "SET A DESTINATION", 18, Aqua, compact);
                Text(x, y + 538, 322, 25, "Try tram, garage, bench or Fotografie.", 16, Cream);
                Text(x, y + 570, 322, 25, "Try park challenge or hill run.", 16, Steel);
                Text(x, y + 595, 322, 25, "Mint follows supported roads.", 16, Steel);
                Text(x, y + 620, 322, 25, "Elsewhere you get a direct distance.", 16, Steel);
                return;
            }
            Text(x, y + 506, 322, 29, pin.Name, pin.Name.Length > 24 ? 19 : 23, Cream, compact);
            string mode = pin.Arrived ? "ARRIVED" : pin.Routed ? "BY ROAD" : "DIRECT";
            Text(x, y + 538, 322, 26, mode + "    /    " + Range(pin), 18, Aqua, compact);
            string note = pin.Arrived ? "You're close to the destination." :
                !pin.Routed ? "Straight-line distance only." :
                pin.Snapped ? "Pin placed on the nearby drive." : "Follow the mint line.";
            if (game.Places.TryEntrance(pin.Name, out var flat))
                note = game.OnFoot ? flat.WalkNote : flat.DriveNote;
            if (pin.Name == TramVisit.Stop || pin.Name == TramVisit.ReturnStop)
                note = game.OnFoot ? "E   Wait or board at a door." : "Park nearby and walk to the stop.";
            if (pin.Name == HillGarage.Name)
                note = game.OnFoot ? "Walk to the garage opening." : "Pull in or back in. Leave room for a door.";
            if (game.PhotoGuide.Find(pin.Name) is PhotoWalk.Stop mark)
                note = game.PhotoGuide.Collected(mark) ? "Saved    /    " + mark.Light
                    : game.OnFoot ? "U   Photo mode    /    " + mark.Light : "Park nearby and walk to the pin.";
            note = ChallengeMapNote(game) ?? note;
            if (roadOption != null && !pin.Arrived)
            {
                if (Action(x, y + 566, 322, 32, roadOption))
                {
                    CancelMapInput();
                    Drop(game, pin.X, pin.Z, "Near " + pin.Name, true);
                    view.CenterOnPlayer(pin.X, pin.Z, 1.8f);
                }
            }
            else Text(x, y + 565, 322, 26, note, 15, Steel);
            if (Action(x, y + 605, 154, 42, game.Challenges.HillSelected ? "SHOW START" : "SHOW PIN"))
            {
                CancelMapInput();
                view.CenterOnPlayer(pin.X, pin.Z, 1.8f);
            }
            if (Action(x + 162, y + 605, 160, 42, "CLEAR PIN"))
            {
                CancelMapInput();
                game.ClearDestination();
            }
        }

        void DistrictPicture(PragueGame game, Rect area)
        {
            Box(area.x, area.y, area.width, area.height, Sea);
            float scale = view.PixelsPerMetre;
            float west = Mathf.Max(FreeDriveMap.West, view.VisibleWest);
            float east = Mathf.Min(FreeDriveMap.East, view.VisibleEast);
            float south = Mathf.Max(FreeDriveMap.South, view.VisibleSouth);
            float north = Mathf.Min(FreeDriveMap.North, view.VisibleNorth);
            Vector2 Project(float x, float z) => new Vector2(area.x + (x - view.VisibleWest) * scale,
                area.y + (view.VisibleNorth - z) * scale);
            Vector2 corner = Project(west, north);
            Rect visible = new Rect(corner.x, corner.y, (east - west) * scale, (north - south) * scale);
            Rect sample = new Rect((west - FreeDriveMap.West) / AreaW, (south - FreeDriveMap.South) / AreaH,
                (east - west) / AreaW, (north - south) / AreaH);
            GUI.DrawTextureWithTexCoords(visible, map, sample, false);
            bool showPin = game.Pin.Active && !game.Challenges.HillDriving;
            if (showPin) PinPath(game.Pin, area, view.VisibleWest, view.VisibleNorth, scale);
            WalkBackPath(game, area, view.VisibleWest, view.VisibleNorth, scale);
            ChallengeGates(game, area, view.VisibleWest, view.VisibleNorth, scale, true);
            var player = Project(game.PlayerX, game.PlayerZ);
            var parked = Project(game.Car.X, game.Car.Z);
            var destination = Project(game.Pin.X, game.Pin.Z);
            // With the world panned under the stationary chrome, yield to markers and labels.
            int metres = scale > 1.6f ? 25 : scale > .74f ? 50 : scale > .37f ? 100 : 200;
            float bar = metres * scale;
            var scaleBox = new Rect(area.x + 10, area.yMax - 44, bar + 26, 34);
            var compass = new Rect(area.xMax - 42, area.y + 10, 32, 32);
            bool Occupied(Rect box)
            {
                var padded = new Rect(box.x - 19, box.y - 19, box.width + 38, box.height + 38);
                return (area.Contains(player) && padded.Contains(player)) ||
                       (showPin && area.Contains(destination) && padded.Contains(destination)) ||
                       (game.OnFoot && area.Contains(parked) && padded.Contains(parked));
            }
            bool showScale = !Occupied(scaleBox), showCompass = !Occupied(compass);
            float lastY = area.y - 50;
            for (int i = 0; i < game.Map.Starts.Count; i++)
            {
                var start = game.Map.Starts[i];
                var p = Project(start.X, start.Z);
                if (!area.Contains(p) || Mathf.Abs(p.y - lastY) < 32 ||
                    p.y < area.y + 15 || p.y > area.yMax - 18) continue;
                float left = p.x < area.x + area.width / 2 ? p.x + 12 : p.x - 145;
                var label = new Rect(left - 16, p.y - 26, 165, 52);
                if (Occupied(new Rect(left - 12, p.y - 13, 145, 26))) continue;
                if (label.x < scaleBox.xMax && label.yMax > scaleBox.y) showScale = false;
                if (label.xMax > compass.x && label.y < compass.yMax) showCompass = false;
                lastY = p.y;
                Box(p.x - 4, p.y - 4, 8, 8, Gold, 4);
                Box(left, p.y - 13, 133, 26, Dim, 5);
                Text(left, p.y - 14, 133, 26, PragueGame.Destinations[i], 16, Cream, compact, TextAnchor.MiddleCenter);
            }
            foreach (var flat in game.Places.Entrances)
            {
                if (!FlatMarker(flat, out float px, out float py)) continue;
                px += area.x;
                py += area.y;
                if (showPin && (new Vector2(px, py) - destination).sqrMagnitude < 81) continue;
                Box(px - 6, py - 6, 12, 12, Aqua, 2);
                Box(px - 3, py - 3, 6, 6, Sea);
                if (scale <= .65f && (Event.current.mousePosition - new Vector2(px, py)).sqrMagnitude > 81)
                    continue;
                float left = px + 144 < area.xMax ? px + 10 : px - 144;
                float top = Mathf.Clamp(py - 12, area.y, area.yMax - 24);
                Box(left, top, 134, 24, Dim, 5);
                Text(left, top, 134, 24, flat.Label, 15, Cream, compact, TextAnchor.MiddleCenter);
            }
            if (game.OnFoot && area.Contains(parked))
            {
                float px = Mathf.Clamp(parked.x, area.x + 11, area.xMax - 11);
                float py = Mathf.Clamp(parked.y, area.y + 11, area.yMax - 11);
                Box(px - 11, py - 11, 22, 22, Mint, 11);
                Text(px - 11, py - 12, 22, 23, "P", 16, Ink, compact, TextAnchor.MiddleCenter);
            }
            if (showPin) DrawPin(area, player, destination, false, game.Pin.Arrived);
            if (area.Contains(player))
            {
                player.x = Mathf.Clamp(player.x, area.x + 17, area.xMax - 17);
                player.y = Mathf.Clamp(player.y, area.y + 17, area.yMax - 17);
                var original = GUI.matrix;
                GUIUtility.RotateAroundPivot(game.PlayerYaw, player);
                GUI.DrawTexture(new Rect(player.x - 13, player.y - 13, 26, 26), pointer);
                GUI.matrix = original;
            }
            if (showScale)
            {
                Box(scaleBox.x, scaleBox.y, scaleBox.width, scaleBox.height, Ink, 5);
                Text(scaleBox.x + 2, scaleBox.y, bar + 22, 25, metres + " m", 15, Steel, compact, TextAnchor.MiddleCenter);
                Box(scaleBox.x + 13, scaleBox.y + 25, bar, 2, Cream);
            }
            if (showCompass)
            {
                Box(compass.x, compass.y, 32, 32, Ink, 16);
                Text(compass.x, compass.y - 1, 32, 32, "N", 19, Cream, compact, TextAnchor.MiddleCenter);
            }
        }
    }
}
