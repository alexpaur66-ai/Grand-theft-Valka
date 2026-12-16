Shader "Prague Drive/Rear Glass"
{
    Properties
    {
        [NoScaleOffset] _BaseMap("Rear camera", 2D) = "black" {}
    }
    SubShader
    {
        Tags { "RenderPipeline"="UniversalPipeline" "RenderType"="Opaque" }
        Pass
        {
            Name "RearGlass"
            Tags { "LightMode"="UniversalForwardOnly" }
            HLSLPROGRAM
            #pragma target 3.5
            #pragma vertex MirrorVertex
            #pragma fragment MirrorFragment
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            TEXTURE2D(_BaseMap);
            SAMPLER(sampler_BaseMap);

            struct MirrorData
            {
                float4 positionCS : SV_POSITION;
                float2 uv : TEXCOORD0;
            };

            MirrorData MirrorVertex(float3 positionOS : POSITION, float2 uv : TEXCOORD0)
            {
                MirrorData o;
                o.positionCS = TransformObjectToHClip(positionOS);
                o.uv = uv;
                return o;
            }

            half4 MirrorFragment(MirrorData input) : SV_Target
            {
                // The world shader has already applied fog and exposure.
                half3 reflected = SAMPLE_TEXTURE2D(_BaseMap, sampler_BaseMap, input.uv).rgb;
                return half4(reflected * half3(.88, .94, .98), 1);
            }
            ENDHLSL
        }
    }
}
