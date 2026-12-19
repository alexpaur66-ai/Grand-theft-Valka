"""Extra parked cars read from the 2025 aerials and added by design (Pod Zaverkou, Krizova).

Each row is (street, x, z, body style, basis). x, z are game metres, +X east and +Z north.
basis "observed": a car seen standing in the IPR Praha 2025 leaf-off aerial
(street-survey/city-open-views/aerial-2025-outlines, Datovy podklad (c) IPR Praha, CC BY).
The pixel was converted to metres from the 60 m frame centred on the address point,
so the position is good to about +-3 m along the street. parking.py snaps it to the
kerb on the same side of the mapped street and keeps only cars that clear every check.
basis "design": placed by design, no source shows a car here.
Body styles are always design: the colour, make and size of the real cars are not used.
"""

SURVEY_ROWS = [
    # Pod Zaverkou, first stretch up from Pod Devinem (frame PZ-09, house no. 4):
    # a nose-to-tail row on the east kerb. The two nearest the junction are already
    # in the street cars (stations 2487 and 2491 m) and are not repeated.
    ("Pod Závěrkou", -95.3, -1915.9, "saloon", "observed"),
    ("Pod Závěrkou", -94.0, -1920.4, "hatch", "observed"),
    ("Pod Závěrkou", -91.3, -1926.4, "estate", "observed"),
    # Pod Zaverkou, west bend (frame PZ-14, house no. 8): two cars on the south kerb.
    ("Pod Závěrkou", -99.7, -1826.2, "hatch", "observed"),
    ("Pod Závěrkou", -91.0, -1826.2, "crossover", "observed"),
    # Pod Zaverkou, upper road (frames PZ-16 and PZ-21, houses 10 and 17):
    # four cars along the south kerb below the railing wall.
    ("Pod Závěrkou", -45.0, -1814.0, "hatch", "observed"),
    ("Pod Závěrkou", -38.5, -1814.0, "saloon", "observed"),
    ("Pod Závěrkou", -33.1, -1813.5, "hatch", "observed"),
    ("Pod Závěrkou", -28.2, -1813.0, "estate", "observed"),
    # Krizova, east kerb going up from Pod Devinem: four design rows (137.6,-1731.6),
    # (141.0,-1722.2), (144.3,-1712.7), (147.1,-1703.1) were dropped. Two of them
    # fitted parking.py, but the Krizova uphill/downhill passing-traffic lanes
    # (Traffic/bake.py, Lanes.csv) run between the existing fleet cars and hit the
    # new cars (Checks/Traffic, lane 9). Moving those lanes means rebaking Lanes.csv,
    # which the sound voices and replay tape depend on, so no Krizova car is added.
]
