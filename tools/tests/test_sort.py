import itertools
import os
import random
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import gen_sort  # noqa: E402
import gen_traits  # noqa: E402
import gui_patches  # noqa: E402
import lint  # noqa: E402
from hearsay_ranges import effective_offsets, grade_of, grade_range, mark_of  # noqa: E402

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
    tokens = re.findall(r"[\w.:-]+|>=|<=|=|\{|\}", VALUES[name])

    def run(i, value, active):
        taken = False
        while i < len(tokens) and tokens[i] != "}":
            op = tokens[i]
            if op in ("if", "else_if", "else"):
                i += 3
                ok = True
                if tokens[i] == "limit":
                    i += 3
                    while tokens[i] != "}":
                        left, sign, right = tokens[i:i + 3]
                        if left not in ("has_variable", "is_alive"):
                            a, b = evaluate(left, env), evaluate(right, env)
                            ok = ok and {">=": a >= b, "<=": a <= b, "=": a == b}[sign]
                        i += 3
                    i += 1
                taken = taken and op != "if"
                go = active and ok and not taken
                i, value = run(i, value, go)
                taken = taken or go
                i += 1
                continue
            if tokens[i + 2] == "{":
                i, arg = run(i + 3, 0, active)
                i += 1
            else:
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
                enumerate(gen_sort.SKILLS, 1), (0, 1, 2, 2.5, 3, 3.5, 4), range(3), range(2), range(0, 27)):
            best = (v + o3) % 5  # any
            yield frame, skill, cert, o3, b, v, {
                skill: v, "hearsay_cert": cert, "var:hearsay_cert": cert, "var:hearsay_o3": o3, "var:hearsay_b": b,
                "hearsay_best_skill": best, "hearsay_state": int(cert * 60) + o3 * 2 + b + (best * 6 if cert == 2.5 else 0)}

    def test_belief_is_the_middle_of_the_range_shown(self):
        for frame, skill, cert, o3, b, v, env in self.cases():
            if cert == 0 or skill not in gen_sort.SORTED:
                continue
            expected = v
            if cert < 4:
                known = 3 if cert == 2.5 and env["hearsay_best_skill"] == frame - 1 else cert
                low, high = grade_range(grade_of(v), known, *effective_offsets(o3, b, frame))
                expected = (low + high) / 2 * 4 + 2.5
                if cert == 3.5:  # no finer than the letter with its sign
                    expected += (-1.5, 0, 0, 1.5)[mark_of(v)]
            self.assertEqual(evaluate(f"hearsay_belief_{skill}", env), expected, (skill, cert, o3, b, v))

    def test_code_matches_the_display(self):
        for frame, skill, cert, o3, b, v, env in self.cases():
            self.assertEqual(evaluate(f"hearsay_code_{skill}", env),
                             gen_loc.display_code(env["hearsay_state"], frame, v))

    def test_rows_show_everyone_once(self):
        """The rule of hearsay_<kind>_row, on random lists: the sorted first, then all others in the window's order."""
        rng = random.Random(1)
        for _ in range(300):
            size = rng.randrange(1, 60)
            known = rng.sample(range(size), rng.randrange(0, size + 1))  # places, in sorted order
            shown = len(known)
            gaps = [p - i + shown for i, p in enumerate(sorted(known))]
            rows = [known[row] if row < shown else row - shown + sum(g <= row for g in gaps) for row in range(size)]
            self.assertEqual(rows, known + [p for p in range(size) if p not in known])

    def test_row_values_follow_that_rule(self):
        for kind in gen_sort.KINDS:
            body = " ".join(VALUES[f"hearsay_{kind}_row"].split())
            self.assertIn(f"limit = {{ scope:hearsay_row < var:hearsay_{kind}_shown }}", body)
            self.assertIn(f"add = var:hearsay_{kind}_place", body)
            self.assertIn(f"add = scope:hearsay_row subtract = var:hearsay_{kind}_shown", body)
            self.assertIn(f"var:hearsay_{kind}_gap <= scope:hearsay_row }} add = 1", body)
            sort = " ".join(lint.top_level_blocks(gen_sort.build_guis())[f"hearsay_{kind}_sort_none"].split())
            self.assertIn(f"name = hearsay_{kind}_gap value = {{ value = var:hearsay_{kind}_place "
                          f"subtract = root.var:hearsay_{kind}_count add = root.var:hearsay_{kind}_shown }}", sort)

    def test_nothing_runs_over_strangers(self):
        """Everyone alive can be tens of thousands: a script may only go through those heard of."""
        self.assertNotIn("every_living_character", gen_sort.build_guis() + gen_sort.build_values())
        lists = set(re.findall(r"\svariable = (\w+)", gen_sort.build_guis() + gen_sort.build_values()))
        self.assertEqual(lists, {"hearsay_tracked", "hearsay_finder_known", "hearsay_picker_known"})
        for rel in WINDOWS:
            text = (ROOT / rel).read_text(encoding="utf-8")
            walk = text[text.index("DataModelSubSpan( CharacterSelectionList.GetList, Min_int32"):][:900]
            self.assertIn(f"'(int32){gen_sort.CHUNK}'", walk)
            self.assertIn("visible = \"[Character.MakeScope.Var('hearsay_cert').IsSet]\"", walk)

    def test_sorting_by_skill(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind, skill, way in itertools.product(gen_sort.KINDS, gen_sort.SORTED, ("desc", "asc")):
            body = guis[f"hearsay_{kind}_sort_{skill}_{way}"]
            # Known exactly, heard of, then the gaps by place.
            belief = f"hearsay_belief_{skill}" + "_asc" * (way == "asc")
            self.assertEqual(re.findall(r"order_by = (\w+)", body), [belief, belief, f"hearsay_{kind}_place_order"])
            self.assertEqual(re.findall(r"hearsay_cert (>=|<) (\d)", body), [(">=", "4"), ("<", "4")])

    def test_sorting_by_opinion(self):
        """Those whose opinion the player knows, then everyone else as the window has them."""
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind, way in itertools.product(gen_sort.KINDS, ("desc", "asc")):
            body = guis[f"hearsay_{kind}_sort_opinion_{way}"]
            place = f"hearsay_{kind}_place_order"
            self.assertEqual(re.findall(r"order_by = (\w+)", body), ["hearsay_opinion_of_us" + "_asc" * (way == "asc"), place, place])
            self.assertEqual(re.findall(r"hearsay_opinion_hidden_trigger = (\w+)", body), ["no", "yes"])
            self.assertEqual(body.count("hearsay_cert >= root.var:"), 2)  # a trait searched for still counts
        # The game's own sort follows the truth: only for a player whom everyone has heard of. Ours for all others.
        for rel in WINDOWS:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(f"Or( {gui_patches.FAMOUS}, Not( EqualTo_string( CharacterListSortItem.GetName, Localize('SORT_OPINION') ) ) )", text)
            self.assertIn(f'visible = "[Not( {gui_patches.FAMOUS} )]"', text)

    def test_the_dead_hold_no_variables(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind in gen_sort.KINDS:
            self.assertRegex(guis[f"hearsay_{kind}_found"], r"is_alive = yes\s*has_variable = hearsay_cert")

    def test_the_engine_never_sorts_by_skill(self):
        """Its order would follow the truth among strangers."""
        for rel, search in WINDOWS.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("SortBySkill(", text)
            self.assertEqual(text.count('blockoverride "skill_sort_buttons"'), 1)
            for skill in gen_sort.BUTTONS:
                for way in ("desc", "asc"):
                    self.assertEqual(text.count(f"Set( '{search.skill}', '{skill}_{way}' )"), 1)

    def test_kinds_share_nothing(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind, other in itertools.permutations(gen_sort.KINDS):
            for name, body in guis.items():
                if name.startswith(f"hearsay_{kind}_"):
                    self.assertNotIn(f"hearsay_{other}_", body, name)

    def test_places_are_kept_and_forgotten(self):
        guis = lint.top_level_blocks(gen_sort.build_guis())
        for kind in gen_sort.KINDS:
            self.assertRegex(guis[f"hearsay_{kind}_found"],
                             rf"name = hearsay_{kind}_place\s*value = \{{\s*value = scope:hearsay_place\s*add = root\.var:hearsay_{kind}_from")
            self.assertIn(f"remove_variable = hearsay_{kind}_place", guis[f"hearsay_{kind}_begin"])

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
        hidden = lint.top_level_blocks((ROOT / "common/scripted_triggers/hearsay_triggers.txt")
                                       .read_text(encoding="utf-8-sig"))["hearsay_trait_hidden_trigger"]
        body = lint.top_level_blocks(gen_sort.build_guis())["hearsay_picker_trait"]
        rules = re.findall(r"hearsay_trait_(\w+)_trigger = yes\s+hearsay_(cert|looks) < ([\d.]+)", hidden)
        self.assertEqual(len(rules), 6)
        self.assertEqual(rules, re.findall(r"hearsay_trait_(\w+)_trigger = yes\s+var:hearsay_picker_(cert|looks) < ([\d.]+)", body))
        self.assertEqual([c for *_, c in rules], re.findall(r"value = ([\d.]+)", body))
        guis = lint.top_level_blocks(gen_sort.build_guis())
        self.assertIn("name = hearsay_picker_looks", guis["hearsay_picker_begin"])
        for name, gui in guis.items():
            if "_sort_" in name:
                self.assertEqual(gui.count("_cert\n"), gui.count("hearsay_looks >= root.var:"), name)

    def test_windows_filter_through_the_engine_then_show_our_list(self):
        defined = set(lint.top_level_blocks(gen_sort.build_guis()))
        for rel, search in WINDOWS.items():
            text, kind = (ROOT / rel).read_text(encoding="utf-8"), search.kind
            self.assertEqual(text.count("{"), text.count("}"), rel)
            self.assertEqual(set(re.findall(r"GetScriptedGui\('(\w+)'\)", text)),
                             {n for n in defined if n.startswith(f"hearsay_{kind}_")}, rel)
            self.assertIn(f"And( Not( {gui_patches.BUILDING} ), {search.engines} )", text)
            self.assertEqual(text.count(f"name = hearsay_{kind}_collect\n"), 1)
            self.assertEqual(text.count(f"PdxGuiTriggerAllAnimations('hearsay_{kind}_collect')"), 1)
            self.assertIn(f"And3( {gui_patches.flag(search.ready)}, PatternItem.IsTrait, PatternItem.IsSelected )", text)
            # Every flag that is waited for is set somewhere.
            self.assertEqual(set(re.findall(r"Exists\( '(\w+)' \)", text)),
                             set(re.findall(r"Set\( '(\w+)', 'yes' \)", text)) | {search.skill}, rel)

    def test_rows_are_the_engines_own(self):
        for rel, search in WINDOWS.items():
            text = (ROOT / rel).read_text(encoding="utf-8")
            grid = text[text.index(f'name = "hearsay_{search.kind}_grid"'):]
            grid = grid[:grid.index("\nfixedgridbox") if "\nfixedgridbox" in grid else 3000]
            self.assertIn(f"ScriptValue( 'hearsay_{search.kind}_row' )", grid)
            self.assertNotIn("datamodel_reuse_widgets", grid[:grid.index("item = {")])

    def test_finder_overrides_blocks_that_exist(self):
        types = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8")
        search = gen_traits.extract_type(types, "window_character_filter")
        for name in re.findall(r'blockoverride "(\w+)"', gui_patches.FINDER_SEARCH.trait_search()):
            self.assertEqual(search.count(f'block "{name}"'), 1, name)
        icon = gen_traits.extract_type(types, "icon_trait")
        for name in ("hearsay_trait_unknown", "hearsay_trait_known"):
            self.assertIn(f'blockoverride "{name}"', search)
            self.assertEqual(icon.count(f'block "{name}"'), 1)

    def test_finder_row_has_the_finders_name(self):
        text = (ROOT / "gui/window_character_finder.gui").read_text(encoding="utf-8")
        self.assertEqual(text.count('text = "CHARACTER_FINDER_NAME_RELATION"'), 2)

    def test_shared_rows_veil_strangers(self):
        text = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8")
        for name in ("widget_character_list_item", "widget_character_list_item_finder"):
            row = gen_traits.extract_type(text, name)
            self.assertEqual(row.count("HearsaySkillVeil"), 2, name)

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
