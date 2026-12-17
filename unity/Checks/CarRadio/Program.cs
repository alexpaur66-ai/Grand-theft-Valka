using System;
using System.Reflection;
using PragueDrive;
using UnityEngine;

static class Program
{
    static readonly CarRadio radio = new CarRadio();
    static readonly AudioSource speaker = radio.speaker;
    static readonly Action update = Message<Action>("LateUpdate");

    static T Message<T>(string name, CarRadio receiver = null) where T : Delegate => typeof(CarRadio)
        .GetMethod(name, BindingFlags.Instance | BindingFlags.NonPublic).CreateDelegate<T>(receiver ?? radio);

    static void Check(bool ok, string message)
    {
        if (!ok) throw new Exception(message);
    }

    static void Run(int frames, float step = .01f)
    {
        while (frames-- > 0)
        {
            speaker.Tick(step);
            update();
            Check(speaker.volume >= 0 && speaker.volume <= .48f, "Gain bounds");
        }
    }

    static void Faders()
    {
        var filter = Message<Action<float[], int>>("OnAudioFilterRead");
        MixLevels full = default;
        var block = new float[2 * 79];
        var silent = full.With(MixBus.Radio, 0);
        var low = full.With(MixBus.Master, 25);
        float firstTime = radio.Elapsed;
        float previous = 1;
        foreach (var levels in new[] { full, silent, low, low.With(MixBus.Radio, 25), full })
        {
            radio.Mix(false, false, false, 0, levels);
            Run(1);
            Check(radio.DriveGain == 1 - .35f * levels.Gain(MixBus.Radio), "Ducking ignores master");
            float target = levels.Gain(MixBus.Master) * levels.Gain(MixBus.Radio);
            for (int k = 0; k < 17; k++)
            {
                Array.Fill(block, 1f);
                filter(block, 2);
                for (int n = 0; n < block.Length; n += 2)
                {
                    float v = block[n];
                    Check(v == block[n + 1] && Math.Abs(v - previous) < .001f, "Click or stereo mismatch");
                    Check(Math.Abs(v - target) <= Math.Abs(previous - target), "Overshoot");
                    previous = v;
                }
            }
            Check(previous == target, "Fader did not settle");
        }
        Check(radio.Elapsed > firstTime && speaker.starts == 1, "Adjustments interrupted playback");
        long allocated = GC.GetAllocatedBytesForCurrentThread();
        for (int k = 0; k < 100; k++)
        {
            radio.Mix(false, false, false, 0, full.With(MixBus.Radio, k));
            Array.Fill(block, 1f);
            filter(block, 2);
        }
        Check(GC.GetAllocatedBytesForCurrentThread() == allocated, "Radio fader allocations");
        radio.Mix(false, false, false, 0);
    }

    // Pause, volume and resume inside the streamed fifth clip. Returns with
    // track five playing at the position it had on entry.
    static void TrackFive()
    {
        float held = radio.Elapsed;
        radio.Mix(false, true, false, 0);
        Run(300);
        Check(!speaker.isPlaying && radio.TrackNumber == 5 && radio.Elapsed == held, "Track five pause holds");
        radio.Mix(false, false, false, 0);
        Run(1);
        Check(speaker.clip.samples == 5376000 && Math.Abs(speaker.timeSamples - held * 48000) < 2, "Track five resume seeks");
        Run(30);
        Check(speaker.volume == .48f && radio.DriveGain == 1 - .35f, "Track five full level");
        radio.Mix(false, false, false, 0, default(MixLevels).With(MixBus.Radio, 50));
        Run(30);
        Check(radio.DriveGain == 1 - .35f * default(MixLevels).With(MixBus.Radio, 50).Gain(MixBus.Radio), "Track five radio fader");
        radio.Mix(false, false, false, 0);
        Run(1);
        // Run up to the last half second, then let it end naturally while paused: the end must wait.
        Run(1, radio.Duration - radio.Elapsed - .5f);
        Check(radio.TrackNumber == 5, "Near the end of track five");
        radio.Mix(false, true, false, 0);
        Run(300);
        Check(radio.TrackNumber == 5 && !speaker.isPlaying, "Paused at the end of track five");
        radio.Mix(false, false, false, 0);
        Run(100);
        Check(radio.TrackNumber == 1 && speaker.clip.samples == 3900000 && speaker.isPlaying, "Track five wraps to one");
        // Return to track five for the natural wrap below.
        for (int i = 0; i < 4; i++) radio.Next();
        Run(60);
        Check(radio.TrackNumber == 5 && radio.Elapsed < .5f, "Skip across four tracks to five");
    }

    // Skips from every track, including from five back to one.
    static void SkipAround()
    {
        int[] samples = { 3900000, 3473333, 5952000, 4704000, 5376000 };
        for (int k = 0; k < 6; k++)
        {
            int expected = radio.TrackNumber % 5 + 1;
            radio.Next();
            Run(60);
            Check(radio.TrackNumber == expected && speaker.clip.samples == samples[expected - 1] && speaker.isPlaying,
                  "Skip to track " + expected);
        }
    }

    static void ReceiverMix()
    {
        // The game uses the same receiver in both cars. Walking from the
        // parked car changes that receiver's perspective without reopening it.
        int starts = speaker.starts;
        radio.Mix(false, false, true, 2);
        Run(45);
        Check(speaker.volume > 0 && speaker.volume < .12f && radio.filterStub.enabled,
            "The station should be quiet and muffled by a parked car");
        float held = radio.Elapsed;
        radio.Mix(false, false, false, 0);
        Run(45);
        Check(speaker.starts == starts && radio.Elapsed > held && speaker.volume == .48f,
            "Returning to either car must keep the same stream");

        // Boarding the tram mutes the parked receiver, even nearby. Its
        // clock continues while ducking stays off in the tram.
        held = radio.Elapsed;
        radio.Mix(true, false, true, 1);
        Check(radio.DriveGain == 1 && speaker.volume == 0, "Muted receiver ducked the tram");
        Run(45);
        Check(radio.Elapsed > held && radio.DriveGain == 1 && speaker.volume == 0,
            "Muted station must continue without ducking the scene");
        radio.Mix(false, false, true, 1);
        Run(1);
        Check(speaker.volume > 0 && speaker.volume < .02f && radio.DriveGain > .98f,
            "Returning to the parked receiver should fade both music and ducking");

        // A flat uses its own receiver and clock. Opening track five there
        // must neither skip the parked receiver nor restart it after exit.
        var flat = new CarRadio();
        Message<Action>("Awake", flat)();
        var updateFlat = Message<Action>("LateUpdate", flat);
        radio.Mix(true, false, true, 1);
        held = radio.Elapsed;
        flat.Toggle();
        for (int i = 0; i < 4; ++i) flat.Next();
        for (int i = 0; i < 60; ++i)
        {
            speaker.Tick(.01f);
            update();
            flat.speaker.Tick(.01f, advanceClock: false);
            updateFlat();
        }
        Check(flat.TrackNumber == 5 && flat.Title == "Night on the Valley" &&
              flat.speaker.volume == .48f && speaker.volume == 0 && radio.DriveGain == 1 &&
              radio.Elapsed > held && speaker.starts == starts, "Flat and parked receivers must be independent");
        Message<Action>("OnDisable", flat)();
        radio.Mix(false, false, false, 0);
        Run(45);
        Check(speaker.starts == starts && speaker.volume == .48f && !radio.filterStub.enabled,
            "Leaving the flat should restore the occupied car's receiver");
    }

    static void Main()
    {
        Message<Action>("Awake")();
        Message<Action>("OnEnable")();
        radio.Next();
        Run(30);
        Check(!radio.Powered && Resources.requests == 0 && speaker.starts == 0, "Free when off");
        radio.Toggle();
        Run(15);
        Check(radio.Loading && radio.TrackNumber == 0 && speaker.starts == 0, "Defer until ready");
        radio.Toggle();
        Resources.ready = true;
        Run(30);
        Check(!radio.Powered && speaker.starts == 0, "Cancel during loading");
        radio.Toggle();
        speaker.delay = true;
        Run(250);
        Check(radio.Loading && radio.TrackNumber == 0 && speaker.volume == 0, "Stream preparing");
        speaker.delay = false;
        speaker.clip.loadState = AudioDataLoadState.Loaded;
        speaker.isPlaying = true;
        Run(50);
        Check(Math.Abs(radio.Elapsed - .49f) < .001f, "Buffering excluded");
        Check(Resources.requests == 5 && radio.Title == "Blue Hour on Kampa" && radio.Duration == 81.25f, "First song");
        Check(speaker.isPlaying && speaker.volume == .48f && !radio.filterStub.enabled, "Stereo playback");

        radio.Mix(true, false, false, 0);
        Check(speaker.volume == 0, "Instant mute");
        Run(100);
        Check(speaker.volume == 0 && radio.Elapsed > 1.4f, "Muted clock runs");
        radio.Mix(false, false, true, 1);
        Run(60);
        float near = speaker.volume;
        Check(near > .05f && near < .12f && radio.filterStub.cutoffFrequency < 1200, "Parked car");
        radio.Mix(false, false, true, 10);
        Run(30);
        Check(speaker.volume > 0 && speaker.volume < near, "Distance attenuation");
        radio.Mix(false, false, true, 17);
        Run(30);
        Check(speaker.volume == 0 && speaker.isPlaying && radio.DriveGain == 1, "Beyond earshot");
        radio.Mix(false, false, false, 0);
        Run(50);
        Check(speaker.volume == .48f && speaker.starts == 1, "Re-entry");

        Faders();
        float held = radio.Elapsed;
        radio.Mix(false, true, false, 0);
        Run(10);
        Check(speaker.volume > 0 && speaker.volume < .48f, "Pause fade");
        Run(300);
        Check(!speaker.isPlaying && radio.Elapsed == held, "Pause holds position");
        radio.Mix(false, false, false, 0);
        Run(1);
        Check(Math.Abs(speaker.timeSamples - held * 48000) < 2, "Resume seeks");
        var focus = Message<Action<bool>>("OnApplicationFocus");
        focus(false);
        Run(1, 300);
        focus(true);
        Run(1);
        Check(radio.Elapsed == held && speaker.isPlaying, "Suspended time skipped");
        radio.Mix(false, false, false, 0, default(MixLevels).With(MixBus.Master, 0));
        AudioSettings.outputSampleRate = 96000;
        AudioSettings.OnAudioConfigurationChanged(true);
        Run(50);
        Check(Math.Abs(radio.Elapsed - held - .49f) < .001, "Device reset");

        var filter = Message<Action<float[], int>>("OnAudioFilterRead");
        var data = new float[2 * 2800];
        Array.Fill(data, 1f);
        filter(data, 2);
        Check(Array.TrueForAll(data, v => v == 0), "Stale level after device reset");
        radio.Mix(false, false, false, 0);
        Array.Fill(data, 1f);
        filter(data, 2);
        Check(data[2400] > .45f && data[2400] < .55f && data[^1] == 1, "Device-rate ramp");

        Run(1, radio.Duration - radio.Elapsed - .05f);
        radio.Next();
        Run(60);
        Check(radio.TrackNumber == 2 && speaker.clip.samples == 3473333, "Skip at boundary");
        radio.Next();
        radio.Next();
        Run(60);
        Check(radio.TrackNumber == 4, "Rapid skips");
        Run(9800);
        Check(radio.TrackNumber == 5 && radio.Title == "Night on the Valley" && radio.Duration == 112f &&
              speaker.clip.samples == 5376000 && speaker.isPlaying, "Redline hands over to track five");
        TrackFive();
        Run(11200);
        Check(radio.TrackNumber == 1 && speaker.clip.samples == 3900000, "Wrap");
        ReceiverMix();
        int starts = speaker.starts;
        long bytes = GC.GetAllocatedBytesForCurrentThread();
        Run(48762);
        Check(GC.GetAllocatedBytesForCurrentThread() == bytes, "Steady-state allocations");
        Check(speaker.starts == starts + 5 && radio.TrackNumber == 1, "One start per track");
        SkipAround();

        speaker.clip.loadState = AudioDataLoadState.Failed;
        Run(40);
        Check(radio.Failed && !speaker.isPlaying && Debug.warnings == 1, "Decode error");
        radio.Toggle();
        Resources.missing = true;
        radio.Toggle();
        Run(40);
        Check(radio.Failed && Debug.warnings == 2 && !speaker.isPlaying, "Missing resource");
        radio.Toggle();
        Resources.missing = false;
        radio.Toggle();
        Run(50);
        Check(!radio.Failed && speaker.isPlaying, "Retry");
        radio.Toggle();
        Run(50);
        Check(!speaker.isPlaying && radio.DriveGain == 1, "Power down");
        Message<Action>("OnDisable")();
        Check(AudioSettings.OnAudioConfigurationChanged == null, "Cleanup");
        Console.WriteLine("PASS CarRadio controls, transport, mix, errors and allocation checks with simulated Unity audio");
    }
}
