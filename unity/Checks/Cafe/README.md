# Café check

`dotnet run -c Release --project unity/Checks/Cafe` loads the production plans, sidewalk, walk steps and map directory. It walks from the Anděl parking approach west along Plzeňská to the café door at 30, 60 and 144 Hz, enters, reaches the till, the pickup and all four tables, leaves from the door, walks back and gets into the GT. It also checks the map search, the west wall, that the staff side behind the counter stays closed, and the counter and wallet logic (ordering, cancelling, paying, making time, pickup, tables, takeaway and too little money).

The Unity view, prompts, input and rendering need a player check on Windows. See [the café notes](../../Tools/Flats/Cafe/README.md).
