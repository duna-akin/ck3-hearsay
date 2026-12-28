import itertools
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
from hearsay_ranges import CONFIDANT, KNOWN, RELIABLE  # noqa: E402
from hearsay_ranges import effective_offsets, grade_of, grade_range, mark_of, range_text, range_words  # noqa: E402

VANILLA_BREAKDOWN = "SkillItem.GetSkillBreakdownTooltip"
VANILLA_EFFECTS = "SkillItem.GetSkillEffects"


class TestLoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.keys = gen_loc.build()

    def test_gui_grade_matches_bands(self):
        for value in range(0, 101):
            self.assertEqual(gen_loc.gui_grade(value), grade_of(value), value)

    def test_every_display_code_has_both_leaves(self):
        for state, frame, value in itertools.product(gen_loc.STATES, range(12), range(0, 41)):
            code = gen_loc.display_code(state, frame, value)
            self.assertIn(f"HSY_V{code}", self.keys, (state, frame, value))
            self.assertIn(f"HSY_W{code}", self.keys, (state, frame, value))

    def test_value_leaf_matches_logic(self):
        for state, frame, value in itertools.product(gen_loc.STATES, range(10), range(0, 27)):
            cert, best, o3, b = gen_loc.unpack(state)
            if cert == 2.5 and best == frame - 1:
                cert = 3  # the one thing they are known for
            text = self.keys[f"HSY_V{gen_loc.display_code(state, frame, value)}"]
            if cert == 0:
                self.assertEqual(text, "#DIE1 #weak ?#!#!")
            else:
                low, high = grade_range(grade_of(value), cert, *effective_offsets(o3, b, frame))
                sign = ("-", "", "", "+")[mark_of(value)] if cert == 3.5 else ""
                self.assertEqual(text, range_text(low, high, sign), (state, frame, value))

    def test_each_state_is_one_level(self):
        """Packed as in hearsay_state, so no two levels share a number and the thresholds hold."""
        seen = {}
        for cert, o3, b in itertools.product((0, 1, 2, 2.5, 3, 3.5), range(3), range(2)):
            for best in range(5 if cert == 2.5 else 1):
                state = int(cert * 60) + best * 6 + o3 * 2 + b
                self.assertNotIn(state, seen)
                seen[state] = cert
                self.assertEqual(gen_loc.unpack(state), (cert, best, o3, b))
                self.assertEqual(state >= RELIABLE, cert >= 3)
                self.assertEqual(state >= CONFIDANT, cert >= 3.5)
        self.assertEqual(sorted(seen), sorted(gen_loc.STATES))
        self.assertLess(max(seen) + 6 * 3, KNOWN)

    def test_a_sign_says_where_in_the_letter(self):
        text = {v: self.keys[f"HSY_V{gen_loc.display_code(CONFIDANT, 1, v)}"] for v in range(12, 25)}
        self.assertEqual([re.sub(r"#\w+ |#!", "", text[v]) for v in (12, 13, 14, 15, 16, 17, 20, 21, 24)],
                         ["C+", "B-", "B", "B", "B+", "A-", "A+", "S-", "S+"])
        self.assertIn("Good, and close to Excellent", self.keys[f"HSY_W{gen_loc.display_code(CONFIDANT, 1, 16)}"])
        self.assertIn("Good, though only just", self.keys[f"HSY_W{gen_loc.display_code(CONFIDANT, 1, 13)}"])

    def test_word_leaf_names_range_and_source(self):
        text = self.keys[f"HSY_W{gen_loc.display_code(2 * 60, 1, 14)}"]
        low, high = grade_range(3, 2, *effective_offsets(0, 0, 1))
        self.assertIn(f"Said to be {range_words(low, high)}.", text)
        self.assertIn("Your sources: rumor.", text)
        self.assertTrue(text.startswith("#T Diplomacy#!\\n"))
        unknown = self.keys[f"HSY_W{gen_loc.display_code(0, 2, 14)}"]
        self.assertIn("You know nothing reliable", unknown)

    def test_top_level_value_expression(self):
        value = self.keys["SKILL_ITEM_VALUE"]
        self.assertIn("Character.MakeScope.ScriptValue( 'hearsay_state' )", value)
        self.assertIn("IntToString( SkillItem.GetValue )", value)
        self.assertIn("Localize( Concatenate( 'HSY_V'", value)

    def test_vanilla_tooltip_preserved_when_known(self):
        tooltip = self.keys["SKILL_ITEM_TOOLTIP"]
        self.assertIn(VANILLA_BREAKDOWN, tooltip)
        self.assertIn(VANILLA_EFFECTS, tooltip)
        self.assertEqual(self.keys["HEARSAY_TT_EFFECTS"], "\\n\\n#S Effects:#!\\n")

    def test_leaves_have_no_data_access(self):
        for key, text in self.keys.items():
            if key.startswith(("HSY_V", "HSY_W", "HEARSAY_TT")):
                self.assertNotIn("[", text, key)

    def test_brackets_balanced(self):
        for key, text in self.keys.items():
            self.assertEqual(text.count("["), text.count("]"), key)
            self.assertEqual(text.count("("), text.count(")"), key)

    def test_written_file(self):
        path = gen_loc.main()
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        self.assertTrue(raw.startswith("\ufeffl_english:\n"))
        self.assertEqual(len(re.findall(r"^ SKILL_ITEM_VALUE:", raw, re.M)), 1)


if __name__ == "__main__":
    unittest.main()
