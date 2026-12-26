import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lint  # noqa: E402
from hearsay_mil import (  # noqa: E402
    RATIOS,
    U_STEPS,
    factor_high,
    factor_low,
    fmt_range,
    fmt_short,
    mil_range,
    round_down_2sf,
    round_up_2sf,
)

ROOT = lint.ROOT
SAMPLES = (0, 1, 7, 99, 950, 1000, 8200, 12400, 99999, 250000)
VALUES = ROOT / "common/script_values/hearsay_mil_values.txt"


class TestMilRanges(unittest.TestCase):
    def test_truth_inside(self):
        for s in SAMPLES:
            for level in RATIOS:
                for u in range(U_STEPS):
                    low, high = mil_range(s, level, u)
                    self.assertLessEqual(low, s, (s, level, u))
                    self.assertGreaterEqual(high, s, (s, level, u))

    def test_display_above_100k(self):
        for s in (100000, 100001, 149999, 250000, 999999, 1234567):
            for level in RATIOS:
                for u in range(U_STEPS):
                    low, high = mil_range(s, level, u)
                    self.assertEqual((low % 10000, high % 10000), (0, 0), (s, level, u))
                    shown = fmt_range(low, high)
                    self.assertEqual(shown, f"{low // 1000}-{high // 1000}K")
        body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))["hearsay_mil_high"]
        self.assertIn("if = { limit = { hearsay_mil_s >= 100000 } divide = 10000 ceiling = yes multiply = 10000 }", body)

    def test_nested(self):
        for s in SAMPLES:
            for u in range(U_STEPS):
                l1, h1 = mil_range(s, 1, u)
                l2, h2 = mil_range(s, 2, u)
                l3, h3 = mil_range(s, 3, u)
                self.assertTrue(l1 <= l2 <= l3 and h3 <= h2 <= h1, (s, u))

    def test_width(self):
        low, high = mil_range(12400, 1, 5)
        self.assertTrue(2.5 <= high / low <= 3.2, (low, high))
        low, high = mil_range(12400, 3, 5)
        self.assertTrue(1.25 <= high / low <= 1.5, (low, high))

    def test_factor_ladder_is_nested(self):
        text = VALUES.read_text(encoding="utf-8")
        for name in ("hearsay_mil_low_factor", "hearsay_mil_high_factor"):
            body = lint.top_level_blocks(text)[name]
            self.assertLessEqual(body.count("hearsay_mil_level_eff"), 4, name)
            self.assertLess(body.index("hearsay_mil_level_eff >= 4"), body.index("hearsay_mil_level_eff = 1"), name)

    def test_rounding_unit_from_strength(self):
        self.assertEqual(mil_range(12400, 1, 5), (7000, 20000))
        body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))["hearsay_mil_low"]
        self.assertIn("limit = { hearsay_mil_s >= 10000 }", body)
        self.assertNotIn("hearsay_mil_low_raw >=", body)

    def test_quality_shows_level_name(self):
        import gen_mil
        _, keys = gen_mil.build_loc()
        for key in ("hearsay_mil_quality_unknown", "hearsay_mil_q1", "hearsay_mil_q2", "hearsay_mil_q3"):
            self.assertTrue(keys[key].startswith("$hearsay_mil_intel$"), key)
        self.assertIn("HearsayMilLevelName", keys["hearsay_mil_intel"])
        custom, _ = gen_mil.build_loc()
        self.assertIn("HearsayMilRealmNote = {", custom)
        self.assertIn("HearsayMilExactFlag = {", custom)
        dw = custom[custom.index("HearsayMilDwExactFlag = {"):]
        self.assertIn("top_liege = { hearsay_mil_level >= 4 }", dw[:300])
        self.assertEqual(keys["hearsay_mil_flag"], "x")

    def test_rounding(self):
        self.assertEqual(round_down_2sf(8249), 8200)
        self.assertEqual(round_up_2sf(8201), 8300)
        self.assertEqual(round_up_2sf(21000), 21000)
        self.assertEqual(round_down_2sf(7), 7)
        self.assertEqual(round_down_2sf(0), 0)
        self.assertEqual(round_up_2sf(7.2), 8)

    def test_fmt_short(self):
        # Task 1 ruling: vanilla shows plain integers.
        self.assertEqual(fmt_short(950), "950")
        self.assertEqual(fmt_short(8200), "8200")
        self.assertEqual(fmt_short(21000), "21000")
        self.assertEqual(fmt_short(0), "0")

    def test_generated_values_match_table(self):
        text = VALUES.read_text(encoding="utf-8")
        for name, fn in (("hearsay_mil_low_factor", factor_low), ("hearsay_mil_high_factor", factor_high)):
            body = lint.top_level_blocks(text)[name]
            found = {}
            for lv, chunk in re.findall(r"limit = \{ hearsay_mil_level_eff = (\d) \}(.*?)\n\t\}", body, re.S):
                for u, v in re.findall(r"hearsay_mil_u_val = (\d+) \} value = ([0-9.]+)", chunk):
                    found[(int(lv), int(u))] = float(v)
            self.assertEqual(len(found), len(RATIOS) * U_STEPS, name)
            for (lv, u), v in found.items():
                self.assertAlmostEqual(v, fn(lv, u), places=4, msg=(name, lv, u))

    def test_custom_loc_keys_defined(self):
        cl = (ROOT / "common/customizable_localization/hearsay_mil_loc.txt").read_text(encoding="utf-8")
        yml = (ROOT / "localization/english/hearsay_mil_l_english.yml").read_text(encoding="utf-8")
        keys = set(re.findall(r"^ ([A-Za-z0-9_.]+):\d*\s*\"", yml, re.M))
        used = set(re.findall(r"localization_key = (\w+)", cl))
        self.assertTrue(used)
        self.assertEqual(used - keys, set())
        for name in ("HearsayMilStrength", "HearsayMilLevelName", "HearsayMilQuality"):
            self.assertIn(name + " = {", cl)

    def test_strength_keys(self):
        yml = (ROOT / "localization/english/hearsay_mil_l_english.yml").read_text(encoding="utf-8")
        self.assertIn('hearsay_mil_exact: "[ROOT.Char.GetMilitaryStrengthText]"', yml)
        self.assertIn("[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_low')|0]-[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_high')|0]", yml)
        self.assertIn("[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_k_low')|1]-[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_k_high')|1]K", yml)
        self.assertIn("[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_k_low')|0]-[ROOT.Char.MakeScope.ScriptValue('hearsay_mil_k_high')|0]K", yml)
        cl = (ROOT / "common/customizable_localization/hearsay_mil_loc.txt").read_text(encoding="utf-8")
        block = cl[cl.index("HearsayMilStrength = {"):cl.index("HearsayMilLevelName = {")]
        self.assertLess(block.index("hearsay_mil_high >= 10000"), block.index("hearsay_mil_high >= 1000 "))

    def test_k_format(self):
        from hearsay_mil import fmt_range
        self.assertEqual(fmt_range(360, 900), "360-900")
        self.assertEqual(fmt_range(1700, 4400), "1.7-4.4K")
        self.assertEqual(fmt_range(390, 2450), "0.3-2.5K")
        self.assertEqual(fmt_range(4100, 10500), "4-11K")
        self.assertEqual(fmt_range(120000, 150000), "120-150K")
        # Always true: the shown low never exceeds the real low, the shown high never falls short.
        for lo, hi in ((390, 2450), (4150, 10450), (999, 1001), (12345, 54321)):
            a, b = fmt_range(lo, hi).rstrip("K").split("-")
            scale = 1000 if fmt_range(lo, hi).endswith("K") else 1
            self.assertLessEqual(float(a) * scale, lo)
            self.assertGreaterEqual(float(b) * scale, hi)
        body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))
        self.assertIn("floor = yes", body["hearsay_mil_k_low"])
        self.assertIn("ceiling = yes", body["hearsay_mil_k_high"])

    # --- army quality (Task 5) ---
    def test_base_types_from_files(self):
        import gen_mil
        types = gen_mil.base_types()
        for t in ("heavy_infantry", "heavy_cavalry", "archers", "pikemen", "light_cavalry",
                  "skirmishers", "siege_weapon", "archer_cavalry"):
            self.assertIn(t, types)
        self.assertNotIn("vanguard_attribute", types)
        self.assertTrue(all(units for units in types.values()))

    def test_faint_phrase_bands(self):
        from hearsay_mil import faint_phrase
        self.assertEqual(faint_phrase(900, {"heavy_cavalry": 100}),
                         "Said to be mostly levies, with some heavy_cavalry.")
        self.assertEqual(faint_phrase(700, {"heavy_cavalry": 300}),
                         "Said to field a mix of levies and trained soldiers, with some heavy_cavalry.")
        self.assertEqual(faint_phrase(400, {"archers": 50, "heavy_cavalry": 550}),
                         "Said to be known for their trained soldiers, with some heavy_cavalry.")
        self.assertEqual(faint_phrase(950, {"heavy_cavalry": 50}), "Said to be mostly levies.")
        self.assertEqual(faint_phrase(0, {}), "Said to be mostly levies.")

    def test_share_band_contains_truth(self):
        from hearsay_mil import share_band
        for share in (0, 19, 20, 99, 100):
            lo, hi = share_band(share)
            self.assertTrue(lo <= share <= hi and hi - lo == 20, (share, lo, hi))

    def test_quality_keys_defined(self):
        import gen_mil
        custom, keys = gen_mil.build_loc()
        used = set(re.findall(r"localization_key = (\w+)", custom))
        self.assertEqual(used - set(keys), set())
        cl = (ROOT / "common/customizable_localization/hearsay_mil_loc.txt").read_text(encoding="utf-8")
        self.assertEqual(cl.lstrip("\ufeff"), custom)
        names = gen_mil.type_names()
        self.assertEqual(set(names), set(gen_mil.base_types()))
        quality = custom.split("HearsayMilQuality = {")[1].split("\n}\n")[0]
        for level in (1, 2):
            self.assertIn(f"hearsay_mil_level = {level}", quality)
        self.assertIn("fallback = yes\n\t\tlocalization_key = hearsay_mil_q3", quality)

    def test_quality_values_per_type(self):
        import gen_mil
        body = lint.top_level_blocks(
            (ROOT / "common/script_values/hearsay_mil_quality_values.txt").read_text(encoding="utf-8"))
        for t, units in gen_mil.base_types().items():
            n = body[f"hearsay_mil_n_{t}"]
            self.assertIn("add = maa_current_troops_count", n)
            for u in units:
                self.assertIn(f"is_maa_type = {u}", n)
            self.assertIn(f"hearsay_mil_n_{t}_low", body)
            self.assertIn(f"hearsay_mil_n_{t}_high", body)
        self.assertIn("hearsay_mil_others_low", body)
        self.assertIn("min = 0", body["hearsay_mil_others"])
        self.assertIn("max = 100", body["hearsay_mil_maa_share"])

    def test_spike_removed(self):
        for rel in (
            "common/script_values/hearsay_spike_values.txt",
            "common/customizable_localization/hearsay_spike_loc.txt",
            "localization/replace/english/hearsay_spike_l_english.yml",
        ):
            self.assertFalse((ROOT / rel).exists(), rel)
        for path in (ROOT / "gui").rglob("*.gui") if (ROOT / "gui").exists() else []:
            self.assertNotIn("hearsay_spike", path.read_text(encoding="utf-8"), path)


if __name__ == "__main__":
    unittest.main()
