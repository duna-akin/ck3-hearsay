import os
import re
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import gen_traits  # noqa: E402
import gen_wealth  # noqa: E402
import lint  # noqa: E402
import masks  # noqa: E402
import playset  # noqa: E402
import trait_rows  # noqa: E402

ROOT = lint.ROOT
# GUI types that only show the player's own people, in ways the player may see.
OWN_PEOPLE = {
    "widget_puppet_entry",  # own puppets
    "resources_top_right_bar",  # the player's own top bar
    "outliner_domicile_info",  # own estate or camp
}
TYPE = re.compile(r"^[ \t]*type\s+(\w+)\s*=", re.M)
DEFINED = re.compile(r'^[ \t]*(type|template)\s+"?(\w+)"?(?:\s*=\s*\w+)?(?:(?:\s*#.*$)?\s*(\{))?', re.M)


def left_over(text: str) -> list[int]:
    """Where a true value is still printed."""
    return sorted(m.start() for regex, _ in masks.RULES for m in regex.finditer(text)
                  if not text[text.rfind("\n", 0, m.start()) + 1:m.start()].lstrip().startswith("#"))


def our_files() -> dict:
    return {p.relative_to(ROOT).as_posix(): p for p in (ROOT / "gui").rglob("*.gui")}


def live_leaks() -> list[str]:
    """Over all GUI files as the game sees them; the first definition of a type wins."""
    seen, out = {}, []
    for rel, path in gen_traits.in_load_order({**dict(gen_traits.gui_files()), **our_files()}):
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


def definitions(path) -> dict[str, Counter]:
    """The lines of each type and template of a GUI file, without their spaces."""
    text, out = path.read_text(encoding="utf-8-sig", errors="replace"), {}
    for m in DEFINED.finditer(text):
        body = text[m.start():trait_rows.block_end(text, m.end()) if m[3] else m.end()]
        out.setdefault(f"{m[1]} {m[2]}", Counter("".join(line.split()) for line in body.splitlines()))
    return out


def shadowed_types() -> list[str]:
    """Types and templates with a change in our copy of a window, while the game uses a definition without it.
    The first definition counts, in our own files too."""
    bases = {rel: definitions(p) for rel, p in gen_traits.gui_files()}
    ours = {rel: definitions(p) for rel, p in our_files().items()}
    used, out = {}, []
    for rel, found in gen_traits.in_load_order({**bases, **ours}):
        for name, lines in found.items():
            used.setdefault(name, (rel, lines))
    for rel in sorted(ours.keys() & bases.keys()):
        for name, lines in ours[rel].items():
            where, there = used[name]
            if lines - bases[rel].get(name, Counter()) - there:
                out.append(f"{rel}: {name} comes from {where}")
    return out


def read_yml(rel: str) -> dict[str, str]:
    return dict(playset.LOC_LINE.findall((ROOT / rel).read_text(encoding="utf-8-sig")))


class TestMasks(unittest.TestCase):
    def test_no_changed_type_is_shadowed(self):
        self.assertEqual(shadowed_types(), [])

    def test_no_window_prints_a_true_value(self):
        self.assertEqual(live_leaks(), [])

    def test_no_text_prints_a_true_value(self):
        index = playset.loc_index([*playset.game_and_mod_dirs(), playset.HEARSAY])
        # Texts of our own that are only reached when the truth is known.
        known = {"hearsay_opinion_of_us", "hearsay_opinion_of_them", "hearsay_mil_exact", "hearsay_personality_known", "hearsay_personality_link_known"}
        known |= {k for k in gen_wealth.build_loc()[1] if k.endswith("_exact")}  # see test_wealth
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

    def test_commander_advantage(self):
        """A number for whoever leads an army of the player; what it is made of only when their skills are known."""
        self.assertEqual(masks.mask("[Character.GetCommanderAdvantage]"),
                         f"[Select_CString( {masks.advantage_known('Character')}, IntToString( Character.GetCommanderAdvantage ), {masks.UNKNOWN} )]")
        self.assertIn(masks.exact("Character"), masks.mask("[Character.GetCommanderAdvantageDesc]"))
        rule = lint.top_level_blocks((ROOT / "common/scripted_triggers/hearsay_triggers.txt").read_text(encoding="utf-8"))
        self.assertRegex(rule["hearsay_advantage_known_trigger"],
                         r"hearsay_cert >= 4[\s\S]*commanding_army \?= \{ army_owner = global_var:hearsay_player \}")
        self.assertIn("HearsayAdvantageFlag = {", (ROOT / "common/customizable_localization/hearsay_mil_loc.txt").read_text(encoding="utf-8"))
        picker = (ROOT / "gui/window_army_select_commander.gui").read_text(encoding="utf-8-sig")
        self.assertIn(masks.leaf("Character", "martial", "V"), picker)
        self.assertNotIn('"[CharacterListItem.GetInt(\'\')]"', picker)

    def test_texts_promise_only_what_can_be_learned(self):
        """Meeting someone or a report never leads beyond a Reliable account (3)."""
        keys = gen_loc.build()
        for state, more in ((60, True), (125, True), (179, True), (180, False), (210, False)):
            text = keys[f"HSY_W{gen_loc.display_code(state, 0, 10)}"]
            self.assertEqual("to learn more" in text, more, state)
        self.assertIn("hearsay_breakdown_skills", masks.mask("[Character.GetCommanderAdvantageDesc]"))
        texts = (ROOT / "localization/english/hearsay_traits_l_english.yml").read_text(encoding="utf-8")
        self.assertNotIn("reliable account", re.search(r"hearsay_breakdown_skills: .*", texts)[0])
        legend = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        self.assertIn("nothing or out of range", re.search(r"hearsay_intel_map_legend: .*", legend)[0])

    def test_modifiers_need_a_reliable_account(self):
        """Neither which ones someone has nor how many. The list stays open when another person is shown, so it needs the rule too."""
        known = re.escape(masks.nature_known("CharacterWindow.GetCharacter"))
        text = re.sub(r"(?m)^\s*#.*\n", "", (ROOT / "gui/window_character.gui").read_text(encoding="utf-8-sig"))
        lists = [m.start() for m in re.finditer(r'datamodel = "\[CharacterWindow\.GetTimedModifiers\]"', text)]
        self.assertEqual(len(lists), 2)
        for at in lists:
            self.assertRegex(text[text.rindex("{", 0, at):at], rf'visible = "\[{known}\]"')
        self.assertRegex(text, rf'visible = "\[And\( {known}, CharacterWindow\.IsExtraModifiersNumberShown \)\]"')
        self.assertEqual(len(re.findall(rf'visible = "\[Not\( {known} \)\]"', text)), 2)  # the "?" and the hint in the list
        self.assertIn("'hearsay_modifiers_unknown'", text)
        others = [rel for rel, path in gen_traits.gui_files() if rel != "gui/window_character.gui" and not rel.startswith("gui/debug/")
                  and re.search(r"Character(Window)?\.GetTimedModifiers", path.read_text(encoding="utf-8-sig", errors="replace"))]
        self.assertEqual(others, [])

    def test_aptitude_needs_a_reliable_account(self):
        """The word, the points behind it, and the effects of whoever is picked, as their size tells the aptitude."""
        for text, who in (
            ("[AppointCourtPositionView.GetAptitudeTextFor(Character.Self)]", "Character"),
            ("[CourtPosition.GetAptitudeText|V]", "CourtPosition.GetEmployee"),
            ("[TaxSlot.GetTaxSlotType.GetTaxCollectorAptitudeTextFor( TaxSlot.GetTaxCollector.Self )]", "TaxSlot.GetTaxCollector"),
            ("[DiarchyWindow.GetDiarchAptitudeText( Character.Self )]", "Character"),
            ("[AppointCourtPositionView.GetLiegeModifierForSelectedEmployee]", "Character"),
        ):
            new = masks.mask(text)
            self.assertIn(masks.nature_known(who) + ", " + text[1:].split("|")[0].rstrip("]"), new, text)
            self.assertEqual(masks.mask(new), new)
            self.assertEqual("|V]" in text, "|V]" in new)
        for rel, count in (("window_court_position_appoint", 3), ("window_court_positions", 2), ("window_the_great_steppe", 1),
                           ("window_appoint_tax_collector", 1), ("window_diarchy", 1)):
            text = (ROOT / f"gui/{rel}.gui").read_text(encoding="utf-8-sig")
            # On what carries the tooltip: the game shows a tooltip widget even if that itself is not visible.
            tips = re.findall(r'tooltip_visible = "\[StringIsEmpty\([^\n]*\n\s*tooltipwidget = \{', text)
            self.assertEqual(len(tips), count, rel)
        # A row of its own says how well they are known; inside a sentence their name stands there instead.
        row = (ROOT / "gui/window_court_position_appoint.gui").read_text(encoding="utf-8-sig")
        self.assertIn(f"raw_text = \"[Select_CString( {masks.nature_known('Character')}, Character.GetAIPersonality, "
                      "Character.Custom('HearsayPersonality') )]\"", row)
        # What someone achieves in office is seen, however little is known of them.
        self.assertEqual(masks.mask("[CourtPosition.GetEmployerBonuses]"), "[CourtPosition.GetEmployerBonuses]")

    def test_gold_when_declaring_war(self):
        self.assertEqual(masks.mask('text = "[CharacterItem.GetGold|0]"'),
                         "text = \"[CharacterItem.GetCharacter.Custom('HearsayGoldAmount')]\"")
        text = (ROOT / "gui/interaction_declare_war.gui").read_text(encoding="utf-8-sig")
        signs = re.findall(r'visible = "([^"\n]*CharacterItem\.GetGold[^"\n]*)"', text)
        self.assertEqual(len(signs), 2)
        for sign in signs:
            self.assertIn("CharacterItem.GetCharacter.Custom('HearsayWealthExactFlag')", sign)
        self.assertEqual(masks.mask("[PlayerValueItem.GetBalance]"), "[PlayerValueItem.GetBalance]")

    def test_councillors_show_the_grade(self):
        """The council window prints skills in two ways of its own, the seats of advisors in one."""
        self.assertEqual(masks.mask('tooltip = "[SkillItem.GetSkillBreakdownTooltip]"'), 'tooltip = "SKILL_ITEM_TOOLTIP"')
        self.assertNotIn("GetSkillModifierForTask", (ROOT / "gui/window_council.gui").read_text(encoding="utf-8-sig"))

    def test_opinion_breakdown_hides_whom_it_is_about(self):
        for text, who in (
            ("[GetPlayer.GetOpinionBreakdownText( Character.Self )]", "Character"),
            ("[Character.GetOpinionBreakdownText( Title.GetHolder )|=]", "Title.GetHolder"),
            ("[Character.GetOpinionBreakdownText( CharacterWindow.GetCharacter.GetLiege )]", "CharacterWindow.GetCharacter.GetLiege"),
        ):
            self.assertIn(masks.nature_known(who), masks.mask(text), text)

    def test_strangers_show_no_opinion(self):
        theirs, ours = masks.opinion_known("Character"), masks.regard_known("Character")
        self.assertIn("HearsayOpinionVeil", theirs)
        self.assertIn("HearsayRegardVeil", ours)
        for text, known in (
            ("[Character.GetOpinionOf( GetPlayer )|=]", theirs),
            ("[Character.GetOpinionOfTint( GetPlayer )]", theirs),
            ("[Character.GetOpinionBreakdownText( GetPlayer )]", theirs),
            ("[GetPlayer.GetOpinionOf( Character.Self )|=]", ours),
            ("[GetPlayer.GetOpinionOfTint( Character.Self )]", ours),
        ):
            new = masks.mask(text)
            self.assertIn(known, new, text)
            self.assertEqual(masks.mask(new), new)
            self.assertEqual(new.count("("), new.count(")"))
            self.assertNotIn("mil_unknown", new)  # grey, and the color of an opinion darkens it further
            self.assertNotIn("OfTint", new)  # the color would tell as much as the number
        # What others think of each other, and the player's own vassals, stay.
        for text in ("[Character.GetOpinionOf( Character.GetLiege )|=]", "[recipient.GetOpinionOf( GetPlayer )|+=]"):
            self.assertEqual(masks.mask(text), text)

    def test_every_strength_balance_is_guarded(self):
        """The widget prints true soldiers, and nothing in it says whose."""
        for path in sorted((ROOT / "gui").rglob("*.gui")):
            text = path.read_text(encoding="utf-8-sig")
            for use in re.finditer(r"(?<!type )\bstrength_balance = \{", text):
                self.assertRegex(text[use.start():use.start() + 400], "HearsayMil|hearsay_mil", f"{path.name}:{text.count(chr(10), 0, use.start()) + 1}")

    def test_offers_do_not_tell_a_strangers_opinion(self):
        lines = read_yml("localization/replace/english/zzz_hearsay_masked_lines_l_english.yml")
        for key, (who, _) in masks.OFFERS.items():
            self.assertIn(f"{who}.Custom('Hearsay", lines[key], key)
            self.assertRegex(lines[key], r"'\$VALUE\|[^$]+q\$'", key)  # q: the game wants it for a value within quotes

    def test_when_an_opinion_is_known(self):
        triggers = lint.top_level_blocks((ROOT / "common/scripted_triggers/hearsay_triggers.txt").read_text(encoding="utf-8"))
        self.assertRegex(triggers["hearsay_opinion_hidden_trigger"], r"hearsay_cert < 2\s+hearsay_famous_trigger = no\s")
        self.assertRegex(triggers["hearsay_famous_trigger"], r"global_var:hearsay_player \?= \{ prestige_level >= 3 \}")
        loc = lint.top_level_blocks((ROOT / "common/customizable_localization/hearsay_opinion_loc.txt").read_text(encoding="utf-8"))
        self.assertIn("hearsay_opinion_hidden_trigger = yes", loc["HearsayOpinionVeil"])
        self.assertRegex(loc["HearsayRegardVeil"], r"hearsay_cert < 2\s")  # fame does not teach us about them

    @unittest.skipIf(playset.PLAIN, "about mods")
    def test_values_other_mods_work_out_from_skills(self):
        types = (ROOT / gen_traits.TYPES_FILE).read_text(encoding="utf-8-sig")
        badge = gen_traits.extract_type(types, "edu_qol_adult_guardian_badge")
        self.assertIn(masks.well_known("Character"), re.search(r"visible = .*", badge)[0])
        bar = gen_traits.extract_type(types, "edu_qol_character_edu_bar_content")
        self.assertIn(masks.nature_known("Character"), re.search(r"visible = .*", bar)[0])
        index = playset.loc_index([*playset.game_and_mod_dirs(), playset.HEARSAY])
        self.assertIn(masks.well_known("Character"), index["ADMIN_WINDOW_THEME_GOVERNOR_EFFICIENCY_VALUE"][0])
        self.assertIn(masks.strength_known("Character"), index["ESR_WIN_REALM_RIVAL_LINES"][0])
        for key in ("ADMIN_WINDOW_THEME_GOVERNOR_EFFICIENCY_VALUE", "ESR_WIN_REALM_RIVAL_LINES"):
            text = index[key][0]
            self.assertEqual(masks.mask(text), text)
            self.assertEqual(text.count("("), text.count(")"))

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
        for key in ("hearsay_breakdown_hidden", "hearsay_w_gold_tip_exact", "hearsay_trait_unnamed", "hearsay_trait_unnamed_is"):
            self.assertIn(key, index)


if __name__ == "__main__":
    unittest.main()
