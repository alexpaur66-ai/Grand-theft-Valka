# Comparing hill runs

Search for `hill run` from the GT at Anděl and complete a run. Repeat the course to see the comparison. The higher clean score wins. The faster time breaks a tie.

The upper mint mark shows how far the best run was through this gate at the current time. The white mark below shows how far you have reached. The gap compares times at the same point on the course. Minus means ahead, plus means behind. For four seconds after each gate the card shows the gate number and the difference measured at that line. The final gate leads straight to the results card.

## Code

* [DriveChallenges](../../../Assets/PragueDrive/Runtime/DriveChallenges.cs) constructs the recorder with the active hill course. Every scoring frame advances the hill run first. Pausing freezes both timers. Cancelling a pin, changing vehicles, travelling or leaving the GT cancels the in-progress comparison.
* [PragueGame](../../../Assets/PragueDrive/Runtime/PragueGame.Challenges.cs) reads the existing best before reading `PragueDrive.HillRun.AndelKesnerka.Pace.v1`. Only a newly accepted best writes both keys. Old scores and their format are preserved. The standalone player uses PlayerPrefs. The editor, batch smoke checks and tests use session state.
* [DrivePanel](../../../Assets/PragueDrive/Runtime/DrivePanel.Challenges.cs) keeps the clean score and the next line visible. A missing trace with valid gate times shows **EST. GAP** between gates. An incomplete or mismatched trace never overrides a valid score.

## Check on Windows

Complete a clean climb, retry and pause just after the first gate. The split should stay visible when you resume. Change cars or clear the pin on a later attempt. Reopen the game and compare the stored score, time and pace on the next climb. Check that the line number remains readable through a sharp bend.
