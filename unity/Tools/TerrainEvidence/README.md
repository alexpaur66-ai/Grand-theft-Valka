# DMR 5G terrain evidence (PRAH72, PRAH73) against the repo route

Evidence only. No geometry, scene or runtime edits. Archives and raw tiles stay outside Git. Source: a verification note compiled 2026-12-16 by a session with open internet access (task 17, issue #7). The figures below are copied from that note; where this folder can recompute them from the committed CSV it does so (see "Recomputed from the CSV").

## Official sources and retrieval (all 2026-12-16 UTC)
- Atom service: https://atom.cuzk.gov.cz/DMR5G-SJTSK/DMR5G-SJTSK.xml (retrieved ~01:23; feed `updated` 2026-07-09).
- Dataset feeds: .../datasetFeeds/CZ-00025712-CUZK_DMR5G-SJTSK_PRAH72.xml and ..._PRAH73.xml (retrieved ~01:24; `updated` 2026-01-19T13:57:54+02:00).
- Files: https://openzu.cuzk.gov.cz/opendata/DMR5G/epsg-5514/PRAH72.zip (2,589,289 B) and .../PRAH73.zip (3,117,814 B), downloaded ~01:24.
- Product metadata (ČÚZK Geoportál, record CZ-CUZK-DMR5G-V, "ZABAGED - Výškopis - DMR 5G", metadata date 2026-11-11, reference date 2026-06-01 revision), retrieved ~02:27: https://geoportal.cuzk.gov.cz/Default.aspx?mode=TextMeta&metadataID=CZ-CUZK-DMR5G-V&metadataXSL=Full&side=vyskopis
- Terms page, retrieved ~02:40: https://www.cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx
- Licence text linked from the terms page: https://creativecommons.org/licenses/by/4.0/legalcode.cs

## Reuse terms, attribution and the unresolved conflict
- Product metadata, "Podmínky pro přístup a užití": "Bez poplatků"; "Licence Creative Commons CC BY 4.0"; "Dle Vyhlášky č. 31/1995 Sb."; "Data evidovaná v Národním katalogu otevřených dat: Ano".
- Terms page: ČÚZK "poskytuje prostorová data spadající do kategorie otevřený dat (včetně metadat) bezúplatně na základě licence Creative Commons CC-BY 4.0". Conditions: dissemination only together with the metadata and the conditions made available (link to the ČÚZK site or another suitable way); print outputs and viewing services over the data "musí obsahovat uvedení zdroje ve formátu: „ČÚZK, [rok]“", where the time data refer to the currency of the data file used; for a modified work, state a description of the modification.
- **Conflict:** the Atom feed (service and both dataset feeds) gives `rights`: "žádné podmínky neplatí" (no conditions apply). That contradicts the CC BY 4.0 statement in the product metadata. **Which statement governs is not verified.** This folder follows the stricter reading: CC BY 4.0 with the credit "ČÚZK, [rok]" and a description of the modification.
- Attribution year is not settled. "ČÚZK, 2026" is not automatically right: the year refers to the currency of the data file. Dataset feeds give 2026-01-19 as updated date; the LAZ header creation date is 2025-10-26. The owner or integrator chooses; the CSV header therefore keeps the placeholder `[year]`.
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
- DMR H at the start (Plzeňská near Anděl) 194.45 m Bpv; at the K Závěrce end 286.61 m: climb 92.2 m. Repo route (SRTM-based) climbs 87.7 m, i.e. 4.4 m less.
- Difference: mean +1.20 m, median +0.59 m, RMS 3.47 m (4.03 m at the 183 original nodes), range -5.41 to +7.98 m; |diff| p50 1.99, p90 6.63, p95 7.29 m.
- By stretch (mean difference): 0-400 m -1.3; 600-1000 m +2.3 to +2.7; 1200-1400 -2.0; 1800-2400 +6.4 to +6.6 (repo too high by about 6.5 m; DMR slope there up to 11.6 %); 2800-3200 -3.4 / -2.1 (repo too low). Worst stretch: 1800-2400 m.
- Slopes: DMR steepest about 15.4 % (around s 2800-3000) versus the repo's stated steepest 11.1 %. Largest DMR step between 4 m samples 0.62 m (s ~2820).
- Caveat: the DMR is sampled at the OSM-derived route centreline; the OSM line may sit metres beside the true carriageway centre. Not checked.

### Recomputed from the CSV (checked by `test_terrain_evidence.py`)
Climb 92.16 vs 87.73 m (difference 4.44 m), mean +1.203, median +0.588, RMS 3.471, range -5.413 to +7.979, |diff| p50 1.989 / p90 6.638 / p95 7.300, largest 4 m step 0.625 m: all agree with the note. One small mismatch: the maximum DMR slope between adjacent 4 m samples is 15.6 % here, the note says about 15.4 % (likely a different smoothing or averaging window). Max repo slope between adjacent samples is 11.1 %, matching the stated 11.1 %. The 183-node RMS (4.03 m) cannot be recomputed, because the node list is not in the CSV.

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
Which licence statement governs (CC BY 4.0 versus "no conditions"); the attribution year; absolute accuracy in this urban setting; OSM route-line offset from the true road centre; whether DMR 5G updates newer than the 2026-01-19 sheet date exist.

## Files
- `route-profile-dmr5g-4m.csv`: derived profile, 800 stations every 4 m, columns `station_m, dmr_rel_height_m, repo_rel_height_m, repo_minus_dmr_m`, preceded by one `#` attribution/modification line. Stations are along the route (0-3196 m), heights relative to the start.
- `sha256.txt`: the four hashes above.
- `test_terrain_evidence.py`: offline stdlib checks. Run `python3 -I -m unittest` in this folder.
