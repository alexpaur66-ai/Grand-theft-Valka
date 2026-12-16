Shader "Prague Drive/Tyre Marks"
{
    Properties
    {
        [HideInInspector] _SkidClock("Drive time", Float) = 0
        [HideInInspector] _SkidInverseLifetime("Inverse lifetime", Float) = 0.08333333
        [HideInInspector] _SkidInverseClockPeriod("Inverse clock period", Float) = 0.00390625
    }

    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Transparent" "Queue"="Transparent-20" }

        Pass
        {
            Name "Tyre rubber"
            Tags { "LightMode"="UniversalForwardOnly" }
            Cull Back
            ZTest LEqual
            ZWrite Off
            Offset -1, -1
            // Multiply the lit road and preserve the camera target's alpha.
            Blend Zero SrcColor, Zero One

            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex SkidVertex
            #pragma fragment SkidFragment
            #include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float _SkidClock;
                float _SkidInverseLifetime;
                float _SkidInverseClockPeriod;
            CBUFFER_END

            float _PragueWeather;

            struct Attributes
            {
                float3 positionOS : POSITION;
                float4 tread : TEXCOORD0;
            };

            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 positionWS : TEXCOORD0;
                float3 tread : TEXCOORD1;
                UNITY_VERTEX_OUTPUT_STEREO
            };

            Varyings SkidVertex(Attributes input)
            {
                Varyings output;
                UNITY_INITIALIZE_VERTEX_OUTPUT_STEREO(output);
                output.positionWS = TransformObjectToWorld(input.positionOS);
                output.positionCS = TransformWorldToHClip(output.positionWS);
                float age = frac((_SkidClock - input.tread.y) * _SkidInverseClockPeriod)
                    / _SkidInverseClockPeriod;
                float opacity = input.tread.z * saturate(1.0 - age * _SkidInverseLifetime);
                output.tread = float3(input.tread.x, opacity, input.tread.w);
                return output;
            }

            // Low-contrast grain is anchored to the street through bends and
            // across adjoining strips. Suppress it as the pixels get larger.
            float Grain(float2 p)
            {
                float2 cell = floor(p);
                float2 f = frac(p);
                f = f * f * (3.0 - 2.0 * f);
                float4 hash = frac(sin(cell.x * 41.7 + cell.y * 123.2
                    + float4(0.0, 41.7, 123.2, 164.9)) * 754.317);
                return lerp(lerp(hash.x, hash.y, f.x), lerp(hash.z, hash.w, f.x), f.y);
            }

            half4 SkidFragment(Varyings input) : SV_Target
            {
                UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(input);
                float across = abs(input.tread.x - .5);
                float edge = 1.0 - smoothstep(.30, .50, across);
                float ribs = .80 + .20 * smoothstep(.05, .21, across);
                float2 noisePosition = input.positionWS.xz * 17.0;
                float grainVisibility = 1.0 - saturate(max(length(ddx(noisePosition)), length(ddy(noisePosition))));
                float grain = lerp(.5, Grain(noisePosition), grainVisibility);
                float tread = lerp(.82, 1.0, grain) * lerp(1.0, .77 + .27 * grain, input.tread.z);

                float weather = _PragueWeather == 1.0 ? .51 : _PragueWeather >= 2.0 ? .58 : .67;
                float haze = InitializeInputDataFog(float4(input.positionWS, 1.0), 0.0);
                float visible = MixFogColor(half3(1.0, 1.0, 1.0), half3(0.0, 0.0, 0.0), haze).r;
                float darkness = input.tread.y * edge * ribs * tread * weather * visible;
                return half4(1.0 - darkness * half3(.97, 1.0, 1.0), 1.0);
            }
            ENDHLSL
        }
    }
}
