using UnityEngine;

namespace PragueDrive
{
    // A two-sided stop display on the production tram-stop pole, between the
    // collar and the flag. Text changes only when the board's Revision does,
    // so steady frames assign nothing and allocate nothing.
    sealed class ArrivalBoardView
    {
        const float Width = .56f, Height = .20f, Depth = .09f, Centre = 2.085f;
        readonly ArrivalBoard board;
        readonly TextMesh[] status = new TextMesh[2];
        int shown = -1;

        public ArrivalBoardView(ArrivalBoard board, Transform parent, Vector3 foot, float yaw)
        {
            this.board = board;
            var root = new GameObject("Stop display " + board.Destination).transform;
            root.SetParent(parent, false);
            root.SetPositionAndRotation(foot + Vector3.up * Centre, Quaternion.Euler(0, yaw, 0));
            var housing = GameObject.CreatePrimitive(PrimitiveType.Cube);
            Object.Destroy(housing.GetComponent<Collider>());
            housing.name = "Housing";
            housing.transform.SetParent(root, false);
            housing.transform.localScale = new Vector3(Width, Height, Depth);
            var tint = new MaterialPropertyBlock();
            tint.SetColor("_BaseColor", new Color(.086f, .157f, .188f));
            housing.GetComponent<MeshRenderer>().SetPropertyBlock(tint);
            var font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            for (int side = 0; side < 2; ++side)
            {
                float facing = side == 0 ? 1 : -1;
                var face = new GameObject(side == 0 ? "Front" : "Back").transform;
                face.SetParent(root, false);
                face.localPosition = new Vector3(0, 0, facing * (Depth / 2 + .002f));
                face.localRotation = Quaternion.Euler(0, side == 0 ? 180 : 0, 0);
                Label(face, font, board.Destination, new Vector3(-.25f, .035f, 0), TextAnchor.MiddleLeft, new Color(1f, .78f, .32f));
                status[side] = Label(face, font, "", new Vector3(.25f, -.045f, 0), TextAnchor.MiddleRight, new Color(1f, .78f, .32f));
            }
            Refresh();
        }

        static TextMesh Label(Transform face, Font font, string text, Vector3 at, TextAnchor anchor, Color color)
        {
            var go = new GameObject("Text");
            go.transform.SetParent(face, false);
            go.transform.localPosition = at;
            var mesh = go.AddComponent<TextMesh>();
            mesh.font = font;
            go.GetComponent<MeshRenderer>().sharedMaterial = font.material;
            mesh.text = text;
            mesh.anchor = anchor;
            mesh.alignment = anchor == TextAnchor.MiddleLeft ? TextAlignment.Left : TextAlignment.Right;
            mesh.fontSize = 64;
            mesh.characterSize = .07f / 64 * 1.6f;
            mesh.color = color;
            return mesh;
        }

        public void Refresh()
        {
            if (shown == board.Revision) return;
            shown = board.Revision;
            foreach (var mesh in status) mesh.text = board.Status;
        }
    }
}
