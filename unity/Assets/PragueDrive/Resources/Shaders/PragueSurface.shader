Shader "Prague Drive/Surface"
{
    Properties
    {
        [MainTexture] _BaseMap("Surface", 2D) = "white" {}
        [MainColor][HDR] _BaseColor("Linear tint", Color) = (1, 1, 1, 1)
        [NoScaleOffset] _CityMap("District reflections", 2D) = "grey" {}
        [NoScaleOffset] _StreetMask("Ground occlusion, wear, wetness", 2D) = "white" {}
        [NoScaleOffset] _ContactDetail("Asphalt chippings", 2D) = "grey" {}
        [PerRendererData][HideInInspector] _PragueRainGlass("GT pane rain, speed, time, drift", Vector) = (0,0,0,0)
        [PerRendererData][HideInInspector] _PragueRainWipe("GT stroke start, previous, duration", Vector) = (0,0,0,0)
        [HideInInspector] _ProbePass("Capture static geometry", Float) = 0
        [HideInInspector] _Finish("Material group", Float) = 0
        [HideInInspector] _PragueTramEnd("Reversed tram lamp atlas", Float) = 0
        [HideInInspector] _WindowLife("Animated evening windows", Float) = 0
        _Smoothness("Smoothness", Range(0, 1)) = 0.24
        _Metallic("Metallic", Range(0, 1)) = 0
        [Enum(Solid,0,Cutout,1,Glass,2,Unlit,3)] _Mode("Finish", Float) = 0
        [HideInInspector] _Contact("Contact decal", Float) = 0
        [Enum(UnityEngine.Rendering.CullMode)] _Cull("Cull", Float) = 2
        [HideInInspector] _SrcBlend("Source blend", Float) = 1
        [HideInInspector] _DstBlend("Destination blend", Float) = 0
        [HideInInspector] _ZWrite("Depth write", Float) = 1
    }

    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" "Queue"="Geometry" }
        Cull [_Cull]

        HLSLINCLUDE
        #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
        #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"

        TEXTURE2D(_BaseMap);
        SAMPLER(sampler_BaseMap);
        TEXTURE2D(_CityMap);
        SAMPLER(sampler_CityMap);
        TEXTURE2D(_StreetMask);
        TEXTURE2D(_ContactDetail);

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            float4 _BaseColor;
            float _Metallic, _Smoothness, _Mode, _Contact;
            float _Cull, _SrcBlend, _DstBlend, _ZWrite;
            float _Finish, _ProbePass, _PragueTramEnd, _WindowLife;
            float4 _PragueRainGlass, _PragueRainWipe;
        CBUFFER_END

        struct Attributes
        {
            float3 positionOS : POSITION;
            float3 normalOS : NORMAL;
            float2 uv : TEXCOORD0;
            half4 color : COLOR;
            UNITY_VERTEX_INPUT_INSTANCE_ID
        };

        #if defined(PRAGUE_BREEZE)
            float _PragueBreezeTime;
        #endif

        float3 SurfacePosition(Attributes input)
        {
            float3 p = input.positionOS;
            #if defined(PRAGUE_BREEZE)
                // LeafCanopy is baked in district metres. In every 4x4 atlas
                // cell the lower row is the anchor and the upper row the tip.
                if (_Finish == 8 && _ProbePass < .5 && frac(input.uv.y * 4) > .5)
                {
                    float t = _PragueBreezeTime;
                    float gust = sin(1.43 * t - dot(p, float3(.46, .18, .27)));
                    float flutter = sin(3.69 * t - dot(p, float3(1.23, -.68, -.51)));
                    // The bottom atlas row holds shrubs and shorter grasses.
                    float reach = input.uv.y >= .25 ? .036 : (input.uv.x < .5 ? .017 : .011);
                    float2 bend = float2(.69, .35) * gust + float2(.17, -.14) * flutter;
                    p.xz += bend * (reach * smoothstep(0, 1.6, t));
                }
            #endif
            return p;
        }

        // Depth and shadow maps use the same cutout as the visible façade.
        // Transparent glass and the GT's soft contact patch never obstruct a ray.
        struct DepthData
        {
            float4 positionCS : SV_POSITION;
            float2 uv : TEXCOORD0;
            half alpha : TEXCOORD1;
            float2 plan : TEXCOORD2;
            UNITY_VERTEX_OUTPUT_STEREO
        };

        DepthData DepthVertex(Attributes input)
        {
            DepthData o;
            UNITY_SETUP_INSTANCE_ID(input);
            UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
            o.positionCS = TransformObjectToHClip(SurfacePosition(input));
            o.plan = TransformObjectToWorld(SurfacePosition(input)).xz;
            o.uv = TRANSFORM_TEX(input.uv, _BaseMap);
            o.alpha = input.color.a * _BaseColor.a;
            return o;
        }

        half4 DepthFragment(DepthData input) : SV_Target
        {
            if (_Mode == 2 || _Contact > 0.5) discard;
            if (_Mode == 1)
                clip(SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).a * input.alpha - 0.47);
            return input.positionCS.zzzz;
        }
        ENDHLSL

        Pass
        {
            Name "Forward"
            Tags { "LightMode"="UniversalForwardOnly" }
            Blend [_SrcBlend] [_DstBlend]
            ZWrite [_ZWrite]

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex SurfaceVertex
            #pragma fragment SurfaceFragment
            #pragma multi_compile_instancing
            #pragma multi_compile_local_vertex _ PRAGUE_BREEZE
            #pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN
            #pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"

            // Shared with PragueAtmosphere. Zero is the original afternoon.
            float _PragueWeather;
            static const float Overcast = 1, BlueHour = 2, Night = 3;
            // Set by PresentLook. One hands linear light to the camera's
            // post-process tone mapping instead of the curve in Expose.
            float _PragueLinearOut;
            float4 _PragueLamps[8];
            float4 _PragueHead, _PragueForward;
            float4 _PragueTramHead, _PragueTramForward;
            float4 _PragueRoomFront, _PragueRoomLight;
            float4 _PragueCoverPose, _PragueCoverBox, _PragueCoverPortal, _PragueCoverBack;
            float4 _PragueReturnTramHead, _PragueReturnTramForward;
            float4 _PragueRoomLamp, _PragueRoomLampZone;

            struct SurfaceDataPD
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                half3 normalWS : TEXCOORD1;
                float2 uv : TEXCOORD2;
                half4 color : TEXCOORD3;
                half4 transfer : TEXCOORD4;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            SurfaceDataPD SurfaceVertex(Attributes input)
            {
                SurfaceDataPD o;
                UNITY_SETUP_INSTANCE_ID(input);
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(o);
                float3 p = SurfacePosition(input);
                o.positionCS = TransformObjectToHClip(p);
                o.positionWS = TransformObjectToWorld(p);
                o.normalWS = TransformObjectToWorldNormal(input.normalOS);
                o.uv = TRANSFORM_TEX(input.uv, _BaseMap);
                // PD01 stores sRGB Color32 swatches and *linear* opacity.
                // Unity already decodes the imported sRGB texture on sample.
                o.color = input.color;
                #ifndef UNITY_COLORSPACE_GAMMA
                    o.color.rgb = SRGBToLinear(input.color.rgb);
                #endif
                o.color *= _BaseColor;
                o.transfer = 0;
                if (_Finish == 14)
                {
                    // The indoor pack carries two exact 16-bit integers per
                    // vertex. Separate their low and high bytes before the
                    // rasterizer interpolates irradiance across each face.
                    float2 hi = floor(input.uv / 256);
                    float2 lo = input.uv - 256 * hi;
                    o.transfer = half4(lo.x, hi.x, lo.y, hi.y) / 255;
                    // Vinyl stores two coordinates in the colour bytes.
                    if (round(input.color.a * 255) == 16)
                        o.uv = (input.color.rg * 255 - 128) / 840;
                }
                return o;
            }

            // The eight captures follow the main road from Anděl uphill. The
            // ascent folds back on itself, so height disambiguates the last bend.
            float ProbePosition(float3 p)
            {
                float first = smoothstep(49, 150, max(-p.x, -p.z * 4));
                float approach = first + smoothstep(23, 148, -p.z) + smoothstep(184, 496, -p.z);
                float climb = smoothstep(645, 1090, -p.z) + smoothstep(1330, 1760, -p.z);
                float villas = smoothstep(43, 61, p.y) + smoothstep(67, 77, p.y);
                return lerp(approach + climb, 5 + villas, smoothstep(41, 58, p.y) * smoothstep(1200, 1450, -p.z));
            }

            // Fold the lower hemisphere across the octahedron's equator. The
            // only UV cut runs underneath the ground, clear of the roofline.
            float2 ProbeUV(float3 ray)
            {
                float2 q = ray.xz / max(dot(abs(ray), float3(1, 1, 1)), 1e-5);
                if (ray.y < 0)
                    q = (1 - abs(q.yx)) * (step(0, q) * 2 - 1);
                return q * 0.5 + 0.5;
            }

            half3 ProbeLookup(float3 pos, float3 ray, float index, half mip)
            {
                // The local street moves across the glass and bodywork as the
                // vehicle passes each capture. Limit parallax outside the block.
                static const float3 places[8] = {
                    float3(-38.615, 2.279, 1.502), float3(-165.477, 3.851, -13.895),
                    float3(-189.249, 6.033, -155.642), float3(-94.065, 5.998, -541.727),
                    float3(133.176, 12.364, -1141.245), float3(64.334, 31.482, -1855.568),
                    float3(-106.085, 64.065, -1950.588), float3(-20.261, 85.330, -1664.357)
                };
                float3 drift = pos - places[(int)index];
                float2 uv = ProbeUV(ray + drift * rsqrt(24 * 24 + 7 * dot(drift, drift)));
                float2 origin = float2(frac(index * 0.5), floor(index * 0.5) * 0.25);
                float edge = exp2(ceil(mip)) * (0.75 / 1024);
                return SAMPLE_TEXTURE2D_LOD(_CityMap, sampler_CityMap,
                    origin + clamp(uv, edge, 1 - edge) * float2(0.5, 0.25), mip).rgb;
            }

            half3 StreetReflection(float3 p, float3 ray, half mip, half alignment)
            {
                float probe = ProbePosition(p);
                float lower = floor(probe);
                half3 a = ProbeLookup(p, ray, lower, mip);
                half3 b = ProbeLookup(p, ray, min(lower + 1, 7), mip);
                half3 env = lerp(a, b, frac(probe));
                // Suppress daylight in the stored captures. Keep the local
                // skyline and desaturate the warm sunlit masonry.
                if (_PragueWeather > 0)
                {
                    half grey = dot(env, half3(.2126, .7152, .0722));
                    env = lerp(env, grey.xxx, .59);
                    // A broad cool skylight replaces the clipped solar spot.
                    half sky = smoothstep(.28, .90, ray.y);
                    env = lerp(env, half3(.45, .49, .54), sky * .78);
                    if (_PragueWeather == Overcast) env *= half3(.86, .98, 1.12);
                    else if (_PragueWeather == Night)
                    {
                        half3 reflected = env * half3(.045, .081, .178);
                        // The cool spot tracks the new light, even on a turn.
                        env = reflected + half3(.065, .095, .16) * Pow4(Pow4(Pow4(alignment)));
                    }
                    else
                    {
                        half west = Pow4(saturate(-ray.x));
                        half3 tint = half3(.118, .219, .384) + half3(.192, .068, .025) * west;
                        env *= tint;
                    }
                }
                else
                {
                    // The baked atlas contains a clipped sun. Restore the
                    // diffuse sun halo for the BRDF, separately from direct specular.
                    env *= half3(1.05, 1.12, 1.19) + smoothstep(0.25, 0.85, ray.y) * 0.18;
                    env += half3(0.42, 0.27, 0.125) * Pow4(Pow4(alignment));
                }
                return env;
            }

            // Surface gradient in world space. A chip on a stone occupies the
            // same place in all views and naturally disappears in low mips.
            float3 TextureRelief(float3 p, float3 n, float height)
            {
                float3 dpdx = ddx(p), dpdy = ddy(p);
                float3 r = cross(dpdy, n), s = cross(n, dpdx);
                float det = dot(dpdx, r);
                float3 slope = (ddx(height) * r + ddy(height) * s) * sign(det) / max(abs(det), 1e-6);
                return normalize(n - slope * rsqrt(1.0 + 9.0 * dot(slope, slope)));
            }

            // Camera response in linear space. Compress bright trim gradually
            // and leave subtle colour differences in the headlight lenses.
            half3 Expose(half3 c)
            {
                c = max(c, 0);
                if (_PragueLinearOut > .5) return c;
                half luma = dot(c, half3(.2126, .7152, .0722));
                c = lerp(c, luma.xxx, .052);
                half3 response = (c * (1.41 * c + .046)) / (c * (1.33 * c + .49) + .080);
                return saturate(response + half3(.0032, .0043, .006) * (1 - saturate(luma)));
            }

            half3 Atmosphere(half3 c, half fog, half3 eye, half3 sun)
            {
                half towards = Pow4(saturate(dot(-eye, sun)));
                half3 haze = lerp(half3(.68, .84, .98), half3(1.28, 1.04, .70), towards);
                if (_PragueWeather > 0)
                {
                    haze = unity_FogColor.rgb;
                    if (_PragueWeather == BlueHour)
                        haze += half3(.198, .043, .016) * Pow4(saturate(eye.x));
                }
                // In the Na Konvářce overlook, let the higher camera see
                // the near roofs below the valley skyline. Resume full
                // scattering before the 780 m far clip. Leave rain alone.
                #if defined(FOG_EXP2_KEYWORD_DECLARED)
                    if (FOG_EXP2 && _PragueWeather != 1 && fog > .96)
                    {
                        float3 camera = GetCameraPositionWS();
                        half east = smoothstep(.41, .68, -eye.x) * smoothstep(16, 46, camera.y)
                                  * smoothstep(850, 1430, -camera.z);
                        fog -= .76 * east * (fog-.96) * (1-smoothstep(2.85, 3.34, fog));
                    }
                #endif
                half3 scattered = MixFogColor(c, haze, fog);
                // A low-density veil lifts shaded detail in the middle distance.
                #if defined(FOG_EXP2_KEYWORD_DECLARED)
                    if (FOG_EXP2)
                        scattered = lerp(scattered, haze,
                            (.042 + .074 * towards) * smoothstep(.020, .52, fog));
                #endif
                return Expose(scattered);
            }

            // Read the pane mask rather than lighting whole elevation tiles.
            // The façade generator assigns each apartment a constant tint.
            // Combine it with the atlas column for stable occupancy per room.
            half3 Interior(float2 uv, half3 paint, half glass, half tint)
            {
                half3 tungsten = half3(1, .61, .295);
                if (_Finish == 13) // Anděl displays behind separate shop glass
                    return paint * tungsten * (uv.y > .367 ? 2.76 : .93);
                if (_Finish != 10) return 0;
                if (uv.y >= .5 && uv.y < .75) // Shop windows
                    return paint * tungsten * (2.32 * glass);
                if (uv.y >= .4375 && uv.y < .5) // Printed fascia panels
                    return paint * half3(.66, .48, .31);
                if (uv.y < .125 || uv.y >= .75)
                {
                    float seed = frac(round(tint * 255) * .38197 + floor(uv.x * 8) * .7423);
                    half level = smoothstep(.58, .86, seed);
                    half value = dot(paint, half3(.29, .62, .09));
                    half3 bulb = lerp(half3(1, .735, .47), half3(1, .466, .162), level);
                    return bulb * (glass * level * (value + .029) * 2.5);
                }
                return 0;
            }

            // Evening rooms behind apartment sashes (Tools/EveningRooms).
            // A box room is traced from the pane in metres, so floors, walls
            // and ceilings keep their depth as the camera passes. Each sash
            // keys on its exact tile and its baked glass tint, both constant
            // across the quad, so rooms never flicker or swap while driving.
            // The tool mirrors these constants and checks them against this file.
            static const half3 RoomWalls[6] = {
                half3(.74, .66, .55), half3(.62, .66, .58), half3(.71, .58, .47),
                half3(.56, .62, .68), half3(.78, .74, .68), half3(.64, .50, .45)
            };
            static const half3 RoomLamps[3] = {
                half3(1, .62, .32), half3(1, .78, .55), half3(.80, .87, 1)
            };
            static const half3 RoomCloth[4] = {
                half3(.83, .36, .25), half3(.86, .78, .60), half3(.40, .55, .50), half3(.93, .90, .84)
            };

            uint RoomHash(uint a)
            {
                a ^= a >> 16; a *= 0x7feb352du;
                a ^= a >> 15; a *= 0x846ca68bu;
                return a ^ (a >> 16);
            }

            // Windows in motion (Tools/Architecture/WindowLife). Only the Ženské
            // domovy sash material sets _WindowLife, so every other façade keeps
            // the rooms above exactly. The clock is the drive clock, which is
            // frozen in photo mode and restored from the frame during replay.
            #if !defined(PRAGUE_BREEZE)
                float _PragueBreezeTime;
            #endif

            // x: light level, y: share of the sash width a side curtain closes,
            // z: walker across the room (-1..1, 9 = nobody), w: sheer sway phase.
            half4 WindowLife(uint key, half level, bool screen)
            {
                half4 life = half4(level, 0, 9, 0);
                if (_WindowLife < .5 || _ProbePass > .5) return life;
                uint k = RoomHash(key ^ 0x5bd1e995u);
                uint pick = k & 15;
                float period = 120 + ((k >> 4) & 63);
                float t = max(_PragueBreezeTime, 0);
                float s = frac(t / period + ((k >> 10) & 1023) / 1024.0) * period;
                uint drape = (key >> 15) & 3;
                if (pick < 2)
                {
                    // Lights: a lit room goes dark for half a minute or so, a dark one comes on.
                    if (level > 0)
                    {
                        float off = 20 + ((k >> 20) & 31);
                        life.x = level * (1 - smoothstep(40, 40.3, s) * (1 - smoothstep(40 + off, 40.3 + off, s)));
                    }
                    else if (!screen)
                    {
                        float on = 25 + ((k >> 20) & 31);
                        half bright = ((k >> 25) & 1) ? 1 : .32;
                        life.x = bright * smoothstep(30, 30.3, s) * (1 - smoothstep(30 + on, 30.3 + on, s));
                    }
                }
                else if (pick < 4 && level > 0)
                {
                    // Somebody crosses the lit room once per cycle in about six seconds.
                    float u = (s - 60) / 6;
                    if (u > 0 && u < 1) life.z = ((k >> 20) & 1) ? 2.4 * u - 1.2 : 1.2 - 2.4 * u;
                }
                else if (pick == 4 && level > 0)
                {
                    if (drape == 1)
                    {
                        // Side curtains are drawn over four seconds and later opened again.
                        float hold = 30 + ((k >> 20) & 31);
                        life.y = .30 * smoothstep(50, 54, s) * (1 - smoothstep(54 + hold, 58 + hold, s));
                    }
                    else if (drape == 2)
                        life.w = .9 * sin(.8 * t + 6.2831853 * ((k >> 20) & 255) / 256.0);
                }
                return life;
            }

            // A soft silhouette at the walker, up to head height, on every room surface.
            half WindowShadow(half4 life, float3 h, float left, float right, float floorY)
            {
                if (life.z > 8) return 1;
                float x = lerp(left, right, .5 + .5 * life.z);
                float a = (h.x - x) / .28;
                half body = 1 - smoothstep(floorY + 1.55, floorY + 1.80, h.y);
                return 1 - .55 * exp(-a * a) * body;
            }

            // dpdx/dpdy and dcx/dcy are taken outside any per-pixel branch.
            half3 ApartmentRoom(float2 uv, float3 pos, half3 v, half3 paint, half glass, half tint,
                                float3 dpdx, float3 dpdy, float2 dcx, float2 dcy, half green)
            {
                // Atlas rows: 32 sashes of 256 x 512 px on top, 8 office bays of 512 x 512 px at the bottom.
                bool office = uv.y < .125;
                float2 cell = uv * float2(office ? 8 : 16, 8);
                // The coloured office glazing includes a sill-to-head gradient.
                // Green exceeds red at every corner of those panes. A screen
                // derivative changes with zoom and can split one room into bands.
                if (office && green > tint + .005) tint = 0;
                #ifndef UNITY_COLORSPACE_GAMMA
                    tint = LinearToSRGB(tint);
                #endif
                uint tile = office ? 32 + (uint)cell.x : (uint)cell.x + 16 * (7 - (uint)cell.y);
                uint key = RoomHash((uint)round(saturate(tint) * 255) * 64 + tile);
                half occupancy = (key & 1023) / 1024.0;
                half3 lamp = RoomLamps[max((key >> 10) & 3, 1) - 1]; // warm 1/2, neutral 1/4, cool 1/4
                half3 wall = RoomWalls[((key >> 12) & 7) % 6];
                uint drape = (key >> 15) & 3;
                half3 cloth = RoomCloth[(key >> 17) & 3];
                half g0 = ((key >> 19) & 31) / 31.0, g1 = ((key >> 24) & 31) / 31.0;
                half g2 = (key >> 29) / 7.0;

                // About three in ten rooms are lit, one in ten dimly from a
                // hallway, one in twelve by a screen. The rest stay dark but
                // keep faint depth from the street.
                half level = occupancy < .30 ? 1 : occupancy < .40 ? .32 : 0;
                bool screen = occupancy >= .40 && occupancy < .48;
                half4 life = WindowLife(key, level, screen);
                level = life.x;

                // Tile frame from screen derivatives: metres per cell along U and V.
                float3 ng = cross(dpdx, dpdy);
                float area = length(ng);
                float dist = distance(pos, GetCameraPositionWS());
                half far = smoothstep(55, 110, dist);
                if (area < 1e-9) far = 1;
                ng = area > 0 ? ng / area : float3(0, 0, 1);
                if (dot(ng, v) < 0) ng = -ng;
                float3 r = cross(dpdy, ng), s = cross(ng, dpdx);
                float det = dot(dpdx, r);
                det = abs(det) < 1e-12 ? 1e-12 : det;
                float3 gu = (dcx.x * r + dcy.x * s) / det;
                float3 gv = (dcx.y * r + dcy.y * s) / det;
                float width = clamp(rsqrt(max(dot(gu, gu), 1e-6)), .4, 6);
                float height = clamp(rsqrt(max(dot(gv, gv), 1e-6)), .4, 6);
                float3 eu = gu * width, ev = gv * height;
                float up = ev.y < 0 ? -1 : 1;

                float3 ray = -v;
                float3 d = float3(dot(ray, eu), up * dot(ray, ev), max(-dot(ray, ng), .03));
                float3 o = float3((frac(cell.x) - .5) * width, up * (frac(cell.y) - .5) * height, 0);
                float floorY = -.47 * height - (office ? .40 : .85);
                float ceilY = max(floorY + 3.05, .47 * height + .25);
                float left = -.5 * width - .6 - 1.6 * g0, right = .5 * width + .6 + 1.6 * g1;
                float depth = 3.2 + 2.6 * g2;
                // Nudge rays parallel to a wall off zero, keeping the chosen wall ahead.
                d.xy = float2(abs(d.x) < 1e-4 ? 1e-4 : d.x, abs(d.y) < 1e-4 ? 1e-4 : d.y);
                float3 inv = 1 / d;
                float tx = ((d.x > 0 ? right : left) - o.x) * inv.x;
                float ty = ((d.y > 0 ? ceilY : floorY) - o.y) * inv.y;
                float tz = depth * inv.z;
                float t = min(tz, min(tx, ty));
                float3 h = o + d * t;

                // Back wall with one tall cupboard, side walls, a plank floor and the ceiling.
                half3 surface = wall;
                if (t == ty)
                    surface = d.y > 0 ? wall * 1.12 : half3(.30, .20, .12) * (.86 + .14 * step(.5, frac(h.x * 5.5)));
                else if (t == tx)
                    surface = wall * .78;
                else
                {
                    float cupboard = left + .35 + (right - left - 1.6) * g1;
                    if (h.x > cupboard && h.x < cupboard + 1.1 && h.y < floorY + 2.05)
                        surface = half3(.24, .17, .12);
                }
                float3 bulb = float3(.5 * (left + right) + (g0 - .5), ceilY - .55, .45 * depth);
                float3 toBulb = bulb - h;
                half glow = .15 + 1.2 / (1 + .32 * dot(toBulb, toBulb));
                half3 room = surface * lamp * glow * level;
                room *= WindowShadow(life, h, left, right, floorY);
                if (screen) room += surface * half3(.20, .30, .62) * (.55 + .45 * saturate(1 - abs(h.x - bulb.x) * .5));
                room += surface * half3(.020, .026, .038); // street spill
                // Far away, settle on the room's mean light to avoid shimmer.
                half3 mean = wall * (lamp * (.45 * level) + (screen ? half3(.13, .20, .41) : 0) + half3(.020, .026, .038));
                room = lerp(room, mean, far);

                // Curtains hang 12 cm inside the glass. Lit cloth glows through.
                float2 c = o.xy + d.xy * (.12 * inv.z);
                half3 lit = lamp * (.15 + .85 * level) + (screen ? half3(.12, .18, .38) : 0);
                half fold = .72 + .28 * sin(c.x * 57.1 + life.w);
                if (drape == 1)
                {
                    half reach = .5 * width - (.10 + .22 * g2) * width;
                    reach -= life.y * width;
                    half cover = smoothstep(reach - .02, reach + .02, abs(c.x));
                    room = lerp(room, cloth * lit * fold * .45, cover * (1 - .5 * far));
                }
                else if (drape == 2)
                    room = lerp(room, cloth * lit * .38, .48 * (1 - .4 * far));
                else if (drape == 3)
                {
                    half blind = smoothstep(-.02, .02, c.y - (.47 - .55 * g0) * height);
                    room = lerp(room, half3(.86, .80, .68) * lit * .40, blind * (1 - .5 * far));
                }
                // Keep the painted sash, curtains and bead shading in the atlas.
                half value = dot(paint, half3(.29, .62, .09));
                return room * glass * saturate(.55 + 2.2 * value) * .7;
            }

            // Approximate area lighting around the closest street lamps.
            // A broader specular lobe on wet stones breaks up the reflection
            // with the existing height field, without an extra render pass.
            half3 LampLight(float3 pos, half3 normal, float3 ray, half3 paint,
                            half wet, half gloss, half grazing)
            {
                half diffuse = 0, specular = 0;
                [loop] for (int i = 0; i < 8; i++)
                {
                    float4 lamp = _PragueLamps[i];
                    float3 offset = lamp.xyz - pos;
                    float d2 = max(dot(offset, offset), .04);
                    float3 dir = offset * rsqrt(d2);
                    half facing = saturate(dot(dir, normal));
                    half cone = saturate(.28 + dir.y);
                    half falloff = lamp.w * cone * saturate(1 - d2 / 380);
                    diffuse += falloff * facing * 20 / (11 + d2);
                    half shine = saturate(dot(dir, ray));
                    half lobe = Pow4(Pow4(shine));
                    specular += falloff * lobe * lobe * 54 / (18 + d2);
                }
                half glossFactor = gloss * gloss * (.068 + .74 * wet + .31 * grazing);
                return half3(1, .495, .167) * (diffuse * paint + specular * glossFactor);
            }

            // Twin dipped beams stay on the paving and follow the car over
            // crests. A soft vertical cutoff limits light above the lenses.
            half SaloonStrip(float2 toStrip, float gap, half3 normal)
            {
                float distance2 = dot(toStrip, toStrip) + gap * gap;
                half invLength = rsqrt(max(.01, distance2));
                half emit = toStrip.y * invLength;
                half facing = saturate(dot(normal.xy, toStrip) * invLength);
                return emit * (.28 + .72 * facing) / (.78 + distance2);
            }

            half3 TramSaloonLight(float3 pos, half3 worldNormal, half3 diffuse)
            {
                // Two rows of five 1.43 m lamps, measured in coach space.
                // The strip distance is continuous between consecutive lamps.
                float3 local = TransformWorldToObject(pos);
                if (abs(local.x) >= 1.18 || abs(local.z) >= 5.94 || local.y <= .81 || local.y >= 2.64)
                    return 0;
                half3 normal = TransformWorldToObjectNormal(worldNormal);
                float center = clamp(round(local.z / 2.35), -2, 2) * 2.35;
                float gap = max(0, abs(local.z - center) - .7145);
                float height = 2.651 - local.y;
                half pool = SaloonStrip(float2(-.612 - local.x, height), gap, normal)
                          + SaloonStrip(float2( .612 - local.x, height), gap, normal);
                half inside = (1 - smoothstep(1.00, 1.18, abs(local.x)))
                            * (1 - smoothstep(5.32, 5.94, abs(local.z)))
                            * smoothstep(.011, .10, height);
                half level = _PragueWeather == Night ? .79 : .57;
                return diffuse * half3(1, .81, .59) * (level * pool * inside);
            }

            half3 Beams(float3 pos, half3 paint, float3 ray, half wet, float4 lamp, float3 f)
            {
                float3 p = pos - lamp.xyz;
                float z = dot(p, f);
                float2 right = float2(f.z, -f.x);
                float x = abs(dot(p.xz, right));
                half3 light = 0;
                [branch] if (!(lamp.w == 0 || z <= .1 || z >= 34 || x > 2 + .9 * z))
                {
                    float y = p.y - f.y * z;
                    float spread = .47 + .28 * max(z, 0);
                    float across = (x - .58 - .075 * z) / spread;
                    half beam = exp2(-1.73 * across * across) * smoothstep(.1, 2.7, z);
                    beam *= 1 - smoothstep(-.46, .09, y + .014 * z);
                    beam *= (1 - smoothstep(18, 34, z)) * 92 / (66 + z * z);

                    // Reflect the view ray onto the headlamp plane. Both vehicles
                    // have lens centres about 53 cm either side of the centreline.
                    // Keep the miss distance scaled by incidence at grazing angles.
                    float facing = saturate(-dot(ray, f));
                    float3 miss = p * facing + z * ray;
                    float2 error = float2(abs(dot(miss.xz, right)) - .53 * facing, .28 * miss.y);
                    float width = .052 + .014 * z;
                    half glint = exp2(-dot(error, error) / (width * width)) * facing * wet;
                    light = lamp.w * half3(1, .67, .35) * beam * (paint + .58 * glint);
                }
                return light;
            }

            // One opt-in enclosed canopy. A reflection still sees the real
            // outdoor atlas if its ray exits through the open bay door.
            float2 CoverFrame(float2 position)
            {
                float s = _PragueCoverPose.z, c = _PragueCoverPose.w;
                return float2(c * position.x - s * position.y, s * position.x + c * position.y);
            }

            half2 CoverLight(float3 pos, float3 ray, inout half3 env)
            {
                // One exit point: FXC flags an early return inside a dynamic
                // branch as a potentially uninitialized result.
                half2 light = half2(0, 1);
                UNITY_BRANCH if (!(_PragueCoverBox.w < .5))
                {
                    float2 local = CoverFrame(pos.xz - _PragueCoverPose.xy);
                    float d = -local.y;
                    float3 portal = _PragueCoverPortal.xyz;
                    float floorY = portal.z + local.x * _PragueCoverPortal.w;
                    // Retain a centimetre of tolerance on the drawn inner planes.
                    float halfSpan = max(_PragueCoverBox.x, max(abs(_PragueCoverBack.x), abs(_PragueCoverBack.y)));
                    UNITY_BRANCH if (!(d <= 0 || d > _PragueCoverBox.y + .012 ||
                        abs(local.x) > halfSpan + .018 || pos.y < floorY - .025 || pos.y > _PragueCoverBox.z + .012))
                    {
                        float2 side = lerp(float2(-_PragueCoverBox.x, _PragueCoverBox.x), _PragueCoverBack.xy,
                            saturate(d / _PragueCoverBox.y));
                        float across = saturate((local.x - side.x) / (side.y - side.x));
                        float back = lerp(_PragueCoverBack.z, _PragueCoverBack.w, across);
                        float edge = min(min(local.x - side.x, side.y - local.x), back - d);
                        UNITY_BRANCH if (!(edge < -.016))
                        {
                            half enclosed = smoothstep(0, .70, d);
                            float2 localRay = CoverFrame(ray.xz);
                            float exitT = d / max(.001, localRay.y);
                            float exitX = local.x + localRay.x * exitT;
                            float exitY = pos.y + ray.y * exitT;
                            float exitFloor = portal.z + exitX * _PragueCoverPortal.w;
                            float clearance = min(portal.x - abs(exitX), min(exitY - exitFloor, portal.y - exitY));
                            half opening = localRay.y > 0 ? smoothstep(-.06, .10, clearance) : 0;
                            // Approximate the reflected room plane from the same measured
                            // bounds. A broad doorway bounce keeps enamel and mirrors
                            // legible without reflecting an outdoor sky through the slab.
                            float sideSpan = localRay.x > 0 ? side.y - local.x : local.x - side.x;
                            float sideT = max(0, sideSpan) / max(.001, abs(localRay.x));
                            float depthSpan = localRay.y > 0 ? d : back - d;
                            float endT = max(0, depthSpan) / max(.001, abs(localRay.y));
                            float floorRay = ray.y - localRay.x * _PragueCoverPortal.w;
                            float floorT = floorRay < -.001 ? max(0, pos.y - floorY) / -floorRay : 8192;
                            float roofT = ray.y > .001 ? max(0, _PragueCoverBox.z - pos.y) / ray.y : 8192;
                            float wallT = min(sideT, endT);
                            float t = min(wallT, min(floorT, roofT));
                            half fill = 1 - smoothstep(.12, 5.1, d - localRay.y * t);
                            half reflectance = roofT <= t ? .69 : floorT <= t ? .86 : 1;
                            half3 bounce = half3(.090, .083, .078) + fill * half3(.14, .112, .077);
                            if (_PragueWeather == Overcast) bounce *= half3(.80, .86, .97);
                            if (_PragueWeather == BlueHour) bounce *= half3(.24, .28, .39);
                            if (_PragueWeather == Night) bounce *= half3(.08, .11, .16);
                            env = lerp(env, bounce * reflectance, enclosed * (1 - opening));

                            // The mouth lets sky fill in, then room bounce takes over.
                            half shade = .66 * smoothstep(0, 4.9, d);
                            half contact = 1 - .34 * (1 - smoothstep(.01, .31, edge)) *
                                (1 - smoothstep(.014, .085, abs(pos.y - floorY))) * enclosed;
                            light = half2(shade, contact);
                        }
                    }
                }
                return light;
            }

            #include "PragueRoom.hlsl"
            #include "PragueRainGlass.hlsl"

            half4 BakeryGlass(half3 env, half3 glint, half3 n, half3 eye, half3 sun, half fog)
            {
                // A clear slab has two reflecting interfaces. Keep a small
                // loss in the body and a little transmission at grazing.
                half edge = 1 - saturate(dot(n, eye));
                half front = .04h + .96h * Pow4(edge) * edge;
                half mirror = 1.88h * front / (1 + front);
                half absorption = .025h + .008h * edge;
                half alpha = mirror + absorption * (1 - mirror);
                // Tone-map the reflected street before weighting it for the
                // existing straight-alpha blend. The display-space highlight
                // needs its own coverage, even on a nearly clear front view.
                half3 street = Atmosphere(env * half3(.96h, .99h, 1), fog, eye, sun);
                half3 gleam = MixFogColor(saturate(glint * .5h), half3(0,0,0), fog);
                half weight = min(.0966h, 1 - alpha);
                alpha += weight * max(gleam.r, max(gleam.g, gleam.b));
                return half4((mirror * street + weight * gleam) / alpha, alpha);
            }

            half3 AndelCrossingPaint(half3 pigment, half grain, float3 pos)
            {
                float fade = 1 - smoothstep(6, 18, distance(GetCameraPositionWS().xz, pos.xz));
                // Metre coordinates of the two carriageways at the Plzeňská
                // zebra. The four paths use an estimated 1.56 m tyre track.
                float2 q = pos.xz - float2(-95.27, -11.455);
                float2 centre = float2(-5.791, 4.165) + float2(.0988, .10385) * q.x;
                float2 tyre = abs(abs(q.y - centre) - .784);
                float pattern = sin(31 * q.x + 9 * q.y) * sin(21 * q.y - 7 * q.x);
                float track = 1 - smoothstep(.066, .32, min(tyre.x, tyre.y) + .032 * pattern);
                half abrasion = .58h * track * fade * lerp(1, .59h, smoothstep(.48h, .99h, grain));
                return lerp(pigment, half3(.108h, .090h, .070h), abrasion);
            }

            static const float RoadContactFinish = 16;

            float2 AsphaltDetail(float2 xz, float viewDistance)
            {
                // Use explicit gradients so the near-field branch can skip
                // the fetch at grazing angles without breaking mip selection.
                float2 uv = float2(.9205 * xz.x - .3907 * xz.y, .3907 * xz.x + .9205 * xz.y) / .64;
                float2 dx = ddx(uv), dy = ddy(uv);
                float footprint = max(dot(dx, dx), dot(dy, dy)) * (256 * 256);
                float strength = (1 - smoothstep(4, 64, footprint)) * (1 - smoothstep(5, 12, viewDistance));
                // One exit point: FXC flags an early return inside a dynamic
                // branch as a potentially uninitialized result.
                float2 detail = 0;
                UNITY_BRANCH if (strength > 0)
                {
                    float2 grain = SAMPLE_TEXTURE2D_GRAD(_ContactDetail, sampler_BaseMap, uv, dx, dy).rg;
                    detail = (grain - 128.0 / 255.0) * strength;
                }
                return detail;
            }

            half4 SurfaceFragment(SurfaceDataPD input, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 pos = input.positionWS;
                UNITY_BRANCH if (_Finish == 14) return RoomSurface(input);
                // Show the real street beyond the windows. The old exterior
                // wall still casts its shadow. No second camera is needed.
                if (_PragueRoomFront.w > 0) clip(dot(pos.xz, _PragueRoomFront.xy) + _PragueRoomFront.z);
                float2 mapUV = input.uv;
                // The same press-glass atlas has white lenses on the left
                // and tail lenses on the right. The saloon lamps stay put.
                if (_PragueTramEnd < -.5) mapUV.x -= .5;
                else if (_PragueTramEnd > .5 && TransformWorldToObject(pos).z > 6.99) mapUV.x += .5;
                half4 texel = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, mapUV);
                half4 paint = input.color * texel;
                if (_Mode == 1) clip(paint.a - 0.47);
                UNITY_BRANCH if (_Finish == 15) paint.rgb = AndelCrossingPaint(paint.rgb, texel.a, pos);
                half fog = InitializeInputDataFog(float4(pos, 1), 0);
                if (_Contact > 0.5)
                {
                    paint.a *= 1.73 - .73 * paint.a;
                    return half4(MixFog(paint.rgb, fog), paint.a);
                }
                half3 v = GetWorldSpaceNormalizeViewDir(pos);
                if (_Mode == 3)
                {
                    if (_PragueWeather >= BlueHour)
                    {
                        if (_Finish == 3)
                            paint.rgb *= _BaseColor.r > 1 ? 1.85 : .21;
                        else if (_Finish == 0 && paint.r > .95 && paint.g > .64 && paint.b > .39)
                            paint.rgb *= half3(5.8, 2.33, .73);
                    }
                    half3 lens = Atmosphere(paint.rgb, fog, v, _MainLightPosition.xyz);
                    if (_PragueWeather == Night)
                    {
                        // Keep HDR energy at the lamp glass for URP bloom.
                        // Fade it through fog before the lens pass.
                        half3 excess = clamp(paint.rgb - 1, 0, 5);
                        lens += .34 * MixFogColor(excess, half3(0,0,0), fog);
                    }
                    return half4(lens, paint.a);
                }

                half3 n = SafeNormalize(input.normalWS) * IS_FRONT_VFACE(face, 1.0, -1.0);
                Light sun = GetMainLight(TransformWorldToShadowCoord(pos), pos, half4(1, 1, 1, 1));
                sun.color *= half3(1.14, 1.17, 1.23);
                half gloss = _Smoothness;
                half metal = _Metallic;
                half ao = 1, wet = 0, glass = 0;
                half3 plane = n;
                bool asphalt = _Finish == RoadContactFinish;
                bool pavement = asphalt || (_Finish >= 4 && _Finish <= 6);
                if (pavement || _Finish == 7)
                {
                    float2 uv = (pos.xz + float2(432, 2160)) / float2(768, 2352);
                    half3 mask = SAMPLE_TEXTURE2D(_StreetMask, sampler_CityMap, uv).rgb;
                    ao = mask.r;
                    paint.rgb *= mask.g;
                    sun.color *= .55 + .45 * ao;
                    if (pavement)
                    {
                        // A linear height channel holds each crown and joint.
                        // As details recede, fade to the road's mesh normals.
                        float relief = _Finish == 5 ? .007 : _Finish == 6 ? .0029 : .0012;
                        float viewDistance = distance(pos, GetCameraPositionWS());
                        float nearView = 1 - smoothstep(17, 32, viewDistance);
                        half stone = _Finish == 5 ? 1 : 0;
                        half path = _Finish == 6 ? 1 : 0;
                        wet = saturate(.045 + .88 * mask.b + .38 * stone * (1 - texel.a));
                        wet *= (1 - .42 * path);
                        if (_PragueWeather > 0)
                        {
                            half pool = smoothstep(.11, .68, mask.b + .14 * (.5 - texel.a));
                            half film = _PragueWeather == Overcast ? .59 : .29;
                            wet = saturate(film + .46 * pool + .18 * stone * (1 - texel.a));
                            wet *= 1 - .28 * path;
                        }
                        float height = texel.a * relief;
                        UNITY_BRANCH if (asphalt && _ProbePass < .5)
                        {
                            float2 grain = AsphaltDetail(pos.xz, viewDistance);
                            paint.rgb *= 1 + grain.r;
                            height += grain.g * .001;
                        }
                        float3 perturbed = TextureRelief(pos, n, height);
                        n = SafeNormalize(lerp(n, perturbed, nearView * (1 - .62 * wet)));
                        paint.rgb *= (1 - .54 * wet) * (1 - .26 * path);
                        gloss = .23 + .47 * wet;
                        if (_PragueWeather > 0) gloss = .36 + .49 * wet;
                    }
                    else paint.rgb *= half3(.77,.96,.90);
                }
                else if (_Finish == 1)
                {
                    // Deep amber enamel under a neutral, glossy clear layer.
                    paint.rgb *= half3(.88, .52, .53);
                    gloss = .82;
                    metal = .14;
                }
                else if (_Finish == 2)
                {
                    gloss = .85;
                    metal = .94;
                }
                else if (_Finish == 8) paint.rgb *= half3(.77, .95, 1.15);
                else if (_Finish == 10)
                {
                    // Alpha stores a pane mask in the opaque window atlas.
                    glass = 1 - smoothstep(.16, .89, texel.a);
                    gloss = lerp(gloss, .76, glass);
                }

                half variance = saturate(dot(ddx(plane), ddx(plane)) + dot(ddy(plane), ddy(plane)));
                gloss = min(.91, gloss) * (1 - .37 * sqrt(variance));
                half grazing = Pow4(1.0 - saturate(dot(n, v)));
                float3 ray = reflect(-v, n);
                half alignment = saturate(dot(ray, sun.direction));
                half3 env = lerp(half3(.07,.074,.08), half3(.43,.55,.70), saturate(.12 + ray.y));
                if (_ProbePass < .5 && (gloss > .50 || pavement || _Mode == 2))
                {
                    half mip = clamp(6.45 * (1 - gloss) + 3 * sqrt(variance), .55, 6);
                    env = StreetReflection(pos, ray, mip, alignment);
                }

                half2 cover = CoverLight(pos, ray, env);

                if (_PragueWeather == Overcast)
                    sun.color *= half3(.96, .93, .86);
                BRDFData brdf;
                half opacity = paint.a;
                InitializeBRDFData(paint.rgb, metal, half3(0,0,0), gloss, opacity, brdf);
                // No punctual solar highlight through cloud or after sunset.
                half3 direct = LightingPhysicallyBased(brdf, sun, n, v, _PragueWeather > 0);
                if (_Mode == 2)
                {
                    half3 window;
                    half alpha;
                    // Alpha 55 in the shared shop-glass batch tags the bakery.
                    UNITY_BRANCH if (_Finish == 9 && abs(input.color.a * 255 - 55) < .5)
                        return BakeryGlass(env, direct, n, v, sun.direction, fog);
                    {
                        half3 tint = _Finish == 12 ? half3(.72,.81,.83) : half3(.65,.81,.94);
                        window = paint.rgb * .21 + env * tint * (.33 + 1.08 * grazing);
                        window += min(direct, half3(2,1.8,1.6)) * .35;
                        alpha = saturate(opacity * (1.30 + .88 * grazing));
                    }
                    // The GT uses its shaped pane gate. The crossover's own
                    // seat-view surface supplies the (x, s) mask in UV0.
                    UNITY_BRANCH if (_PragueRainGlass.x > 0 && _Finish == 0)
                        RainGlassApply(window, alpha, env, TransformWorldToObject(pos),
                                       TransformWorldToObjectNormal(input.normalWS), input.uv);
                    return half4(Atmosphere(window, fog, v, sun.direction), alpha);
                }

                // Cool sky bounce and a small warm contribution from below
                // preserve distinct sunlit and sheltered sides of the street.
                half3 ambient = SampleSH(n);
                if (_PragueWeather == 0)
                {
                    half3 fill = lerp(half3(.056,.065,.072), half3(.22,.34,.51), n.y * .5 + .5);
                    ambient = (.71 * fill + .31 * ambient * half3(.48,.89,1.45)) * ao;
                }
                if (_PragueWeather == Overcast)
                    ambient = (ambient * .72 + half3(.079, .098, .122)) * ao;
                if (_PragueWeather == BlueHour)
                    ambient = (ambient * .65 + half3(.006, .013, .021)) * ao;
                if (_PragueWeather == Night)
                    ambient = (ambient * .79 + half3(.004, .008, .016)) * ao;
                if (cover.x > 0)
                {
                    half gray = dot(ambient, half3(.2126, .7152, .0722));
                    ambient = lerp(ambient, .49 * gray * half3(1.02, .96, .89), cover.x);
                }
                if (cover.y < 1) ambient *= cover.y;
                half3 indirect = EnvironmentBRDF(brdf, ambient, env * ao * (.27 + .74 * gloss), grazing);
                half3 color = direct + indirect;
                UNITY_BRANCH if (_Finish == 17 && (_PragueWeather == BlueHour || _PragueWeather == Night))
                    color += TramSaloonLight(pos, n, brdf.diffuse);
                if (_Finish == 1)
                {
                    half fresnel = .072 + .41 * grazing;
                    color = color * (1 - fresnel) + env * fresnel;
                }
                else if (_Finish == 8)
                {
                    // Diffuse transmission from the sun through leaf clusters.
                    half scatter = Pow4(saturate(dot(-v, sun.direction)));
                    color += paint.rgb * sun.color * (.18 + .68 * scatter) * sun.shadowAttenuation;
                }
                else if (pavement)
                {
                    half fresnel = .015 + .29 * Pow4(1 - saturate(dot(plane, v)));
                    color = lerp(color, env * ao, fresnel * wet);
                }
                else if (_Finish == 9) color = lerp(color, env * half3(.83,.90,1), .155 + .42 * grazing);
                else if (_Finish == 10) color = lerp(color, env * half3(.68,.86,1), glass * (.27 + .38 * grazing));
                if (_PragueWeather == Overcast && (_Finish == 13 || (_Finish == 10 && input.uv.y < .75)))
                    color += .22 * Interior(input.uv, paint.rgb, glass, input.color.r);
                if (_PragueWeather >= BlueHour)
                {
                    // Derivatives stay in uniform control flow.
                    float3 dpdx = ddx(pos), dpdy = ddy(pos);
                    float2 dcx = ddx(input.uv), dcy = ddy(input.uv);
                    if (_Finish == 10 && (input.uv.y < .125 || input.uv.y >= .75))
                    {
                        float columns = input.uv.y < .125 ? 8 : 16;
                        color += ApartmentRoom(input.uv, pos, v, paint.rgb, glass, input.color.r,
                                               dpdx, dpdy, dcx * float2(columns, 8), dcy * float2(columns, 8), input.color.g);
                    }
                    else
                        color += Interior(input.uv, paint.rgb, glass, input.color.r);
                    // Warm bounce from street level on the GT's vertical panels.
                    if (_Finish == 1)
                        color += paint.rgb * half3(.062, .079, .067) * (1 - .66 * abs(n.y));
                    color += LampLight(pos, n, ray, paint.rgb, wet, gloss, grazing);
                }
                if (_PragueWeather > 0 && (pavement || (_Mode == 1 && n.y > .9)))
                {
                    half3 beams = Beams(pos, paint.rgb, ray, wet, _PragueHead, _PragueForward.xyz);
                    beams += Beams(pos, paint.rgb, ray, wet, _PragueTramHead, _PragueTramForward.xyz);
                    beams += Beams(pos, paint.rgb, ray, wet, _PragueReturnTramHead, _PragueReturnTramForward.xyz);
                    color += beams * (_PragueWeather == Overcast ? .28 : 1);
                }
                return half4(Atmosphere(color, fog, v, sun.direction), 1);
            }
            ENDHLSL
        }

        Pass
        {
            Name "ShadowCaster"
            Tags { "LightMode"="ShadowCaster" }
            ZWrite On
            ZTest LEqual
            ColorMask 0

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex ShadowVertex
            #pragma fragment DepthFragment
            #pragma multi_compile_instancing
            #pragma multi_compile_local_vertex _ PRAGUE_BREEZE
            #pragma multi_compile_vertex _ _CASTING_PUNCTUAL_LIGHT_SHADOW
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Shadows.hlsl"

            float3 _LightDirection;
            float3 _LightPosition;

            DepthData ShadowVertex(Attributes input)
            {
                DepthData o = DepthVertex(input);
                float3 p = TransformObjectToWorld(SurfacePosition(input));
                float3 n = TransformObjectToWorldNormal(input.normalOS);
                #if defined(_CASTING_PUNCTUAL_LIGHT_SHADOW)
                    float3 l = SafeNormalize(_LightPosition - p);
                #else
                    float3 l = _LightDirection;
                #endif
                o.positionCS = ApplyShadowClamping(TransformWorldToHClip(ApplyShadowBias(p, n, l)));
                return o;
            }
            ENDHLSL
        }

        Pass
        {
            Name "DepthOnly"
            Tags { "LightMode"="DepthOnly" }
            ZWrite On
            ColorMask R
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex DepthVertex
            #pragma fragment StreetDepth
            #pragma multi_compile_instancing
            #pragma multi_compile_local_vertex _ PRAGUE_BREEZE
            float4 _PragueRoomFront;
            half4 StreetDepth(DepthData input) : SV_Target
            {
                if (_PragueRoomFront.w > 0 && _Finish != 14)
                    clip(dot(input.plan, _PragueRoomFront.xy) + _PragueRoomFront.z);
                return DepthFragment(input);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
