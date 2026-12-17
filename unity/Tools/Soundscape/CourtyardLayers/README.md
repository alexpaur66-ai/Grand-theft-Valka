# CourtyardLayers: a physical crockery layer for the Ženské domovy court

Tasks 338–340. Base: main `64232c9`. The court ceramics that #235 proposed
and #254 integrated (`unity/Assets/PragueDrive/Sound/HillCourtsSound.cs`,
merged at `435c489`) are the layer this tool improves. The garden layer
(log stack and rake on Na Konvářce) is unchanged.

Nothing here edits shared files. `CourtCrockery.cs` is a drop-in class for
`Sound/`; `court.diff` is the hook (see [HOOKS.md](HOOKS.md)).

## 338 · Free tools and datasets reviewed (text only, nothing run)

Read on 2026-12-17. Code rights and asset rights are listed separately.

| Source | Pinned evidence | Code rights | Asset rights | Notes | Decision |
|---|---|---|---|---|---|
| Synthesis ToolKit (STK), `Shakers.cpp` (PhISEM / PhOLIES) | `thestk/stk` HEAD `6aacd357d76250bb7da2b1ddf675651828784bbc` (git ls-remote); `src/Shakers.cpp` SHA-256 `05db8a15…c79326e` | MIT-style `LICENSE` (Perry R. Cook and Gary P. Scavone, 1995–2023) with a non-binding request to send modifications back | The repository also ships `rawwaves/` sample files; their rights were not reviewed and none are used | README "Legal and Ethical": "Some of the concepts are covered by various patents"; `Shakers.cpp` itself carries no patent note. C++ with native realtime I/O. The GitHub API was not reachable from here, so commit activity, issues and advisories were not checked | Idea reference only: many objects colliding with a decaying energy. No code, constants or resonances copied (STK's mug resonances are not used). Our model is an explicit restitution chain, not PhISEM's per-sample random trigger |
| Freesound | [FAQ](https://freesound.org/help/faq/), [API docs](https://freesound.org/docs/api/) | Not applicable (no code used); the site's own code licence was not checked | Per file: CC0, CC BY 4.0 or CC BY-NC 4.0 (FAQ). Credit per file for BY; NC excludes any commercial release. Rights depend on each uploader | API needs a token or OAuth2. No sound was downloaded or auditioned | Not used. The brief forbids copied recordings; at most a listening reference with per-file licence records |
| BBC Sound Effects archive | [licensing page](https://sound-effects.bbcrewind.co.uk/licensing) | Not applicable | Page states personal/educational use, otherwise a paid licence | No file downloaded | Excluded for the game |

No package was installed, built or executed.

## 339 · The model (`CourtCrockery.cs`)

The production court plays one modal clink per event from four kinds
(plate, cutlery, cup) with random pitch. `CourtCrockery` keeps a fixed
set of objects for the session (seeded): four stoneware plates, two
porcelain bowls, two mugs, four pieces of cutlery, a wire drainer and a
wooden worktop. Each has four modes from textbook mode-ratio families
(free circular plate, Rayleigh ring for cups and bowls, free–free bar for
cutlery), jittered ±3 % per object. These ratios were written from memory
as design inputs and not checked against the source texts.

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

Contact speed scales the upper modes and the click faster than the
fundamental (harder contact, brighter hit); strike position changes the
mode balance. Phrasing follows production: washing-up runs of 3–7 actions
0.7–2.6 s apart, or a cup or two, then 7–24 s rest. The schedule is kept
in seconds so device rates agree. It uses the production
`HillCourtsListener` court fields (level, pan, occlusion corner) unchanged.

## 340 · A/B against production (`results.json`)

48 kHz, 10 minutes, seeds as shipped. "Reference" is the production check's
north-court path point (−78.16, −366); "1 m" is 1 m north of the source.

| | Production | CourtCrockery |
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

Fingerprint: log octave energies in the 150 ms after each event onset,
heard 1 m from the source through the production listener filter. The
new layer is about 2.6–3 dB fuller below 1 kHz and 1.3–1.7 dB softer above
2 kHz (the worktop and mug bodies), still muffled through the opening.

## Checks

```
dotnet run -c Release --project unity/Tools/Soundscape/CourtyardLayers/Check \
  [-- --wav /tmp/court-ab] [-- --json unity/Tools/Soundscape/CourtyardLayers/results.json]
```

24 of 24 pass: level and peak match (±1 dB), centroid within an octave,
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
with +24 dB make-up for listening; they are not committed.

The render-cost line (about 0.8 % of one core for either layer) includes the
harness and is the same for both; it is an upper bound on this shared 4-core
container, not a device figure.

## Unknowns

* Nobody has listened to it on a device. The numbers say "less repetitive
  and similarly muffled", not "better sounding".
* In the production Sound check's 8.5 s window the wet court reads −67.9
  dBFS RMS with the hook, against −61.8 on main: the first washing-up run is
  sparser (0.7–2.6 s between actions instead of 0.14–0.94 s between clinks).
  The check still passes; over 10 minutes the levels match.
* Mode ratios, decays, restitution and pacing are design choices, not
  measurements of real crockery or of this court.
* Occlusion is the production three-ray opening; nothing new was modelled.
