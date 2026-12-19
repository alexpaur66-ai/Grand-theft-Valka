# Respray check

`dotnet run -c Release --project unity/Checks/Respray` runs the garage rules (`Economy/Respray/RespraySession.cs`) against the real `GtPaint` (through the GtPaint check's stub) for all three player bodies (GT, crossover, saloon): the finish list, repainting to every other finish, the charge and ledger line, a wallet that is too short (nothing changes), keeping the colour to fix dents only, and that the repair callback clears a dented `DentModel`.

Prices (350 Kč respray, 150 Kč dents only) and the 2 s confirm delay are design values. The bay test (`HillGarage.AtEntrance`), the Return key, the on-screen line and the real repair of the dented mesh (`PragueGame.RepairDents`) need a Windows player check. Not yet in the CI suite list; that edit is left to the owner.
