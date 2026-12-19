// The flat packs are a single static draw each. Blender computes local
// visibility, the solid angle of the open windows, pendant lighting and
// reading light independently. Switches mix these values while walking.
float FlatHash(float2 c)
{
    float3 q = frac(c.xyx * float3(.1031, .1030, .0973));
    q += dot(q, q.yzx + 33.33);
    return frac((q.x + q.y) * q.z);
}

float RoomNoise(float2 p)
{
    float2 c = floor(p);
    float2 f = frac(p);
    f = f * f * (3 - 2 * f);
    float x = lerp(FlatHash(c), FlatHash(c + float2(1, 0)), f.x);
    float y = lerp(FlatHash(c + float2(0, 1)), FlatHash(c + 1), f.x);
    return lerp(x, y, f.y);
}

half Timber(float2 grain, float seed, float pixel)
{
    float2 p = grain + float2(3.55, .91) * seed;
    float warp = RoomNoise(p * float2(2.2, 18));
    float bands = sin(p.y * 530 + 6.4 * warp + 1.8 * sin(18 * p.x + 113 * p.y));
    return .94 + .13 * warp + .048 * bands * (1 - smoothstep(.001, .007, pixel));
}

half Boards(float2 p, bool herringbone, float pixel)
{
    if (herringbone) p = float2(p.x+p.y, p.x-p.y) * .707107;
    float width = herringbone ? .107 : .153;
    float length = herringbone ? .642 : 1.83;
    float2 cell = floor(p / width);
    if (herringbone && frac((cell.x + cell.y) / 12) < .5)
    {
        p = p.yx;
        cell = cell.yx;
        p.x -= .642;
    }
    p.x += herringbone ? cell.y * width : FlatHash(cell.yy) * length;
    float2 size = float2(length, width);
    float2 local = frac(p / size) * size;
    float2 d = min(local, size-local);
    float joint = saturate((min(d.x,d.y)-.0007) / max(.0007, pixel) + .36);
    float seed = FlatHash(floor(p / size));
    return (.63 + .37 * joint) * (.79 + .38 * seed) * Timber(local, seed, pixel);
}

// The Anděl room's _BaseMap stores bulb visibility traced against its mesh.
// Each tile holds four consecutive slices. Adjacent tiles share an endpoint
// so the hardware filters XY and interpolation along Z uses the same sample.
half BedsideVisibility(float3 fromBulb, half3 n)
{
    float2 outward = _PragueRoomLampZone.xy;
    // Lift the receiver off the furniture so nearby interior voxels do not
    // dim the lit face. The separate lamp draw binds white and stays clear.
    float3 ray = fromBulb + .035 * n;
    float3 local = float3(dot(ray.xz, float2(-outward.y, outward.x)), ray.y, -dot(ray.xz, outward));
    float3 voxel = saturate((local + float3(2.08, 1.44, 3.445)) / float3(4.55, 3.31, 3.67))
                 * float3(111, 79, 63);
    voxel.z = min(voxel.z, 62.9999);
    float slice = floor(voxel.z);
    float group = floor(slice / 3);
    float row = floor(group / 7);
    float2 pixel = voxel.xy + .5 + float2(group - 7 * row, row) * float2(112, 80);
    half4 visibility = SAMPLE_TEXTURE2D_LOD(_BaseMap, sampler_BaseMap, pixel / float2(784, 240), 0);
    int channel = (int)(slice - 3 * group);
    return lerp(visibility[channel], visibility[channel + 1], voxel.z - slice);
}

// The bedside shade keeps the original diffuse falloff and open cone.
half2 BedsideLamp(float3 p, half3 n)
{
    float3 d = _PragueRoomLamp.xyz - p;
    float d2 = dot(d, d);
    float r = sqrt(max(d2, 1e-8));
    float3 l = d / r;
    half open = max(smoothstep(.466, .586, l.y), smoothstep(.71, .83, -l.y));
    float depth = _PragueRoomLampZone.z - dot(p.xz, _PragueRoomLampZone.xy);
    // Fade within the actual 16 cm bedroom partition and 13.7 cm hall
    // wall. The left face of the hall is 2.325 m right of the bulb.
    float lateral = dot(-d.xz, float2(-_PragueRoomLampZone.y, _PragueRoomLampZone.x));
    half zone = smoothstep(.01, .14, depth - _PragueRoomLampZone.w)
              * (1 - smoothstep(2.33, 2.45, lateral)) * (1 - smoothstep(2.9, 3.6, r));
    half light = saturate(dot(n, l)) * (.22 + .78 * open) * .7225 / (.7225 + d2);
    UNITY_BRANCH if (light * zone > 0)
        light *= BedsideVisibility(-d, n);
    return half2(light * zone, zone);
}

half4 RoomSurface(SurfaceDataPD input)
{
    float3 p = input.positionWS;
    float2 front = _PragueRoomFront.xy;
    float3 q = float3(dot(p.xz, float2(-front.y, front.x)), p.y, -dot(p.xz, front));
    half3 n = SafeNormalize(input.normalWS);
    half3 v = GetWorldSpaceNormalizeViewDir(p);
    half3 paint = input.color.rgb;
    int kind = (int)round(input.color.a * 255);
    // One exit point: FXC flags an early return inside a dynamic
    // branch as a potentially uninitialized result.
    half4 color = 0;
    if (kind == 15)
    {
        half3 printColor = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, saturate(input.uv)).rgb;
        if (any(abs(input.uv - .5) > .5)) printColor = half3(.88, .81, .67);
        // A print on paper catches the ceiling light. It never glows like
        // a screen, and keeps a faint neutral white border in shade.
        half daylight = _PragueWeather == 0 ? .50 : _PragueWeather == 1 ? .35 :
                         _PragueWeather == BlueHour ? .13 : .055;
        half3 illuminant = daylight + half3(.61,.50,.39) * _PragueRoomLight.x;
        color = half4((printColor * .97 + .018) * illuminant, 1);
    }
    else
    {
        float2 pattern = abs(n.y) > .67 ? q.xz :
            (abs(dot(n.xz, front)) > .52 ? q.xy : q.zy);
        float pixel = max(.0001, max(length(ddx(pattern)), length(ddy(pattern))));
        half fibre = 1 - smoothstep(.0008, .006, pixel);
        half pebble = RoomNoise(pattern * 125) - .5;
        if (kind == 8 || kind == 9)
            paint *= Boards(pattern, kind == 9, pixel);
        else if (kind == 1)
            paint *= Timber(pattern, .275, pixel);
        else if (kind == 3 || kind == 12)
        {
            float2 weft = sin(pattern * 1360);
            paint *= 1 + .21 * pebble * fibre + .096 * weft.x * weft.y * fibre;
            if (kind == 12)
                paint *= .88 + .21 * smoothstep(.32, .4, abs(frac(pattern.x * 5) - .5));
        }
        else if (kind == 10)
            paint *= .97 + .046 * RoomNoise(pattern * 5) + .14 * pebble * fibre;
        else if (kind == 11)
        {
            float2 edge = abs(frac(pattern * 5) - .5);
            paint *= .92 + .16 * FlatHash(floor(pattern * 5));
            paint *= 1 - .41 * smoothstep(.49 - 5*pixel, .49 + 5*pixel, max(edge.x,edge.y));
        }

        else if (kind == 16)
        {
            float2 lp = input.uv;
            float radius = length(lp);
            // Groove highlights stay in the window light. The screen-printed
            // centre label and the small paper streak rotate with the platter.
            float s, c;
            sincos(_PragueRoomLight.w, s, c);
            float2 label = float2(lp.x*c - lp.y*s, lp.x*s + lp.y*c);
            float groove = sin(radius * 2870) * (1 - smoothstep(.00045, .0015, pixel));
            float highlight = pow(saturate(1 - abs(lp.x+.31*lp.y)/max(.01, radius)), 5);
            paint = (.022 + .006 * groove + .084 * highlight) * half3(.88, .91, 1);
            if (radius < .044)
            {
                paint = half3(.43, .055, .022);
                if (radius > .038 || (abs(label.x) < .024 && abs(label.y-.017) < .004))
                    paint = half3(.88, .62, .28);
                if (label.y < -.009 && abs(label.x) < .018 && label.y > -.025)
                    paint *= .74 + .26 * sin(label.y * 1150);
            }
        }

        half4 light = input.transfer;
        half ceiling = _PragueRoomLight.x;
        half reading = _PragueRoomLight.y;
        half bedside = _PragueRoomLamp.w;
        half2 bedLight = bedside > 0 ? BedsideLamp(p, n) : half2(0, 0);
        half3 daylight = half3(3.3, 3.27, 3.15);
        half3 bounce = half3(.43, .397, .358);
        if (_PragueWeather == Overcast)
        {
            daylight = half3(1.71, 1.94, 2.37);
            bounce = half3(.265, .292, .342);
        }
        if (_PragueWeather == BlueHour)
        {
            daylight = half3(.33, .54, .96);
            bounce = half3(.069, .092, .15);
        }
        if (_PragueWeather == Night)
        {
            daylight = half3(.102, .16, .312);
            bounce = half3(.022, .032, .074);
        }
        half3 tungsten = half3(1, .697, .399);
        half3 fill = bounce + tungsten * (.155 * ceiling + .043 * reading + .03 * bedLight.y);
        half ao = light.r * (.68 + .32 * light.r);
        half3 incident = daylight * light.g
            + tungsten * (1.84 * ceiling * light.b)
            + half3(1, .56, .215) * (1.58 * (reading * light.a + bedLight.x));
        half3 rgb = paint * (fill * (.075 + .925 * ao) + incident * (.56 + .44 * ao));
        half edge = Pow4(1 - saturate(dot(n,v)));
        if (kind == 2 || kind == 4 || kind == 6 || kind == 8 || kind == 9)
        {
            half surface = kind == 2 ? .54 : kind == 6 ? .73 : kind == 4 ? .175 : .062;
            half3 ray = reflect(-v, n);
            half window = Pow4(Pow4(saturate(dot(ray.xz, front) + .09 * ray.y)));
            rgb += surface * ao * ((.14 + .47 * edge) * (incident + fill)
                + daylight * (.3 * window * (.36 + .64 * edge)));
        }
        if (kind == 3) rgb += paint * edge * fill * .19;
        if (kind == 7 || kind == 13 || kind == 17)
        {
            half on = kind == 7 ? ceiling : kind == 17 ? bedside : reading;
            rgb += paint * tungsten * (2.27 * on);
            color = half4(Expose(rgb) + paint * tungsten * (.56 * on), 1);
        }
        else
        {
            if (kind == 14) rgb += paint * _PragueRoomLight.z;
            color = half4(Expose(rgb), 1);
        }
    }
    return color;
}
