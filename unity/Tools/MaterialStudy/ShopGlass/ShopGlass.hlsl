// Shop glass for one Anděl storefront (Tools/MaterialStudy/ShopGlass).
// Original code. The bakery bay on Zlatý Anděl's Plzeňská front
// (andel-bays.json edge 32, U 0.167–6.500, glass plane 2.0 m behind the
// mapped footprint) is treated as a thin clear pane:
//   * two-interface Fresnel: Schlick with F0 0.04 (IOR 1.5), then the
//     thin-slab sum 2r / (1 + r); transmission (1 - R) times a small body
//     absorption along the refracted path;
//   * a dark glazing gasket 8 mm wide beside every frame bar, faded by
//     pixel footprint so it thins out instead of shimmering;
//   * faint vertical streaks within 16 cm of each vertical bar, densest
//     near the floor, made from a hash of the position (no texture).
// Everything else the glass shader draws is returned unchanged. The blend
// stays SrcAlpha / OneMinusSrcAlpha, so colour is divided by alpha.
// Frame positions come from the baked Andel.bytes "Shop aluminium" and
// "Shop painted steel" batches. Gasket width, streak strength and the
// absorption are design values, not measurements.

static const float2 ShopGlassOrigin = float2(-4.4696, -16.9030); // u 0 at the left jamb centre (world xz)
static const float2 ShopGlassAlong = float2(-0.986089, -0.166217); // left → right seen from the street
static const float2 ShopGlassOut = float2(-0.166217, 0.986089);    // glass normal, towards the street
static const float ShopGlassLength = 6.333;
static const float ShopGlassJambs[6] = { 0.0, 0.25, 2.277, 3.629, 4.981, 6.333 };
static const float ShopGlassBar = 0.03;     // half width of each aluminium bar
static const float ShopGlassDoor0 = 0.25, ShopGlassDoor1 = 2.277;
static const float ShopGlassKick = 0.48;    // top of the painted kick plate
static const float ShopGlassHeader = 2.67;  // underside of the door header
static const float ShopGlassTransom0 = 2.77, ShopGlassTransom1 = 2.85;
static const float ShopGlassHead = 4.29;    // underside of the head rail
static const float ShopGlassGasket = 0.008;
static const float ShopGlassStreak = 0.16;

float ShopGlassHash(float x)
{
    return frac(sin(x * 12.9898) * 43758.5453);
}

// Returns 1 inside the storefront's glass plane, 0 elsewhere.
float ShopGlassInside(float3 pos)
{
    float2 q = pos.xz - ShopGlassOrigin;
    float u = dot(q, ShopGlassAlong), d = dot(q, ShopGlassOut);
    return (abs(d) < 0.03 && u > 0 && u < ShopGlassLength &&
            pos.y > 0.15 && pos.y < 4.40) ? 1 : 0;
}

// window, alpha: the glass shader's colour and alpha for this pixel.
// env: street reflection; glint: the shader's capped sun highlight.
void ShopGlassApply(inout half3 window, inout half alpha, half3 env, half3 glint,
                    float3 pos, half3 n, half3 v, float weather)
{
    // Derivatives before any position-dependent branch.
    float foot = max(length(fwidth(pos)), 1e-4);
    UNITY_BRANCH if (ShopGlassInside(pos) < 0.5) return;

    float u = dot(pos.xz - ShopGlassOrigin, ShopGlassAlong);
    float y = pos.y;

    // Distance to the nearest bar face (vertical and horizontal frame).
    float jamb = 1e3;
    [unroll] for (int i = 0; i < 6; i++)
        jamb = min(jamb, abs(u - ShopGlassJambs[i]) - ShopGlassBar);
    bool door = u > ShopGlassDoor0 && u < ShopGlassDoor1;
    float rail = min(abs(y - ShopGlassHead), door ? abs(y - ShopGlassHeader) : abs(y - ShopGlassKick));
    rail = min(rail, max(ShopGlassTransom0 - y, y - ShopGlassTransom1));
    float edge = max(min(jamb, rail), 0);

    // Gasket line with box-filtered coverage.
    float gasket = saturate((ShopGlassGasket - edge) / foot + 0.5) * saturate(2 * ShopGlassGasket / foot);

    // Streaks: 5.5 mm columns, one in three marked, stronger low down.
    float column = floor(u * 180);
    float mark = step(0.66, ShopGlassHash(column)) * (0.5 + 0.5 * ShopGlassHash(column + 17.0));
    mark = lerp(mark, 0.17, saturate(foot / 0.0055));
    float near = 1 - smoothstep(0, ShopGlassStreak, max(jamb, 0));
    float low = 0.35 + 0.65 * (1 - saturate((y - 0.5) / 2.4));
    float streak = mark * near * low * (weather == 1 ? 1.6 : 1.0);

    // Thin clear pane.
    half c = saturate(abs(dot(n, v)));
    half r = 0.04 + 0.96 * pow(1 - c, 5);
    half mirror = 2 * r / (1 + r);
    half cosT = sqrt(1 - (1 - c * c) / 2.25);
    half3 body = pow(half3(0.972, 0.984, 0.978), (1 / max(cosT, 0.2)).xxx);
    half3 through = (1 - mirror) * body * (1 - 0.06 * streak);

    half haze = 0.022 * streak;
    // The sun highlight keeps today's head-on weight (alpha 0.276).
    half3 light = mirror * env + 0.276 * glint + haze * (env + 0.5 * glint);
    half3 rubber = half3(0.018, 0.019, 0.02) * (env + glint);

    half open = 1 - gasket;
    half3 transmit = through * open;
    half a = saturate(1 - dot(transmit, half3(0.2126, 0.7152, 0.0722)));
    half3 premultiplied = light * open + rubber * gasket;
    alpha = max(a, 1e-3);
    window = premultiplied / alpha;
}
