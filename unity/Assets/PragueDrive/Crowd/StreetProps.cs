using System;
using System.Numerics;
using static System.MathF;

namespace PragueDrive
{
    // Belongings of the people sitting and sleeping rough around Anděl:
    // flattened cardboard, a sleeping mat, a rolled bag for a pillow, a
    // paper cup, a holdall and carrier bags. Original low-poly geometry in
    // world metres, vertex-coloured, built once when the crowd loads. They
    // are decoration only: the person's contact box already covers them.
    internal static class StreetProps
    {
        const uint Card = 0xA07A4C, CardDark = 0x7C5C38, Cup = 0xE6E1D6, CupBand = 0x8C3B2E, Holdall = 0x2B303B,
                   Carrier = 0xD9D9D0, CarrierBlue = 0x5A78A8, Mat = 0x3C4A37, Roll = 0x5B3B2A;

        internal static Umbrellas.Model Build(StreetLife street, StreetLife.Resident person)
        {
            var model = new Umbrellas.Model();
            if (!person.Anchored || !person.Rough) return model;
            var ground = street.Ground;
            float yaw = person.Heading;
            Vector3 f = new Vector3(Sin(yaw), 0, Cos(yaw)), r = new Vector3(f.Z, 0, -f.X);
            Vector2 p = person.Start;
            float Floor(Vector3 at) => ground.Sample(at.X, at.Z).Height;
            Vector3 At(float right, float forward)
            {
                var flat = new Vector3(p.X, 0, p.Y) + r*right + f*forward;
                return new Vector3(flat.X, Floor(flat), flat.Z);
            }
            static Vector3 Level(Vector3 at, float y) => new Vector3(at.X, y, at.Z);
            // A flat board rests on the highest point under its corners.
            Vector3 High(float right, float forward, float halfRight, float halfForward)
            {
                var centre = At(right, forward);
                for (int i = -1; i <= 1; i++)
                for (int j = -1; j <= 1; j++)
                    centre.Y = Max(centre.Y, At(right + i*halfRight, forward + j*halfForward).Y);
                return centre;
            }
            float tilt = .18f*(person.Phase-.5f);
            Vector3 rt = Vector3.Normalize(r*Cos(tilt) + f*Sin(tilt)), ft = new Vector3(rt.Z, 0, -rt.X)*-1;

            if (person.Role == 6)
            {
                // Two boards, the upper one askew, under the hips and shoes.
                var board = person.Board;
                float top = person.BoardTop(ground);
                Box(model, Level(At(board.Right, board.Ahead), top - .006f), r, f, board.HalfRight, .006f, board.HalfAhead, Card);
                Box(model, Level(At(.05f, .12f), top + .004f), rt, ft, .30f, .004f, .28f, CardDark);
                // The cup sits in front of the shoes, a holdall and a carrier bag beside.
                Vector3 cup = At(.16f, .80f);
                model.Tube(new[] { cup, cup + Vector3.UnitY*.10f }, new[] { .032f, .042f }, 10, Cup);
                model.Tube(new[] { cup + Vector3.UnitY*.035f, cup + Vector3.UnitY*.06f }, new[] { .0365f, .0395f }, 10, CupBand);
                Box(model, High(-.50f, .08f, .14f, .25f) + Vector3.UnitY*.13f, f, -r, .25f, .13f, .14f, Holdall);
                Lump(model, At(.48f, .14f) + Vector3.UnitY*.11f, f, -r, .14f, .11f, .12f, person.Phase < .5f ? Carrier : CarrierBlue);
            }
            else
            {
                // Lying along the wall: cardboard, a thin mat on it, a
                // rolled bag under the head and carrier bags by the feet.
                float mat = person.SeatHeight;
                var board = person.Board;
                float top = person.BoardTop(ground);
                Box(model, Level(At(board.Right, board.Ahead), top - .006f), r, f, board.HalfRight, .006f, board.HalfAhead, Card);
                Box(model, Level(At(board.Right, board.Ahead), top + mat/2), r, f, .84f, mat/2, .40f, Mat);
                Vector3 pillow = Level(At(.76f, .22f), top + mat + .11f);
                model.Tube(new[] { pillow - f*.28f, pillow - f*.24f, pillow + f*.24f, pillow + f*.28f },
                           new[] { .10f, .13f, .13f, .10f }, 12, Roll);
                Lump(model, At(-.27f, .42f) + Vector3.UnitY*.12f, f, -r, .15f, .12f, .13f, Carrier);
                Lump(model, At(-.30f, .06f) + Vector3.UnitY*.10f, r, f, .12f, .10f, .11f, CarrierBlue);
            }
            return model;
        }

        // An oriented box with flat faces; x, y and z are half sizes.
        static void Box(Umbrellas.Model model, Vector3 centre, Vector3 xAxis, Vector3 zAxis, float x, float y, float z, uint rgb)
        {
            Vector3 X = Vector3.Normalize(xAxis), Z = Vector3.Normalize(zAxis), Y = Vector3.Cross(Z, X);
            Vector3[] normals = { X, -X, Y, -Y, Z, -Z };
            float[] half = { x, x, y, y, z, z };
            for (int face = 0; face < 6; face++)
            {
                Vector3 n = normals[face], u = face < 2 ? Y : face < 4 ? Z : X, v = Vector3.Cross(n, u);
                float hu = face < 2 ? y : face < 4 ? z : x, hv = face < 2 ? z : face < 4 ? x : y;
                Vector3 c = centre + n*half[face];
                uint shade = face == 2 ? rgb : Darken(rgb, .86f);
                int a = model.Vertex(c - u*hu - v*hv, n, shade), b = model.Vertex(c + u*hu - v*hv, n, shade),
                    d = model.Vertex(c + u*hu + v*hv, n, shade), e = model.Vertex(c - u*hu + v*hv, n, shade);
                model.Triangle(a, d, b);
                model.Triangle(a, e, d);
            }
        }

        // A soft squashed ellipsoid for a carrier bag, knotted at the top.
        static void Lump(Umbrellas.Model model, Vector3 centre, Vector3 xAxis, Vector3 zAxis, float x, float y, float z, uint rgb)
        {
            Vector3 X = Vector3.Normalize(xAxis), Z = Vector3.Normalize(zAxis), Y = Vector3.Cross(Z, X);
            const int rings = 6, sides = 10;
            int first = model.Positions.Count;
            for (int i = 0; i <= rings; i++)
            {
                float lat = PI*i/rings - PI/2, squash = i < rings/2 ? .8f : 1;
                for (int j = 0; j < sides; j++)
                {
                    float lon = 2*PI*j/sides, wobble = 1 + .08f*Sin(3*lon + i);
                    Vector3 unit = X*(Cos(lat)*Cos(lon)) + Y*Sin(lat) + Z*(Cos(lat)*Sin(lon));
                    Vector3 local = X*(x*wobble*Cos(lat)*Cos(lon)) + Y*(y*squash*Sin(lat)) + Z*(z*wobble*Cos(lat)*Sin(lon));
                    model.Vertex(centre + local, unit, i == rings ? Darken(rgb, .9f) : rgb);
                }
            }
            for (int i = 0; i < rings; i++)
            for (int j = 0; j < sides; j++)
            {
                int a = first + i*sides + j, b = first + i*sides + (j+1)%sides, c = a + sides, d = b + sides;
                model.Triangle(a, c, b);
                model.Triangle(b, c, d);
            }
            Vector3 knot = centre + Y*(y*1.05f);
            model.Tube(new[] { knot, knot + Y*.05f }, new[] { .02f, .012f }, 6, Darken(rgb, .9f));
        }

        static uint Darken(uint rgb, float k) =>
            ((uint)(((rgb >> 16) & 255)*k) << 16) | ((uint)(((rgb >> 8) & 255)*k) << 8) | (uint)((rgb & 255)*k);
    }
}
