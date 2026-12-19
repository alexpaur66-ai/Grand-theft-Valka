namespace PragueDrive
{
    // The photo-selling odd job at the Fotografie counter. The logic lives in
    // Flats/PhotoSales.cs; this part only connects it to the shop and the
    // photo mode. F11 switches the job off and on (PragueGame).
    internal sealed partial class FlatView
    {
        internal readonly PhotoSales Sales = new PhotoSales();

        // A framed photo of a listed view. Returns what Fotografie would pay
        // now, or -1 when the job is off.
        internal int NotePhoto(string title, string light) => Sales.Note(title, light);

        internal string TogglePhotoJob()
        {
            Sales.Enabled = !Sales.Enabled;
            SyncSell();
            return Sales.Enabled ? "Photo job on   /   sell framed views at Fotografie" : "Photo job off";
        }

        void SyncSell() => desk.SellOption = Sales.Enabled;
    }
}
