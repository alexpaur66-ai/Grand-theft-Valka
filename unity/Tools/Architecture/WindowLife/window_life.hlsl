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

