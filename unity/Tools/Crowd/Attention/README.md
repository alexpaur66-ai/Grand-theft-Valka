# Crowd attention

Some pedestrians glance up when you walk toward them or idle nearby in the driver’s seat. They look away again after a moment. A close **G** horn tap can make someone flinch and briefly look toward the car. **L** still controls the headlamps. The horn uses the existing synthesized car sound and the same keyboard binding.

[See the looks, turns and nods](../../../../docs/unity/Pavement-glances.jpg). The comparison uses the production character poses and shaders in an offline Vulkan renderer.

## In the street

| Cue | Range and response |
| --- | --- |
| Walking toward a resident | Within 6.5 m while closing, or within 2.6 m at a standstill. Each approach is more likely to catch the eye of a waiting or seated person. |
| Idling in the car | Within 9 m at under 0.3 km/h. A resident who can see the windscreen may glance up. |
| Close horn | Within 14 m with a clear line. The first flinch is strongest, and a second horn soon after has less effect. A horn to the side or rear can produce a brief flinch while the resident keeps facing forward. |

A glance starts within about 80° of the resident’s forward direction. Turns ease in and out, and active glances stop tracking when the sight line is blocked or the player moves behind. Walking turns are limited to 46° and other turns to 63°. Normal looks hold for up to 1.8 seconds with a 6–12 second cooldown. Conversation and locker poses remain focused on their existing activity. A horn can add a small head flinch during those poses.

The head, eyelids and jaw share the animated neck pivot. This keeps umbrellas, bags, arms, leg tracks and seated poses attached. When you sit down, residents look toward your seated eye position. Map, photo and focus pauses hold the current pose. Interiors and tram transfers disable the stimulus. The same sight index as the driving camera blocks walls and moving traffic. For a seated resident the sight line starts above their own bench.

## Verify

```sh
dotnet run -c Release --project unity/Tools/Crowd/Attention/Replay
dotnet run -c Release --project unity/Checks/Crowd
dotnet run -c Release --project unity/Checks/Umbrellas
dotnet run -c Release --project unity/Checks/Sound
dotnet run -c Release --project unity/Checks/CarRadio
```

The attention replay exercises synthetic walls, side and rear approaches, an idling or moving GT, a close horn, active pauses, recovery, pose isolation and steady allocations. It uses the 221 production residents and baked ground for its district checks. Its frame cap is 48 visibility queries, with a typical active look refreshing at 10 Hz. The ranges and chances are gameplay settings.
