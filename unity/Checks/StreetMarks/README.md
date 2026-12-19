# Street marks check

Speed spots and jump spots (`Assets/PragueDrive/Challenges/StreetMarks`). Runs without Unity.

```
dotnet run --project unity/Checks/StreetMarks -c Release
```

Checks the count (6 to 8 speed, 3 to 4 jump), spacing, and that every spot sits on a straight (under 6 degrees),
gentle (under 3 %), paved stretch inside the baked ground, then scripted passes: first mark, best kept for the session,
slow, reversing, off-route and interrupted passes score nothing, jump length from speed.

The jump length is scored, not flown: the car model has no airborne state, so it is a ballistic estimate from
the speed at the lip at a design launch angle. Names, spots and angle are design values.
