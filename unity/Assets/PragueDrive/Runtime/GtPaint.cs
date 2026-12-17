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
        // The saloon's two painted parts use neutral vertex colours.
        static readonly (string Name, Vector4 Tint)[] Saloon =
        {
            ("Pine", new Vector4(.04666509f, .10702310f, .06662594f, 1)),
            ("Cream", new Vector4(.75294222f, .70110189f, .57758044f, 1))
        };
        readonly (string Name, Vector4 Tint)[] palette;
        internal bool Tinted => Index != 0 || palette == Saloon;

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

        public GtPaint(MeshRenderer body, bool saloon = false)
        {
            palette = saloon ? Saloon : Crossover;
            this.body = body;
            if (saloon)
            {
                Index = -1;
                Select(0);
            }
        }

        public string Cycle() => Select((Index + 1) % palette.Length);

        public string Select(int index)
        {
            if (index == Index) return palette[index].Name;
            Index = index;
            // SetVector avoids a second sRGB conversion. The original GT and
            // crossover finishes use the baked colours without an override.
            var finish = palette[index];
            if (Tinted) tint.SetVector(ColorKey, finish.Tint);
            body.SetPropertyBlock(Tinted ? tint : null);
            bonnet?.SetPropertyBlock(Tinted ? tint : null);
            return finish.Name;
        }
    }
}
