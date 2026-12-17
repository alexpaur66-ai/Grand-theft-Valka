# Courtyard mixer

[The game sound source](../../../Assets/PragueDrive/Sound/CourtCrockery.cs)
lives in the Unity project. The mixer uses it for the Ženské domovy court
and continues to use `HillCourtsSound` for the garden. Both pass through the
Surroundings fader, limiter and master control. Wall and cabin screening come
from the existing `HillCourtsAcoustics` listener.

`DriveSynth.DetailBlock` calls the court layer with the same listener and
pause state that it uses for the garden. A new scene rearms the court. A
missed mute or pause drops ringing and pending contacts through the mailbox's
district revision. The phrase clock keeps its place when the player pauses.

Run `python3 -I unity/Tools/Soundscape/CourtyardLayers/apply_hook.py --check`
for a read-only source and metadata check. The `court.diff` file records the
prototype hook before integration. The standalone comparison links the game
source and enables tracing in its own .NET build.
