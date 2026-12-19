# Ragdoll check

Checks the knockdown ragdoll (`Assets/PragueDrive/Crowd/Ragdoll/`) on the
crowd's own rig and data, without Unity:

```
dotnet run -c Release                    # about 9 s
dotnet run -c Release -- --trace <dir>   # also writes ragdoll-<speed>.csv, 20 drawn joints per frame
```

A car hits each of the first 16 open-route walkers at 4, 8.4 and 12 m/s
(StreetLife's fatal threshold is 8.4). Every frame solves the Stride pose
as `StreetCrowd.Draw` does and hands it to `RagdollCrowd.Apply`. It fails if:

- any collision sphere or drawn joint goes more than 1 cm into the ground,
  or a point more than 1 cm into a district box;
- the body has not settled 2.5 s after the hit (settled: no point strays
  more than 3 cm from where it was, for the rest of the time lying);
- the lying pelvis is 0.6 m or more from StreetLife's own lying body (its
  car contact box);
- for the 4 m/s get-up: the last ragdoll frame is 2 cm or more from that
  frame's walk pose, or any drawn joint's step changes by 7 cm or more
  between frames, beyond what the walk pose itself does;
- a fatal hit gets up, or the ragdoll keeps a resident that StreetLife
  reset out of range;
- a repeated hit differs, `Apply` allocates after the first frame, or the
  off-switch or a full pool fails to draw the old rigid topple.

`hook-StreetCrowd.diff` wires it into `StreetCrowd.cs`. It is a patch for
the integration officer, not applied on this branch, because
`StreetCrowd.cs` belongs to other packets. Apply it with
`git apply unity/Checks/Ragdoll/hook-StreetCrowd.diff` from the repository root.
