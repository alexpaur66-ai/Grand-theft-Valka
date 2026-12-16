Shader "Prague Drive/Sky"
{
    Properties
    {
        _Zenith("Upper sky", Color) = (0.25, 0.48, 0.70, 1)
        _Horizon("Horizon haze", Color) = (0.91, 0.78, 0.62, 1)
        _CloudCoverage("Cloud coverage", Range(0, 1)) = 0.43
        _SunStrength("Sun strength", Range(0, 2)) = 1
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
                // Sub-LSB dither prevents banding on an eight-bit display.
                float dither = frac(52.982 * frac(dot(input.positionCS.xy, float2(.06711, .005838)))) - .5;
                return half4(max(0, sky * _Exposure + dither * .003), 1);
            }
            ENDHLSL
        }
    }
    Fallback Off
}
