"""Checks for the evening rooms (tasks 104–106) against the real bake.

    cd unity/Tools/EveningRooms && python3 -I -B -m unittest
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evening_rooms as er  # noqa: E402

TEXT = er.SHADER.read_text(encoding="utf-8")
MESH_LIBRARY = er.UNITY / "Assets/PragueDrive/Packs/MeshLibrary.cs"


def function(text, signature):
    start = text.index(signature)
    end = text.index("\n            }\n", start)
    return text[start:end]


def block_after(text, head):
    """The braces block that follows `head`."""
    start = text.index("{", text.index(head))
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            return text[start:i+1]
    raise ValueError(head)


ROWS = er.survey()


class ShaderInterface(unittest.TestCase):
    """105: the change keeps URP macros, properties, weather and light interfaces."""

    def test_surface_properties(self):
        props = re.findall(r"^\s*(?:\[[^\]]*\]\s*)*(_\w+)\(", TEXT[TEXT.index("Properties"):TEXT.index("SubShader")], re.M)
        self.assertEqual(props, ["_BaseMap", "_BaseColor", "_CityMap", "_StreetMask", "_ContactDetail",
                                 "_PragueRainGlass", "_PragueRainWipe", "_ProbePass", "_Finish", "_PragueTramEnd", "_WindowLife",
                                 "_Smoothness", "_Metallic", "_Mode", "_Contact", "_Cull", "_SrcBlend",
                                 "_DstBlend", "_ZWrite"])

    def test_pragmas_and_includes_kept(self):
        for line in (
            '#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"',
            '#include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl"',
            '#include_with_pragmas "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Fog.hlsl"',
            '#include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"',
            "#pragma multi_compile _ _MAIN_LIGHT_SHADOWS _MAIN_LIGHT_SHADOWS_CASCADE _MAIN_LIGHT_SHADOWS_SCREEN",
            "#pragma multi_compile_fragment _ _SHADOWS_SOFT _SHADOWS_SOFT_LOW _SHADOWS_SOFT_MEDIUM _SHADOWS_SOFT_HIGH",
            "#pragma multi_compile_local_vertex _ PRAGUE_BREEZE",
            "float _PragueWeather;",
            "static const float Overcast = 1, BlueHour = 2, Night = 3;",
            "float4 _PragueLamps[8];",
        ):
            self.assertIn(line, TEXT)
        # No new keywords or global uniforms: only the pragmas above.
        self.assertEqual(len(re.findall(r"#pragma multi_compile", TEXT)), 9)
        self.assertNotIn("PRAGUE_ROOMS", TEXT)

    def test_room_is_cheap_and_self_contained(self):
        body = function(TEXT, "half3 ApartmentRoom(")
        for banned in ("SAMPLE_TEXTURE", "for (", "while", "ddx(", "ddy(", "fwidth(", "_PragueLamps", "discard", "clip("):
            self.assertNotIn(banned, body)

    def test_called_only_after_dusk_for_apartment_rows(self):
        self.assertEqual(TEXT.count("ApartmentRoom("), 2)  # definition and one call
        dusk = block_after(TEXT, "if (_PragueWeather >= BlueHour)\n                {\n                    // Derivatives")
        self.assertIn("ApartmentRoom(", dusk)
        call = dusk[dusk.index("if (_Finish == 10"):]
        self.assertTrue(call.startswith("if (_Finish == 10 && (input.uv.y < .125 || input.uv.y >= .75))"))
        # Derivatives are taken before the per-pixel branch.
        self.assertLess(dusk.index("ddx(pos)"), dusk.index("if (_Finish == 10"))
        # Rain keeps the original rule, and the afternoon adds no interior light.
        self.assertIn("color += .22 * Interior(input.uv, paint.rgb, glass, input.color.r);", TEXT)
        self.assertEqual(TEXT.count("Interior(input.uv"), 2)

    def test_constants_mirror_the_shader(self):
        got = er.shader_constants(TEXT)
        self.assertEqual(got["RoomWalls"], er.ROOM_WALLS)
        self.assertEqual(got["RoomLamps"], tuple(tuple(float(c) for c in x) for x in er.ROOM_LAMPS))
        self.assertEqual(got["RoomCloth"], er.ROOM_CLOTH)
        body = function(TEXT, "half3 ApartmentRoom(")
        for snippet in ("occupancy < .30 ? 1 : occupancy < .40 ? .32 : 0",
                        "occupancy >= .40 && occupancy < .48",
                        "-.47 * height - (office ? .40 : .85)",
                        "depth = 3.2 + 2.6 * g2",
                        "half glow = .15 + 1.2 / (1 + .32 * dot(toBulb, toBulb));",
                        "(uint)round(saturate(tint) * 255) * 64 + tile",
                        "office ? 32 + (uint)cell.x : (uint)cell.x + 16 * (7 - (uint)cell.y)",
                        "return room * glass * saturate(.55 + 2.2 * value) * .7;"):
            self.assertIn(snippet, body)

    @unittest.skipUnless(shutil.which("glslangValidator"), "glslangValidator not installed")
    def test_room_function_compiles(self):
        """Compile ApartmentRoom() with the glslang HLSL front end and stub URP helpers."""
        start = TEXT.index("            // Evening rooms behind")
        end = TEXT.index("            // Approximate area lighting")
        source = ("#define real half\nfloat3 _WorldSpaceCameraPos;\nfloat _WindowLife, _ProbePass;\n"
                  "float3 GetCameraPositionWS() { return _WorldSpaceCameraPos; }\n"
                  "half LinearToSRGB(half c) { return c <= .0031308 ? c * 12.92 : 1.055 * pow(abs(c), 1 / 2.4) - .055; }\n"
                  + TEXT[start:end] +
                  "float4 main(float4 sv : SV_POSITION, float3 pos : TEXCOORD0, float2 uv : TEXCOORD1,"
                  " half4 col : TEXCOORD2) : SV_Target\n{\n"
                  "    half3 v = normalize(_WorldSpaceCameraPos - pos);\n"
                  "    float3 dpdx = ddx(pos), dpdy = ddy(pos);\n"
                  "    float2 dcx = ddx(uv) * float2(16, 8), dcy = ddy(uv) * float2(16, 8);\n"
                  "    return float4(ApartmentRoom(uv, pos, v, col.rgb, col.a, col.r, dpdx, dpdy, dcx, dcy, col.g), 1);\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "room.hlsl"
            path.write_text(source, encoding="utf-8")
            done = subprocess.run(["glslangValidator", "-D", "-e", "main", "-S", "frag", "-V",
                                   "-o", str(Path(tmp) / "room.spv"), str(path)],
                                  capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


class RealBakeIsolation(unittest.TestCase):
    """106: material and UV isolation on the baked packs."""

    def test_only_facade_bays_get_the_apartment_finish(self):
        text = MESH_LIBRARY.read_text(encoding="utf-8")
        mapping = re.search(r"SurfaceKind\(.*?\{(.*?)\};", text, re.S).group(1)
        tens = re.findall(r'"([^"]+)" => 10\b', mapping)
        self.assertEqual(tens, ["Smichov/FacadeBays"])
        # Vehicles and the hand-furnished Anděl shops have their own finishes.
        self.assertIn('"Architecture/AndelShops" => 13', mapping)
        self.assertIn('"Car/Lenses" => 3', mapping)
        users = set()
        for path in sorted(er.RES.rglob("*.bytes")):
            try:
                batches = er.read_pack(path)
            except (ValueError, OSError, EOFError):
                continue  # not a PD01 mesh pack
            if any(b["texture"] == er.TEXTURE for b in batches):
                users.add(path.relative_to(er.RES).as_posix())
        self.assertEqual(users, set(er.PACKS))

    def test_every_apartment_quad_stays_in_one_tile(self):
        quads = er.apartment_panes()
        self.assertGreater(len(quads), 25000)
        graded = 0
        for q in quads:
            uv = q["uv"]
            office = uv[0, 1] < .125
            cell = uv*np.array((8 if office else 16, 8))
            # Corners sit inside the 8 px mip gutter, never on a tile edge.
            self.assertEqual(len({tuple(np.floor(c)) for c in cell}), 1, q["id"] if "id" in q else q["quad"])
            frac = cell - np.floor(cell)
            self.assertTrue(np.all((frac > .01) & (frac < .99)))
            # The rule must select a single key over the entire facet and
            # in both colour spaces, independent of distance or photo zoom.
            if office:
                rgb = q["color"][:, :3].astype(float)/255
                delta = rgb[:, 1] - rgb[:, 0]
                linear = er.srgb_to_linear(rgb)
                self.assertTrue(np.all(delta == 0) or np.all(delta > .008))
                self.assertTrue(np.all((linear[:, 1] > linear[:, 0] + .005) == (delta > .005)))
            if not np.all(q["color"][:, 0] == q["color"][0, 0]):
                graded += 1
                self.assertLess(uv[0, 1], .125)
                self.assertTrue(np.all(delta > .005))
        self.assertLess(graded, 40)
        self.assertIn("office && green > tint + .005", TEXT)
        self.assertNotIn("fwidth(input.color.r)", TEXT)

    def test_tile_frames_are_upright_rectangles(self):
        sloped = 0
        for r in ROWS:
            eu, ev = r["eu"]/r["width"], r["ev"]/r["height"]
            self.assertLess(abs(eu[1]), .01)
            # Only 14 sashes on tiles 24–27 lean back (sloped panes).
            if abs(ev[1]) < .99:
                sloped += 1
                self.assertIn(r["tile"], range(24, 28))
                self.assertGreater(abs(ev[1]), .6)
            self.assertLess(abs(float(eu @ ev)), .01)
            self.assertTrue(.4 <= r["width"] <= 6 and .4 <= r["height"] <= 6, r["id"])
        self.assertLess(sloped, 30)

    def test_other_atlas_rows_are_untouched(self):
        """Shops, fascias, accents, garages and doors never enter the room branch."""
        seen = 0
        for pack in er.PACKS:
            for batch in er.read_pack(er.RES / pack):
                if batch["texture"] != er.TEXTURE:
                    continue
                v = batch["uvs"][:, 1]
                rows = (v >= .75) | (v < .125)
                for tri in batch["indices"]:
                    flags = rows[tri]
                    self.assertTrue(flags.all() or not flags.any())
                seen += int((~rows).sum())
        self.assertGreater(seen, 1000)


class Rooms(unittest.TestCase):

    def params(self, tint=240, tile=17, **over):
        p = {k: (v.item() if hasattr(v, "item") else v) for k, v in er.room_params(tint, tile).items()}
        p.update(over)
        return p

    def test_hash_matches_reference_lowbias32(self):
        def ref(a):
            a &= 0xFFFFFFFF
            a ^= a >> 16
            a = (a*0x7feb352d) & 0xFFFFFFFF
            a ^= a >> 15
            a = (a*0x846ca68b) & 0xFFFFFFFF
            return a ^ (a >> 16)
        for a in (0, 1, 224*64+3, 255*64+39, 123456789):
            self.assertEqual(int(er.room_hash(a)), ref(a))

    def test_straight_view_sees_back_wall_steep_view_sees_ceiling(self):
        p = self.params()
        o = np.zeros((3, 2))
        d = np.array([(0, 0, 1), (0, .9, .3), (0, -.9, .3)], float)
        kind, _, _ = er.trace(o, d, 1.2, 2.0, False, p)
        self.assertEqual(list(kind), ["back", "ceiling", "floor"])

    def test_glass_only_and_dark_rooms_stay_dim(self):
        o, d = np.zeros((1, 2)), np.array([(0, 0, 1.)])
        lit = self.params(level=1.0, screen=False, drape=0)
        dark = self.params(level=0.0, screen=False, drape=0)
        self.assertEqual(float(er.shade(o, d, 1.2, 2, False, lit, glass=0).max()), 0)
        a = er.shade(o, d, 1.2, 2, False, lit).sum()
        b = er.shade(o, d, 1.2, 2, False, dark).sum()
        self.assertGreater(b, 0)
        self.assertGreater(a, 6*b)

    def test_far_rooms_settle_on_their_mean(self):
        p = self.params(level=1.0, drape=0)
        o = np.random.default_rng(1).uniform(-.4, .4, (40, 2))
        d = np.column_stack([np.random.default_rng(2).uniform(-.5, .5, (40, 2)), np.ones(40)])
        far = er.shade(o, d, 1.2, 2, False, p, far=1)
        self.assertTrue(np.allclose(far, far[0]))

    def test_occupancy_and_variety_on_the_street(self):
        s = er.summary(ROWS)
        self.assertTrue(.25 <= s["lit_after"] <= .35, s)
        self.assertLess(s["alike_neighbours_after"], s["alike_neighbours_before"]/3)
        self.assertLess(s["unlit_before"] - (1 - s["lit_after"] - s["dim_after"] - s["screen_after"]), .3)

    def test_light_budget_close_to_the_original(self):
        """Mean evening light leaving street-facing sashes, old rule vs new room."""
        facing = er.street_facing(ROWS)[::7]
        bulb = np.array((1, .61, .295))
        old, new = [], []
        for r in facing:
            # Original: bulb x level x (median baked glass luminance .12 + .029) x 2.5
            old.append(float(r["old_level"])*(.12+.029)*2.5*(bulb @ (.2126, .7152, .0722)))
            eye = np.array((r["rx"], r["route_y"]+er.EYE_M, r["rz"]))
            _, rgb, _ = er.view_of(r, eye)
            new.append(float(rgb @ (.2126, .7152, .0722)))
        ratio = np.mean(new)/np.mean(old)
        self.assertTrue(.5 < ratio < 2, ratio)


class Outputs(unittest.TestCase):

    def test_samples_cover_both_priority_areas(self):
        rows = er.samples(ROWS)
        for zone in er.ZONES:
            mine = [r for r in rows if r["zone"] == zone]
            self.assertGreaterEqual(len(mine), 5)
            kinds = {r["room"].split(",")[0].split()[0] for r in mine}
            self.assertTrue({"lit", "dark"} <= kinds, kinds)
            for r in mine:
                self.assertAlmostEqual(r["back"]+r["side"]+r["floor"]+r["ceiling"], 1, delta=.02)
            self.assertTrue(any(r["back"] >= .3 for r in mine), zone)

    def test_committed_outputs_are_current(self):
        self.assertEqual(er.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()
