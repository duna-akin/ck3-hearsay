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
            found = {
                (int(lv), int(u)): float(v)
                for lv, u, v in re.findall(
                    r"hearsay_mil_level_eff = (\d) hearsay_mil_u_val = (\d+) \} value = ([0-9.]+)", body
                )
            }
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

    def test_spike_removed(self):
        for rel in (
            "common/script_values/hearsay_spike_values.txt",
            "common/customizable_localization/hearsay_spike_loc.txt",
            "localization/replace/english/hearsay_spike_l_english.yml",
            "gui/window_war_overview.gui",
        ):
            self.assertFalse((ROOT / rel).exists(), rel)


if __name__ == "__main__":
    unittest.main()
