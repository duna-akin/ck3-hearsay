import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import lint  # noqa: E402

ROOT = lint.ROOT


def blocks(rel):
    return lint.top_level_blocks((ROOT / rel).read_text(encoding="utf-8"))


class TestScript(unittest.TestCase):
    def test_lint_rejects_double_bom(self):
        bad = [p for p in lint.lint() if "BOM" in p]
        self.assertEqual(bad, [])
        for path in list(lint.script_files()) + list(lint.loc_files()):
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf"), path)

    def test_known_state_codes_resolve_to_defined_empty_keys(self):
        keys = gen_loc.build()
        for state in range(24, 30):
            for frame in range(10):
                code = gen_loc.display_code(state, frame, 14)
                self.assertEqual(keys.get(f"HSY_V{code}"), "", (state, frame))
                self.assertEqual(keys.get(f"HSY_W{code}"), "", (state, frame))
        self.assertIn("Min_int32( FixedPointToInt", keys["SKILL_ITEM_VALUE"])

    def test_death_stores_auto_known_before_succession(self):
        oa = blocks("common/on_action/hearsay_on_actions.txt")
        self.assertIn("hearsay_on_death", oa.get("on_death", ""))
        self.assertIn("hearsay_store_known_effect", oa["hearsay_on_death"])
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        self.assertIn("hearsay_store_known_effect", effects["hearsay_refresh_effect"])

    def test_player_change_guarded(self):
        body = blocks("common/on_action/hearsay_on_actions.txt")["hearsay_on_player_change"]
        self.assertRegex(body, r"exists\s*=\s*scope:previous_player_character")
        self.assertRegex(body, r"NOT\s*=\s*\{\s*scope:previous_player_character\s*=\s*root\s*\}")

    def test_player_change_does_nothing_without_real_previous_character(self):
        body = blocks("common/on_action/hearsay_on_actions.txt")["hearsay_on_player_change"]
        guard_start = body.index("scope:previous_player_character = root")
        self.assertEqual(body.count("hearsay_start_effect"), 1)
        self.assertGreater(body.index("hearsay_start_effect"), guard_start)
        depth_at_start = body[:body.index("hearsay_start_effect")].count("{") - body[:body.index("hearsay_start_effect")].count("}")
        self.assertGreaterEqual(depth_at_start, 2, "hearsay_start_effect must sit inside the guard's if block")

    def test_ticker_weekly_with_monthly_rumor_roll(self):
        body = blocks("events/hearsay_ticker_events.txt")["hearsay.9000"]
        self.assertRegex(body, r"id\s*=\s*hearsay\.9000\s+days\s*=\s*7\b")
        roll = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_rumor_roll_effect"]
        self.assertIn("hearsay_rumor_month", roll)

    def test_no_debug_logging_shipped(self):
        for path in lint.script_files():
            self.assertNotIn("debug_log", path.read_text(encoding="utf-8"), path)

    def test_release_version(self):
        self.assertIn('version="1.0.0"', (ROOT / "descriptor.mod").read_text())

    def test_tracking_add_has_no_linear_scan(self):
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        self.assertNotIn("is_target_in_global_variable_list", effects["hearsay_set_cert_at_least_effect"])
        self.assertIn("add_to_global_variable_list", effects["hearsay_assign_offsets_effect"])


if __name__ == "__main__":
    unittest.main()
