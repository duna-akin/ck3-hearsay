import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import gen_traits  # noqa: E402
import lint  # noqa: E402
import masks  # noqa: E402
import playset  # noqa: E402

ROOT = lint.ROOT
# GUI types and files that only show people the player always knows.
OWN_PEOPLE = {
    "ueig_knight_card_trial",  # own knights and guests
    "button_commander_list_item",  # commanders for an own army
    "court_position_candidate_list_item",  # own courtiers and guests
    "widget_puppet_entry",  # own puppets
    "gui/window_create_accolade.gui",  # own knights
}
TYPE = re.compile(r"^[ \t]*type\s+(\w+)\s*=", re.M)


def left_over(text: str) -> list[int]:
    """Where a true value is still printed."""
    return sorted(m.start() for regex, _ in masks.RULES for m in regex.finditer(text)
                  if not text[text.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith("#"))


def live_leaks() -> list[str]:
    """Over all GUI files as the game sees them; the first definition of a type wins."""
    files = dict(gen_traits.gui_files())
    files.update({p.relative_to(ROOT).as_posix(): p for p in (ROOT / "gui").rglob("*.gui")})
    seen, out = {}, []
    for rel, path in sorted(files.items()):
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        types = [(m.start(), m[1]) for m in TYPE.finditer(text)]
        for _, name in types:
            seen.setdefault(name, rel)
        if rel.startswith("gui/debug/"):
            continue
        for at in left_over(text):
            name = next((n for start, n in reversed(types) if start < at), None)
            # Only when the place really is inside that type.
            if name and at - text.rindex(f"type {name}", 0, at) >= len(gen_traits.extract_type(text, name) or ""):
                name = None
            if name and seen[name] != rel or {name, rel} & OWN_PEOPLE:
                continue
            out.append(f"{rel}:{text.count(chr(10), 0, at) + 1} ({name}): {text[at:at + 70]!r}")
    return out


class TestMasks(unittest.TestCase):
    def test_no_window_prints_a_true_value(self):
        self.assertEqual(live_leaks(), [])

    def test_no_text_prints_a_true_value(self):
        index = playset.loc_index([*playset.game_and_mod_dirs(), playset.HEARSAY])
        # Texts of our own that are only reached when the truth is known.
        known = {"hearsay_mil_exact", "hearsay_personality_known", "hearsay_personality_link_known",
                 "hearsay_ai_personality_tt", "hearsay_intel_step_2_toast"}
        self.assertEqual([k for k, (t, _) in index.items() if left_over(t) and k not in known], [])
        for key, (text, _) in index.items():
            if masks.TRAIT_LINES.fullmatch(key) and "TRAIT.GetName" in text:
                self.assertIn("HearsayTraitSeen", text, key)

    def test_soldier_boxes_need_exact_knowledge(self):
        for rel, source, count in (
            ("window_ghw", "GreatHolyWarWindow.GetArmyComposition", 2), ("window_the_great_steppe", "HerdLeaderboard.GetArmyComposition", 1),
            ("window_ledger", "LedgerWarItem.GetAttackersComposition", 1), ("window_ledger", "LedgerWarItem.GetDefendersComposition", 1),
            ("interaction_templates", "CharacterInteractionConfirmationWindow.GetArmyComposition", 1),
            ("window_artifact_details", "ClaimantEntry.GetArmyComposition", 1),
        ):
            text = (ROOT / f"gui/{rel}.gui").read_text(encoding="utf-8")
            places = [m.start() for m in re.finditer(re.escape(source), text)]
            self.assertEqual(len(places), count, rel)
            for at in places:
                near = text[at:at + 500] if rel == "window_artifact_details" else text[at - 330:at]
                self.assertRegex(near, r'visible = "\[[^\n]*(HearsayMil\w*Exact|hearsay_mil_\w+_exact)', rel)

    def test_prowess_tooltip(self):
        text = masks.mask("[Character.GetProwessBreakdown]")
        self.assertIn(masks.exact("Character") + ", Character.GetProwessBreakdown, ", text)
        self.assertIn("'HSY_W'", text)
        # The tooltip and the number above it use one code, so they always agree.
        self.assertIn("hearsay_code_prowess", gen_loc.build()["CHARACTER_PROWESS"])

    def test_forms(self):
        for text, who in (
            ("[enemy.GetProwess]", "enemy"),
            ("[ROOT.Char.GetSkill( 'martial' )|V]", "ROOT.Char"),
            ("[EventWindowData.GetPortraitCharacter('left_portrait').GetProwess|0]", "EventWindowData.GetPortraitCharacter('left_portrait')"),
            ("[CHARACTER.GetSkillWithLevel('martial')]", "CHARACTER"),
        ):
            self.assertIn(masks.exact(who), masks.mask(text), text)
        self.assertEqual(masks.mask("[GetPlayer.GetDreadBreakdown]"), "[GetPlayer.GetDreadBreakdown]")
        for text in ("[Character.GetProwess]", "[Character.GetDreadBreakdown]", "[Character.GetMilitaryStrengthText]"):
            self.assertEqual(masks.mask(masks.mask(text)), masks.mask(text))
            self.assertEqual(masks.mask(text).count("("), masks.mask(text).count(")"))

    def test_leaves_exist(self):
        index = playset.loc_index([playset.HEARSAY])
        for key in ("hearsay_breakdown_hidden", "hearsay_gold", "hearsay_trait_unnamed", "hearsay_trait_unnamed_is"):
            self.assertIn(key, index)

    def test_named_trait_needs_the_same_knowledge_as_its_icon(self):
        blocks = lint.top_level_blocks((ROOT / "common/customizable_localization/hearsay_trait_loc.txt").read_text(encoding="utf-8-sig"))
        veil = re.findall(r"hearsay_trait_(\w+)_trigger = yes\s*hearsay_cert < (\d)", blocks["HearsayTraitVeil"])
        seen = re.findall(r"hearsay_trait_(\w+)_trigger = yes\s*hearsay_cert < (\d)", blocks["HearsayTraitSeen"].split("NOR = {")[1])
        self.assertRegex(blocks["HearsayTraitSeen"], r"has_trait = scope:trait")
        self.assertEqual(len(veil), 3)
        self.assertEqual(veil, seen)


if __name__ == "__main__":
    unittest.main()
