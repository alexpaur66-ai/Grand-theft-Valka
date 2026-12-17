// Rain on the GT windscreen and the crossover's seat-view pane.
// Original math for Prague Drive. No textures, keywords, loops or render
// targets. Target: shader model 3.5, the same as PragueSurface.shader.
//
// Coordinates follow WiperDrive.cs: X runs across the coupe, S up the rake,
// both in metres in the cabin frame. The baked lens grid in
// Tools/Cabin/bake.py lies exactly on WiperDrive.Pane, so the pane
// coordinates are recovered from the object-space position.
//
// GtCabin applies a property block to the lens renderer only. Both
// UnityPerMaterial vectors default to zero for the rest of the city.
// Tools/RainGlass and its tests read their constants from this include.
//
// Uniforms, set once per frame from the cabin (see README.md):
//   _PragueRainGlass = (rain 0..1, airspeed m/s, drive time s,
//                       creep distance m, integrated on the CPU and wrapped
//                       to RG_CREEP_WRAP)
//   _PragueRainWipe  = (current stroke start s, previous stroke start s,
//                       stroke length s, crossover pane flag).
//                       Use -1000 when no stroke yet. The crossover mask
//                       stores (x, s) metres directly in its mesh UV0.
// rain == 0 returns the input untouched, so dry days and nights are
// bit-identical to the current glass.

#ifndef PRAGUE_RAIN_GLASS
#define PRAGUE_RAIN_GLASS

// Windscreen profile, from WiperDrive.Pane and Tools/Cabin/bake.py.
static const float RG_PANE_Y0 = .801, RG_PANE_YV = .507, RG_PANE_YU = .008;
static const float RG_PANE_Z0 = .985, RG_PANE_ZV = .671, RG_PANE_ZU = .080;
static const float RG_HALF0 = .785, RG_HALFV = .149;
static const float RG_S_V = .841005, RG_S_UU = .059006, RG_S_UUV = .063828;
static const float RG_GATE = .006;          // metres off the glass still treated as windscreen
// Blade geometry, from WiperDrive.cs.
static const float RG_HEIGHT = .082, RG_DRIVER = -.107, RG_PASSENGER = .540;
static const float RG_INNER = .108, RG_OUTER = .572;
static const float RG_LIMIT_DRIVER = 1.8325957, RG_LIMIT_PASSENGER = 1.5707963; // 105° and 90°
// Crossover linkage arc from Tools/PlayerCar/WetCabin/layout.json.
static const float RG_CROSS_HEIGHT = .045, RG_CROSS_DRIVER = -.050, RG_CROSS_PASSENGER = .575;
static const float RG_CROSS_INNER = .070, RG_CROSS_OUTER = .590;
static const float RG_CROSS_LIMIT_DRIVER = 1.9198622, RG_CROSS_LIMIT_PASSENGER = 1.5707963;
// Saloon linkage arc from Tools/PlayerSaloon/WetScreen/layout.json (_PragueRainWipe.w == 2).
static const float RG_SALOON_HEIGHT = 0.045, RG_SALOON_DRIVER = -0.075, RG_SALOON_PASSENGER = 0.6;
static const float RG_SALOON_INNER = 0.12, RG_SALOON_OUTER = 0.64;
static const float RG_SALOON_LIMIT_DRIVER = 1.9198622, RG_SALOON_LIMIT_PASSENGER = 1.5707963;
// Droplets: one candidate per cell, drop kept inside its cell.
static const float RG_CELL = .012;          // metres
static const float RG_RADIUS_MIN = .0008, RG_RADIUS_RANGE = .0021;  // as WindscreenWater.cs
static const float RG_DELAY_MIN = .12, RG_DELAY_RANGE = 2.6;        // seconds after a pass, as WindscreenWater.cs
static const float RG_LIFE_MIN = 1.3, RG_LIFE_RANGE = 3.5;          // seconds, as WindscreenWater.cs
static const float RG_CREEP_START = 8, RG_CREEP_RATE = .0022;      // m/s airspeed; metres per second per m/s (assumed)
// Hash rows repeat every RG_CREEP_ROWS cells, so wrapping the creep distance
// by RG_CREEP_WRAP = RG_CELL * RG_CREEP_ROWS moves no drop. Taller than the pane.
static const float RG_CREEP_ROWS = 128, RG_CREEP_WRAP = 1.536;
static const float RG_CYCLE_SALTS = 64;     // drop cycles before the per-cell pattern repeats
static const float RG_FACING = .9;          // min |cos| between surface normal and the rake normal
static const float RG_RAKE_NY = .797855, RG_RAKE_NZ = .60285;      // pane normal at its centre
// Thin runoff: a few rivulets down the rake when slow.
static const float RG_RUN_PITCH = .043, RG_RUN_WIDTH = .0011, RG_RUN_SPEED = .035, RG_RUN_SLOW = 3;
static const float RG_RUN_LENGTH = .22, RG_RUN_TOP = .80, RG_RUN_CYCLE = 30;   // metres, metres, seconds
// Damp trailing wipe.
static const float RG_FILM_DECAY = .45;     // seconds (assumed)
static const float RG_NEVER = 1000;

struct RainGlassSample
{
    half drop;    // 0..1 droplet coverage
    half rim;     // 0..1 lower bright rim of a droplet
    half runoff;  // 0..1 rivulet coverage
    half film;    // 0..1 damp film just behind a blade
};

// Pane coordinates (x, s) and distance off the glass from a cabin-frame point.
float3 RainGlassPane(float3 p)
{
    float v = (p.y - RG_PANE_Y0) / RG_PANE_YV;
    float side = p.x / (RG_HALF0 - RG_HALFV * v);
    v = (p.y - RG_PANE_Y0 + RG_PANE_YU * side * side) / RG_PANE_YV;
    side = p.x / (RG_HALF0 - RG_HALFV * v);
    v = (p.y - RG_PANE_Y0 + RG_PANE_YU * side * side) / RG_PANE_YV;
    side = p.x / (RG_HALF0 - RG_HALFV * v);
    float z = RG_PANE_Z0 - RG_PANE_ZV * v - RG_PANE_ZU * side * side * (1 - v);
    float s = RG_S_V * v + side * side * (RG_S_UU - RG_S_UUV * v);
    float off = (abs(side) <= 1.001 && v >= -.001 && v <= 1.001) ? abs(p.z - z) : RG_NEVER;
    return float3(p.x, s, off);
}

// Fraction of the blade's travel at which it reaches (x, s); 2 if never.
float RainGlassContact(float pivot, float limit, float2 q, float height, float inner, float outer)
{
    float across = pivot - q.x, up = q.y - height;
    float r2 = across * across + up * up;
    bool inside = up >= 0 && r2 >= inner * inner && r2 <= outer * outer;
    return inside ? atan2(up, across) / limit : 2;
}

// Seconds since a blade last crossed fraction c, given two stroke starts.
float RainGlassAge(float c, float now, float start, float previous, float stroke)
{
    if (c > 1) return RG_NEVER;
    // Sweep = .5 - .5 cos(2 pi t / T) crosses c at t1 going up and T - t1 coming back.
    float t1 = stroke * acos(1 - 2 * c) * .15915494;
    float best = -RG_NEVER;
    float a = start + t1, b = start + stroke - t1;
    float d = previous + t1, e = previous + stroke - t1;
    // The absent-stroke sentinel must be tested before adding the crossing
    // time. Otherwise it can masquerade as a wipe near startup.
    if (previous > -RG_NEVER)
    {
        best = d <= now ? max(best, d) : best;
        best = e <= now ? max(best, e) : best;
    }
    if (start > -RG_NEVER)
    {
        best = a <= now ? max(best, a) : best;
        best = b <= now ? max(best, b) : best;
    }
    return min(now - best, RG_NEVER);
}

// Deterministic per-cell values from irrational multipliers and a quadratic scramble.
float RainGlassHash(float2 cell, float salt)
{
    float a = frac(dot(cell, float2(.7548777, .5698403)) + salt * .6180340);
    return frac(a * (a * 211.37 + 47.13));
}

RainGlassSample RainGlassEvaluate(float3 pane, bool crossover, bool saloon)
{
    RainGlassSample o = (RainGlassSample)0;
    float rain = _PragueRainGlass.x;
    if (rain <= 0 || pane.z > RG_GATE) return o;
    float2 q = pane.xy;
    float now = _PragueRainGlass.z, speed = _PragueRainGlass.y;
    float height = saloon ? RG_SALOON_HEIGHT : crossover ? RG_CROSS_HEIGHT : RG_HEIGHT;
    float inner = saloon ? RG_SALOON_INNER : crossover ? RG_CROSS_INNER : RG_INNER;
    float outer = saloon ? RG_SALOON_OUTER : crossover ? RG_CROSS_OUTER : RG_OUTER;
    float driver = saloon ? RG_SALOON_DRIVER : crossover ? RG_CROSS_DRIVER : RG_DRIVER;
    float passenger = saloon ? RG_SALOON_PASSENGER : crossover ? RG_CROSS_PASSENGER : RG_PASSENGER;
    float driverLimit = saloon ? RG_SALOON_LIMIT_DRIVER : crossover ? RG_CROSS_LIMIT_DRIVER : RG_LIMIT_DRIVER;
    float passengerLimit = saloon ? RG_SALOON_LIMIT_PASSENGER : crossover ? RG_CROSS_LIMIT_PASSENGER : RG_LIMIT_PASSENGER;
    float ageD = RainGlassAge(RainGlassContact(driver, driverLimit, q, height, inner, outer), now,
                              _PragueRainWipe.x, _PragueRainWipe.y, _PragueRainWipe.z);
    float ageP = RainGlassAge(RainGlassContact(passenger, passengerLimit, q, height, inner, outer), now,
                              _PragueRainWipe.x, _PragueRainWipe.y, _PragueRainWipe.z);
    float age = min(ageD, ageP);
    bool swept = age < RG_NEVER;
    // Wipe epoch keeps each new set of drops different from the last.
    float epoch = swept ? fmod(floor((now - age) * 4), 997) : 0;
    // Drop clock: time since the last pass, or drive time on glass that no
    // blade reaches, so drops there keep forming and fading.
    float clock = swept ? age : now;

    // Moving droplets creep up the rake above a threshold airspeed. The
    // distance is integrated on the CPU, so a change of speed never jumps.
    float creep = _PragueRainGlass.w;
    float2 m = float2(q.x, q.y - creep) / RG_CELL;
    float2 cell = floor(m);
    float2 f = m - cell;
    cell.y -= RG_CREEP_ROWS * floor(cell.y / RG_CREEP_ROWS);
    float h1 = RainGlassHash(cell, epoch + 1.5);
    float h2 = RainGlassHash(cell, epoch + 2.5);
    float life = RG_LIFE_MIN + RG_LIFE_RANGE * h1;
    float delay = RG_DELAY_MIN + RG_DELAY_RANGE * h2 * h2 * (1.6 - .6 * rain);
    float local = clock - delay;
    float cycles = local / life;
    float phase = local >= 0 ? frac(cycles) : -1;
    // Each new drop in a cell gets its own size and presence.
    float turn = 4 * fmod(max(0, floor(cycles)), RG_CYCLE_SALTS);
    float h0 = RainGlassHash(cell, epoch + turn);
    float h3 = RainGlassHash(cell, epoch + 3.5 + turn);
    float radius = RG_RADIUS_MIN + RG_RADIUS_RANGE * h0 * h0;
    float present = (phase >= 0 && h3 < .12 + .33 * rain) ? 1 : 0;
    float2 centre = .5 + (float2(h1, h2) - .5) * (1 - 2 * (radius / RG_CELL + .02));
    float2 d = (f - centre) * RG_CELL / radius;
    float r2 = dot(d, d);
    float rise = saturate(phase * life * 18), fade = saturate((1 - phase) * life * 4);
    float level = present * rise * fade * rain;
    o.drop = (half)(saturate(1 - r2) * level);
    o.rim = (half)(saturate(1 - r2) * saturate(-d.y - .45) * 2 * level);

    // Runoff: thin rivulets down the rake when the car is slow.
    float column = floor(q.x / RG_RUN_PITCH);
    float hr = RainGlassHash(float2(column, 7), epoch);
    float cx = (column + .25 + .5 * hr) * RG_RUN_PITCH + .002 * sin(q.y * 61 + hr * 6.283);
    // Unswept glass has no wipe age, so its rivulets cycle on drive time.
    float runAge = age >= RG_NEVER ? now + hr * RG_RUN_CYCLE : max(0, age - .6 - 2 * hr);
    float head = RG_RUN_TOP - RG_RUN_SPEED * fmod(runAge, RG_RUN_CYCLE);
    float wide = saturate(1 - abs(q.x - cx) / RG_RUN_WIDTH);
    float slow = saturate((RG_RUN_SLOW - speed) / RG_RUN_SLOW);
    float along = (q.y > head && q.y < head + RG_RUN_LENGTH) ? 1 : 0;
    o.runoff = (half)(wide * along * (hr > .6 ? 1 : 0) * slow * saturate(rain * 2 - .6));

    // Damp trailing wipe: a thin film right behind each pass.
    o.film = (half)(exp(-age / RG_FILM_DECAY) * rain);
    return o;
}

// True for a surface facing along the windscreen rake (either side).
bool RainGlassFacing(float3 objectNormal)
{
    float3 n = normalize(objectNormal);
    return abs(n.y * RG_RAKE_NY + n.z * RG_RAKE_NZ) >= RG_FACING;
}

// Splice into the glass branch of PragueSurface (_Mode == 2) just before its
// return. Leaves window and alpha untouched when rain is zero.
void RainGlassApply(inout half3 window, inout half alpha, half3 env, float3 objectPosition,
                    float3 objectNormal, float2 wetCoordinates)
{
    if (_PragueRainGlass.x <= 0) return;
    bool crossover = _PragueRainWipe.w > .5;   // the saloon pane (2) also carries (x, s) in UV0
    bool saloon = _PragueRainWipe.w > 1.5;
    float3 pane = float3(wetCoordinates, 0);
    UNITY_BRANCH if (!crossover)
    {
        if (!RainGlassFacing(objectNormal)) return;
        pane = RainGlassPane(objectPosition);
    }
    RainGlassSample r = RainGlassEvaluate(pane, crossover, saloon);
    half3 body = half3(.094, .129, .169), bright = half3(.898, .957, .980);  // WindscreenWater colours
    half water = max(r.drop, r.runoff);
    window = lerp(window, body + env * .35, water * .55);
    window += bright * r.rim * .45;
    window = lerp(window, env * half3(.68, .86, 1), r.film * .18);
    alpha = saturate(alpha + water * .30 + r.film * .04);
}

#endif
