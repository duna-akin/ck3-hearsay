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


def tasks():
    return _blocks("common/council_tasks/hearsay_council_tasks.txt")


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

    # --- Task 3: the council task ---
    def test_task_shape(self):
        t = tasks()["task_hearsay_gather_intel"]
        for needle in ("position = councillor_spymaster", "task_type = task_type_county",
                       "county_target = all", "task_progress = task_progress_percentage",
                       "restart_on_finish = yes", "skill = intrigue", "monthly_on_action = hearsay_intel_monthly"):
            self.assertIn(needle, t)
        self.assertRegex(t, r"ai_will_do = \{\s*value = 0\s*\}")

    def test_potential_county_rule(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("scope:county.holder = { hearsay_intel_target_trigger = yes }", t)

    def test_valid_county_needs_work(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_next_step > 0", t)

    def test_progress_uses_value_and_lying_low(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_monthly_progress", t)
        self.assertIn("has_variable = hearsay_intel_lying_low", values()["hearsay_intel_monthly_progress"])

    def test_task_ends_when_done(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_apply_step_effect = yes", t)
        self.assertIn("set_council_task = { task_type = task_disrupt_schemes }", t)

    def test_task_loc(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for key in ("task_hearsay_gather_intel", "task_hearsay_gather_intel_desc", "task_hearsay_gather_intel_effect_desc",
                    "hearsay_intel_nothing_left"):
            self.assertIn(f" {key}:", yml)
