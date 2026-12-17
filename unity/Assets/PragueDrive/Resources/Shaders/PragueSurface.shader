Shader "Prague Drive/Surface"
{
    Properties
    {
        [MainTexture] _BaseMap("Surface", 2D) = "white" {}
        [MainColor][HDR] _BaseColor("Linear tint", Color) = (1, 1, 1, 1)
        [NoScaleOffset] _CityMap("District reflections", 2D) = "grey" {}
        [NoScaleOffset] _StreetMask("Ground occlusion, wear, wetness", 2D) = "white" {}
        [HideInInspector] _ProbePass("Capture static geometry", Float) = 0
        [HideInInspector] _Finish("Material group", Float) = 0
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

        CBUFFER_START(UnityPerMaterial)
            float4 _BaseMap_ST;
            float4 _BaseColor;
            float _Metallic, _Smoothness, _Mode, _Contact;
            float _Cull, _SrcBlend, _DstBlend, _ZWrite;
            float _Finish, _ProbePass;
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
            float4 _PragueLamps[8];
            float4 _PragueHead, _PragueForward;
            float4 _PragueTramHead, _PragueTramForward;
            float4 _PragueRoomFront, _PragueRoomLight;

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
                    if (_PragueWeather == Overcast) return env * half3(.86, .98, 1.12);
                    if (_PragueWeather == Night)
                    {
                        half3 reflected = env * half3(.045, .081, .178);
                        // The cool spot tracks the new light, even on a turn.
                        return reflected + half3(.065, .095, .16) * Pow4(Pow4(Pow4(alignment)));
                    }
                    half west = Pow4(saturate(-ray.x));
                    half3 tint = half3(.118, .219, .384) + half3(.192, .068, .025) * west;
                    return env * tint;
                }
                // The baked atlas contains a clipped sun. Restore the
                // diffuse sun halo for the BRDF, separately from direct specular.
                env *= half3(1.05, 1.12, 1.19) + smoothstep(0.25, 0.85, ray.y) * 0.18;
                env += half3(0.42, 0.27, 0.125) * Pow4(Pow4(alignment));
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
            half3 Beams(float3 pos, half3 paint, float3 ray, half wet, float4 lamp, float3 f)
            {
                float3 p = pos - lamp.xyz;
                float z = dot(p, f);
                float2 right = float2(f.z, -f.x);
                float x = abs(dot(p.xz, right));
                [branch] if (lamp.w == 0 || z <= .1 || z >= 34 || x > 2 + .9 * z) return 0;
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
                return lamp.w * half3(1, .67, .35) * beam * (paint + .58 * glint);
            }

            #include "PragueRoom.hlsl"

            half4 SurfaceFragment(SurfaceDataPD input, FRONT_FACE_TYPE face : FRONT_FACE_SEMANTIC) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float3 pos = input.positionWS;
                UNITY_BRANCH if (_Finish == 14) return RoomSurface(input);
                // Show the real street beyond the windows. The old exterior
                // wall still casts its shadow. No second camera is needed.
                if (_PragueRoomFront.w > 0) clip(dot(pos.xz, _PragueRoomFront.xy) + _PragueRoomFront.z);
                half4 texel = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv);
                half4 paint = input.color * texel;
                if (_Mode == 1) clip(paint.a - 0.47);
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
                bool pavement = _Finish >= 4 && _Finish <= 6;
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
                        float nearView = 1 - smoothstep(17, 32, distance(pos, GetCameraPositionWS()));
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
                        float3 perturbed = TextureRelief(pos, n, texel.a * relief);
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

                if (_PragueWeather == Overcast)
                    sun.color *= half3(.96, .93, .86);
                BRDFData brdf;
                half opacity = paint.a;
                InitializeBRDFData(paint.rgb, metal, half3(0,0,0), gloss, opacity, brdf);
                // No punctual solar highlight through cloud or after sunset.
                half3 direct = LightingPhysicallyBased(brdf, sun, n, v, _PragueWeather > 0);
                if (_Mode == 2)
                {
                    half3 tint = _Finish == 12 ? half3(.72,.81,.83) : half3(.65,.81,.94);
                    half3 window = paint.rgb * .21 + env * tint * (.33 + 1.08 * grazing);
                    window += min(direct, half3(2,1.8,1.6)) * .35;
                    half alpha = saturate(opacity * (1.30 + .88 * grazing));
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
                half3 indirect = EnvironmentBRDF(brdf, ambient, env * ao * (.27 + .74 * gloss), grazing);
                half3 color = direct + indirect;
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
