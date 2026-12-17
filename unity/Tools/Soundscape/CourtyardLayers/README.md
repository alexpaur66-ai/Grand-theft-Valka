# CourtyardLayers: a physical crockery layer for the Ženské domovy court

Follow the north-court footpath from Ostrovského toward the public entrance. The fictional shared service area at the west side of the court carries short groups of ceramic taps, with stretches of quiet between them. The layer follows the same Surroundings control and wall screening as the earlier single clinks.

The [generator](../../../Assets/PragueDrive/Sound/CourtCrockery.cs) is part of the game. [Mixer notes](HOOKS.md) cover the runtime handoff and offline checks.

## Research references

The original research note was authored on 2026-12-17. It separates the sources’ code and recording terms. The game synthesizes every contact in C# and builds without these sources, accounts or sample libraries.

| Source | Pinned evidence | Code rights | Asset rights | Notes | Decision |
|---|---|---|---|---|---|
| Synthesis ToolKit (STK), `Shakers.cpp` (PhISEM / PhOLIES) | `thestk/stk` HEAD `6aacd357d76250bb7da2b1ddf675651828784bbc` (git ls-remote); `src/Shakers.cpp` SHA-256 `05db8a15…c79326e` | MIT-style `LICENSE` (Perry R. Cook and Gary P. Scavone, 1995–2023) with a non-binding request to send modifications back | The repository also ships `rawwaves/` sample files; their rights were not reviewed and none are used | README "Legal and Ethical": "Some of the concepts are covered by various patents"; the note gives no assessment of individual concepts or advisories | Idea reference only: many objects colliding with a decaying energy. No code, constants or resonances copied (STK's mug resonances are not used). Our model is an explicit restitution chain, not PhISEM's per-sample random trigger |
| Freesound | [FAQ](https://freesound.org/help/faq/), [API docs](https://freesound.org/docs/api/) | Not applicable (no code used); the site's own code licence was not checked | Per file: CC0, CC BY 4.0 or CC BY-NC 4.0 (FAQ). Credit per file for BY; NC excludes any commercial release. Rights depend on each uploader | API needs a token or OAuth2. No sound was downloaded or auditioned | Not used. The brief forbids copied recordings; at most a listening reference with per-file licence records |
| BBC Sound Effects archive | [licensing page](https://sound-effects.bbcrewind.co.uk/licensing) | Not applicable | Page states personal/educational use, otherwise a paid licence | No file downloaded | Excluded for the game |

## Contact model

The earlier court used a single clink per plate, cup or cutlery hit, with a little pitch variation. `CourtCrockery` keeps a fixed
set of objects for the session (seeded): four stoneware plates, two
porcelain bowls, two mugs, four pieces of cutlery, a wire drainer and a
wooden worktop. Each has four authored modal ratios, jittered ±3% per object. The modes evoke circular plates, rings and free bars.

Every action is a chain of contacts:

* **Plate on a pile:** hit with the plate below answering, then 1–3
  bounces. Each bounce has restitution 0.32–0.54 on speed, and the gap
  shrinks with it.
* **Mug set down:** first contact with the worktop, then 2–5 rim rocks
  alternating between two contact points, period shrinking 0.58–0.75 per rock.
* **Cutlery into the drainer:** 2–4 pieces up to 0.39 s apart, each
  landing on the wire and rattling 1–3 times.
* **Bowl nested:** one contact with the other bowl, a 60–140 ms glazed
  scrape, one settle tap.

Harder contacts emphasize the upper modes and the click. Strike position changes the mode balance. Phrasing follows production: washing-up runs of 3–7 actions
0.7–2.6 s apart, or a cup or two, then 7–24 s rest. The schedule is kept
in seconds so device rates agree. It uses the production
`HillCourtsListener` court fields (level, pan, occlusion corner) unchanged.

## Comparison with the earlier court mix

[Listen to the walk from Ostrovského into the courtyard](../../../../docs/unity/north-court-walk-ab.mp3). Both halves follow the same 11.2 s walk with the game mix intact. The second pass begins at 11.9 s. Listen for crockery behind the footsteps. This is a deterministic offline replay.

48 kHz, 10 minutes, seeds as shipped. "Reference" is the production check's
north-court path point (−78.16, −366). The close comparison sits 1 m north of the source.

| | Earlier mix | CourtCrockery |
|---|---|---|
| RMS at reference | −62.38 dBFS | −62.35 dBFS |
| Peak at reference / at 1 m | −30.41 / −26.66 dBFS | −30.46 / −26.71 dBFS |
| Octave share at 1 m, 125…8k Hz (dB re total) | −23.4, −17.2, −9.9, −3.9, −4.6, −10.1, −17.8 | −20.3, −14.6, −7.2, −3.5, −6.2, −11.8, −19.1 |
| Band centroid at 1 m | 1,688 Hz | 1,399 Hz |
| Events in 10 min (hits / actions) | 198 | 127 actions, 624 contacts (4.9 each) |
| Consecutive events, mean fingerprint correlation | 0.893 | 0.757 |
| Near-identical consecutive events (corr ≥ 0.98, level within 1.5 dB) | 27.4 % | 9.5 % |
| Distinct fingerprints (greedy, same threshold) | 13 | 25 |
| Event level spread p10–p90 | 8.8 dB | 13.7 dB |

The fingerprints use octave energies in the 150 ms after each event onset, heard 1 m from the source through the production listener filter. The
new layer is about 2.6–3 dB fuller below 1 kHz and 1.3–1.7 dB softer above
2 kHz (the worktop and mug bodies), still muffled through the opening.

On the 17 s approach from Ostrovského, the isolated court layer measured −72.6 dBFS in the earlier mix and −62.5 dBFS with the new contacts. The clearest groups occur from the public walk near the screened opening. The 8.5 s stationary wet-court fixture measures −67.9 dBFS with the new schedule, compared with −61.8 dBFS with the earlier schedule. The fixture catches the first rest, while the longer comparison includes several complete phrases.

## Checks

```sh
dotnet run -c Release --project unity/Tools/Soundscape/CourtyardLayers/Check
dotnet run -c Release --project unity/Checks/Sound
```

Add `-- --wav /tmp/court-ab` for optional WAVs or `-- --json /tmp/court-ab.json` for the bench measurements.

All 24 checks passed, including level and peak agreement (±1 dB), centroid within an octave,
fewer near-duplicates and at least as many distinct events, multi-hit
actions, bounce and rock ordering (80 actions), cue timing (settle, phrase
and rest gaps), bit-identical output at block sizes 1, 64, 333/17/1024, 800,
4096, seed variation, no NaN, 44.1 and 96 kHz with the same 38 action times
within 2 samples and level within 0.03 dB of 48 kHz, blocked opening −20.6 dB
and duller (1,232 → 1,055 Hz), indoors −20.1 dB, right source +15.5 dB on
the right, mono equals the channel average, pause exact silence with the
schedule frozen, clean resume, teleport > 20 m waits the settle time, out of
range adds nothing and keeps no clock, gain 0 adds nothing, 0 bytes allocated
over 20,000 callbacks including pauses. `--wav` writes 90 s A/B files at 1 m
with 24 dB of playback gain.

Silent intervals advance the audio clock to the next contact without per-sample voice work. The mixer and callback checks also cover the case where the audio device misses the entire pause transition. The garden plays the same samples with the earlier court enabled or disabled.

The contact spectra and pace are authored to suit the game’s fictional service area. The baked scene supplies the wall geometry. The comparisons use offline playback and compile-only Unity checks.
