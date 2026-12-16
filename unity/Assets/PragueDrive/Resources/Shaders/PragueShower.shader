Shader "Prague Drive/Street Shower"
{
    Properties
    {
        [HideInInspector] _ShowerState("Clock, intensity, span", Vector) = (0, 0, 32, 0)
        [HideInInspector] _ShowerTravel("Velocity", Vector) = (0, 0, 0, 0)
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent"
               "Queue"="Transparent-10" "DisableBatching"="True" }
        Pass
        {
            Name "Rain"
            Tags { "LightMode"="UniversalForwardOnly" }
            Cull Off
            ZTest LEqual
            ZWrite Off
            Blend SrcAlpha OneMinusSrcAlpha, Zero One

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex ShowerVertex
            #pragma fragment ShowerFragment
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _ShowerState;
                float4 _ShowerTravel;
                float4x4 _ShowerBody;
            CBUFFER_END

            float _PragueWeather;

            struct Attributes
            {
                float3 origin : POSITION;
                float4 motion : TEXCOORD0;
                float2 corner : TEXCOORD1;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float2 corner : TEXCOORD0;
                half4 tint : COLOR;
            };

            Varyings ShowerVertex(Attributes input)
            {
                Varyings o;
                float time = _ShowerState.x;
                float3 eye = GetCameraPositionWS();
                float size = abs(input.motion.w);
                float3 p = input.origin;
                float3 halfTrail;
                float opacity;
                float radius;
                bool bead = input.motion.y > 0;
                if (bead)
                {
                    // A brief ballistic rebound at a sampled pavement height.
                    float age = frac(time * input.motion.y + input.motion.x) / input.motion.y;
                    float lift = .78 * size;
                    p.y += .008 + age * (lift - 4.905 * age);
                    p.xz += (input.motion.xz - .5) * .62 * age;
                    halfTrail = float3(0, .011, 0);
                    opacity = size * .54 * saturate(1.0 - age * (4.905 / max(lift, .01)));
                    radius = 12;
                }
                else
                {
                    // Only change the tile representative when it is already
                    // transparent. The velocity and phase are in world space.
                    float span = _ShowerState.z * (input.motion.w < 0 ? .5 : 1);
                    p += input.motion.xyz * time;
                    p -= span * floor((p - eye) / span + .5);
                    halfTrail = (input.motion.xyz - _ShowerTravel.xyz) * (.006 + .005 * size);
                    opacity = .36 * size;
                    radius = span * .5;
                }
                float3 local = mul(_ShowerBody, float4(p, 1)).xyz;
                // Leave clearance for both ends of the trail even at top speed.
                float edge = max(max(abs(local.x) - 1.35, abs(local.z) - 2.55), local.y - 1.28);
                float distanceToEye = length(p - eye);
                opacity *= smoothstep(0, .44, edge) * (1 - smoothstep(radius * .67, radius, distanceToEye));
                float4 centre = TransformWorldToHClip(p);
                opacity *= smoothstep(1.35, 3.1, centre.w) * _ShowerState.y;
                o.corner = input.corner;
                if (opacity <= 0)
                {
                    o.positionCS = float4(0, 0, 0, 1);
                    o.tint = 0;
                    return o;
                }

                // Offset perpendicular to the projected trajectory. A soft
                // pixel-wide core stays legible at the far end of the street.
                float4 d = mul(UNITY_MATRIX_VP, float4(halfTrail, 0));
                float2 axis = (centre.w * d.xy - d.w * centre.xy) * _ScreenParams.xy;
                float2 side = float2(-axis.y, axis.x) * rsqrt(max(dot(axis, axis), 1e-8));
                float pixels = bead ? 1.6 : 1.0 + .65 * size;
                pixels *= clamp(_ScreenParams.y / 960, .95, 1.6);
                // Limit the longest glints when using a telephoto lens or
                // looking sideways at speed, independently of the frame rate.
                d *= min(1, .074 * _ScreenParams.y * centre.w * centre.w / max(length(axis), 1e-4));
                o.positionCS = centre + input.corner.y * d;
                o.positionCS.xy += input.corner.x * side * (2 * pixels * o.positionCS.w) / _ScreenParams.xy;
                half3 sky = _PragueWeather == 2 ? half3(.28, .43, .66) :
                            _PragueWeather == 1 ? half3(.64, .76, .87) : half3(.94, .83, .69);
                o.tint = half4(sky, opacity);
                return o;
            }

            half4 ShowerFragment(Varyings input) : SV_Target
            {
                float2 falloff = saturate(1 - input.corner * input.corner);
                return half4(input.tint.rgb, input.tint.a * falloff.x * falloff.x * falloff.y);
            }
            ENDHLSL
        }
    }
}
