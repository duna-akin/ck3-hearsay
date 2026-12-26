import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lint  # noqa: E402
from hearsay_intel import (  # noqa: E402
    CATCH_MAX, CATCH_MIN, MAIN_VASSALS, PROGRESS_BASE, PROGRESS_MIN,
    catch_pct, monthly_progress, months_per_step,
)

ROOT = lint.ROOT
VALUES = ROOT / "common/script_values/hearsay_intel_values.txt"


def _blocks(rel):
    return lint.top_level_blocks((ROOT / rel).read_text(encoding="utf-8"))


def triggers():
    return _blocks("common/scripted_triggers/hearsay_triggers.txt")


def effects():
    out = {}
    for path in sorted((ROOT / "common/scripted_effects").glob("*.txt")):
        out.update(lint.top_level_blocks(path.read_text(encoding="utf-8")))
    return out


def values():
    return lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))


class TestIntel(unittest.TestCase):
    def test_progress_pace(self):
        self.assertAlmostEqual(months_per_step(10, 10), 5.0)
        self.assertLess(months_per_step(20, 10), months_per_step(10, 10))
        self.assertEqual(monthly_progress(10, 10, True), 0)
        self.assertEqual(monthly_progress(0, 40, False), PROGRESS_MIN)

    def test_catch_chance(self):
        self.assertEqual(catch_pct(10, 10), 3)
        self.assertEqual(catch_pct(20, 5), 1)
        self.assertEqual(catch_pct(None, 10), 7)
        self.assertEqual(catch_pct(None, 30), 8)

    def test_script_values_match_mirror(self):
        body = values()
        self.assertIn(f"add = {PROGRESS_BASE}", body["hearsay_intel_monthly_progress"])
        self.assertIn(f"min = {PROGRESS_MIN}", body["hearsay_intel_monthly_progress"])
        self.assertIn(f"min = {CATCH_MIN}", body["hearsay_intel_catch_pct"])
        self.assertIn(f"max = {CATCH_MAX}", body["hearsay_intel_catch_pct"])

    def test_formulas_handle_missing_spymaster(self):
        self.assertIn("cp:councillor_spymaster ?=", values()["hearsay_intel_target_spymaster_intrigue"])

    def test_target_trigger(self):
        body = triggers()["hearsay_intel_target_trigger"]
        self.assertIn("hearsay_mil_auto_exact_trigger = no", body)
        self.assertIn("is_landed = yes", body)

    def test_steps_order_and_levels(self):
        eff = effects()["hearsay_intel_apply_step_effect"]
        for needle in ("hearsay_set_mil_at_least_effect = { LEVEL = 2 }",
                       "hearsay_set_cert_at_least_effect = { LEVEL = 3 }",
                       "hearsay_set_mil_at_least_effect = { LEVEL = 3 }"):
            self.assertIn(needle, eff)
        self.assertIn("every_councillor", eff)
        self.assertIn("primary_heir", eff)
        self.assertIn(f"max = {MAIN_VASSALS}", eff)
        self.assertIn("order_by = current_military_strength", eff)

    def test_steps_skip_missing_people(self):
        t = triggers()
        self.assertIn("any_councillor", t["hearsay_intel_step_3_useful_trigger"])
        self.assertIn("any_vassal", t["hearsay_intel_step_4_useful_trigger"])
        nxt = values()["hearsay_intel_next_step"]
        for k in range(1, 6):
            self.assertIn(f"hearsay_intel_step_{k}_useful_trigger = yes", nxt)

    def test_toast_keys_defined(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for k in range(1, 6):
            self.assertIn(f" hearsay_intel_step_{k}_toast:", yml)

    def test_spike_removed(self):
        self.assertEqual([p for p in ROOT.rglob("hearsay_spike*") if ".superpowers" not in p.parts], [])
