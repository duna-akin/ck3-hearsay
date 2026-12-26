import itertools
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import gen_sort  # noqa: E402
import gen_traits  # noqa: E402
import gui_patches  # noqa: E402
import lint  # noqa: E402
from hearsay_ranges import effective_offsets, grade_of, grade_range  # noqa: E402

ROOT = lint.ROOT
VALUES = lint.top_level_blocks(gen_sort.build_values())


def evaluate(name, env):
    """Run a generated script value: statements in order, as the game does."""
    if name in env:
        return env[name]
    try:
        return float(name)
    except ValueError:
        pass
    tokens = re.findall(r"[\w.:-]+|>=|=|\{|\}", VALUES[name])

    def run(i, value, active):
        taken = False
        while i < len(tokens) and tokens[i] != "}":
            op = tokens[i]
            if op in ("if", "else_if", "else"):
                i += 3
                ok = True
                if tokens[i] == "limit":
                    if tokens[i + 3] == "has_variable":
                        ok = True
                        assert tokens[i + 6] == "}"
                    else:
                        assert tokens[i + 4] == ">="
                        ok = evaluate(tokens[i + 3], env) >= float(tokens[i + 5])
                        assert tokens[i + 6] == "}"
                    i += 7
                taken = taken and op != "if"
                go = active and ok and not taken
                i, value = run(i, value, go)
                taken = taken or go
                i += 1
                continue
            arg = 0 if tokens[i + 2] == "yes" else evaluate(tokens[i + 2], env) if active else 0
            i += 3
            if active:
                value = {"value": lambda: arg, "add": lambda: value + arg, "subtract": lambda: value - arg,
                         "multiply": lambda: value * arg, "divide": lambda: value / arg, "min": lambda: max(value, arg),
                         "max": lambda: min(value, arg), "modulo": lambda: value % arg,
                         "floor": lambda: value // 1}[op]()
        return i, value

    return run(0, 0, True)[1]


class TestSort(unittest.TestCase):
    def cases(self):
        for (frame, skill), cert, o3, b, v in itertools.product(
                enumerate(gen_sort.SKILLS, 1), range(5), range(3), range(2), range(0, 27)):
            yield frame, skill, cert, o3, b, v, {
                skill: v, "hearsay_cert": cert, "var:hearsay_o3": o3, "var:hearsay_b": b,
                "hearsay_state": cert * 6 + o3 * 2 + b}

    def test_belief_is_the_middle_of_the_range_shown(self):
        for frame, skill, cert, o3, b, v, env in self.cases():
            if cert == 0:
                continue
            expected = v
            if cert < 4:
                low, high = grade_range(grade_of(v), cert, *effective_offsets(o3, b, frame))
                expected = (low + high) / 2 * 4 + 2.5
            self.assertEqual(evaluate(f"hearsay_belief_{skill}", env), expected, (skill, cert, o3, b, v))

    def test_code_matches_the_display(self):
        for frame, skill, cert, o3, b, v, env in self.cases():
            self.assertEqual(evaluate(f"hearsay_code_{skill}", env),
                             gen_loc.display_code(env["hearsay_state"], frame, v))

    def test_unknown_people_are_never_listed(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        self.assertEqual(list(guis), [f"hearsay_sort_{s}" for s in gen_sort.SKILLS])
        for body in guis.values():
            self.assertEqual(len(re.findall(r"limit = \{\s*is_alive = yes\s*hearsay_cert >= 1\s*\}", body)), 2)

    def test_finder_shows_our_lists_while_sorting(self):
        text = (ROOT / "gui/window_character_finder.gui").read_text(encoding="utf-8")
        for i, skill in enumerate(gen_sort.SKILLS):
            self.assertRegex(text, rf"IsSortingBySkill\('\(int32\){i}'\)\]\"\s*\n\s*state = \{{\s*name = _show\s*"
                                   rf"on_start = \"\[GetScriptedGui\('hearsay_sort_{skill}'\)")
        self.assertIn(f"And( Not(CharacterSelectionList.IsBuildingList), Not( {gui_patches.SKILL_SORT} ) )", text)
        for name in gen_sort.LISTS.values():
            self.assertIn(f"GetPlayer.MakeScope.GetList('{name}')", text)

    def test_shared_rows_veil_strangers(self):
        text = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8")
        for name in ("widget_character_list_item", "widget_character_list_item_finder"):
            row = gen_traits.extract_type(text, name)
            self.assertEqual(row.count("HearsaySkillVeil"), 2, name)
        known = gen_traits.extract_type(text, "hearsay_known_list_item")
        self.assertNotIn("CharacterListItem", known)

    def test_character_skill_texts_are_veiled(self):
        for skill in gen_sort.SKILLS:
            text = gen_loc.build()[f"CHARACTER_{skill.upper()}"]
            self.assertIn(f"hearsay_code_{skill}", text)
            self.assertNotIn("GetSkill", text)

    def test_generated_files_are_current(self):
        for rel, build in gen_sort.FILES.items():
            self.assertEqual((ROOT / rel).read_text(encoding="utf-8-sig"), build(), rel)


if __name__ == "__main__":
    unittest.main()
