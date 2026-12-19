using System;
using System.Collections.Generic;
using static System.MathF;

namespace PragueDrive
{
    /// <summary>
    /// Original procedural artwork for the grit layer: stains, gum, spills, butts, flyers on a
    /// 1024 x 1024 ground atlas and tags, bubble pieces, posters, torn paper and grime on a
    /// 2048 x 1024 wall atlas. Nothing is traced or copied: shapes come from noise and
    /// Catmull-Rom strokes, the "text" is blocky bars and the marks are abstract. Output is
    /// straight-alpha RGBA32 in sRGB, first row at the bottom (Unity's texture layout).
    /// </summary>
    internal static class GritAtlas
    {
        internal const int GroundSize = 1024, GroundCell = 128, GroundColumns = 8;
        internal const int WallWidth = 2048, WallHeight = 1024, WallCell = 256, WallColumns = 8;

        // Cell numbers: variants of one kind are consecutive.
        static readonly GritKind[] GroundOrder = { GritKind.Stain, GritKind.Gum, GritKind.Spill, GritKind.Wet, GritKind.Butts, GritKind.Dust, GritKind.Flyer };
        static readonly GritKind[] WallOrder = { GritKind.Tag, GritKind.Bubble, GritKind.Piece, GritKind.Poster, GritKind.TornPoster, GritKind.WallStain, GritKind.Drip, GritKind.Sticker };

        static int Index(GritKind[] order, GritKind kind, int variant)
        {
            int n = 0;
            foreach (var k in order)
            {
                if (k == kind) return n + variant;
                n += StreetGrit.Variants(k);
            }
            throw new ArgumentException("Kind has no artwork: " + kind);
        }

        /// <summary>True when the kind lives on the wall atlas, false for the ground atlas.</summary>
        internal static bool OnWallAtlas(GritKind kind) => StreetGrit.IsWall(kind);

        /// <summary>The artwork's rectangle in UV, inset by a texel so bilinear taps stay inside.</summary>
        internal static void Rect(GritKind kind, int variant, out float u0, out float v0, out float u1, out float v1)
        {
            bool wall = OnWallAtlas(kind);
            int cell = wall ? WallCell : GroundCell, columns = wall ? WallColumns : GroundColumns;
            float w = wall ? WallWidth : GroundSize, h = wall ? WallHeight : GroundSize;
            int i = Index(wall ? WallOrder : GroundOrder, kind, variant);
            float inset = 1.2f;
            u0 = (i % columns * cell + inset) / w; u1 = (i % columns * cell + cell - inset) / w;
            v0 = (i / columns * cell + inset) / h; v1 = (i / columns * cell + cell - inset) / h;
        }

        internal static byte[] PaintGround() => Paint(GroundOrder, GroundSize, GroundSize, GroundCell, GroundColumns);
        internal static byte[] PaintWall() => Paint(WallOrder, WallWidth, WallHeight, WallCell, WallColumns);

        static byte[] Paint(GritKind[] order, int width, int height, int cell, int columns)
        {
            var data = new byte[width * height * 4];
            int index = 0;
            foreach (var kind in order)
                for (int variant = 0; variant < StreetGrit.Variants(kind); variant++, index++)
                {
                    var canvas = new Canvas(cell, StreetGrit.Aspect(kind, variant));
                    Draw(canvas, kind, variant);
                    canvas.CopyTo(data, width, index % columns * cell, index / columns * cell);
                }
            return data;
        }

        // ---------- Noise ----------
        static float H(int x, int y, int s)
        {
            unchecked
            {
                uint h = (uint)(x * 374761393 + y * 668265263 + s * 1442695041);
                h = (h ^ (h >> 13)) * 1274126177u;
                return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777216f;
            }
        }

        static float N(float x, float y, int s)
        {
            int ix = (int)Floor(x), iy = (int)Floor(y);
            float fx = x - ix, fy = y - iy;
            fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
            float a = H(ix, iy, s), b = H(ix + 1, iy, s), c = H(ix, iy + 1, s), d = H(ix + 1, iy + 1, s);
            return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
        }

        static float Fbm(float x, float y, int s, int octaves = 4)
        {
            float sum = 0, amp = .5f, norm = 0;
            for (int i = 0; i < octaves; i++, amp *= .5f, x *= 2.03f, y *= 2.03f) { sum += amp * N(x, y, s + i * 17); norm += amp; }
            return sum / norm;
        }

        static float Smooth(float a, float b, float x)
        {
            float t = Max(0, Min(1, (x - a) / (b - a)));
            return t * t * (3 - 2 * t);
        }

        static float Mix(float a, float b, float t) => a + (b - a) * t;

        // ---------- Canvas ----------
        // Domain: x in [0, aspect], y in [0, 1] upwards, mapped onto a square cell.
        // So a circle drawn here is round on a quad whose width is aspect x height.
        sealed class Canvas
        {
            readonly int size;
            internal readonly float Aspect;
            readonly float[] px;
            readonly float pixel;

            internal Canvas(int size, float aspect)
            {
                this.size = size; Aspect = aspect;
                px = new float[size * size * 4];
                pixel = 1f / size;
            }

            internal void Base(float r, float g, float b)
            {
                for (int i = 0; i < px.Length; i += 4) { px[i] = r; px[i + 1] = g; px[i + 2] = b; }
            }

            float X(int ix) => (ix + .5f) * Aspect / size;
            float Y(int iy) => (iy + .5f) / size;
            int IX(float x) => (int)Floor(x * size / Aspect);
            int IY(float y) => (int)Floor(y * size);

            // Evaluate a colour and coverage for every pixel.
            internal void Each(Func<float, float, (float r, float g, float b, float a)> f)
            {
                for (int iy = 0; iy < size; iy++)
                    for (int ix = 0; ix < size; ix++)
                    {
                        var c = f(X(ix), Y(iy));
                        if (c.a > 0) Over(ix, iy, c.r, c.g, c.b, c.a);
                    }
            }

            internal void Over(int ix, int iy, float r, float g, float b, float a)
            {
                if (ix < 0 || iy < 0 || ix >= size || iy >= size || a <= 0) return;
                int i = (iy * size + ix) * 4;
                float oa = px[i + 3], na = a + oa * (1 - a);
                float k = oa * (1 - a);
                px[i] = (r * a + px[i] * k) / na; px[i + 1] = (g * a + px[i + 1] * k) / na; px[i + 2] = (b * a + px[i + 2] * k) / na;
                px[i + 3] = na;
            }

            // A soft-edged disc; radius in domain units (height 1).
            internal void Disc(float cx, float cy, float radius, float r, float g, float b, float alpha = 1f, float soft = 1f)
            {
                int x0 = IX(cx - radius - 2 * pixel * Aspect), x1 = IX(cx + radius + 2 * pixel * Aspect);
                int y0 = IY(cy - radius - 2 * pixel), y1 = IY(cy + radius + 2 * pixel);
                float edge = pixel * soft;
                for (int iy = Math.Max(0, y0); iy <= Math.Min(size - 1, y1); iy++)
                    for (int ix = Math.Max(0, x0); ix <= Math.Min(size - 1, x1); ix++)
                    {
                        float dx = X(ix) - cx, dy = Y(iy) - cy;
                        float cover = Max(0, Min(1, (radius - Sqrt(dx * dx + dy * dy)) / edge + .5f));
                        if (cover > 0) Over(ix, iy, r, g, b, alpha * cover);
                    }
            }

            // A smooth stroke through control points (Catmull-Rom), stamped with discs.
            internal void Stroke(IList<(float x, float y)> pts, float radius, float r, float g, float b, float alpha = 1f,
                                 bool closed = false, float taper = 0f, float offsetX = 0, float offsetY = 0)
            {
                int n = pts.Count, segments = closed ? n : n - 1;
                (float x, float y) P(int i) => closed ? pts[((i % n) + n) % n] : pts[Math.Max(0, Math.Min(n - 1, i))];
                float total = 0;
                for (int s = 0; s < segments; s++) total += Dist(P(s), P(s + 1));
                float done = 0;
                for (int s = 0; s < segments; s++)
                {
                    var p0 = P(s - 1); var p1 = P(s); var p2 = P(s + 1); var p3 = P(s + 2);
                    float len = Dist(p1, p2);
                    int steps = Math.Max(2, (int)Ceiling(len / Max(pixel, radius * .3f)));
                    for (int i = 0; i < steps; i++)
                    {
                        float t = i / (float)steps, t2 = t * t, t3 = t2 * t;
                        float x = .5f * (2 * p1.x + (-p0.x + p2.x) * t + (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 + (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3);
                        float y = .5f * (2 * p1.y + (-p0.y + p2.y) * t + (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 + (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3);
                        float along = (done + len * t) / Max(total, 1e-5f);
                        float rad = radius * (taper > 0 ? Mix(1f - taper, 1f, Min(1, Min(along, 1 - along) * 4)) : 1f);
                        Disc(x + offsetX, y + offsetY, rad, r, g, b, alpha);
                    }
                    done += len;
                }
            }

            static float Dist((float x, float y) a, (float x, float y) b) => Sqrt((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y));

            internal void Rectangle(float x0, float y0, float x1, float y1, float r, float g, float b, float a = 1f)
            {
                for (int iy = Math.Max(0, IY(y0)); iy <= Math.Min(size - 1, IY(y1)); iy++)
                    for (int ix = Math.Max(0, IX(x0)); ix <= Math.Min(size - 1, IX(x1)); ix++)
                        if (X(ix) >= x0 && X(ix) <= x1 && Y(iy) >= y0 && Y(iy) <= y1) Over(ix, iy, r, g, b, a);
            }

            internal void CopyTo(byte[] data, int stride, int ox, int oy)
            {
                for (int iy = 0; iy < size; iy++)
                    for (int ix = 0; ix < size; ix++)
                    {
                        int s = (iy * size + ix) * 4, d = ((oy + iy) * stride + ox + ix) * 4;
                        for (int c = 0; c < 4; c++) data[d + c] = (byte)Max(0, Min(255, (int)(px[s + c] * 255f + .5f)));
                    }
            }
        }

        // ---------- Painters ----------
        static (float r, float g, float b) Pick((float, float, float)[] palette, int i) => palette[i % palette.Length];

        static void Draw(Canvas c, GritKind kind, int v)
        {
            int seed = (int)kind * 101 + v * 13 + 7;
            switch (kind)
            {
                case GritKind.Stain: Stain(c, v, seed); break;
                case GritKind.Gum: Gum(c, v, seed); break;
                case GritKind.Spill: Spill(c, v, seed); break;
                case GritKind.Wet: Wet(c, v, seed); break;
                case GritKind.Butts: Butts(c, v, seed); break;
                case GritKind.Dust: Dust(c, v, seed); break;
                case GritKind.Flyer: Flyer(c, v, seed); break;
                case GritKind.Tag: Tag(c, v, seed); break;
                case GritKind.Bubble: Bubble(c, v, seed); break;
                case GritKind.Piece: Piece(c, v, seed); break;
                case GritKind.Poster: Poster(c, v, seed); break;
                case GritKind.TornPoster: Torn(c, v, seed); break;
                case GritKind.WallStain: WallStain(c, v, seed); break;
                case GritKind.Drip: Drip(c, v, seed); break;
                case GritKind.Sticker: Sticker(c, v, seed); break;
            }
        }

        static readonly (float, float, float)[] StainTones =
        {
            (.10f, .095f, .085f), (.13f, .10f, .07f), (.08f, .09f, .08f), (.17f, .11f, .07f), (.09f, .09f, .10f), (.12f, .12f, .10f)
        };

        // A soft, irregular dark stain: a warped disc with a mottled body and a darker core.
        static void Stain(Canvas c, int v, int s)
        {
            var (r, g, b) = Pick(StainTones, v);
            c.Base(r, g, b);
            float elong = 1f + .5f * (v % 3);
            c.Each((x, y) =>
            {
                float dx = (x - .5f) * 2.2f, dy = (y - .5f) * 2.2f * elong;
                float wx = dx + (Fbm(x * 4, y * 4, s) - .5f) * .8f, wy = dy + (Fbm(x * 4 + 9, y * 4, s + 3) - .5f) * .8f;
                float d = Sqrt(wx * wx + wy * wy);
                float body = 1 - Smooth(.35f, 1f, d);
                float mottle = .55f + .6f * Fbm(x * 18, y * 18, s + 9);
                float core = Smooth(.7f, 0f, d);
                float a = body * mottle * (.55f + .3f * core);
                return (r * (1 - .3f * core), g * (1 - .3f * core), b * (1 - .3f * core), Min(.85f, a));
            });
            // Splash dots around the edge.
            for (int i = 0; i < 14; i++)
            {
                float a = H(i, v, s) * 2 * PI, rad = .3f + .15f * H(i, v, s + 1);
                c.Disc(.5f + Cos(a) * rad, .5f + Sin(a) * rad, .01f + .018f * H(i, 5, s), r, g, b, .6f);
            }
        }

        static readonly (float, float, float)[] GumTones = { (.55f, .52f, .50f), (.40f, .39f, .38f), (.62f, .56f, .55f), (.30f, .30f, .31f) };

        // Trodden chewing gum: a flat grey blob, darker at the rim and speckled with grit.
        static void Gum(Canvas c, int v, int s)
        {
            var (r, g, b) = Pick(GumTones, v);
            c.Base(r, g, b);
            c.Each((x, y) =>
            {
                float dx = x - .5f, dy = (y - .5f) * (1f + .25f * (v % 2));
                float d = Sqrt(dx * dx + dy * dy) + (Fbm(x * 9, y * 9, s) - .5f) * .12f;
                float a = 1 - Smooth(.34f, .38f, d);
                float rim = Smooth(.18f, .36f, d);
                float speck = H((int)(x * 90), (int)(y * 90), s) > .9f ? .5f : 1f;
                float k = (1 - .45f * rim) * speck * (.85f + .3f * Fbm(x * 22, y * 22, s + 4));
                return (r * k, g * k, b * k, a);
            });
        }

        static readonly (float, float, float)[] SpillTones = { (.17f, .09f, .05f), (.24f, .15f, .09f), (.62f, .60f, .54f), (.06f, .06f, .05f) };

        // A thrown drink: a central pool with radial fingers and droplets.
        static void Spill(Canvas c, int v, int s)
        {
            var (r, g, b) = Pick(SpillTones, v);
            c.Base(r, g, b);
            float alpha = v == 2 ? .55f : .72f;
            c.Each((x, y) =>
            {
                float dx = x - .5f, dy = y - .5f;
                float ang = Atan2(dy, dx), d = Sqrt(dx * dx + dy * dy);
                float fingers = .16f + .11f * N(ang * 2.2f + 3, 1.5f, s) + .09f * Max(0, Sin(ang * (5 + v) + H(v, 1, s) * 6)) * N(ang * 3, 7, s + 2);
                float a = 1 - Smooth(fingers - .02f, fingers + .015f, d);
                a *= .75f + .35f * Fbm(x * 14, y * 14, s + 1);
                return (r, g, b, Min(1, a) * alpha);
            });
            for (int i = 0; i < 12; i++)
            {
                float a = H(i, 1, s) * 2 * PI, rad = .24f + .2f * H(i, 2, s);
                c.Disc(.5f + Cos(a) * rad, .5f + Sin(a) * rad, .008f + .02f * H(i, 3, s), r, g, b, alpha);
            }
        }

        // Wet pavement: a darkening patch with a faint bright rim where the water sits.
        static void Wet(Canvas c, int v, int s)
        {
            c.Base(.04f, .045f, .05f);
            c.Each((x, y) =>
            {
                float dx = (x - .5f) * 2f, dy = (y - .5f) * 2f * (1f + .3f * (v % 2));
                float wx = dx + (Fbm(x * 3, y * 3, s) - .5f) * .9f, wy = dy + (Fbm(x * 3 + 5, y * 3, s + 1) - .5f) * .9f;
                float d = Sqrt(wx * wx + wy * wy);
                float body = 1 - Smooth(.45f, .75f, d);
                float rim = Smooth(.5f, .62f, d) * (1 - Smooth(.62f, .74f, d));
                float a = body * .42f + rim * .18f;
                float l = .04f + rim * .25f;
                return (l, l * 1.05f, l * 1.15f, a);
            });
        }

        // A little heap of cigarette ends and ash.
        static void Butts(Canvas c, int v, int s)
        {
            c.Base(.5f, .46f, .4f);
            for (int i = 0; i < 5; i++)
                c.Disc(.5f + (H(i, v, s) - .5f) * .6f, .5f + (H(i, v, s + 1) - .5f) * .6f, .08f + .1f * H(i, 3, s), .25f, .24f, .22f, .22f, 8f);
            int count = 7 + v * 2;
            for (int i = 0; i < count; i++)
            {
                float cx = .5f + (H(i, v, s + 2) - .5f) * .7f, cy = .5f + (H(i, v, s + 3) - .5f) * .7f;
                float ang = H(i, v, s + 4) * PI, len = .09f + .03f * H(i, 6, s);
                float dx = Cos(ang) * len, dy = Sin(ang) * len;
                // Filter end (tan or white) and a grey burnt tip, side by side.
                bool tan = H(i, 1, s + 5) < .55f;
                var pts = new List<(float, float)> { (cx - dx, cy - dy), (cx + dx * .3f, cy + dy * .3f) };
                c.Stroke(pts, .017f, tan ? .72f : .88f, tan ? .55f : .86f, tan ? .30f : .82f);
                var tip = new List<(float, float)> { (cx + dx * .3f, cy + dy * .3f), (cx + dx, cy + dy) };
                c.Stroke(tip, .016f, .30f, .28f, .26f);
            }
        }

        // Dust and blown grit piled along the foot of a wall. The wall is the top edge (y = 1).
        static void Dust(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            c.Base(.58f, .53f, .45f);
            c.Each((x, y) =>
            {
                float ex = Smooth(0, .5f, x) * Smooth(0, .5f, a - x);
                float drift = Pow(y, 1.4f) + (Fbm(x * 2.5f + v * 3, y * 6, s) - .5f) * .6f;
                float grain = .5f + .6f * Fbm(x * 30, y * 30, s + 2);
                float al = Max(0, drift) * ex * grain * .62f;
                float tone = .85f + .3f * Fbm(x * 7, y * 7, s + 3);
                return (.58f * tone, .53f * tone, .45f * tone, Min(.7f, al));
            });
        }

        static readonly (float, float, float)[] PaperTones = { (.93f, .93f, .90f), (.96f, .86f, .42f), (.95f, .62f, .68f), (.55f, .84f, .90f) };

        // A dropped flyer: coloured paper, a header bar and blocky lines. No real words.
        static void Flyer(Canvas c, int v, int s)
        {
            var (r, g, b) = Pick(PaperTones, v);
            c.Base(r, g, b);
            c.Each((x, y) =>
            {
                float edge = .06f + .02f * N(x * 20, y * 20, s);
                if (x < edge || x > 1 - edge || y < edge || y > 1 - edge) return (0, 0, 0, 0);
                float crumple = (Fbm(x * 6, y * 6, s) - .5f) * .3f;
                float k = 1 + crumple;
                float ink = 0;
                if (y > .74f && y < .88f) ink = .85f;
                else if (y > .12f && y < .68f)
                {
                    int row = (int)((y - .12f) / .07f);
                    float within = ((y - .12f) % .07f) / .07f;
                    float len = .35f + .55f * H(row, v, s);
                    if (within < .55f && x > .14f && x < .14f + len * .72f) ink = .55f;
                }
                float rr = Mix(r, v == 0 ? .15f : .75f * r, ink), gg = Mix(g, v == 0 ? .15f : .2f, ink), bb = Mix(b, v == 0 ? .17f : .25f, ink);
                return (rr * k, gg * k, bb * k, 1f);
            });
        }

        // ---------- Wall artwork ----------
        static readonly (float, float, float)[][] Fills =
        {
            new[] { (.05f, .05f, .06f), (.05f, .05f, .06f) },
            new[] { (.70f, .08f, .10f), (.95f, .35f, .25f) },
            new[] { (.85f, .87f, .90f), (.55f, .60f, .70f) },
            new[] { (.10f, .30f, .75f), (.30f, .65f, .95f) },
            new[] { (.95f, .75f, .10f), (.95f, .50f, .10f) },
            new[] { (.10f, .65f, .35f), (.60f, .90f, .35f) },
            new[] { (.85f, .15f, .55f), (.98f, .55f, .75f) }
        };

        static List<(float, float)> Squiggle(Canvas c, int s, int points, float x0, float x1, float yLow, float yHigh)
        {
            var pts = new List<(float, float)>();
            for (int i = 0; i < points; i++)
            {
                float t = i / (float)(points - 1);
                float up = i % 2 == 0 ? 1f : 0f;
                pts.Add((Mix(x0, x1, t) + (H(i, 1, s) - .5f) * .05f, Mix(yLow, yHigh, Max(0, Min(1, up * .8f + H(i, 2, s) * .3f)))));
            }
            return pts;
        }

        static void Drips(Canvas c, int s, List<(float x, float y)> pts, float radius, (float, float, float) col, int count)
        {
            for (int i = 0; i < count; i++)
            {
                var p = pts[(int)(H(i, 3, s) * pts.Count) % pts.Count];
                float len = .08f + .22f * H(i, 4, s);
                var line = new List<(float, float)> { (p.x, p.y), (p.x + (H(i, 5, s) - .5f) * .01f, Max(.02f, p.y - len)) };
                c.Stroke(line, radius * .45f, col.Item1, col.Item2, col.Item3);
                c.Disc(line[1].Item1, line[1].Item2, radius * .6f, col.Item1, col.Item2, col.Item3);
            }
        }

        // A fast scrawled handle: one looping marker line with an outline, a flick under it and drips.
        static void Tag(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            var fill = Fills[v % Fills.Length][0];
            var outline = v % 2 == 1 ? (.04f, .04f, .05f) : (.9f, .9f, .92f);
            c.Base(fill.Item1, fill.Item2, fill.Item3);
            var pts = Squiggle(c, s, 8 + v % 3, a * .12f, a * .88f, .3f, .75f);
            if (v != 0) c.Stroke(pts, .05f, outline.Item1, outline.Item2, outline.Item3, 1f, false, .5f);
            c.Stroke(pts, .035f, fill.Item1, fill.Item2, fill.Item3, 1f, false, .6f);
            var flick = new List<(float, float)> { (a * .1f, .16f), (a * .4f, .12f + .04f * H(1, 1, s)), (a * .92f, .2f) };
            c.Stroke(flick, .016f, fill.Item1, fill.Item2, fill.Item3, 1f, false, .5f);
            // A second pass through the middle for a thick marker feel.
            var mid = Squiggle(c, s + 5, 6, a * .2f, a * .8f, .35f, .7f);
            c.Stroke(mid, .022f, fill.Item1, fill.Item2, fill.Item3, 1f, false, .6f);
            Drips(c, s, pts, .035f, fill, 3);
        }

        // Rounded inflated letters: closed loops and S curves with a shadow, outline, fill and shine.
        static void Bubble(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            var f0 = Fills[(v + 1) % Fills.Length][0]; var f1 = Fills[(v + 1) % Fills.Length][1];
            c.Base(f0.Item1, f0.Item2, f0.Item3);
            int letters = 3 + v % 2;
            float step = a * .8f / letters;
            var all = new List<(float x, float y)>();
            var shapes = new List<List<(float, float)>>();
            for (int i = 0; i < letters; i++)
            {
                float cx = a * .1f + step * (i + .5f), rx = step * .33f, ry = .27f;
                var pts = new List<(float, float)>();
                bool loop = (i + v) % 3 != 1;
                int n = loop ? 6 : 5;
                for (int k = 0; k < n; k++)
                {
                    float t = k / (float)n * 2 * PI;
                    pts.Add(loop ? (cx + Cos(t) * rx * (1 + .25f * (H(k, i, s) - .5f)), .5f + Sin(t) * ry * (1 + .25f * (H(k, i, s + 1) - .5f)))
                                 : (cx + (k % 2 == 0 ? -1 : 1) * rx * (.5f + .5f * H(k, i, s)), .22f + .56f * k / (n - 1f)));
                }
                shapes.Add(pts);
                all.AddRange(pts);
            }
            foreach (var pts in shapes)
            {
                bool loop = pts.Count == 6;
                c.Stroke(pts, .095f, 0, 0, 0, .35f, loop, 0f, .02f, -.025f);   // shadow
                c.Stroke(pts, .095f, .03f, .03f, .04f, 1f, loop);                // outline
                c.Stroke(pts, .068f, f0.Item1, f0.Item2, f0.Item3, 1f, loop);   // fill
                c.Stroke(pts, .04f, f1.Item1, f1.Item2, f1.Item3, 1f, loop, 0f, .008f, .014f);
                c.Stroke(pts, .012f, 1f, 1f, 1f, .7f, loop, 0f, -.018f, .022f); // shine
            }
            Drips(c, s, all, .03f, f0, 3);
        }

        // A large piece: a burst behind chunky angular letter blocks with outline, two-tone fill and highlights.
        static void Piece(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            var f0 = Fills[(v + 2) % Fills.Length][0]; var f1 = Fills[(v + 2) % Fills.Length][1];
            var back = Fills[(v + 4) % Fills.Length][1];
            c.Base(f0.Item1, f0.Item2, f0.Item3);
            // Background cloud, a union of discs with a dark rim.
            for (int pass = 0; pass < 2; pass++)
                for (int i = 0; i < 16; i++)
                {
                    float t = i / 16f * 2 * PI, rx = a * (.38f + .06f * H(i, 1, s)), ry = .38f + .08f * H(i, 2, s);
                    float rad = .13f + .05f * H(i, 3, s) + (pass == 0 ? .02f : 0);
                    if (pass == 0) c.Disc(a * .5f + Cos(t) * rx, .5f + Sin(t) * ry, rad, .03f, .03f, .04f);
                    else c.Disc(a * .5f + Cos(t) * rx, .5f + Sin(t) * ry, rad, back.Item1, back.Item2, back.Item3);
                }
            c.Disc(a * .5f, .5f, .36f, back.Item1, back.Item2, back.Item3);
            // Blocky letters: zigzag polylines drawn by many close control points so the corners stay sharp.
            int letters = 4 + v % 2;
            float step = a * .78f / letters;
            for (int i = 0; i < letters; i++)
            {
                float x0 = a * .11f + step * i + step * .1f, w = step * .7f;
                var pts = new List<(float, float)>();
                int n = 4 + (int)(H(i, v, s) * 3);
                for (int k = 0; k < n; k++)
                {
                    float x = x0 + (k % 2 == 0 ? 0 : w) * (.6f + .4f * H(k, i, s));
                    float y = .22f + .56f * (k / (n - 1f));
                    pts.Add((x, y)); pts.Add((x + w * .02f, y));
                }
                c.Stroke(pts, .12f, .02f, .02f, .03f);
                c.Stroke(pts, .09f, f0.Item1, f0.Item2, f0.Item3);
                c.Stroke(pts, .05f, f1.Item1, f1.Item2, f1.Item3, 1f, false, 0f, .004f, .012f);
                c.Stroke(pts, .01f, 1f, 1f, 1f, .8f, false, 0f, -.02f, .022f);
            }
            for (int i = 0; i < 5; i++)
            {
                float x = a * (.08f + .84f * H(i, 8, s)), y = .1f + .8f * H(i, 9, s), r = .03f + .025f * H(i, 10, s);
                c.Stroke(new List<(float, float)> { (x - r, y), (x + r, y) }, .006f, 1, 1, 1);
                c.Stroke(new List<(float, float)> { (x, y - r), (x, y + r) }, .006f, 1, 1, 1);
            }
        }

        static readonly (float, float, float)[] PosterPapers =
        {
            (.94f, .92f, .86f), (.96f, .80f, .35f), (.35f, .60f, .85f), (.88f, .38f, .32f), (.30f, .30f, .34f), (.55f, .78f, .60f)
        };

        // A pasted paper poster: header bar, a pictureless block, bars of fake text, wear and creases.
        static void Poster(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            var (pr, pg, pb) = Pick(PosterPapers, v);
            bool dark = v == 4;
            float ink = dark ? .92f : .1f;
            c.Base(pr, pg, pb);
            c.Each((x, y) =>
            {
                float u = x / a;
                float edge = .012f + .01f * N(x * 40, y * 40, s);
                if (u < edge || u > 1 - edge || y < edge || y > 1 - edge) return (0, 0, 0, 0);
                float k = .92f + .16f * Fbm(x * 8, y * 8, s) - .08f * Smooth(.97f, 1f, 1 - Abs(u - .5f) * 2);
                // A fold across the middle and a lighter glue edge.
                k *= 1f - .07f * (1 - Smooth(0, .006f, Abs(y - .5f - .02f * Sin(u * 5))));
                float rr = pr, gg = pg, bb = pb;
                if (y > .82f)
                {
                    rr = dark ? .9f : .08f; gg = dark ? .75f : .08f; bb = dark ? .2f : .1f;
                    if (y < .94f && u > .1f && u < .9f && H((int)(u * 11), v, s) > .35f) { rr = pr; gg = pg; bb = pb; }
                }
                else if (y > .38f && y < .78f)
                {
                    float d = Sqrt((u - .5f) * (u - .5f) + (y - .58f) * (y - .58f) * .6f);
                    bool ring = d < .27f;
                    float shade = ring ? 1 - d * 2.2f : 0;
                    var f = Fills[(v + 1) % Fills.Length];
                    rr = ring ? Mix(f[0].Item1, f[1].Item1, shade) : Mix(pr, ink, .12f);
                    gg = ring ? Mix(f[0].Item2, f[1].Item2, shade) : Mix(pg, ink, .12f);
                    bb = ring ? Mix(f[0].Item3, f[1].Item3, shade) : Mix(pb, ink, .12f);
                }
                else if (y > .08f && y < .32f)
                {
                    int row = (int)((y - .08f) / .045f);
                    float within = ((y - .08f) % .045f) / .045f;
                    float len = .4f + .55f * H(row, v, s + 2);
                    if (within < .6f && u > .1f && u < .1f + len * .8f) { rr = Mix(pr, ink, .8f); gg = Mix(pg, ink, .8f); bb = Mix(pb, ink, .8f); }
                }
                // Rain-soaked grime near the bottom and a rust-brown water ring.
                float grime = Smooth(.35f, 0f, y) * Fbm(x * 10, y * 10, s + 3) * .45f;
                float ring2 = Max(0, 1 - Abs(Sqrt((u - .7f) * (u - .7f) + (y - .25f) * (y - .25f)) - .12f) / .01f) * .12f;
                float shadeAll = k * (1 - grime) * (1 - ring2);
                return (rr * shadeAll, gg * shadeAll, bb * shadeAll, 1f);
            });
        }

        // Layers of old paper: patches of two papers and the bare wall in between, ragged tears.
        static void Torn(Canvas c, int v, int s)
        {
            var top = PosterPapers[(v * 2 + 1) % PosterPapers.Length];
            var low = PosterPapers[(v * 2 + 3) % PosterPapers.Length];
            c.Base(low.Item1, low.Item2, low.Item3);
            c.Each((x, y) =>
            {
                float u = x / c.Aspect;
                float n1 = Fbm(x * 3.2f + v * 5, y * 3.2f, s) + .12f * (y - .5f), n2 = Fbm(x * 3f + 11, y * 3f + v, s + 5);
                // Vertical strip tears: paper peels in strips from the bottom.
                float strip = N(u * 9, y * .7f, s + 8);
                bool upper = n1 + (strip - .5f) * .35f > .5f;
                bool lower = n2 > .46f;
                if (!upper && !lower) return (0, 0, 0, 0);
                var p = upper ? top : low;
                float k = .88f + .2f * Fbm(x * 9, y * 9, s + 2);
                float shadow = upper && !(n1 + (strip - .5f) * .35f > .56f) ? .72f : 1f;
                // Torn white fibre edge between layers.
                float rr = p.Item1, gg = p.Item2, bb = p.Item3;
                // Torn fibre: the paper greys where it is about to give way.
                float edgeBand = upper ? 1 - Smooth(0f, .07f, n1 + (strip - .5f) * .35f - .5f) : 1 - Smooth(0f, .05f, n2 - .46f);
                rr = Mix(rr, .92f, edgeBand * .5f); gg = Mix(gg, .9f, edgeBand * .5f); bb = Mix(bb, .85f, edgeBand * .5f);
                // Leftover ink bars from the poster underneath.
                if (!upper && H((int)(y * 16), v, s + 9) > .55f && (y * 16) % 1 < .5f && u > .15f && u < .85f) { rr *= .6f; gg *= .6f; bb *= .6f; }
                return (rr * k * shadow, gg * k * shadow, bb * k * shadow, 1f);
            });
        }

        // Damp, soot and salt at the foot of a wall: a mottled band that thins out upwards (blended, so no hard edge).
        static void WallStain(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            (float r, float g, float b) col = v == 2 ? (.82f, .80f, .72f) : v == 1 ? (.10f, .11f, .09f) : (.16f, .14f, .10f);
            c.Base(col.r, col.g, col.b);
            c.Each((x, y) =>
            {
                float ex = Smooth(0, .3f, x) * Smooth(0, .3f, a - x);
                float h = .45f + .4f * Fbm(x * 2.2f + v * 4, 3, s) ;
                float body = 1 - Smooth(h - .35f, h, y);
                float mottle = .35f + .9f * Fbm(x * 9, y * 9, s + 1);
                float streak = .7f + .5f * N(x * 40, y * 1.5f, s + 2);
                float al = body * ex * mottle * streak * (v == 2 ? .42f : .6f);
                return (col.r, col.g, col.b, Min(.8f, al));
            });
        }

        // Rain streaks of rust and dirt running down a wall from a ledge or a drain. y = 1 is the top.
        static void Drip(Canvas c, int v, int s)
        {
            float a = c.Aspect;
            (float r, float g, float b) col = v == 0 ? (.30f, .17f, .09f) : v == 1 ? (.11f, .11f, .10f) : (.18f, .22f, .14f);
            c.Base(col.r, col.g, col.b);
            int streaks = 3;
            c.Each((x, y) =>
            {
                float best = 0;
                for (int i = 0; i < streaks; i++)
                {
                    float sx = a * (.2f + .6f * H(i, v, s) + .03f * Sin(y * 12 + i)), w = a * (.04f + .05f * H(i, 3, s));
                    float len = .5f + .5f * H(i, 4, s);
                    float prof = Exp(-(x - sx) * (x - sx) / (w * w));
                    float fade = Smooth(1 - len, 1 - len + .3f, y) * (1 - Smooth(.97f, 1f, y) * .3f);
                    best = Max(best, prof * fade * (.55f + .5f * N(x * 30, y * 6, s + i)));
                }
                return (col.r, col.g, col.b, Min(.65f, best * .7f));
            });
        }

        // Stuck-on stickers: bold geometric abstractions on white, one corner lifted.
        static void Sticker(Canvas c, int v, int s)
        {
            var f0 = Fills[(v + 2) % Fills.Length][0]; var f1 = Fills[(v + 5) % Fills.Length][0];
            c.Base(.95f, .95f, .93f);
            c.Each((x, y) =>
            {
                float dx = Abs(x - .5f), dy = Abs(y - .5f);
                bool round = v == 1;
                float shape = round ? Sqrt(dx * dx + dy * dy) : Max(dx, dy);
                if (shape > .46f) return (0, 0, 0, 0);
                float k = 1;
                if (shape > .41f) return (.96f, .96f, .95f, 1);
                float stripes = Sin((x + y) * (14 + 6 * v) + H(v, 2, s) * 6);
                float inner = Sqrt((x - .5f) * (x - .5f) + (y - .5f) * (y - .5f));
                bool disc = inner < .17f;
                var col = disc ? f1 : stripes > 0 ? f0 : (.97f, .97f, .96f);
                // Peeled corner at top right.
                if (x + y > 1.62f) k = .78f;
                return (col.Item1 * k, col.Item2 * k, col.Item3 * k, 1f);
            });
        }
    }
}
