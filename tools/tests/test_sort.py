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
WINDOWS = {
    "gui/window_character_finder.gui": gui_patches.FINDER_SEARCH,
    "gui/interaction_marriage.gui": gui_patches.PICKER_SEARCH,
    "gui/interaction_concubine.gui": gui_patches.PICKER_SEARCH,
}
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

    def test_only_people_known_well_enough_are_listed(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind in gen_sort.KINDS:
            self.assertRegex(guis[f"hearsay_{kind}_sort_none"],
                             rf"limit = \{{\s*hearsay_cert >= 1\s*hearsay_cert >= root\.var:hearsay_{kind}_cert\s*\}}")

    def test_order_by_skill_never_follows_the_truth(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind in ("finder",):
            for skill in gen_sort.SKILLS:
                parts = re.split(r"(?=ordered_in_\w+ = \{)", guis[f"hearsay_{kind}_sort_{skill}"])[1:]
                self.assertEqual(len(parts), 4)
                for known, heard in (parts[:2], parts[2:]):
                    # The engine's (true) order is only the source for people known exactly.
                    self.assertRegex(known, rf"variable = hearsay_{kind}_found\s*limit = \{{ hearsay_cert >= 4 \}}")
                    self.assertIn("variable = hearsay_tracked", heard)
                    self.assertRegex(heard, r"hearsay_cert >= 1\s*hearsay_cert < 4\s*"
                                            rf"hearsay_cert >= root\.var:hearsay_{kind}_cert")

    def test_a_picker_leaves_nobody_out(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for skill in gen_sort.SKILLS:
            body = guis[f"hearsay_picker_sort_{skill}"]
            # Never the engine's order, which follows the truth.
            self.assertNotIn("hearsay_place_order", body)
            self.assertRegex(body, r"every_living_character = \{\s*limit = \{ has_variable = hearsay_place \}")
            for name in ("desc", "asc"):
                # Known exactly, heard of, strangers: together everyone, each once, strangers in no order by skill.
                parts = [p for p in re.split(r"(?=(?:ordered|every)_in_list = \{)", body) if f"name = hearsay_picker_{name}\n" in p]
                self.assertEqual([re.findall(r"hearsay_cert (>=|<) (\d)", p) for p in parts],
                                 [[(">=", "4")], [(">=", "1"), ("<", "4")], [("<", "1")]])
                self.assertEqual(["order_by" in p for p in parts], [True, True, False])

    def test_kinds_share_nothing(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind, other in itertools.permutations(gen_sort.KINDS):
            for name, body in guis.items():
                if name.startswith(f"hearsay_{kind}_"):
                    self.assertNotIn(f"hearsay_{other}_", body, name)

    def test_places_are_kept_and_forgotten(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        self.assertRegex(guis["hearsay_picker_found"], r"name = hearsay_place\s*value = scope:hearsay_place")
        begin = guis["hearsay_picker_begin"]
        self.assertLess(begin.index("remove_variable = hearsay_place"), begin.index("clear_variable_list"))
        self.assertNotIn("hearsay_place", guis["hearsay_finder_found"])

    def test_windows_offer_no_sort_by_hidden_values(self):
        index = gen_traits.playset.loc_index(gen_traits.playset.game_and_mod_dirs())
        for rel in WINDOWS:
            text = (ROOT / rel).read_text(encoding="utf-8")
            for key in gui_patches.CLOSED_SORTS:
                self.assertIn(key, index)
                self.assertIn(f"Localize('{key}')", text)
        types = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8")
        self.assertEqual(gen_traits.extract_type(types, "dropdown_sort_characterlist").count('block "hearsay_sort_option"'), 1)

    def test_search_asks_for_the_certainty_that_reveals_the_trait(self):
        veil = lint.top_level_blocks((ROOT / "common/customizable_localization/hearsay_trait_loc.txt")
                                     .read_text(encoding="utf-8-sig"))["HearsayTraitVeil"]
        body = lint.top_level_blocks(gen_sort.build_guis())["hearsay_picker_trait"]
        rules = re.findall(r"hearsay_trait_(\w+)_trigger = yes\s+hearsay_cert < (\d)", veil)
        self.assertEqual(len(rules), 3)
        self.assertEqual(rules, re.findall(r"hearsay_trait_(\w+)_trigger = yes\s+var:hearsay_picker_cert < (\d)", body))
        self.assertEqual([c for _, c in rules], re.findall(r"value = (\d)", body))

    def test_windows_filter_through_the_engine_then_show_our_list(self):
        defined = set(lint.top_level_blocks(gen_sort.build_guis()))
        for rel, search in WINDOWS.items():
            text, kind = (ROOT / rel).read_text(encoding="utf-8"), search.kind
            self.assertEqual(text.count("{"), text.count("}"), rel)
            self.assertEqual(set(re.findall(r"GetScriptedGui\('(\w+)'\)", text)),
                             {n for n in defined if n.startswith(f"hearsay_{kind}_")}, rel)
            self.assertIn(f"And( Not( {gui_patches.BUILDING} ), Not( {search.ours} ) )", text)
            for name in search.lists.values():
                self.assertIn(f"GetPlayer.MakeScope.GetList('{name}')", text)
            self.assertEqual(text.count(f"name = hearsay_{kind}_collect\n"), 1)
            self.assertEqual(text.count(f"PdxGuiTriggerAllAnimations('hearsay_{kind}_collect')"), 1)
            self.assertIn(f"And3( {gui_patches.flag(search.ready)}, PatternItem.IsTrait, PatternItem.IsSelected )", text)
            # Every flag that is waited for is set somewhere.
            self.assertEqual(set(re.findall(r"Exists\( '(\w+)' \)", text)),
                             set(re.findall(r"Set\( '(\w+)', 'yes' \)", text)), rel)

    def test_picker_rows_are_the_engines_own(self):
        for rel, search in WINDOWS.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            picker = search.kind == "picker"
            self.assertEqual(text.count("ObjectsEqual( Scope.GetCharacter, CharacterListItem.GetCharacter )"), 2 * picker)
            self.assertEqual(text.count("hearsay_known_list_item = {"), 2 * (not picker))
            self.assertEqual("PdxGuiWidget.GetIndexInDataModel" in text, picker)

    def test_finder_overrides_blocks_that_exist(self):
        types = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8")
        search = gen_traits.extract_type(types, "window_character_filter")
        for name in re.findall(r'blockoverride "(\w+)"', gui_patches.FINDER_SEARCH.trait_search()):
            self.assertEqual(search.count(f'block "{name}"'), 1, name)
        icon = gen_traits.extract_type(types, "icon_trait")
        for name in ("hearsay_trait_unknown", "hearsay_trait_known"):
            self.assertIn(f'blockoverride "{name}"', search)
            self.assertEqual(icon.count(f'block "{name}"'), 1)

    def test_own_row_has_the_finders_name(self):
        row = gen_traits.extract_type((ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8"), "hearsay_known_list_item")
        self.assertIn("CHARACTER_FINDER_NAME_RELATION", row)
        self.assertNotIn("GetRelationToString", row)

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
