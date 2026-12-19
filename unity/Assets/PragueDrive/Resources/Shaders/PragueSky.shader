Shader "Prague Drive/Sky"
{
    Properties
    {
        _Zenith("Upper sky", Color) = (0.25, 0.48, 0.70, 1)
        _Horizon("Horizon haze", Color) = (0.91, 0.78, 0.62, 1)
        _CloudCoverage("Cloud coverage", Range(0, 1)) = 0.43
        _SunStrength("Sun strength", Range(0, 2)) = 1
        [NoScaleOffset] _ValleyAtlas("East bank", 2D) = "black" {}
        _Exposure("Exposure", Range(0.1, 2)) = 1
    }

    SubShader
    {
        Tags { "Queue"="Background" "RenderType"="Background" "PreviewType"="Skybox" "RenderPipeline"="UniversalPipeline" }
        Cull Off
        ZWrite Off
        ZTest LEqual

        Pass
        {
            Name "Late afternoon"
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex SkyVertex
            #pragma fragment SkyFragment
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Zenith, _Horizon;
                float _CloudCoverage, _SunStrength, _Exposure;
            CBUFFER_END

            float _PragueWeather;

            bool ValleyEvening()
            {
                // BlueHour and Night in PragueAtmosphere.Look.
                return _PragueWeather == 2 || _PragueWeather == 3;
            }

            TEXTURE2D(_ValleyAtlas);
            SAMPLER(sampler_ValleyAtlas);

            // Atlas coordinates address texel centres, from the top left of
            // the PNG. The importer keeps the channels linear, without mips.
            float4 Valley(float col, float row)
            {
                return SAMPLE_TEXTURE2D_LOD(_ValleyAtlas, sampler_ValleyAtlas,
                                            float2((col+.5)/4096, 1-(row+.5)/512), 0);
            }

            // Adjacent radar posts in RG. Interpolate after sampling so
            // devices that round filtered UNORM8 cannot snap by a metre.
            float BankSlope(uint column, float east, float3 eye, float3 ray)
            {
                float t = (east-eye.x)/ray.x;
                float z = eye.z + t*ray.z;
                float row = clamp((.927994-z/111230.0)*1200.0-1015.0, 0, 171);
                float2 pair = Valley(floor(row), float(column)).rg * 255 - 67.6539727;
                float y = lerp(pair.x, pair.y, frac(row));
                return (y-eye.y)/t;
            }

            // Match the far edge of PragueSurface.Atmosphere. The distant
            // section planes stay fixed as the driver changes height and street.
            half3 ValleyHaze(float3 ray, float3 sun)
            {
                half facing = Pow4(saturate(dot(ray, sun)));
                half3 c = lerp(half3(.68, .84, .98), half3(1.28, 1.04, .70), facing);
                if (_PragueWeather > 0)
                {
                    c = unity_FogColor.rgb;
                    if (_PragueWeather == 2)
                        c += half3(.198, .043, .016) * Pow4(saturate(-ray.x));
                }
                half luma = dot(c, half3(.2126, .7152, .0722));
                c = lerp(c, luma.xxx, .052);
                half3 response = (c * (1.41*c + .046)) / (c * (1.33*c + .49) + .080);
                return saturate(response + half3(.0032, .0043, .006) * (1-saturate(luma)));
            }

            // Orthogonal half-axes in XZ give each slab its apparent width
            // at this bearing. Project in metres on its east-facing plane.
            float2 Slab(float3 eye, float2 slope, float pixel, float panelContrast,
                        float4 bounds, float4 axes, float4 finish)
            {
                float t = bounds.x - eye.x;
                float2 yz = eye.yz + slope*t;
                float2 extent = axes.yw - slope.y*axes.xz;
                float offset = yz.y - bounds.y;
                float side = abs(extent.x) + abs(extent.y) - abs(offset);
                float span = pixel*t;
                float vertical = min(yz.x-bounds.z + .55*span, bounds.w-yz.x);
                float inverseSpan = rcp(span);
                float coverage = saturate(.5 + min(side, vertical)*inverseSpan);
                float corner = -dot(sign(axes.xz), extent);
                float face = saturate(.5 + .5*(offset-corner)*inverseSpan);
                // Shade each facade around its projected corner. Filter the
                // repeating mullions and spandrels as they become unresolved.
                float panel = abs(frac(dot(float2(offset-corner, yz.x), finish.zw))-.5);
                float frame = saturate(6*panel-1.86);
                float shade = lerp(finish.x, finish.y, face) + panelContrast*frame;
                return coverage*float2(1, shade);
            }

            // Composite a nearer facade across a farther one while retaining
            // the same envelope as the union of their projected footprints.
            float2 SkylineOver(float2 front, float2 back)
            {
                float extra = max(0, back.x-front.x);
                return float2(max(front.x, back.x), front.y + extra*back.y/max(.001, back.x));
            }

            float2 PankracLayers(float2 cityTower, float2 cityEmpiria, float2 pankracV, float2 panorama)
            {
                float2 background = SkylineOver(panorama, cityEmpiria);
                return SkylineOver(pankracV, SkylineOver(cityTower, background));
            }

            float2 EasternSkyline(float3 eye, float2 slope, float pixel, bool showPankrac)
            {
                // Side and front reflectance, followed by the horizontal
                // and vertical frequency of the facade divisions per metre.
                const float4 cityTowerFinish = float4(.25, .66, .105, 0);
                const float4 cityEmpiriaFinish = float4(.38, .68, 0, .24);
                const float4 pankracVFinish = float4(.28, .70, .16, 0);
                const float4 panoramaFinish = float4(.35, .59, 0, .19);
                const float4 grandHotelFinish = float4(.33, .64, 0, .17);
                const float4 roofFinish = float4(.32, .72, 0, 0);
                float finishEast = showPankrac ? 2340 : 2020;
                float panelContrast = .16*saturate(2.4-.54*pixel*(finishEast-eye.x));
                // Begin eastern skyline
                // © OpenStreetMap contributors via Protomaps, ODbL 1.0. See Horizon/towers.json.
                float2 skyline = 0;
                UNITY_BRANCH if (showPankrac)
                {
                    // City Tower
                    float2 cityTower = 0;
                    cityTower = max(cityTower, Slab(eye, slope, pixel, panelContrast,
                                                   float4(2315.4, -2405.6, 43.3, 177.3),
                                                   float4(8.79, -36.05, -13.75, -3.35), cityTowerFinish));
                    cityTower = max(cityTower, Slab(eye, slope, pixel, panelContrast,
                                                   float4(2312.4, -2404.4, 177.3, 182.3),
                                                   float4(8.30, -32.09, -8.83, -2.28), roofFinish));
                    // City Empiria
                    float2 cityEmpiria = 0;
                    cityEmpiria = max(cityEmpiria, Slab(eye, slope, pixel, panelContrast,
                                                       float4(2532.7, -2419.4, 42.3, 176.3),
                                                       float4(23.72, 4.48, 2.73, -14.47), cityEmpiriaFinish));
                    cityEmpiria = max(cityEmpiria, Slab(eye, slope, pixel, panelContrast,
                                                       float4(2554.4, -2427.1, 176.3, 178.3),
                                                       float4(3.65, 0.29, 0.17, -2.14), roofFinish));
                    cityEmpiria = max(cityEmpiria, Slab(eye, slope, pixel, panelContrast,
                                                       float4(2515.4, -2434.2, 176.3, 178.3),
                                                       float4(3.57, 1.15, 0.68, -2.11), roofFinish));
                    // Pankrác V-shaped tower
                    float2 pankracV = 0;
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2282.9, -2547.3, 43.8, 103.8),
                                                 float4(14.60, 8.81, 8.48, -14.06), pankracVFinish));
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2280.9, -2548.6, 103.8, 148.8),
                                                 float4(16.60, 10.05, 8.51, -14.05), pankracVFinish));
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2277.7, -2550.5, 148.8, 178.8),
                                                 float4(19.84, 11.97, 8.48, -14.06), pankracVFinish));
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2311.6, -2525.8, 43.8, 103.8),
                                                 float4(8.49, -13.49, -12.61, -7.94), pankracVFinish));
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2318.0, -2521.8, 103.8, 148.8),
                                                 float4(8.42, -13.47, -12.81, -8.01), pankracVFinish));
                    pankracV = max(pankracV, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2327.0, -2516.1, 148.8, 178.8),
                                                 float4(8.47, -13.50, -12.69, -7.96), pankracVFinish));
                    // Panorama Hotel
                    float2 panorama = 0;
                    panorama = max(panorama, Slab(eye, slope, pixel, panelContrast,
                                                 float4(2457.1, -2536.9, 44.3, 153.3),
                                                 float4(15.40, 2.91, 2.80, -14.80), panoramaFinish));
                    skyline = PankracLayers(cityTower, cityEmpiria, pankracV, panorama);
                }
                else
                {
                    // Grand Hotel Prague Towers
                    float2 grandHotel = 0;
                    grandHotel = max(grandHotel, Slab(eye, slope, pixel, panelContrast,
                                                     float4(2008.7, -1013.4, 11.3, 116.3),
                                                     float4(0.61, -17.33, -13.52, -0.47), grandHotelFinish));
                    grandHotel = max(grandHotel, Slab(eye, slope, pixel, panelContrast,
                                                     float4(2018.7, -1041.5, 11.3, 124.3),
                                                     float4(0.67, -15.90, -7.98, -0.33), grandHotelFinish));
                    grandHotel = max(grandHotel, Slab(eye, slope, pixel, panelContrast,
                                                     float4(2032.0, -1037.8, 11.3, 121.3),
                                                     float4(0.58, -12.71, -5.48, -0.25), grandHotelFinish));
                    skyline = grandHotel;
                }
                return skyline;
                // End eastern skyline
            }

            // R, G and B carry luminance, warm tint and lit windows. The
            // alpha channel covers the silhouette. All three are premultiplied.
            half3 Terrace(half3 behind, half3 fog, float3 eye, float2 slope,
                          float east, float topRow, half contrast, bool bluff)
            {
                float2 yz = eye.yz + slope*(east-eye.x);
                float u = bluff ? (-674-yz.y)/1.5-.5 : (1180-yz.y)*.8-.5;
                float v = clamp((128-yz.x)*.8-.5, 0, 119);
                half4 c = Valley(clamp(u, 0, bluff ? 255 : 4095), topRow+v);
                half mask = bluff ? smoothstep(0, 34, u)*(1-smoothstep(222,255,u))
                                  : smoothstep(-3650, -3430, yz.y)*(1-smoothstep(650, 850, yz.y));
                half warm = c.g - .5*c.a;
                half3 paint = c.r + warm*half3(.60, .12, -.39);
                half3 pigment = fog*(.26*c.a + .74*paint);
                if (ValleyEvening())
                    pigment = fog*(.34*c.a + .38*paint) + half3(.33, .134, .042)*c.b;
                half3 tint = lerp(fog*c.a, pigment, contrast);
                return behind + mask*(tint - behind*c.a);
            }

            half3 River(half3 hill, half3 fog, float3 eye, float3 ray)
            {
                // Project the tree line on the outer shore. Refine the
                // intersection once for oblique views around the bend.
                float2 slope = ray.yz/ray.x;
                float z = eye.z + (925-eye.x)*slope.y;
                float eastX = Valley(clamp((1100-z)/50, 0, 100), 9).x*1147.5;
                z = eye.z + (eastX-eye.x)*slope.y;
                eastX = Valley(clamp((1100-z)/50, 0, 100), 9).x*1147.5;
                float2 yz = eye.yz + (eastX-eye.x)*slope;
                half4 trees = Valley(clamp((1100-yz.y)*.8, 0, 4095), 10+clamp(15-yz.x, 0, 21));
                half mask = smoothstep(-3250, -2690, yz.y)*(1-smoothstep(-1100, -660, yz.y));
                half shore = mask*smoothstep(-6.5, -4.5, yz.x);
                hill += shore*(fog*(trees.r*.67+.38*trees.a) - hill*trees.a);
                // Approximate water height, independent of gaps in radar returns.
                float t = (eye.y+6.5)/max(.001, -ray.y);
                float2 xz = eye.xz + t*ray.xz;
                float row = clamp((1100-xz.y)/50, 0, 100);
                float4 west = Valley(row, 8)*1147.5;
                float4 east = Valley(row, 9)*1147.5;
                float4 channel = min(xz.x-west, east-xz.x);
                float signedDistance = max(max(channel.x, channel.y), max(channel.z, channel.w));
                half water = smoothstep(-6, 10, signedDistance);
                half bank = smoothstep(-40, -4, signedDistance);
                half3 colour = lerp(half3(.49, .60, .58), half3(.72, .85, .97), water);
                colour *= .92 + .08*smoothstep(0, 43, signedDistance);
                mask = smoothstep(-3750, -3610, xz.y)*(1-smoothstep(950, 1100, xz.y));
                return lerp(hill, colour*fog, mask*bank*smoothstep(-.003, .005, -ray.y));
            }

            half3 EastBank(half3 sky, float3 ray, float3 sun)
            {
                float3 eye = GetCameraPositionWS();
                float rayPixel = fwidth(ray.y);
                float soft = max(.00085, .75*rayPixel);
                float ratio = ray.z / max(.36, ray.x);
                float weight = smoothstep(650, 1050, -eye.z) * smoothstep(.37, .57, ray.x)
                             * smoothstep(-1.04, -.61, ratio) * (1-smoothstep(1.4, 2.13, ratio));
                // One exit point: FXC flags an early return inside a dynamic
                // branch as a potentially uninitialized result.
                half3 color = sky;
                UNITY_BRANCH if (!(weight <= 0 || ray.y >= .14))
                {
                    float farZ = eye.z + (4974.9561-eye.x)*ratio;
                    weight *= smoothstep(-6711, -6460, farZ) * (1-smoothstep(8870, 9138, farZ));
                    half3 haze = ValleyHaze(ray, sun);
                    UNITY_BRANCH if (ray.y < -.125)
                        color = lerp(sky, haze, weight);
                    else
                    {
                        float left = max(BankSlope(0u, 1992.0395, eye, ray), BankSlope(1u, 2290.3311, eye, ray));
                        float nearBank = max(left, BankSlope(2u, 2528.9645, eye, ray));
                        float middle = max(BankSlope(3u, 2827.2561, eye, ray), BankSlope(4u, 3304.5228, eye, ray));
                        float farBank = max(BankSlope(5u, 3841.4478, eye, ray),
                                            max(BankSlope(6u, 4259.0561, eye, ray), BankSlope(7u, 4974.9561, eye, ray)));
                        float3 cover = smoothstep(-soft, soft, float3(farBank, middle, nearBank) - ray.y);
                        half visibility = _PragueWeather == 1 ? .33 : 1;
                        half veil = visibility * smoothstep(-max(.026, (eye.y+6)/760), .008, ray.y);
                        half3 tint = half3(.47, .39, .31);
                        half3 terrain = lerp(sky, haze*(1-tint*veil*.34), cover.x);
                        terrain = lerp(terrain, haze*(1-tint*veil*.66), cover.y);
                        terrain = lerp(terrain, haze*(1-tint*veil), cover.z);
                        float crest = max(farBank, max(middle, nearBank));
                        float againstSky = smoothstep(-.008, soft, ray.y-crest);
                        float cluster = eye.z + (2340-eye.x)*ratio;
                        float hotel = eye.z + (2020-eye.x)*ratio;
                        float2 slope = ray.yz/ray.x;
                        bool showPankrac = abs(cluster+2480) < 390;
                        UNITY_BRANCH if (againstSky > 0 && (showPankrac || abs(hotel+1030) < 130))
                        {
                            float2 shape = EasternSkyline(eye, slope, soft*1.5/ray.x, showPankrac);
                            half3 body = haze*half3(.24, .33, .45);
                            half skyReflection = .76 + .24*saturate(33*(ray.y-crest));
                            half3 reflection = haze*half3(.22, .24, .29) * skyReflection;
                            UNITY_BRANCH if (ValleyEvening() && shape.x > 0)
                            {
                                float finishEast = showPankrac ? 2340 : 2020;
                                float y = eye.y + (finishEast-eye.x)*slope.x;
                                float z = showPankrac ? cluster : hotel;
                                // Fixed eight by four metre office bays. Only a few
                                // groups are occupied and they fade as pixels widen.
                                float2 office = float2(z*.125, y*.25);
                                int2 cell = int2(floor(office));
                                uint room = (asuint(cell.x)*0x8da6b343u) ^ (asuint(cell.y)*0xd8163841u);
                                room = (room ^ (room >> 15)) * 0x846ca68bu;
                                float2 edge = .5-abs(frac(office)-.5);
                                float window = saturate((edge.x-.07)*6) * saturate((edge.y-.28)*7);
                                float resolved = saturate((2.15-finishEast*rayPixel)*.73);
                                body += half3(.106, .048, .017) * window * resolved * ((room >> 27) >= 29u);
                            }
                            // At the crest the bank absorbs the lower floors into haze.
                            half contact = .52 + .48*saturate(53*(ray.y-crest));
                            half3 mass = shape.x*(body-terrain) + shape.y*reflection;
                            terrain += mass * againstSky * visibility * .93 * contact;
                        }
                        float above = eye.y + 6.5;
                        half3 valley = Terrace(terrain, haze, eye, slope, 1850, 392, .47, false);
                        valley = Terrace(valley, haze, eye, slope, 1620, 272, .57, false);
                        valley = Terrace(valley, haze, eye, slope, 1390, 152, .67, false);
                        valley = Terrace(valley, haze, eye, slope, 1150, 32, .78, false);
                        valley = Terrace(valley, haze, eye, slope, 982, 32, .88, true);
                        float reveal = smoothstep(12, 21, above) * smoothstep(.003, .018, -ray.y);
                        UNITY_BRANCH if (reveal > 0)
                            valley = lerp(valley, River(valley, haze, eye, ray), reveal);
                        // Ease the painted valley into the fog already covering the
                        // last terrain strip. The crest and skyline stay above this band.
                        float fadeStart = .88;
                        if (_PragueWeather == 2) fadeStart = .40;
                        else if (_PragueWeather == 3) fadeStart = .70;
                        float edge = smoothstep(fadeStart, 1.015, -ray.y*775/clamp(above, 12, 94));
                        color = lerp(sky, lerp(terrain, lerp(valley, haze, edge), visibility), weight);
                    }
                }
                return color;
            }

            struct SkyInput
            {
                float3 positionOS : POSITION;
                UNITY_VERTEX_INPUT_INSTANCE_ID
            };

            struct SkyData
            {
                float4 positionCS : SV_POSITION;
                float3 direction : TEXCOORD0;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            SkyData SkyVertex(SkyInput input)
            {
                SkyData o;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                o.positionCS = TransformObjectToHClip(input.positionOS);
                o.positionCS.z = o.positionCS.w * UNITY_RAW_FAR_CLIP_VALUE;
                o.direction = TransformObjectToWorldDir(input.positionOS, false);
                return o;
            }

            // Value noise on the cloud plane. Mixing the four corners as
            // unsigned integers keeps distant lattice points independent.
            float CloudNoise(float2 p)
            {
                float2 f = frac(p);
                f *= f * (3.0 - 2.0 * f);
                int2 cell = int2(floor(p));
                uint h = asuint(cell.x) * 0x8da6b343u + asuint(cell.y) * 0xd8163841u;
                uint4 v = h + uint4(0u, 0x8da6b343u, 0xd8163841u, 0x65bceb84u);
                v = (v ^ (v >> 16)) * 0x7feb352du;
                v = (v ^ (v >> 15)) * 0x846ca68bu;
                float4 hash = float4(v >> 8) * (1.0 / 16777216.0);
                float2 band = lerp(hash.xz, hash.yw, f.x);
                return lerp(band.x, band.y, f.y);
            }

            // Project the whole upper hemisphere to one disk. This keeps
            // the points fixed on turns, without a longitude seam or poles.
            half Stars(float3 direction)
            {
                float2 starCoord = 43.0 * direction.xz / (1 + saturate(direction.y));
                float2 cell = floor(starCoord);
                float3 n = frac(cell.xyx * float3(.1031, .1030, .0973));
                n += dot(n, n.yzx + 33.33);
                float3 seed = frac((n.xxy + n.yzz) * n.zyx);
                float2 d = frac(starCoord) - (.18 + .64 * seed.xy);
                float2 dx = ddx(starCoord), dy = ddy(starCoord);
                float r2 = .00026 + .22 * (dot(dx, dx) + dot(dy, dy));
                float footprint = exp2(-dot(d, d) / r2) * min(1., .00065 / r2);
                return footprint * smoothstep(.91, 1, seed.z);
            }

            half4 SkyFragment(SkyData input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 ray = normalize(input.direction);
                float3 sun = _MainLightPosition.xyz;
                sun = dot(sun, sun) > 0.01 ? normalize(sun) : normalize(float3(-0.74, 0.38, 0.56));
                float altitude = saturate(ray.y);
                float separation = length(ray - sun);
                float edge = max(fwidth(separation), 0.0006);
                float disc = 1 - smoothstep(0.005 - edge, 0.005 + edge, separation);
                float facing = saturate(dot(ray, sun));
                float haze = Pow4(facing) * _SunStrength;
                half3 amber = half3(1.0, .705, .385);
                // The longer path through the air close to the horizon
                // desaturates blue before the ground disappears into haze.
                half3 zenith = _Zenith.rgb * half3(.48, .49, .65);
                half3 horizon = _Horizon.rgb * half3(1.09, 1.29, 1.62);
                half3 sky = lerp(zenith, horizon, exp2(-float3(9.1, 5.75, 1.36) * altitude));
                sky = lerp(sky, half3(.98, .79, .53), .48 * saturate(haze));
                sky += amber * (.116 * haze);

                // Broken altocumulus. The wind advects a continuous world-
                // space layer rather than sliding a texture on the skybox.
                float2 p = ray.xz * float2(1.55, 2.28) / max(0.08, altitude + 0.065);
                p += float2(4.79, 7.13) + _Time.y * float2(0.005, -0.0014);
                const float2x2 octave = float2x2(1.77, 1.10, -1.10, 1.77);
                float veil = CloudNoise(p * float2(1.31, .47) + 23.4);
                p += .22 * float2(CloudNoise(p * 1.53), CloudNoise(p * 1.32 + 12));
                float2 delta = .20 * sun.xz;
                float mass = .42 * CloudNoise(p) + .245 * CloudNoise(mul(octave, p));
                float litSide = .42 * CloudNoise(p + delta) + .245 * CloudNoise(mul(octave, p + delta));
                p = mul(octave, mul(octave, p));
                float detail = .154 * CloudNoise(p) + .096 * CloudNoise(mul(octave, p));
                p = mul(octave, mul(octave, p));
                detail += .055 * CloudNoise(p) + .030 * CloudNoise(mul(octave, p));
                float density = mass + detail;
                // High haze catches warm sunlight even between the larger clouds.
                float wisps = smoothstep(.56, .91, veil + (.25 - density) * .12);
                sky = lerp(sky, half3(1, .91, .79), .27 * wisps * _CloudCoverage);
                float threshold = .87 - _CloudCoverage * .74;
                float coverage = smoothstep(threshold - .04, threshold + .10, density);
                coverage *= smoothstep(.021, .155, altitude) * saturate(4 * _CloudCoverage);
                float rim = saturate(.61 + 4.8 * (mass - litSide) + 2.6 * (.59 - density) + 1.2 * (detail - .17));
                half3 cloud = lerp(half3(.31, .37, .485), half3(1.0, .887, .70), rim);
                cloud += amber * (.21 * haze * rim);
                sky = lerp(sky, cloud, .93 * coverage);

                float glow = .042 / (.011 + separation * separation * 3.5);
                float energy = (1 - .86 * coverage) * _SunStrength;
                sky += (amber * glow * facing + half3(3.1, 2.77, 1.97) * disc) * energy;
                sky = lerp(half3(.22, .21, .20), sky, smoothstep(-.29, -.008, ray.y));
                // The same moving cloud field persists when the look changes.
                // Hide the solar disc behind the rain deck or below the horizon.
                if (_PragueWeather == 1)
                {
                    float layer = smoothstep(.01, .25, altitude);
                    half3 deck = lerp(half3(.155, .193, .236), half3(.51, .58, .65),
                        saturate(.22 + 1.74 * (.62 - density) + .29 * rim));
                    deck += half3(.18, .163, .131) * Pow4(facing) * (.3 + .7 * rim);
                    sky = lerp(half3(.55, .614, .68), deck, layer);
                }
                else if (_PragueWeather == 2)
                {
                    // The brightest part of the afterglow stays low in the west.
                    half west = Pow4(saturate(dot(ray.xz, sun.xz)));
                    half3 glowBand = half3(.132, .171, .326) + half3(.33, .105, .022) * west;
                    sky = lerp(half3(.009, .034, .123), glowBand,
                        exp2(-float3(12, 6, 3.8) * altitude));
                    half3 violet = lerp(half3(.017, .035, .095), half3(.106, .099, .191), rim);
                    violet += half3(.28, .094, .045) * west * rim * exp2(-5 * altitude);
                    sky = lerp(sky, violet, coverage * .79);
                    sky += half3(.069, .032, .027) * wisps * west;
                }
                else if (_PragueWeather == 3)
                {
                    // The city glow lies across the river. The top of the
                    // hill stays cool, with just a few stars above the haze.
                    half east = saturate(.5 + .5 * ray.x);
                    half3 city = lerp(half3(.033, .045, .088), half3(.105, .070, .079), east);
                    half layer = exp2(-7.3 * altitude);
                    half overcast = smoothstep(.44, .81, _CloudCoverage);
                    half obscured = saturate(coverage + .45 * wisps + .68 * overcast);
                    half3 lunar = half3(.61, .758, 1);
                    sky = lerp(half3(.0026, .006, .023), city, layer);
                    sky += lunar * (.46 * Stars(ray) * smoothstep(.09, .40, altitude));
                    float close = separation * separation;
                    half aureole = .0028 / (.06 + 1.7 * close) + .00010 / (.0008 + close);
                    sky += lunar * aureole;
                    half3 cloudLight = lerp(half3(.013, .018, .035), half3(.034, .052, .09), rim);
                    cloudLight += city * (.7 * layer + .15 * overcast) + lunar * (.8 * aureole * rim);
                    sky = lerp(sky, cloudLight, obscured);

                    // A small gibbous moon. The terminator and halo share
                    // the very same direction used for the street shadows.
                    float radius = .0095;
                    float limb = 1 - smoothstep(radius - edge, radius + edge, separation);
                    float side = dot(ray, normalize(float3(sun.z, 0, -sun.x))) / radius;
                    float normalZ = sqrt(saturate(1 - close / (radius * radius)));
                    float phase = smoothstep(-.06, .16, .64 * side + .77 * normalZ);
                    sky += lunar * ((.043 + 1.58 * phase) * limb * (1 - obscured));
                }
                sky = EastBank(sky, ray, sun);
                // Sub-LSB dither prevents banding on an eight-bit display.
                float dither = frac(52.982 * frac(dot(input.positionCS.xy, float2(.06711, .005838)))) - .5;
                return half4(max(0, sky * _Exposure + dither * .003), 1);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
