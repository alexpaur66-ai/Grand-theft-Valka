# Bench study · a pause on foot (tasks 140–142)

[Tasks 140–142](https://github.com/alexpaur66-ai/Grand-theft-Valka/issues/7#issuecomment-7790690962) ask for comfortable public seats where a walking player could sit down: at Ženské domovy, Anděl or Na Knížecí, and Na Konvářce. This folder finds every seat in the baked world, rejects any seat that is occupied, unsafe or out of reach, and lists the rest with the data a sit/stand interaction needs. The study writes approved positions to the small `Resources/Smichov/Benches.csv` table. The player checks the current landing before sitting down or getting up.

```sh
python3 -m pip install numpy shapely     # as Tools/Smichov
python3 -I unity/Tools/BenchStudy/bench_study.py           # rewrite both survey files and Benches.csv
python3 -I unity/Tools/BenchStudy/bench_study.py --check   # fail if either is stale
python3 -I -m unittest discover -s unity/Tools/BenchStudy -v   # 17 tests, about 90 s
```

Inputs, all committed: every PD01 pack under `Resources` except the moving models (car, tram, fleet, crowd, cabin), the PG01 ground and obstacle boxes in `Smichov/Ground.bytes`, `Smichov/WalkSteps.csv`, `Smichov/Route.csv` and `Crowd/Promenades.csv`.

## How a seat is found and tested (140, 142)

1. **Seat.** Inside each PG01 obstacle box, take the upward-facing level faces of solid meshes between 0.38 and 0.56 m above the ground. The level with the largest area is the seat top. It must be at least 0.90 m long, 0.30–0.65 m deep and at least 55 % covered by faces, so slat gaps are allowed. Window sills, kerbs and 0.66 m bus-bay plinths fail this.
2. **Facing.** The side with solid or glass geometry 0.15–0.60 m above the seat is the back. The seat faces away from it. A seat with no back is tested both ways.
3. **Sitting positions.** One sitter needs ±0.23 m along the seat. Hips start 0.06 m in front of the back edge, knees reach 0.25 m past the front edge, and the space must be clear from 0.015 m to 0.95 m above the slat top against every triangle in the packs. Positions are 0.6 m apart, starting from the centre. On the 1.77 m fixture bench the armrests at ±0.685 m leave exactly one sitter in the middle.
4. **Stand point.** This is the first point straight ahead where the player's 0.28 m world-aligned square clears every PG01 box by 0.02 m, within 0.45 m of the seat front.
5. **Foot ground.** The stand point must pass `WalkModel.Footing`: no more than 0.30 m rise across probes 0.25 m either side, and at least 2 m from the district edge. WalkSteps treads count. The slat must be 0.40–0.53 m above the stand point. This is the range `StreetLife` accepts for a seated resident.
6. **Static clearance.** The seated legs box from `StreetLife` (0.435 m ahead, half 0.21 × 0.235 m) must not enter any PG01 box except the seat's own.
7. **Residents.** The sitter and stand point must be 0.10 m clear of every walking resident's path, after the resident's 0.23 m body is allowed for. They must also be 0.5 m clear of every standing, chatting or seated resident.
8. **Approach.** The approach is the shortest walk from the stand point to any asphalt cell. It runs on a 0.2 m grid within 45 m, then a 0.4 m grid within 110 m. Both grids use the player square against PG01 boxes, the 0.225 m riser limit and the grade rule.
9. **Information only.** The study also records plan sight lines: 17 rays, ±40° from the facing, up to 80 m, against PG01 boxes, which include building walls. It records whether a roof or tree is overhead, the nearest street on the drive route and the surface under the stand point.

The tests check these steps on a synthetic bench (facing at three angles, armrests, a bag, a sill). On the baked world they recompute the table. They also re-read the boxes and the crowd independently to verify every candidate: slats under the hips, stand clearance, knees, foot ground and grade, and walker gaps. Each of the three hand-placed seated residents is found at the right seat, facing within 0.1° and slat height within 1 mm, and is rejected as occupied.

## Result (141)

[`seats.csv`](seats.csv) has 78 rows from 48 seats. **28 rows are candidates.** Coordinates are Unity metres. `x, y, z` is the sitter's root on the slat top, as in `Promenades.csv`. `yaw` is the facing heading: forward = (sin yaw, cos yaw). `stand_*` is where the player stands before sitting.

A shortlist, one or two per place:

| Id | Seat x, y, z | Yaw | Stand x, y, z | Slat over stand | Walk from road | View | Cover | Why |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AN11 | −83.421, 2.131, −49.947 | 171.10 | −83.317, 1.653, −50.612 | 0.478 | 1.4 m | 37 m | open | Plzeňská pavement bench beside the drive (route 95 m). No resident path within 10 m. |
| AN12 | −83.976, 2.153, −44.998 | 80.14 | −83.309, 1.667, −44.882 | 0.486 | 0.4 m | 25 m | open | The second bench of the same pair, turned 90°. |
| AN07 | −136.168, 3.151, −59.720 | 354.36 | −136.233, 2.666, −59.063 | 0.485 | 56 m | 15 m | tree | Nearest of the ten benches in the paved area about 52 m off Plzeňská (route 152–168 m). They need a walk of 56–87 m. |
| ZD02 | −107.369, 5.918, −427.940 | 208.78 | −107.722, 5.429, −428.583 | 0.489 | 6.3 m | 41 m | open | The only free bench near Ženské domovy. The stand point is on grass. |
| NK15 | 47.322, 1.910, −389.262 | 141.42 | 47.754, 1.405, −389.803 | 0.505 | 3.1 m | 75 m | roof | Bus canopy bench at Na Knížecí, roofed, with a long view. |
| NK16 | 102.015, 1.499, −387.495 | 347.43 | 101.887, 1.025, −386.923 | 0.474 | 1.0 m | 80 m | roof | Island shelter bench. Two more sitters fit at ±0.6 m (NK17, NK18). |
| NK09 | 160.092, 2.060, −395.551 | 345.39 | 159.909, 1.583, −394.849 | 0.477 | 1.5 m | 80 m | open | Terminal edge bench on Radlická with an open view. |

Other candidates: AN01–AN10 in the same paved area as AN07, NK01–NK05 (five sitters on one 3.58 m island bench), NK17–NK24.

**Rejected** (with the reason in each row):
- **Occupied:** ZD03 (Radlická bench by Ženské domovy), AN13 (north of Anděl) and NK23 (north island) already hold the three seated residents. The north island resident's holdall stays with them.
- **On a walker's path:** ZD04 and ZD05, the other two Radlická benches, are crossed by the walker placed "just west of the first two benches" in `Tools/Crowd/routes.py`. The gap is −0.14 and −0.17 m after the body. NK06–NK08 and NK10–NK14 at Na Knížecí also have walkers through them.
- **Blocked:** ZD01 has a tree canopy (`LeafCanopy_0640`) inside the head space.

**Na Konvářce: hold.** There is no public bench in the current packs within 150 m of the Na Konvářce centre (0, −1990). The 18 level surfaces found at seat height are all rejected, because each one continues upward inside the sitter's space:
- The `Konvářce stone frontage` steps rise a further 0.38–0.52 m.
- The south-garden stands and walls (W1, E3) have geometry up to 0.87 m above them.
- The `Pod Děvínem garden` walls rise similarly.

The garden pieces are also inside private gardens. A seat there would need new dressing; that is outside this packet.

## Interface for the sit / stand input

Each candidate row gives:
- **`x, y, z, yaw`:** the seated root and facing, in the same convention as a `Promenades.csv` role 4 row. `y` is the slat top in world metres.
- **`slat_above_root`:** the value `StreetLife` stores as `start` for a seated pose.
- **`stand_x, stand_y, stand_z`:** a valid `WalkModel` position before and after sitting.
- **`stand_gap`:** the extra distance beyond the closest fit.
- **`stand_clearance`:** the distance from the player square to the nearest PG01 box.

The game keeps the player's standing square in front of the seat while the camera lowers. That position stays visible to traffic and pedestrians. Getting up checks it again. [Three featured seats](../../../docs/unity/Smichov-seats.jpg) appear under `bench` and `lavička` on the map.

## Limits

- The offline generator checks the crowd layout. The live approach checks the parked GT, traffic, tram and people. `Checks/FootTraffic` visits all 28 available positions at 10, 60 and 144 Hz.
- **Walkers:** residents walk back and forth on straight spans. A gap of 0.10 m is tight if a walker swings a bag. Residents do not yet react to a seated player.
- **Sight lines:** these are plan rays against PG01 boxes only. Foliage, signs and glass do not stop them. An 80 m value means the ray reached its limit.
- **Comfort:** this rests on geometry. Seat height, back, cover and view are measured. Warmth, noise and what the player sees were not judged.
- **District labels:** each seat goes to the nearest of four hand-set centres within 150 m: Anděl (−30, 0), Ženské domovy (−75, −380), Na Knížecí (60, −375) and Na Konvářce (0, −1990). The ten AN01–AN10 benches are about 125 m west of the Anděl centre.
- Offline Vulkan checks covered all 28 resting views. Native Unity rendering and the moving camera during the transition still need playtesting.
