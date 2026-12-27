import hashlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import check_gui_bases  # noqa: E402
import gen_mil  # noqa: E402
import gen_traits  # noqa: E402
import gui_patches  # noqa: E402
import lint  # noqa: E402

ROOT = lint.ROOT
BASES = json.loads((ROOT / "tools/gui_bases.json").read_text())
EXPECTED = {
    "gui/window_court.gui",
    "gui/window_kill_list.gui",
    "gui/window_council.gui",
    "gui/00_sotc_story_list.gui",
    "gui/window_activity_guest_list.gui",
    "gui/window_appoint_tax_collector.gui",
    "gui/window_army_select_commander.gui",
    "gui/window_court_position_appoint.gui",
    "gui/window_hired_troops_detail.gui",
    "gui/window_organization.gui",
    "gui/window_situation_list.gui",
    "gui/window_title_election.gui",
    "gui/window_trade.gui",
    "gui/window_travel_planner.gui",
    "gui/shared/RewReg_cooltip.gui",
    "gui/window_intrigue_potential_faction_member.gui",
    "gui/00_esr_portrait_opinion.gui",
    "gui/window_character_finder.gui",
    "gui/interaction_marriage.gui",
    "gui/interaction_concubine.gui",
    "gui/interaction_templates.gui",
    "gui/window_character.gui",
    "gui/more_family_relations_window_character.gui",
    "gui/interaction_declare_war.gui",
    "gui/window_war_overview.gui",
    "gui/window_war_declared_overview.gui",
    "gui/shared/lists.gui",
    "gui/shared/cooltip.gui",
    "gui/multie_window.gui",
    "gui/sotc_curia_window.gui",
    "gui/window_accolade.gui",
    "gui/window_domicile.gui",
    "gui/window_migration.gui",
    "gui/window_title.gui",
    "gui/window_army.gui",
    "gui/window_battle_summary.gui",
    "gui/window_combat.gui",
    "gui/window_ledger.gui",
    "gui/window_ghw.gui",
    "gui/window_the_great_steppe.gui",
    "gui/window_artifact_details.gui",
    "gui/window_title_claimants.gui",
}
# Bindings that reveal exact strength; each must sit right after a Hearsay visibility check.
RAW = re.compile(
    r"GetCachedMilitaryStrengthText|Character\.GetMilitaryStrengthText\]|Character\.GetCurrentMilitaryStrength\]|InteractionWindow\.GetMilitaryStrength\]"
    r"|GetRatioDescription|GetDefenderCharacter\]\"\s*\n\s*datacontext = \"\[CharacterItem\.GetComposition"
    r"|GetDefenderTopLiegeCharacter\]\"\s*\n\s*datacontext = \"\[CharacterItem\.GetComposition"
    r"|SideComposition\]|WarParticipantItem\.GetComposition\]|GuiMilitaryStrength\.GetFrame"
)


class TestGui(unittest.TestCase):
    def test_anchor_missing_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp, "base.gui")
            base.write_text("widget = {}\n", encoding="utf-8")
            out = Path(tmp, "out.gui")
            with self.assertRaises(gui_patches.AnchorError) as ctx:
                gui_patches.apply(base, [(r"name = \"missing\"", 1, "x")], out)
            self.assertIn("missing", str(ctx.exception))
            self.assertFalse(out.exists())

    def test_failed_generation_leaves_nothing_behind(self):
        before = {rel: (ROOT / rel).read_bytes() for rel in EXPECTED}
        good = next(iter(gui_patches.PATCHES))
        broken = {good: gui_patches.PATCHES[good], "gui/window_war_overview.gui": [(r"no such anchor", 1, "x")]}
        with mock.patch.object(gui_patches, "PATCHES", broken), self.assertRaises(gui_patches.AnchorError):
            gen_mil.write_gui()
        self.assertFalse((ROOT / ".gen_gui_tmp").exists())
        self.assertEqual({rel: (ROOT / rel).read_bytes() for rel in EXPECTED}, before)

    def test_generated_files_are_the_expected_set(self):
        found = {p.relative_to(ROOT).as_posix() for p in (ROOT / "gui").rglob("*.gui")}
        self.assertEqual(found - {gen_traits.TYPES_FILE, "gui/hearsay_intel_map.gui"}, EXPECTED)
        self.assertEqual(set(BASES), EXPECTED)

    def test_generated_files_have_no_raw_foreign_strength(self):
        for rel in EXPECTED:
            text = (ROOT / rel).read_text(encoding="utf-8")
            for m in RAW.finditer(text):
                before = text[max(0, m.start() - 700): m.start()]
                allowed = gui_patches.ALLOWED_RAW.get(rel, ())
                context = text[max(0, m.start() - 200): m.end() + 50]
                if any(a in context for a in allowed):
                    continue
                self.assertRegex(before, r"hearsay_mil|HearsayMil", f"{rel}: unguarded {m.group(0)!r}")

    def test_bases_recorded(self):
        for rel, info in BASES.items():
            base = Path(info["base"])
            self.assertTrue(base.exists(), rel)
            self.assertEqual(hashlib.sha256(base.read_bytes()).hexdigest(), info["sha256"], rel)

    def test_base_is_winner(self):
        self.assertEqual(check_gui_bases.problems(), [])

    def test_header_comment(self):
        for rel in EXPECTED:
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("\ufeff# Generated by tools/gen_mil.py"), rel)
            self.assertIn(BASES[rel]["sha256"], text.splitlines()[1] + text.splitlines()[0])

    def test_character_window_patch(self):
        for rel in ("gui/window_character.gui", "gui/more_family_relations_window_character.gui"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("[CharacterWindow.GetCharacter.Custom('HearsayMilStrength')]", text)
            self.assertIn("And( NotEqualTo_int32(CharacterWindow.GetMaxSoldiers, '(int32)0')", text)

    def test_character_window_range_fits_cell(self):
        # The strength cell is 72 wide: an estimate gets a 20px icon and a text that shrinks to fit
        # (in game "1700-4400" ran past the window edge beside the 30px icon).
        exact = gui_patches.lvl("CharacterWindow.GetCharacter")
        for rel in ("gui/window_character.gui", "gui/more_family_relations_window_character.gui"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            big = text[text.index('name = "icon_combat_strength"'):][:300]
            self.assertIn(f'visible = "[{exact}]"', big, rel)
            small = text[text.index('name = "icon_combat_strength_estimate"'):][:300]
            self.assertIn(f'visible = "[Not( {exact} )]"', small, rel)
            self.assertIn("size = { 20 20 }", small, rel)
            est = text[text.index('name = "military_total_strength_estimate"'):][:400]
            self.assertIn(f'visible = "[Not( {exact} )]"', est, rel)
            self.assertIn("fontsize_min = 10", est, rel)
            width = int(re.search(r"max_width = (\d+)", est).group(1))
            self.assertLessEqual(20 + 3 + width, 72, rel)

    def test_declare_war_estimate_mirrors_our_box(self):
        text = (ROOT / "gui/interaction_declare_war.gui").read_text(encoding="utf-8")
        exact = gui_patches.lvl(gui_patches.DEF)
        box = text[text.index('name = "enemy_army"'):][:200]
        self.assertNotIn("visible", box)  # the box stays; its content switches
        est = text[text.index('name = "hearsay_enemy_estimate"'):][:900]
        self.assertIn(f'visible = "[Not( {exact} )]"', est)
        self.assertIn("size = { 30 30 }", est)
        self.assertIn("using = Font_Size_Medium", est)
        self.assertIn(f"{gui_patches.DEF}.Custom('HearsayMilStrength')", est)
        self.assertIn(f"{gui_patches.DEF}.Custom('HearsayMilQuality')", est)
        spacer = text[text.index('name = "hearsay_balance_spacer"'):][:300]
        self.assertIn(f'visible = "[Not( {gui_patches.DW_EXACT} )]"', spacer)
        self.assertIn("size = { 60 60 }", spacer)
        self.assertIn(f"{gui_patches.DEF}.Custom('HearsayMilIntelLine')", gui_patches.COMPARE)
        self.assertNotIn("'Their strength", gui_patches.COMPARE)

    def test_exact_check_uses_custom_loc(self):
        # In game, a GUI ScriptValue('hearsay_mil_level') read 4 for unknown rulers while the
        # custom loc path read 0: every exact check must go through the custom loc flag.
        self.assertIn("Custom('HearsayMilExactFlag')", gui_patches.lvl("X"))
        files = list((ROOT / "gui").glob("**/*.gui")) + [ROOT / "localization/replace/english/zzz_hearsay_mil_lines_l_english.yml"]
        for f in files:
            self.assertNotIn("ScriptValue( 'hearsay_mil_level' )", f.read_text(encoding="utf-8"), f.name)

    def test_miv_defender_rows_hidden_unless_exact(self):
        text = (ROOT / "gui/interaction_declare_war.gui").read_text(encoding="utf-8")
        for name in ("miv_defender_answering", "miv_defender_withheld", "miv_defender_betraying"):
            at = text.index(f'name = "{name}"')
            self.assertIn("HearsayMilExactFlag", text[at: at + 400], name)

    def test_declare_war_guards_top_liege(self):
        # GUI expressions do not short-circuit: touching an independent defender's top liege made
        # the whole condition fail (shown by default). The top-liege test lives in custom loc.
        self.assertEqual(gui_patches.DW_EXACT,
                         "Not( StringIsEmpty( DeclareWarInteractionWindow.GetDefenderCharacter.GetCharacter.Custom('HearsayMilDwExactFlag') ) )")
        self.assertIn("HearsayMilIntelLine", gui_patches.COMPARE)  # carries HearsayMilLevelName

    def test_lint_allows_only_recorded_gui(self):
        self.assertEqual([p for p in lint.lint() if "gui" in p], [])


if __name__ == "__main__":
    unittest.main()
