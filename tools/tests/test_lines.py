import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_mil  # noqa: E402
import lint  # noqa: E402
import playset  # noqa: E402

ROOT = lint.ROOT
LINES = ROOT / "localization/replace/english/zzz_hearsay_mil_lines_l_english.yml"
CALLS = ("GetMilitaryStrengthText",)


def generated():
    text = LINES.read_text(encoding="utf-8")
    return dict(re.findall(r'^ ([A-Za-z0-9_.]+): "(.*)"$', text, re.M))


class TestLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = playset.loc_index(playset.game_and_mod_dirs())
        cls.gen = generated()

    def test_every_strength_line_replaced(self):
        expected = {
            k for k, (text, _) in self.index.items()
            if "GetMilitaryStrengthText" in text and k not in gen_mil.SKIPPED
        }
        self.assertGreater(len(expected), 30)
        self.assertEqual(expected - set(self.gen), set())
        for key in expected:
            text = self.gen[key]
            self.assertNotIn("GetMilitaryStrengthText", text, key)
            original = self.index[key][0]
            undone = re.sub(r"\.Custom\('HearsayMilStrength'\)", ".GetMilitaryStrengthText", text)
            undone = undone.replace("[Character.Custom('HearsayMilRealmNote')]", "")  # realm tooltip addition
            self.assertEqual(undone, original, key)

    def test_starts_from_winning_text(self):
        # Descriptions for Everything replaces the realm tooltip; ours must build on its version.
        self.assertIn("ck3de_realm_title", self.gen["COA_REALM_TOOLTIP_CHARACTER_ALIVE"])
        self.assertIn("[Character.Custom('HearsayMilStrength')|V]", self.gen["COA_REALM_TOOLTIP_CHARACTER_ALIVE"])

    def test_winning_order_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp, "a"), Path(tmp, "b")
            for d, folder, text in ((a, "replace", "from a replace"), (b, "", "from b normal")):
                p = d / "localization/english" / folder / "x_l_english.yml"
                p.parent.mkdir(parents=True)
                p.write_text('\ufeffl_english:\n K1:0 "%s"\n K2: "%s"\n' % (text, text), encoding="utf-8")
            later = b / "localization/english/replace/y_l_english.yml"
            later.parent.mkdir(parents=True)
            later.write_text('\ufeffl_english:\n K2: "from b replace"\n', encoding="utf-8")
            c = Path(tmp, "c")
            top = c / "localization/replace/english/z_l_english.yml"
            top.parent.mkdir(parents=True)
            top.write_text('\ufeffl_english:\n K3: "from c top-level replace"\n', encoding="utf-8")
            normal = a / "localization/english/k3_l_english.yml"
            normal.write_text('\ufeffl_english:\n K3: "from a normal"\n', encoding="utf-8")
            idx = playset.loc_index([a, b, c])
            self.assertEqual(idx["K3"][0], "from c top-level replace")  # localization/replace/english layout
            self.assertEqual(idx["K1"][0], "from a replace")  # replace beats a later normal file
            self.assertEqual(idx["K2"][0], "from b replace")  # among replace, later path wins
            # In game, MIV's localization/replace/english/interactive_replace_* beat an earlier-sorting
            # hearsay_mil_lines_* from a later mod: replace files are ordered by path, then by mod.
            early = Path(tmp, "d") / "localization/replace/english/i_l_english.yml"
            early.parent.mkdir(parents=True)
            early.write_text('\ufeffl_english:\n K4: "from d, sorts later"\n', encoding="utf-8")
            late = Path(tmp, "e") / "localization/replace/english/h_l_english.yml"
            late.parent.mkdir(parents=True)
            late.write_text('\ufeffl_english:\n K4: "from e, sorts earlier"\n', encoding="utf-8")
            idx = playset.loc_index([a, b, c, Path(tmp, "d"), Path(tmp, "e")])
            self.assertEqual(idx["K4"][0], "from d, sorts later")

    def test_our_lines_file_sorts_last(self):
        # Every other replace provider of a key we replace must sort before our file.
        ours = "localization/replace/english/zzz_hearsay_mil_lines_l_english.yml"
        idx_files = {}
        for d in playset.game_and_mod_dirs():
            _, rep = playset._loc_files(d)
            for f in rep:
                rel = f.relative_to(d).as_posix()
                for key in re.findall(r'^ ([A-Za-z0-9_.]+):', f.read_text(encoding="utf-8-sig", errors="replace"), re.M):
                    if key in self.gen:
                        self.assertLess(rel, ours, key)

    def test_character_window_tooltip(self):
        text = self.gen["CHARACTER_WINDOW_MILITARY_STRENGTH_TOOLTIP"]
        self.assertIn("Select_CString(", text)
        self.assertIn("CharacterWindow.GetCharacter.Custom('HearsayMilExactFlag')", text)
        self.assertIn("CharacterWindow.GetMilitaryStrengthTooltip", text)
        self.assertIn("CharacterWindow.GetCharacter.Custom('HearsayMilQuality')", text)
        self.assertIn("AddLocalizationIf(", text)
        # More Interactive Vassals' replace version wins, and its vassal-strength part is gated.
        self.assertIn("MIV_BANNERMEN_STRENGTH", text)
        for part in re.findall(r"AddLocalizationIf\(.*?'[A-Z_]+' ?\)", text):
            self.assertIn("HearsayMilExactFlag", part, part)

    def test_realm_tooltip_has_quality(self):
        text = self.gen["COA_REALM_TOOLTIP_CHARACTER_ALIVE"]
        self.assertIn("[Character.Custom('HearsayMilRealmNote')]", text)

    def test_skipped_non_character(self):
        for key, (text, _) in self.index.items():
            if re.search(r"SituationDynasticCycleWindow\.GetMilitaryStrength|CharacterListItem\.GetMilitaryStrength"
                         r"|GetMaxMilitaryStrengthWithoutHires", text):
                self.assertIn(key, gen_mil.SKIPPED, key)

    def test_side_values_sum(self):
        body = lint.top_level_blocks(
            (ROOT / "common/script_values/hearsay_mil_values.txt").read_text(encoding="utf-8"))
        for side, it in (("attackers", "every_war_attacker"), ("defenders", "every_war_defender")):
            self.assertIn(f"{it} = {{ add = hearsay_mil_low }}", body[f"hearsay_mil_{side}_low_sum"])
            self.assertIn(f"value = hearsay_mil_{side}_low_sum", body[f"hearsay_mil_{side}_low"])
            self.assertIn("floor = yes", body[f"hearsay_mil_{side}_low"])
            self.assertIn(f"{it} = {{ add = hearsay_mil_high }}", body[f"hearsay_mil_{side}_high_sum"])
            self.assertIn(f"value = hearsay_mil_{side}_high_sum", body[f"hearsay_mil_{side}_high"])
            self.assertIn("ceiling = yes", body[f"hearsay_mil_{side}_high"])
            self.assertIn(f"{it} = {{ add = hearsay_mil_s }}", body[f"hearsay_mil_{side}_s"])
            self.assertIn("hearsay_mil_level < 4", body[f"hearsay_mil_{side}_exact"])
        cl = (ROOT / "common/customizable_localization/hearsay_mil_loc.txt").read_text(encoding="utf-8")
        self.assertIn("HearsayMilAttackers = {\n\ttype = war", cl)
        self.assertIn("HearsayMilDefenders = {\n\ttype = war", cl)

    def test_side_totals_use_k(self):
        custom, keys = gen_mil.build_loc()
        body = lint.top_level_blocks(custom)
        for side, name, short in (("attackers", "HearsayMilAttackers", "att"), ("defenders", "HearsayMilDefenders", "def")):
            self.assertLess(body[name].index("_exact"), body[name].index(f"hearsay_mil_{side}_high >= 10000"))
            self.assertLess(body[name].index(f"hearsay_mil_{side}_high >= 10000"),
                            body[name].index(f"hearsay_mil_{side}_high >= 1000 "))
            self.assertIn(f"hearsay_mil_{side}_k_low')|0]", keys[f"hearsay_mil_{short}_range_k0"])
            self.assertIn(f"hearsay_mil_{side}_k_high')|1]K", keys[f"hearsay_mil_{short}_range_k1"])
        gui = (ROOT / "gui/window_war_overview.gui").read_text(encoding="utf-8")
        for name in ("HearsayMilAttackers", "HearsayMilDefenders"):
            self.assertIn(f"WarOverviewWindow.GetWar.Custom('{name}')", gui)

    def test_unknown_member_counts_as_faint(self):
        body = lint.top_level_blocks(
            (ROOT / "common/script_values/hearsay_mil_values.txt").read_text(encoding="utf-8"))
        self.assertIn("hearsay_mil_level_eff", body["hearsay_mil_low_factor"])
        eff = body["hearsay_mil_level_eff"]
        self.assertIn("min = 1", eff)


if __name__ == "__main__":
    unittest.main()
