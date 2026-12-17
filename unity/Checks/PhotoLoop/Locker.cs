using System;
using System.IO;
using System.Numerics;
using PragueDrive;
using PragueDrive.Signals;
using UnityEngine;
using static System.MathF;

static partial class Program
{
    static void LockerLoop()
    {
        var car = Car();
        var fleet = new StreetVehicles(new StreetTram(File.ReadAllText(PathIn("Transit/Track.csv"))), ground,
            File.ReadAllText(PathIn("Traffic/Lanes.csv")),
            new StreetTram(File.ReadAllText(PathIn("Transit/ReturnTrack.csv")), returnService: true));
        var signals = new SignalController(AndelJunction.Plan());
        var occupancy = new JunctionOccupancy(signals.Plan, 3);
        fleet.Signals(signals, occupancy);
        signals.Start();
        var crossing = new PlayerJunction(signals, occupancy);
        car.SetMovingObstacles(fleet.Boxes);
        car.Reset(-149.1f, -357.5f, 160);
        fleet.MakeRoom(car);
        var street = new WalkModel(ground, fleet.Boxes, walkSteps: steps);
        Check(street.TryExit(car), "Could not get out at the locker approach");
        var target = new Vector2(PrintLockerSite.UseX, PrintLockerSite.UseZ);
        var heading = PrintLockerSite.Yaw + 180;
        var probe = new WalkModel(ground, fleet.Boxes, walkSteps: steps);
        Check(probe.TryExit(car) && probe.TryLanding(target, ground.Sample(target.X, target.Y).Height, heading),
            "The locker target cannot hold the real walking square");
        var reverse = new FootRoute();
        Check(reverse.Plan(probe) == FootRouteResult.Found, "No clear path between the locker and the parked GT");
        var art = new MeshLibrary();
        var audio = new DriveSound();
        var view = new FlatView(art, new Camera(), new Transform());
        var click = AudioSource.Last;
        var map = new FreeDriveMap(File.ReadAllText(PathIn("Smichov/Route.csv")));
        var directory = new DistrictDirectory(map, File.ReadAllText(PathIn("Names/Streets.txt")),
            File.ReadAllText(PathIn("Names/Places.txt")));
        view.RegisterMap(directory);
        directory.Find("print locker", onFoot: true);
        bool found = false;
        foreach (var spot in directory.Results)
            if (spot.Kind == "Locker" && new Vector2(spot.X, spot.Z) == target) found = true;
        Check(found, "The map did not find the exact locker approach");
        void Tick()
        {
            signals.Step(Dt);
            fleet.Step(car, Dt, street.Body);
            view.StepLocker(street, Dt);
        }
        for (int i = reverse.Count - 2; i >= 0; --i) Go(street, reverse[i], step: Tick);
        Go(street, target, step: Tick);
        FaceLocker();
        Console.WriteLine($"  Print locker reached with {street.Distance:F2} m of live walking");
        void FaceLocker() => street.Step(Dt, 0, 0, false, IEEERemainder(heading - street.Yaw, 360), 0);
        var seats = new StreetSeats(File.ReadAllText(PathIn("Smichov/Benches.csv")));
        Check(seats.Near(street).Id == null && crossing.FootHint(street.X, street.Z) == "" &&
              !street.CanEnter && !TramVisit.AtStop(street) && !TramVisit.NearReturn(street) && view.Prompt(street) == "",
              "The print panel competes with another street interaction");
        Check(view.LockerPrompt(street, true).Contains("View for a photo") &&
              view.LockerPrompt(street, false).Contains("U for a photo"), "Empty locker hint has the wrong controls");

        var pad = new WalkPad();
        bool Press(PadButtons buttons, WalkPadContext context, WalkCommand command)
        {
            pad.Step(context, true, default, Dt, default);
            var sample = new WalkPadSample(buttons, 0, 0, 0, 0);
            var hit = pad.Step(context, true, sample, Dt, default);
            Check(!pad.Step(context, true, sample, Dt, default).Has(command), "Held controller command repeated");
            return hit.Has(command);
        }
        string Interact()
        {
            Check(Press(PadButtons.A, WalkPadContext.OnFoot, WalkCommand.Interact), "Locker lost A");
            Check(view.TryUseLocker(street, false, out string text), "The live approach missed the panel");
            return text;
        }
        Check(Interact().Contains("Take a photo") && click.Cues == 0, "An empty locker played a cue");
        var original = Save(view, 8);
        Check(Interact().Contains("Print this") && view.LockerPrompt(street, true).Contains("B  Cancel"), "A did not start the order");
        Check(Press(PadButtons.B, WalkPadContext.OnFoot, WalkCommand.Cancel) && view.CancelPrintChoice(), "B did not cancel the order");
        Check(view.TryUseLocker(street, false, out _) && view.CancelPrintChoice(), "Esc did not cancel the keyboard order");
        Check(view.TryUseLocker(street, false, out _) && view.ClosePrintInteraction(), "The map/photo boundary did not cancel the order");

        // Turning away and walking away cancel even when the HUD never polls.
        Interact();
        street.Step(Dt, 0, 0, false, 180, 0);
        Tick();
        FaceLocker();
        Check(!view.LockerPrompt(street, true).Contains("Cancel"), "Turning away left the order pending");
        Interact();
        var clear = target + new Vector2(PrintLockerSite.NormalX, PrintLockerSite.NormalZ) * .80f;
        Go(street, clear, step: Tick);
        Check(!view.CancelPrintChoice() && view.LockerPrompt(street, true) == "" && click.Cues == 0,
            "Leaving the panel with a hidden HUD did not cancel silently");
        Go(street, target, step: Tick);
        FaceLocker();
        Interact();
        var levels = default(MixLevels).With(MixBus.Master, 60).With(MixBus.Ambience, 55);
        view.MixLocker(.8f, levels, false, true);
        Check(Abs(click.volume - Pow(.8f * .6f * .55f, 1.5f)) < .00001f, "Wrong print click fader curve");
        Check(Interact().Contains("Preparing") && click.Cues == 1, "The confirmed order did not start the slot and click");
        var cover = art.Locker["cover"].transform.parent;
        var image = art.Locker["image"];
        const float Travel = PrintLocker<Texture2D>.CoverTravel;
        view.MixLocker(.8f, levels, true, true);
        float stopped = cover.localPosition.y;
        view.StepLocker(street, 0);
        Check(click.paused && cover.localPosition.y == stopped && !image.enabled, "Pause advanced or played the slot");
        view.MixLocker(.8f, levels, false, true);
        Check(Interact().Contains("Preparing") && click.Cues == 1, "A collected paper before it appeared");
        for (int i = 0; i < 30; i++) Tick();
        Check(Abs(cover.localPosition.y - Travel) < .00001f && image.enabled && image.Texture == original,
            "The slot failed to present the original photo");
        Check(view.LockerPrompt(street, true) == "A  Collect print", "The ready panel has the wrong controller prompt");
        var newer = Save(view, 9);
        Check(image.Texture == original && original && newer != original, "A later photo changed the waiting print");
        Check(view.TryUseLocker(street, true, out _) && view.CancelPrintChoice() && image.Texture == original,
            "Cancelling replacement lost the waiting print");
        foreach (var bus in new[] { MixBus.Master, MixBus.Ambience })
        {
            view.MixLocker(.8f, levels.With(bus, 0), false, true);
            Check(click.volume == 0, "A mute fader leaked into the cabinet source");
        }
        view.MixLocker(0, levels, false, true);
        Check(Interact().Contains("Print collected") && click.Cues == 1 && !image.enabled,
            "Collect failed under master mute or retained a visible duplicate print");
        for (int i = 0; i < 20; i++) Tick();
        Check(cover.localPosition.y == 0 && fleet.Tram.Station > 20 && fleet.Traffic.Count == 11,
            "The shutter did not close or the street stopped updating");
        foreach (var home in new[] { city, hill })
        {
            ParkAtHome(car, street, home);
            Check(view.Use(street, car, audio, false).Contains(home.Title), "Could not reach " + home.Title);
            ToHomeFrame(view);
            Check(Press(PadButtons.X, WalkPadContext.Indoors, WalkCommand.ChooseShopPrint) &&
                  view.UseControllerPrint().Contains("Hang print") && view.Prompt(street, true).Contains("A  Hang print"),
                  "X did not select the locker print inside a home");
            Check(Press(PadButtons.A, WalkPadContext.Indoors, WalkCommand.Interact) &&
                  view.Use(street, car, audio, false).Contains("Your print") && art.Frames["Flats/" + home.Key].Texture == original,
                  "The same actual locker photo did not reach both frames");
            view.Exit();
        }
        view.Dispose();
        Check(!original && !newer && Texture2D.Created.TrueForAll(t => t.Destroyed == 1), "Locker loop leaked a print");
        Check(AudioClip.Created.TrueForAll(clip => !clip), "Locker click survived disposal");
        Console.WriteLine("PASS  Physical locker approach with live traffic, keyboard and controller cancellation, slot reveal, muted collection and both home frames");
    }
}
