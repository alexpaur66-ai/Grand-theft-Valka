using UnityEngine;

namespace PragueDrive
{
    // Only the body enamel and the seat view's copy of the bonnet use this tint.
    sealed class GtPaint
    {
        // Linear multipliers on the baked #FF870E gradient. Blue starts near
        // zero and PragueSurface applies a second warm tint under the clearcoat.
        static readonly (string Name, Vector4 Tint)[] Finishes =
        {
            ("Copper", Vector4.one),
            ("Petrol green", new Vector4(.019f, 1.05f, 41f, 1)),
            ("Burgundy", new Vector4(.325f, .15f, 15f, 1)),
            ("Ivory", new Vector4(.893f, 5.04f, 181f, 1))
        };

        // PlayerCar starts with neutral white panels and baked shading.
        static readonly (string Name, Vector4 Tint)[] Crossover =
        {
            ("Porcelain", Vector4.one),
            ("River blue", new Vector4(.028f, .226f, .39f, 1)),
            ("Chilli red", new Vector4(.69f, .055f, .038f, 1)),
            ("Forest green", new Vector4(.028f, .194f, .114f, 1))
        };
        readonly (string Name, Vector4 Tint)[] palette;

        static readonly int ColorKey = Shader.PropertyToID("_BaseColor");
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        readonly MeshRenderer body, bonnet;
        public static int Count => Finishes.Length;
        public int Index { get; private set; }

        public GtPaint(MeshRenderer body, MeshRenderer bonnet)
        {
            palette = Finishes;
            this.body = body;
            this.bonnet = bonnet;
        }

        public GtPaint(MeshRenderer body)
        {
            palette = Crossover;
            this.body = body;
        }

        public string Cycle() => Select((Index + 1) % palette.Length);

        public string Select(int index)
        {
            if (index == Index) return palette[index].Name;
            Index = index;
            // SetVector avoids a second sRGB conversion. Remove the override
            // entirely for the original finish, including on the hidden mesh.
            var finish = palette[index];
            if (index != 0) tint.SetVector(ColorKey, finish.Tint);
            body.SetPropertyBlock(index == 0 ? null : tint);
            bonnet?.SetPropertyBlock(index == 0 ? null : tint);
            return finish.Name;
        }
    }
}
