Shader "Prague Drive/Street Shower"
{
    Properties
    {
        [HideInInspector] _ShowerState("Clock, intensity, span, coach present", Vector) = (0, 0, 32, 0)
        [HideInInspector] _ShowerTravel("GT velocity", Vector) = (0, 0, 0, 0)
        [HideInInspector] _ShowerDropTravel("Streak reference velocity", Vector) = (0, 0, 0, 0)
        [HideInInspector] _ShowerLeft("Left tyre", Vector) = (0, 0, 0, 0)
        [HideInInspector] _ShowerRight("Right tyre", Vector) = (0, 0, 0, 0)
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
                float4 _ShowerLeft, _ShowerRight;
                float4 _ShowerDropTravel;
                float4x4 _ShowerCoach;
                float _ShowerRoofCount;
                // ShowerField.MaxVisibleRoofs. Positions are packed as X, ceiling Y, Z.
                float4 _ShowerRoofCentres[24];
                float4 _ShowerRoofAxes[24];
            CBUFFER_END

            float _PragueWeather;
            float4 _PragueRoomFront;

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

            float RoofClearance(float3 p, float3 halfTrail)
            {
                float clearance = 1;
                [loop]
                for (int i = 0; i < (int)_ShowerRoofCount; ++i)
                {
                    float4 roof = _ShowerRoofAxes[i];
                    float3 delta = p - _ShowerRoofCentres[i].xyz;
                    float2 localX = float2(roof.x, -roof.y);
                    float2 localZ = float2(roof.y, roof.x);
                    float2 centre = float2(dot(delta.xz, localX), dot(delta.xz, localZ));
                    float2 reach = abs(float2(dot(halfTrail.xz, localX), dot(halfTrail.xz, localZ)));
                    float2 edge = abs(centre) - roof.zw - reach - .032;
                    float outside = max(max(edge.x, edge.y), delta.y - abs(halfTrail.y));
                    clearance = min(clearance, smoothstep(0, .13, outside));
                }
                return clearance;
            }

            // A short wake relative to the current patch. Its absolute clock
            // freezes with photos and no history survives a reset or teleport.
            Varyings TyreSpray(Attributes input, float time, half3 sky)
            {
                Varyings o;
                float4 tyre = input.motion.w < 0 ? _ShowerLeft : _ShowerRight;
                if (tyre.w <= 0)
                {
                    o.positionCS = float4(0, 0, 0, 1);
                    o.corner = 0;
                    o.tint = 0;
                }
                else
                {
                    // Age stays below 0.2 s, and longitudinal travel stays below 3.2 m.
                    float rate = abs(input.motion.z);
                    float u = frac(time * rate + input.motion.x);
                    float age = u / rate;
                    float speed = length(_ShowerTravel.xyz);
                    float3 forward = _ShowerTravel.xyz / max(.1, speed);
                    float3 outwards = sign(input.motion.w) * float3(forward.z, 0, -forward.x);
                    float drift = min(speed, 16);
                    float travel = drift * age;
                    float3 path = -forward + outwards * input.origin.z;
                    float3 p = tyre.xyz + outwards * input.origin.x + travel * path;
                    float rise = age * (input.origin.y * min(1.45, speed * .09) - 4.905 * age);
                    p.y += .012 + max(0, rise) * smoothstep(.1, 1.1, travel);

                    // Stretch the glint along the fan, keeping a soft core even
                    // when the camera looks almost straight along its trajectory.
                    bool mist = input.motion.z < 0;
                    float size = abs(input.motion.w);
                    float2 r = mist ? float2(.09, .05) : float2(.0062, .004);
                    float2 offset = input.corner * r * size * (.7 + u);
                    p += UNITY_MATRIX_V[0].xyz * offset.x - UNITY_MATRIX_V[1].xyz * offset.y;
                    p += path * input.corner.y * size * (mist ? .045 : .0019 * drift);
                    o.positionCS = TransformWorldToHClip(p);
                    o.corner = input.corner;
                    float fade = smoothstep(.06, .23, u) * (1 - smoothstep(.4, 1, u));
                    fade *= smoothstep(1.2, 2.4, o.positionCS.w);
                    UNITY_BRANCH
                    if (_ShowerRoofCount > 0) fade *= RoofClearance(p, float3(.06, .02, .06));
                    o.tint = half4(sky, (mist ? .034 : .285) * fade * size * tyre.w * _ShowerState.y);
                }
                return o;
            }

            float CoachClearance(float3 p, float3 halfTrail, float3 seed, bool bead)
            {
                float3 local = mul(_ShowerCoach, float4(p, 1)).xyz;
                float3 reach = abs(mul((float3x3)_ShowerCoach, halfTrail));
                if (bead) reach += abs(mul((float3x3)_ShowerCoach, p - seed));

                // Pad the coach shell and bevel its ends. Fade only when the
                // whole streak and, for rebounds, the pavement seed clear it.
                float2 plan = abs(local.xz) - reach.xz;
                float2 side = plan - float2(1.32, 7.06);
                float edge = max(max(side.x, side.y), local.y - reach.y - 3.20);
                edge = max(edge, plan.x + plan.y - 7.77);
                return smoothstep(0, .22, edge);
            }

            Varyings ShowerVertex(Attributes input)
            {
                Varyings o;
                float time = _ShowerState.x;
                half3 sky = _PragueWeather == 3 ? half3(.16, .245, .39) :
                            _PragueWeather == 2 ? half3(.28, .43, .66) :
                            _PragueWeather == 1 ? half3(.64, .76, .87) : half3(.94, .83, .69);
                if (input.motion.y == 0) return TyreSpray(input, time, sky);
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
                    halfTrail = (input.motion.xyz - _ShowerDropTravel.xyz) * (.006 + .005 * size);
                    opacity = .36 * size;
                    radius = span * .5;
                }
                float3 local = mul(_ShowerBody, float4(p, 1)).xyz;
                if (_PragueRoomFront.w > 0 && dot(p.xz, _PragueRoomFront.xy) + _PragueRoomFront.z < 0)
                    opacity = 0;
                UNITY_BRANCH
                if (_ShowerState.w > 0) opacity *= CoachClearance(p, halfTrail, input.origin, bead);
                // Leave clearance for both ends of the trail even at top speed.
                float edge = max(max(abs(local.x) - 1.35, abs(local.z) - 2.55), local.y - 1.28);
                float distanceToEye = length(p - eye);
                opacity *= smoothstep(0, .44, edge) * (1 - smoothstep(radius * .67, radius, distanceToEye));
                float4 centre = TransformWorldToHClip(p);
                opacity *= smoothstep(1.35, 3.1, centre.w) * _ShowerState.y;
                UNITY_BRANCH
                if (_ShowerRoofCount > 0 && opacity > 0)
                {
                    // A streak cannot protrude through the eave. Also test
                    // the pavement seed so a rebound cannot start in shelter.
                    opacity *= RoofClearance(p, halfTrail);
                    if (bead) opacity *= RoofClearance(input.origin, float3(0, 0, 0));
                }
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
