import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_intel_map as gen  # noqa: E402
import lint  # noqa: E402

ROOT = lint.ROOT


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8-sig")


class TestIntelMap(unittest.TestCase):
    def test_generated_files_are_current(self):
        for rel, build in gen.FILES.items():
            self.assertEqual(read(rel), build(), rel)

    def test_color_counts_reports_and_rank(self):
        table = {r: [gen.worth(n, r) for n in gen.REPORTS] for r in range(4)}
        self.assertEqual(table, {3: [5, 4, 3, 2, 1], 2: [4, 3, 2, 2, 1], 1: [3, 2, 2, 1, 1], 0: [2, 2, 1, 1, 1]})
        colors = [gen.color(w) for w in gen.WORTHS] + [gen.NOTHING]
        self.assertEqual(len(set(colors)), 6)
        self.assertTrue(all(0 <= c <= 255 for rgb in colors for c in rgb))
        green, red = gen.color(5), gen.color(1)
        self.assertGreater(green[1], green[0])
        self.assertGreater(red[0], red[1])
        self.assertGreater(red[0], 190)  # still readable as a word in a dark tooltip
        painting = lint.top_level_blocks(gen.build_guis())["hearsay_intel_paint_map"]
        self.assertEqual(painting.count("set_title_color"), 6)
        self.assertIn("value = hearsay_intel_worth", painting)

    def test_values_cover_every_report(self):
        values = lint.top_level_blocks(read("common/script_values/hearsay_intel_values.txt"))
        steps = r"limit = \{ (hearsay_intel_step_\d_useful_trigger = yes) \}\s*(?:add|value) = (\d)"
        left, following = (re.findall(steps, values[f"hearsay_intel_{n}"]) for n in ("reports_left", "next_step"))
        self.assertEqual([t for t, _ in left], [t for t, _ in following])
        self.assertEqual([n for _, n in following], list("12345"))
        self.assertIn("max = 3", values["hearsay_intel_rank"])
        self.assertEqual(" ".join(values["hearsay_intel_worth"].split()),  # as gen.worth
                         "value = hearsay_intel_rank add = 2 multiply = hearsay_intel_reports_left divide = 5 round = yes "
                         "if = { limit = { hearsay_intel_reports_left > 0 } min = 1 }")

    def test_picker_paints_and_explains(self):
        window = read("gui/window_council.gui").split('name = "potential_task_location_window"')[1].split("types CouncilWindow")[0]
        start = re.search(r'name = _show\s+on_start = "\[GetScriptedGui\( (.*) \)\.Execute\( GuiScope\.SetRoot\( GetPlayer\.MakeScope', window)[1]
        name = "EqualTo_string( PotentialTaskLocationWindow.GetTaskType.GetName, Localize('{}') )"
        pick = re.findall(r"Select_CString\( " + re.escape(name).replace(r"\{\}", r"(\w+)") + r", '(\w+)'", start)
        self.assertEqual(pick, [("task_hearsay_gather_intel", "hearsay_intel_paint_map"),
                                ("task_convince_dejure", "hearsay_intel_paint_de_jure"),
                                ("task_fabricate_claim", "hearsay_intel_paint_abroad")])
        paintings = [gui for _, gui in pick] + re.findall(r", '(\w+)'(?: \))+$", start)
        self.assertEqual(sorted(paintings), sorted(lint.top_level_blocks(read("common/scripted_guis/hearsay_intel_guis.txt"))))
        self.assertRegex(window, re.escape(f'visible = "[{name.format(pick[0][0])}]"') + r'\s+text = "hearsay_intel_map_legend"')
        self.assertIn(" hearsay_intel_map_legend: ", read("localization/english/hearsay_intel_l_english.yml"))

    def test_each_county_says_why_it_has_its_color(self):
        loc = lint.top_level_blocks(read("common/customizable_localization/hearsay_intel_loc.txt"))
        texts = dict(gen.playset.LOC_LINE.findall(read("localization/english/hearsay_intel_l_english.yml")))
        for name, value, key, cases in (("HearsayIntelWorth", "worth", "worth", gen.WORTHS),
                                        ("HearsayIntelReports", "reports_left", "reports", gen.REPORTS)):
            self.assertEqual(re.findall(rf"hearsay_intel_{value} = (\d) \}}\s*localization_key = (\w+)", loc[name]),
                             [(str(n), f"hearsay_intel_{key}_{n}") for n in cases])
        for n in gen.WORTHS:  # the word has the very color of the map
            rgb = ",".join(f"{c / 255:.2f}" for c in gen.color(n))
            self.assertRegex(texts[f"hearsay_intel_worth_{n}"], rf"^#color:\{{{re.escape(rgb)}\}} [\w ]+#!: [\w ]+\\n$")
        for n in gen.REPORTS:
            self.assertTrue(texts[f"hearsay_intel_reports_{n}"].startswith(f"{n} of 5 reports left"))
        # Only while the map shows these colors, not in the council window.
        # In one text: a text within a text no longer knows the county.
        self.assertEqual(texts["hearsay_intel_map_reason"], "".join(
            f"[Select_CString( IsMapMode('{gen.MODE}'), county.GetHolder.Custom('HearsayIntel{c}'), '' )]" for c in ("Worth", "Reports", "Standing")))
        task = read("common/council_tasks/hearsay_council_tasks.txt")
        self.assertRegex(task, r"effect_desc = \{\s*triggered_desc = \{\s*trigger = \{ exists = scope:county \}\s*desc = hearsay_intel_map_reason\s*\}")

    def test_mode_replaces_the_one_of_the_game(self):
        rel = "gfx/map/map_modes/zz_hearsay_map_modes.txt"
        self.assertGreater(rel, gen.MODES)  # the last definition counts
        text = read(rel)
        self.assertEqual(re.findall(r"^(\w+) = \{", text, re.M), [gen.MODE])
        self.assertEqual(re.findall(r"color_mode = (\w+)", text), ["baronies"])
        used = set(re.findall(r"@(\w+)", text.split(f"{gen.MODE} = {{")[1]))
        self.assertLessEqual(used, set(re.findall(r"^@(\w+)", text, re.M)))
        self.assertEqual(text.count("{"), text.count("}"))


if __name__ == "__main__":
    unittest.main()
