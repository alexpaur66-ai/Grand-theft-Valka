# Fleet integration

[HillParking](README.md) searches the street using Fleet exclusions and existing obstacle sources. It considers the original street cars and SouthCourt occupants for spacing, and excludes only its own later selection when regenerating. The search reads static obstacles with the Fleet layer switched off, then adds the existing cars once. Coincident fixtures remain obstacles.

[parking.py](../../Fleet/parking.py) validates the selected left-kerb poses against asphalt, route, access, nearby parked cars and suspension limits. It appends a separate section so the original serials, paint and plate cells remain stable. The single fleet sidecar keeps the original street cars, court selection and hill picks in that order. [street.py](../../Smichov/street.py) keeps the original street and court contacts in place. In the combined bake, the four recycling contacts follow the 12,922 original obstacles. The four hill cars follow those bins, immediately before the porch retaining wall. Adding those cars preserved all 12,926 prior PG01 obstacles and 152,385 surface triangles byte for byte, including the kerb ramps and recycling pad.

## Rebake after a placement change

Run from the repository root. Inspect the proposed rows before baking. The street and the fleet need to agree.

```sh
python3 -B unity/Tools/MotorPool/HillParking/hill_parking.py
python3 -B unity/Tools/Fleet/build.py
python3 -B unity/Tools/Smichov/street.py
python3 -B unity/Tools/metadata.py
python3 -B unity/Tools/Fleet/check.py
python3 -B unity/Tools/MotorPool/HillParking/hill_parking.py --check
python3 -B -m unittest discover -s unity/Tools/MotorPool/HillParking
dotnet run -c Release --project unity/Tools/MotorPool/HillParking/Check
```

Compare the PG01 obstacle sequence before updating the reviewed obstacle digest in [check_route_heights.py](../../Smichov/check_route_heights.py). A parking-only edit should preserve every road surface group and every unrelated obstacle, including the previous ordering.

## Wider driving checks

```sh
dotnet run -c Release --project unity/Checks/Route
dotnet run -c Release --project unity/Checks/Route -- --wet
dotnet run -c Release --project unity/Checks/Route -- --crossover
dotnet run -c Release --project unity/Checks/Route -- --crossover --wet
dotnet run -c Release --project unity/Checks/HillRun
dotnet run -c Release --project unity/Checks/Traffic
dotnet run -c Release --project unity/Checks/RecoveryStress
dotnet run -c Release --project unity/Checks/Crowd
dotnet run -c Release --project unity/Checks/Packs
```

These are offline checks. In the editor, drive up and down the climb at night and inspect both pairs from the seat and chase cameras. Walk past the kerb-side mirrors and check the hill entrances.
