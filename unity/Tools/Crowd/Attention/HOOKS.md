# Attention and the crowd rig

`PragueGame.Attention.cs` builds the stimulus from the active driver or the player’s outdoor eye. The walking camera uses that same eye when transitioning onto a bench. The existing **G** driver horn supplies a press to attention and a held input to the sound synthesizer. World reactions follow the horn input even when the driver's audio is muted.

`StreetCrowd.Step` advances street movement, rain and attention before drawing. It snapshots the resident states into a preallocated buffer and supplies the same sight index as the camera. `StreetCrowd.Draw` solves each actor, corrects the feet for the pavement and applies the head reaction before sending the joints to the skinned rig. A world reset clears the reactions. The head cue advances on the existing simulation clock, so a side or rear camera angle does not change which residents react.

Run [the attention replay](README.md#verify) from the repository root for angle, sight-line, allocation and timing checks.
