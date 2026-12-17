# DMR 5G terrain evidence (PRAH72, PRAH73) against the repo route

The comparisons below use the original radar profile in `route-elevated.csv`. The [current driving surface](../Smichov/data/ELEVATION.md) uses the DMR 5G fit and rises 92.30 m.

Evidence only. No geometry, scene or runtime edits. Archives and raw tiles stay outside Git. Source: a verification note compiled 2026-12-16 by a session with open internet access (task 17, issue #7). Sources, terms and the derivation were re-checked on 2026-12-16 from 03:09 UTC, and the CSV is now produced by `derive_profile.py` in this folder (see "Reproducing the CSV").

## Official sources and retrieval
Re-checked 2026-12-16 between 03:09 and 03:12 UTC (times from the servers' HTTP `Date` headers). The earlier session's retrieval times (about 01:23 to 02:27 UTC) were estimates without a recorded timezone check; its stated time of about 02:40 for the terms page cannot be right, because its own note file was saved at 02:29 UTC. Only the re-check times below are verified.

- Atom service feed: https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml (fetched 03:09:31 UTC).
- Dataset feed PRAH72 (Praha 7-2): https://atom.cuzk.gov.cz/DMR5G-SJTSK/datasetFeeds/CZ-00025712-CUZK_DMR5G-SJTSK_PRAH72.xml (fetched 03:09:37 UTC). `updated` 2026-01-19T13:57:54+02:00; entry link https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH72.zip, `length` 2589289; `rights` "žádné podmínky neplatí".
- Dataset feed PRAH73 (Praha 7-3): https://atom.cuzk.gov.cz/DMR5G-SJTSK/datasetFeeds/CZ-00025712-CUZK_DMR5G-SJTSK_PRAH73.xml (fetched 03:09:39 UTC). `updated` 2026-01-19T13:57:54+02:00; entry link https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH73.zip, `length` 3117814; same `rights` text.
- The ZIPs were downloaded earlier the same day (time not verified). Their sizes match the feed `length` values and their hashes are below.
- Product metadata, record `CZ-CUZK-DMR5G-V` ("ZABAGED® - Výškopis - DMR 5G … v S-JTSK, Bpv", dateStamp 2026-11-11, revision date 2026-06-01, temporal extent 2010–2025, maintenance "continual"). The Geoportál page https://geoportal.cuzk.gov.cz/Default.aspx?mode=TextMeta&metadataID=CZ-CUZK-DMR5G-V&metadataXSL=Full&side=vyskopis now redirects to the general policy PDF https://geoportal.cuzk.gov.cz/Dokumenty/Podminky.pdf, so the same ISO record was read from the national INSPIRE catalogue (CSW, fetched 03:10 UTC): https://geoportal.gov.cz/php/micka/csw/index.php?service=CSW&version=2.0.2&request=GetRecords&typeNames=gmd:MD_Metadata&resultType=results&outputSchema=http://www.isotc211.org/2005/gmd&elementSetName=full&constraintLanguage=CQL_TEXT&constraint_language_version=1.1.0&constraint=Title%20like%20%27%25DMR%205G%25%27
- Terms page (fetched 03:09:40 UTC): https://www.cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx
- Licence text linked from the terms page: https://creativecommons.org/licenses/by/4.0/legalcode.cs

## Reuse terms, attribution and the unresolved conflict
- Product metadata `CZ-CUZK-DMR5G-V`, resource constraints (verbatim): "Bez omezení veřejného přístupu"; "Otevřená data ČR"; "Bez poplatků"; "Licence Creative Commons CC BY 4.0" (link https://creativecommons.org/licenses/by/4.0/); "Dle Vyhlášky č. 31/1995 Sb.". The record has no `credit` element, so it prescribes no credit text itself. Custodian: Český úřad zeměměřický a katastrální.
- Terms page: ČÚZK "poskytuje prostorová data spadající do kategorie otevřený dat (včetně metadat) bezúplatně na základě licence Creative Commons CC-BY 4.0". Its open-data list includes "údaje ZABAGED®", and the DMR 5G record title begins "ZABAGED® - Výškopis". Conditions: dissemination only together with the metadata and the conditions made available (link to the ČÚZK site or another suitable way); print outputs and viewing services over the data "musí obsahovat uvedení zdroje ve formátu: „ČÚZK, [rok]“, kde časové údaje jsou vztaženy k aktuálnosti použitého datového souboru"; for a modified work, state a description of the modification.
- **Conflict:** the Atom feeds give `rights`: "žádné podmínky neplatí" (no conditions apply), which contradicts CC BY 4.0 in the product metadata. **Which statement governs is not verified.** This folder follows the stricter reading: CC BY 4.0 with the ČÚZK credit and a description of the modification.

### Years (kept separate)
- **Release (data file currency):** both dataset feeds and their entries say `updated` 2026-01-19T13:57:54+02:00, so the sheet files used are the 2026 release.
- **File creation:** the LAZ headers say creation date 2025-10-26 (software "lasclip64 251013-gov").
- **Source survey:** airborne laser scanning 2009–2013; metadata temporal extent 2010–2025; metadata revision date 2026-06-01.

### Credit used
`ČÚZK, 2026`, with a link to the terms page and the CC BY 4.0 licence. The year follows the terms page rule (the currency of the data file used), read here as the 2026-01-19 release date of the two sheets. That reading is ours: neither the terms page nor the metadata names which date field is meant. If the owner prefers the creation year, the credit would be `ČÚZK, 2025`.

- **Modification statement (for the derived CSV):** the DMR 5G bare-earth TIN points of sheets PRAH72 and PRAH73 were linearly interpolated (TIN) at 4 m stations along the repo route (route lon/lat converted to S-JTSK, points within 150 m used), and each height was expressed relative to the first station. The raw points are not redistributed.

## Hashes (SHA-256)
- PRAH72.zip `884f80733b65019264ac5499a33235a18dbde016f47508fad0e02a6cfef8907c`
- PRAH73.zip `1584eeba7f38d89700e1093bf8b85e32ba96d27521db200afc05f9634f951dbe`
- PRAH72.laz `05baab735adb4ea6cf5d3d640f18f9d42ddf4442107ba59d5704549e8794664e`
- PRAH73.laz `f5d716e1d9caeb3b94f7231dc15db16a1056ac9ebfab126de8f004e8d345e4bf`

ZIP integrity test passed (per the note). Each ZIP holds one .laz. The same values are machine-checked in `sha256.txt`.

## Datum, coverage, spacing, accuracy
- Horizontal: S-JTSK / Krovak East North, EPSG:5514 (from the Atom feed; the LAZ has no CRS VLR). Vertical: "Výškový systém baltský - po vyrovnání (Bpv)" (EPSG 8357 in the metadata).
- Content: irregular TIN points X,Y,H of bare terrain from airborne laser scanning 2009-2013, whole country completed 2016-06-30; metadata time range 2010-2025; continuous maintenance, from 2026 ZMVP scan data are also used.
- Sheets (SM 5): PRAH72 Praha 7-2 lon 14.3928-14.4312, lat 50.0582-50.0791; PRAH73 Praha 7-3 lon 14.3966-14.435, lat 50.0404-50.0612. LAZ headers: PRAH72 X -745000..-742500, Y -1046000..-1044000; PRAH73 X -745000..-742500, Y -1048000..-1046000 (2.5 x 2 km each).
- LAS 1.4, point format 6, scale 0.01 m; software tag "lasclip64 251013-gov", file creation 2025-10-26; all points classification 8 (model key points = TIN vertices). Points: PRAH72 436,823; PRAH73 554,938. Z range PRAH72 186.01-295.70 m, PRAH73 186.70-309.52 m.
- Sample spacing: mean sheet density 0.087 and 0.111 pts/m2 (about 3.4 m and 3.0 m mean spacing), irregular because the points are thinned TIN vertices (a property of the product, not of the raw scan). Within 50 m of the route (37,758 points): nearest-neighbour distance median 1.26 m, mean 1.56 m, p10 1.00 m, p90 2.69 m. Route sample to nearest DMR point: median 1.84 m, p90 2.77 m, max 3.55 m.
- **Stated accuracy:** total mean height error 0.18 m in open terrain, 0.3 m in forested terrain (metadata, measurement dated 2012-11-07). **Not stated for built-up streets**; absolute accuracy here is unverified.

## Measured differences against the repo route
Route: `unity/Tools/Smichov/data/route-elevated.csv` on main. Method: route lon/lat to S-JTSK (pyproj), densified to 4 m (800 samples, s 0-3196 m), DMR height from a linear TIN over points within 150 m of the route, compared as height relative to the start (repo Y is relative to start). Difference = repo minus DMR.
- DMR H at the start (Plzeňská near Anděl) 194.45 m Bpv.
- **Last 4 m station, s 3196 m:** DMR H 286.61 m, 92.16 m above the start; repo 87.73 m; repo minus DMR -4.44 m. This is the value in the CSV.
- **Actual route end, s 3198.884 m (last node, Pod Děvínem at K Závěrce):** DMR H 286.75 m, 92.30 m above the start; repo 87.73 m; repo minus DMR -4.57 m. Not in the CSV, because it is off the 4 m grid; `derive_profile.py` prints it.
- So the DMR climb to the real end is 92.3 m against the repo's 87.7 m (4.6 m less); "92.2 m" in the earlier note is the 3196 m station.
- Difference: mean +1.20 m, median +0.59 m, RMS 3.47 m (4.03 m at the 183 original nodes, recomputed by the same pipeline), range -5.41 to +7.98 m; |diff| p50 1.99, p90 6.63, p95 7.29 m (linear-interpolated percentiles).
- By stretch (mean difference): 0-400 m -1.3; 600-1000 m +2.3 to +2.7; 1200-1400 -2.0; 1800-2400 +6.4 to +6.6 (repo too high by about 6.5 m; DMR slope there up to 11.6 %); 2800-3200 -3.4 / -2.1 (repo too low). Worst stretch: 1800-2400 m.
- Slopes: DMR steepest about 15.4 % (around s 2800-3000) versus the repo's stated steepest 11.1 %. Largest DMR step between 4 m samples 0.62 m (s ~2820).
- Caveat: the DMR is sampled at the OSM-derived route centreline; the OSM line may sit metres beside the true carriageway centre. Not checked.

### Recomputed from the CSV (checked by `test_terrain_evidence.py`)
At s 3196: 92.16 vs 87.73 m (difference 4.44 m), mean +1.203, median +0.588, RMS 3.471, range -5.413 to +7.979, |diff| p50 1.986 / p90 6.627 / p95 7.289, largest 4 m step 0.625 m. One small mismatch: the maximum DMR slope between adjacent 4 m samples is 15.6 % here, the note says about 15.4 % (likely a different smoothing or averaging window). Max repo slope between adjacent samples is 11.1 %, matching the stated 11.1 %. The 183-node RMS (4.03 m) is not in the CSV; it was recomputed from the LAZ with the same pipeline (4.030 m).

## Reproducing the CSV
`derive_profile.py` is local only (no network). It needs the two LAZ files from the dataset feeds above, whose SHA-256 must match `sha256.txt`. Keep the original sheet filenames. The script checks both names and hashes before reading point data and writes to a new output path. Compare that file with the committed CSV.

```
python3 -I derive_profile.py --route ../Smichov/data/route-elevated.csv \
    --laz /path/PRAH72.laz /path/PRAH73.laz --out /tmp/route-profile-dmr5g-4m.csv
```

Pipeline:
1. Projection: route node longitude/latitude (WGS 84, EPSG:4326) to S-JTSK / Krovak East North (EPSG:5514) with pyproj `Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)`. The LAZ files carry no CRS record; EPSG:5514 comes from the feed category. Heights stay in Bpv; no vertical transform.
2. Stations: every 4 m on the repo's own `s_m` scale, 0 to 3196 (800 stations). Station x/y and the repo height `y` are linearly interpolated between neighbouring nodes by `s_m`. The route's length in the S-JTSK plane is 3198.59 m against `s_m` 3198.884 m (0.01 % apart).
3. TIN inputs: every LAZ point (all classification 8, model key points) within 150 m of the route polyline (densified to 1 m in S-JTSK): 100,744 points from PRAH72 and PRAH73.
4. Interpolation: scipy `LinearNDInterpolator` (Delaunay triangulation, linear within each triangle). No smoothing.
5. Output: heights relative to the first station, rounded to 1 mm; `repo_minus_dmr_m` = repo minus DMR.

Versions used for the committed CSV: Python 3 with numpy 2.5.3, scipy 1.18.1, pyproj 3.8.0 (PROJ 9.8.1), laspy 2.7.0, lazrs 0.9.0. Before this commit, the CSV from the first run of this PR differed from this script's output at 2 of 800 stations (s 904 m by 0.048 m, s 1120 m by 0.021 m); every other station matched to 1 mm. The cause was not traced (the first run's point selection was not recorded). The CSV is now the script's output.

## District ground grid
`derive_ground.py` turns the same two sheets into `../Smichov/data/ground-dmr5g.csv.gz`: a linear TIN height at every node of the 2 m district grid (X -560 to 524 m, Z -2280 to 314 m), in centimetres above the TIN height at the route start (194.45 m Bpv). Grid nodes go from the repo tangent frame (`../Smichov/data/projection.py`) to WGS 84 and then to S-JTSK with pyproj, without an extra shift. 19,695 nodes west of the sheets take the nearest point. Seven of them are inside the playable bounds, on the west edge at X -432 m between Z -2160 and -2148 m, within 2 m of the sheet edge. Modification statement: bare-earth TIN points interpolated linearly on the district grid and expressed relative to the route start; no raw points are included.

```sh
python3 -I unity/Tools/TerrainEvidence/derive_ground.py --laz /path/PRAH72.laz /path/PRAH73.laz \
    --out unity/Tools/Smichov/data/ground-dmr5g.csv.gz
```

## Road surfaces near Radlická and Kroupova
Question from review: do road surfaces above the terrain need separate treatment there? Evidence-based answer: **no raised road surface is indicated; unknowns remain.**
- OSM API map reads on 2026-12-16 03:11 UTC around Radlická (bbox 14.39967,50.06224,14.40650,50.07268) and around Kroupova, s 2544-2744 (bbox 14.39946,50.05397,14.40276,50.05665): no way within 60 m of the route has `bridge=*` or a positive `layer` for a road. Everything layered there is below ground: Mrázovka tunnel and its links (ways 863265332, 863265334, 863265331, 527062816; layers -1/-2), service and foot tunnels near Anděl, and Metro B (ways 654603350, 654603352, layer -3). The only raised items within 60 m are a footway (way 1590364210, layer 1, 55 m away near s 2688) and a roof (way 899868186, layer 1, 32 m away near s 435).
- DMR profile on Radlická (s 215-1271): largest 4 m step 0.17 m, steepest 4.3 %; repo minus DMR from -2.43 to +2.81 m. Around Kroupova (s 2544-2744): largest step 0.31 m, steepest 7.8 %; repo minus DMR +0.32 to +4.21 m. Every station is within 3.55 m of a DMR point. There is no gap or step that a deck removed from a bare-earth model would leave.
- **Unknown:** whether the road surface itself was kept as "ground" in the DMR where the Mrázovka tunnel links pass close to the route (s ~1038-1067; the metadata does not say how roads were treated), kerb and cross-slope heights, and whether the OSM centreline sits on the carriageway centre. These would need a surface model (DMP) or a site survey, which were not used.

## Flags (kept separate; only what the note supports)
Basis: OSM API read of the route box on 2026-12-16 (ways within 25 m of the route) plus DMR profile behaviour.

### Bridges
- No way with a bridge tag lies within 25 m of the route; none of the 33 route ways has bridge, tunnel, embankment or cutting tags. The DMR profile has no step above 0.62 m per 4 m, so there is no sign of a deck-versus-ground discontinuity. **Unproven:** a bridge not mapped in OSM; the railway viaduct near U Dívčích hradů was not within 25 m.

### Tunnels and culverts (surface-only caveat)
- Beneath the route: Motolský potok culvert (way 83146044, layer -1) s 0-236 m; Mrázovka road tunnel (ways 863265332, 863265334) s ~1060-1392 m; Metro B (ways 654603350, 654603352) s ~2096-2648 m.
- **DMR is the ground surface above them.** Whether the repo's road deck sits at that height is not checked. The Mrázovka stretch lies where the repo is -2.0 m versus DMR.

### Cuts, embankments and retaining walls
- No cuts or embankments are tagged in OSM; none inferred.
- Retaining walls (barrier=retaining_wall, 6-7 m beside the route): ways 762676685 (s ~1008-1084), 542664296 (s ~1804-1876), 542664297 (s ~1872-2080). The latter two overlap the stretch where the repo is ~6.5 m above the DMR, so a cut or walled slope is **plausible but not proven**.

### Tram and platforms
- Tram tracks run on the route or within 10 m for s 0-1184 m (many short OSM ways, e.g. 914751625, 1178768914, 915118968, 915118981).
- Platforms (railway=platform) 150818836 (ref A, 10.8 m away) and 150818802 (ref B, 1.3 m away) beside s ~0-96 m (Anděl stop on Plzeňská); tram stop positions (railway=tram_stop) nodes 4599701596 and 4718293055 are 6.3 and 10 m from the route.
- DMR 5G does not model kerbs or platform edges (bare-earth TIN, 1.3-2 m spacing here), so **platform heights cannot be taken from it**.

### General
- DMR points represent bare ground. The metadata does not say how road decks, tram tracks or building passages were treated; **not verified**.

## Unverified / open
Which licence statement governs (CC BY 4.0 versus "no conditions"); whether "ČÚZK, 2026" (release) or "ČÚZK, 2025" (file creation) is the intended year; the exact ZIP download time; absolute accuracy in this urban setting; OSM route-line offset from the true road centre; whether DMR 5G updates newer than the 2026-01-19 sheet date exist.

## Files
- `route-profile-dmr5g-4m.csv`: derived profile, 800 stations every 4 m, columns `station_m, dmr_rel_height_m, repo_rel_height_m, repo_minus_dmr_m`, preceded by one `#` attribution/modification line. Stations are along the route (0-3196 m), heights relative to the start. The route end at 3198.884 m is reported above, not in the CSV.
- `derive_profile.py`: local rebuild of the CSV from the LAZ files (needs numpy, scipy, pyproj, laspy with lazrs). Not run by the tests.
- `sha256.txt`: the four hashes above.
- `test_terrain_evidence.py`: offline stdlib checks. Run `python3 -I test_terrain_evidence.py` in this folder.
