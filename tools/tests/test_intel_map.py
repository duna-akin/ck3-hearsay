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

    def test_our_task_opens_the_map(self):
        council = read("gui/window_council.gui")
        # The game ignores SetMapMode while it lets the player pick a county.
        self.assertNotIn("hearsay", council.split('name = "potential_task_location_window"')[1].split("types CouncilWindow")[0])
        starts = [m.end() for m in re.finditer(r'onclick = "\[GuiPotentialCouncilTask\.SelectTaskType\]"', council)]
        parts = council.split('name = "hearsay_open_intel_map"')[1:]
        self.assertEqual((len(starts), len(parts)), (3, 2))  # the third is for the kurultai of nomads
        for part in parts:
            part = part[:part.index("CouncilWindow.Close]")]
            self.assertIn("And( ObjectsEqual( GetCouncilTaskType('task_hearsay_gather_intel'), "
                          "GuiPotentialCouncilTask.GetCouncilTaskType.Self ), GuiPotentialCouncilTask.CanSelect )", part)
            # The map must be open before picking is noted, or the watcher would cancel at once.
            order = [part.index(x) for x in ("hearsay_intel_paint_map", f"SetMapMode( '{gen.MODE}' )", "Set( 'hearsay_picking'")]
            self.assertEqual(order, sorted(order))

    def test_map_closes(self):
        watcher = read("gui/hearsay_intel_map.gui")
        self.assertNotIn("trigger_when", watcher)
        picking, ours = "GetVariableSystem.Exists( 'hearsay_picking' )", f"IsMapMode( '{gen.MODE}' )"
        for name, visible, action in (
            ("left", f"And( {picking}, Not( {ours} ) )", "GetVariableSystem.Clear( 'hearsay_picking' )"),
            ("close", f"And( {ours}, Not( {picking} ) )", "SetMapMode( 'realms' )"),
        ):
            part = watcher.split(f'name = "hearsay_intel_map_{name}"')[1].split("\twidget = {")[0]
            self.assertIn(f'visible = "[{visible}]"', part)
            self.assertRegex(part, r"name = _show\s+on_start = \"\[" + re.escape(action))
        scripted = read("gui/scripted_widgets/hearsay_intel_map.txt")
        for name in ("watcher", "banner"):
            self.assertIn(f"gui/hearsay_intel_map.gui = hearsay_intel_map_{name}", scripted)
            self.assertIn(f'name = "hearsay_intel_map_{name}"', watcher)

    def test_send_button(self):
        window = read("gui/window_character.gui")
        part = window.split('name = "hearsay_send_spymaster"')[1].split('name = "main_content"')[0]
        self.assertIn("GetVariableSystem.Exists( 'hearsay_picking' )", part)
        for call in ("IsValid", "Execute", "BuildTooltip"):
            self.assertIn(f"GetScriptedGui( 'hearsay_intel_send' ).{call}( GuiScope.SetRoot( GetPlayer.MakeScope )"
                          ".AddScope( 'target', CharacterWindow.GetCharacter.MakeScope ).End )", part)
        guis = lint.top_level_blocks(read("common/scripted_guis/hearsay_intel_guis.txt"))
        self.assertIn("hearsay_intel_paint_map", guis)
        # The same conditions as clicking a county of the task.
        self.assertIn("hearsay_intel_target_trigger = yes", guis["hearsay_intel_send"])
        self.assertIn("hearsay_intel_next_step > 0", guis["hearsay_intel_send"])
        effect = lint.top_level_blocks(read("common/scripted_effects/hearsay_intel_effects.txt"))["hearsay_intel_send_effect"]
        self.assertRegex(effect, r"task_type = task_hearsay_gather_intel\s+target = scope:hearsay_intel_county\.title_province")
        texts = read("localization/english/hearsay_intel_l_english.yml")
        used = set(re.findall(r"text = (hearsay_\w+)", guis["hearsay_intel_send"])) | {"hearsay_intel_send"}
        for key in (gen.MODE, *(gen.MODE + x for x in ("_desc", "_legend", "_instruction", "_tt", "_none_tt")), *used):
            self.assertIn(f" {key}: ", texts)

    def test_mode_is_complete(self):
        text = read(f"gfx/map/map_modes/{gen.MODE}s.txt")
        used = set(re.findall(r"@(\w+)", text.split(f"{gen.MODE} = {{")[1]))
        self.assertLessEqual(used, set(re.findall(r"^@(\w+)", text, re.M)))
        self.assertEqual(text.count("{"), text.count("}"))
        self.assertIn("selection = selected_character_realms_or_holdings", text)  # as the normal map


if __name__ == "__main__":
    unittest.main()
