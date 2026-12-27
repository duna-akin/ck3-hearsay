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

    def test_every_case_has_its_own_color(self):
        colors = [gen.color(n, r) for n in gen.REPORTS for r in gen.RANKS] + [gen.NOTHING]
        self.assertEqual(len(set(colors)), 21)
        self.assertTrue(all(0 <= c <= 255 for rgb in colors for c in rgb))
        for n in gen.REPORTS:  # a greater ruler is always the brighter one
            shades = [max(gen.color(n, r)) for r in gen.RANKS]
            self.assertEqual(shades, sorted(shades, reverse=True))
        green, red = gen.color(5, 3), gen.color(1, 3)
        self.assertGreater(green[1], green[0])
        self.assertGreater(red[0], red[1])
        effect = lint.top_level_blocks(gen.build_effects())["hearsay_intel_paint_map_effect"]
        self.assertEqual(effect.count("hearsay_intel_paint_county_effect = {"), 22)

    def test_values_cover_every_report(self):
        values = lint.top_level_blocks(read("common/script_values/hearsay_intel_values.txt"))
        steps = r"hearsay_intel_step_done < (\d) hearsay_intel_step_(\d)_useful_trigger"
        self.assertEqual(re.findall(steps, values["hearsay_intel_reports_left"]), re.findall(steps, values["hearsay_intel_next_step"]))
        self.assertIn("max = 3", values["hearsay_intel_rank"])

    def test_map_opens_for_our_task_only_and_closes(self):
        council, watcher = read("gui/window_council.gui"), read("gui/hearsay_intel_map.gui")
        self.assertNotIn("SetMapMode", council.split('name = "potential_task_location_window"')[1])
        self.assertEqual(council.count("Set( 'hearsay_task_placed', PotentialTaskLocationWindow.GetTaskType.GetName )"), 2)
        self.assertEqual(council.count("Clear( 'hearsay_task_placed' )"), 1)
        ours = "GetVariableSystem.HasValue( 'hearsay_task_placed', Localize('task_hearsay_gather_intel') )"
        # In a widget that always exists, by visibility: a state inside the window never fired.
        self.assertNotIn("trigger_when", watcher)
        for name, visible, action in (
            ("paint", ours, "GetScriptedGui( 'hearsay_intel_paint_map' ).Execute("),
            ("open", f"And( {ours}, Not( IsMapMode( '{gen.MODE}' ) ) )", f"SetMapMode( '{gen.MODE}' )"),
            ("close", f"And( IsMapMode( '{gen.MODE}' ), Not( GetVariableSystem.Exists( 'hearsay_task_placed' ) ) )", "SetMapMode( 'realms' )"),
        ):
            part = watcher.split(f'name = "hearsay_intel_map_{name}"')[1].split("\twidget = {")[0]
            self.assertIn(f'visible = "[{visible}]"', part)
            self.assertRegex(part, r"name = _show\s+on_start = \"\[" + re.escape(action))
        self.assertIn("gui/hearsay_intel_map.gui = hearsay_intel_map_watcher", read("gui/scripted_widgets/hearsay_intel_map.txt"))
        self.assertIn('name = "hearsay_intel_map_watcher"', watcher)
        self.assertIn("hearsay_intel_paint_map", lint.top_level_blocks(read("common/scripted_guis/hearsay_intel_guis.txt")))
        texts = read("localization/english/hearsay_intel_l_english.yml")
        for key in (gen.MODE, gen.MODE + "_desc", gen.MODE + "_legend", gen.MODE + "_tt", gen.MODE + "_none_tt"):
            self.assertIn(f" {key}: ", texts)

    def test_mode_is_complete(self):
        text = read(f"gfx/map/map_modes/{gen.MODE}s.txt")
        used = set(re.findall(r"@(\w+)", text.split(f"{gen.MODE} = {{")[1]))
        self.assertLessEqual(used, set(re.findall(r"^@(\w+)", text, re.M)))
        self.assertEqual(text.count("{"), text.count("}"))
        self.assertIn("selection = counties", text)


if __name__ == "__main__":
    unittest.main()
