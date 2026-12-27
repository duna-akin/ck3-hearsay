import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lint  # noqa: E402
from hearsay_intel import (  # noqa: E402
    AGENT_CUTS, CATCH_BASE, CATCH_MAX, CATCH_MIN, MAIN_VASSALS, PROGRESS_BASE, PROGRESS_MIN, SPY_CULTURE,
    SPY_LANGUAGE, SPY_SPEED,
    catch_pct, monthly_progress, months_per_step,
)

ROOT = lint.ROOT
VALUES = ROOT / "common/script_values/hearsay_intel_values.txt"


def _blocks(rel):
    return lint.top_level_blocks((ROOT / rel).read_text(encoding="utf-8"))


def triggers():
    return _blocks("common/scripted_triggers/hearsay_triggers.txt")


def effects():
    out = {}
    for path in sorted((ROOT / "common/scripted_effects").glob("*.txt")):
        out.update(lint.top_level_blocks(path.read_text(encoding="utf-8")))
    return out


def tasks():
    return _blocks("common/council_tasks/hearsay_council_tasks.txt")


def positions():
    return _blocks("common/court_positions/types/hearsay_court_positions.txt")


def on_actions():
    return _blocks("common/on_action/hearsay_on_actions.txt")


def values():
    return lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))


class TestIntel(unittest.TestCase):
    def test_progress_pace(self):
        self.assertAlmostEqual(months_per_step(10, 10), 5.0)
        self.assertLess(months_per_step(20, 10), months_per_step(10, 10))
        self.assertEqual(monthly_progress(10, 10, True), 0)
        self.assertEqual(monthly_progress(0, 40, False), PROGRESS_MIN)
        self.assertEqual([monthly_progress(10, 10, False, n) for n in (None, 0, 2, 4)], [20, 22, 26, 30])
        self.assertEqual(monthly_progress(10, 10, True, 4), 0)

    def test_catch_chance(self):
        self.assertEqual(catch_pct(None, 10), 7)   # nameless informants
        self.assertEqual(catch_pct(2, 10), 4)      # average agent
        self.assertEqual(catch_pct(4, 10), 2)      # excellent agent
        self.assertEqual(catch_pct(4, 0), 1)       # floor
        self.assertEqual(catch_pct(None, 30), 8)   # cap
        self.assertEqual(AGENT_CUTS, (1, 2, 3, 4, 5))

    def test_script_values_match_mirror(self):
        body = values()
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn(f"value = {PROGRESS_BASE}", t)
        self.assertIn(f"min = {PROGRESS_MIN}", t)
        self.assertRegex(t, rf"hearsay_intel_has_agent_trigger = yes \}} \}}\s*add = \{{\s*"
                            rf"value = scope:councillor_liege\.hearsay_intel_spy_level\s*multiply = {SPY_SPEED}\s*desc = hearsay_intel_progress_spy")
        self.assertIn(f"value = {CATCH_BASE}", body["hearsay_intel_catch_pct"])
        self.assertIn("add = aptitude:hearsay_foreign_agent_court_position", body["hearsay_intel_spy_level"])
        self.assertIn(f"min = {CATCH_MIN}", body["hearsay_intel_catch_pct"])
        self.assertIn(f"max = {CATCH_MAX}", body["hearsay_intel_catch_pct"])

    def test_formulas_handle_missing_spymaster(self):
        self.assertIn("cp:councillor_spymaster ?=", values()["hearsay_intel_target_spymaster_intrigue"])

    def test_target_trigger(self):
        body = triggers()["hearsay_intel_target_trigger"]
        self.assertIn("hearsay_mil_auto_exact_trigger = no", body)
        self.assertIn("is_landed = yes", body)

    def test_steps_order_and_levels(self):
        eff = effects()["hearsay_intel_apply_step_effect"]
        for needle in ("hearsay_set_mil_at_least_effect = { LEVEL = 2 }",
                       "hearsay_set_cert_at_least_effect = { LEVEL = 3 }",
                       "hearsay_set_mil_at_least_effect = { LEVEL = 3 }"):
            self.assertIn(needle, eff)
        self.assertIn("every_councillor", eff)
        self.assertIn("primary_heir", eff)
        self.assertIn(f"max = {MAIN_VASSALS}", eff)
        self.assertIn("order_by = current_military_strength", eff)
        # Each step is stored and told by the same effect, once its knowledge is there.
        self.assertEqual(re.findall(r"next_step = (\d) \}.*?hearsay_intel_report_effect = \{ STEP = (\d) \}\s*\}", eff, re.S),
                         [(str(k), str(k)) for k in range(1, 6)])

    def test_steps_skip_missing_people(self):
        t = triggers()
        self.assertIn("any_councillor", t["hearsay_intel_step_3_useful_trigger"])
        self.assertIn("any_vassal", t["hearsay_intel_step_4_useful_trigger"])
        nxt = values()["hearsay_intel_next_step"]
        for k in range(1, 6):
            self.assertIn(f"hearsay_intel_step_{k}_useful_trigger = yes", nxt)

    def test_toast_keys_defined(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for k in range(1, 6):
            self.assertIn(f" hearsay_intel_step_{k}_toast:", yml)

    def test_spike_removed(self):
        self.assertEqual([p for p in ROOT.rglob("hearsay_spike*") if ".superpowers" not in p.parts], [])

    # --- Task 3: the council task ---
    def test_task_shape(self):
        t = tasks()["task_hearsay_gather_intel"]
        for needle in ("position = councillor_spymaster", "task_type = task_type_county",
                       "county_target = all", "task_progress = task_progress_percentage",
                       "restart_on_finish = yes", "skill = intrigue", "monthly_on_action = hearsay_intel_monthly"):
            self.assertIn(needle, t)
        self.assertRegex(t, r"ai_will_do = \{\s*value = 0\s*\}")

    def test_potential_county_rule(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("scope:county.holder = { hearsay_intel_target_trigger = yes }", t)

    def test_valid_county_needs_work(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_next_step > 0", t)

    def test_progress_uses_value_and_lying_low(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("has_variable = hearsay_intel_lying_low", t)
        for key in ("hearsay_intel_progress_base", "SCALED_COUNCILLOR_INTRIGUE_VALUE",
                    "hearsay_intel_progress_theirs", "hearsay_intel_progress_lying_low"):
            self.assertIn(f"desc = {key}", t)
        self.assertNotIn("hearsay_intel_monthly_progress", values())

    def test_task_ends_when_done(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_apply_step_effect = yes", t)
        self.assertIn("set_council_task = { task_type = task_disrupt_schemes }", t)

    def test_task_loc(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for key in ("task_hearsay_gather_intel", "task_hearsay_gather_intel_desc", "hearsay_intel_effect_at_100",
                    "hearsay_intel_nothing_left"):
            self.assertIn(f" {key}:", yml)

    # --- Task 4: Foreign Spy and discovery ---
    def test_position_player_only(self):
        p = positions()["hearsay_foreign_agent_court_position"]
        self.assertIn("max_available_positions = 1", p)
        for block in ("is_shown_character", "valid_character"):  # a courtier without land
            self.assertRegex(p, rf"\b{block} = \{{\s*scope:employee = \{{\s*is_courtier_of = scope:liege\s*is_landed = no\s")
        self.assertIn("skill = intrigue", p)
        self.assertIn("is_ai = no", p)

    def test_spy_aptitude_like_vanilla(self):
        p = positions()["hearsay_foreign_agent_court_position"]
        apt = p[p.index("\taptitude = {"):p.index("is_shown = {")]
        self.assertRegex(apt, r"value = intrigue\s+multiply = 2\.5\s+max = 50\s")
        bonus = {t: int(v) for t, v in re.findall(r"limit = \{ has_trait = (\w+) \}\s*add = \{\s*value = (-?\d+)", apt)}
        good = sum(sorted((v for v in bonus.values() if v > 0), reverse=True)[:2])
        self.assertLess(1 + 50, 60)  # skill alone is average
        self.assertGreaterEqual(1 + 50 + good, 80)  # with the right nature, excellent
        known = __import__("gen_layers").traits()
        self.assertEqual([t for t in re.findall(r"has_trait = (\w+)", apt) if t not in known], [])

    def test_spy_blends_in(self):
        value = values()["hearsay_intel_spy_blends_in"]
        self.assertRegex(value, rf"knows_language_of_culture = scope:county\.holder\.culture \}}\s*add = {SPY_LANGUAGE}\s")
        self.assertRegex(value, rf"has_same_culture_as = scope:county\.holder \}}\s*add = {SPY_CULTURE}\s")
        self.assertIn("exists = scope:county.holder", value)
        self.assertIn("is_available_adult = yes", value)
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("desc = hearsay_intel_progress_blends_in", t)
        self.assertLess(t.index("hearsay_intel_progress_blends_in"), t.index(f"min = {PROGRESS_MIN}"))
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        self.assertIn(" hearsay_intel_progress_blends_in:", yml)

    def test_position_icon_and_loc(self):
        self.assertTrue((ROOT / "gfx/interface/icons/court_position_types/hearsay_foreign_agent_court_position.dds").is_file())
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        self.assertIn(" hearsay_foreign_agent_court_position:", yml)
        self.assertIn(" hearsay_foreign_agent_court_position_desc:", yml)

    def test_agent_must_be_available(self):
        self.assertIn("is_available_adult = yes", triggers()["hearsay_intel_has_agent_trigger"])

    def test_monthly_roll(self):
        oa = on_actions()["hearsay_intel_monthly"]
        self.assertIn("NOT = { has_variable = hearsay_intel_lying_low }", oa)
        self.assertIn("hearsay_intel_catch_pct", oa)
        self.assertIn("hearsay_intel_discovered_effect = yes", oa)

    def test_discovery_consequences(self):
        eff = effects()["hearsay_intel_discovered_effect"]
        self.assertIn("hearsay_caught_spying_opinion", eff)
        self.assertRegex(eff, r"name = hearsay_intel_lying_low\s+value = yes\s+months = 3")
        self.assertIn("hearsay_intel_cruel_target_trigger = yes", eff)
        cruel = triggers()["hearsay_intel_cruel_target_trigger"]
        for trait in ("sadistic", "callous", "paranoid", "vengeful", "wrathful"):
            self.assertIn(f"has_trait = {trait}", cruel)
        with_spy, without = eff.split("else = {\n\t\tscope:councillor = { save_scope_as = hearsay_intel_agent }")
        self.assertEqual([re.findall(r"trigger_event = (hearsay\.\d+)", part) for part in (with_spy, without)],
                         [["hearsay.0022", "hearsay.0023"], ["hearsay.0025", "hearsay.0024", "hearsay.0021"]])
        ev24 = _blocks("events/hearsay_intel_events.txt")["hearsay.0024"]
        self.assertIn("imprison = {", ev24)
        events = _blocks("events/hearsay_intel_events.txt")
        self.assertEqual([e for e in sorted(events) if "add_prestige = minor_prestige_loss" in events[e]], ["hearsay.0021", "hearsay.0024", "hearsay.0025"])
        self.assertIn("type = dungeon", ev24)
        for n, fate in (("21", "add_character_modifier"), ("22", "type = dungeon"), ("23", "add_character_modifier"),
                        ("24", "type = dungeon"), ("25", "type = house_arrest")):
            told = events[f"hearsay.00{n}"].split("show_as_tooltip = {")[1]
            for part in ("hearsay_caught_spying_opinion", fate, "hearsay_intel_lying_low_tt"):
                self.assertIn(part, told)
        self.assertIn("type = house_arrest", events["hearsay.0025"])
        self.assertRegex(without, r"hearsay_intel_noble_captive_trigger = yes \}\s*\}\s*trigger_event = hearsay\.0025")
        self.assertNotIn("revoke_court_position", ev24)
        self.assertNotIn("fire_councillor", ev24)
        self.assertIn("hearsay_disgraced_agent_modifier", _blocks("events/hearsay_intel_events.txt")["hearsay.0021"])
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for ev in ("hearsay.0021", "hearsay.0022", "hearsay.0023", "hearsay.0024", "hearsay.0025"):
            for part in ("t", "desc", "a"):
                self.assertIn(f" {ev}.{part}: ", yml)
        self.assertNotRegex(yml, r"(?i)foreign agent|our agent|your agent")
        ev22 = _blocks("events/hearsay_intel_events.txt")["hearsay.0022"]
        self.assertIn("imprison", ev22)
        self.assertIn("revoke_court_position", ev22)

    def test_opinion_and_modifier(self):
        op = _blocks("common/opinion_modifiers/hearsay_opinion_modifiers.txt")["hearsay_caught_spying_opinion"]
        self.assertIn("opinion = -25", op)
        self.assertIn("years = 5", op)
        mod = _blocks("common/modifiers/hearsay_modifiers.txt")["hearsay_disgraced_agent_modifier"]
        self.assertIn("intrigue = -2", mod)

    # --- Task 5: fellow-vassal baseline migration ---
    def test_migration_once_and_scoped(self):
        eff = effects()["hearsay_mil_baseline_migrate_effect"]
        self.assertIn("every_vassal_or_below", eff)
        self.assertIn("hearsay_mil_auto_exact_trigger = no", eff)
        self.assertIn("var:hearsay_mil = 3", eff)
        self.assertIn("value = 2", eff)
        start = effects()["hearsay_start_effect"]
        self.assertIn("NOT = { exists = global_var:hearsay_v12_migrated }", start)
        self.assertIn("hearsay_mil_baseline_migrate_effect = yes", start)
        self.assertIn("hearsay_mil_baseline_migrate_effect", lint.MIL_WRITERS)

    # --- Final review fixes ---
    def test_target_spymaster_guards_county(self):
        self.assertIn("exists = scope:county", values()["hearsay_intel_target_spymaster_intrigue"])

    def test_task_stops_when_nothing_left_midbar(self):
        oa = on_actions()["hearsay_intel_monthly"]
        self.assertIn("hearsay_intel_next_step = 0", oa)
        self.assertIn("set_council_task = { task_type = task_disrupt_schemes }", oa)
        self.assertIn("hearsay_intel_done_toast", oa)

    def test_finish_rechecks_target(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertRegex(t, r"on_finish_task_county = \{\s*if = \{\s*limit = \{ scope:county\.holder = \{ hearsay_intel_target_trigger = yes \} \}")

    def test_migration_after_refresh(self):
        start = effects()["hearsay_start_effect"]
        self.assertLess(start.index("hearsay_refresh_effect = yes"), start.index("hearsay_mil_baseline_migrate_effect = yes"))

    def test_position_uses_vanilla_validity_and_hooks(self):
        p = positions()["hearsay_foreign_agent_court_position"]
        self.assertIn("base_court_position_validity_trigger = { EMPLOYER = scope:liege }", p)
        for hook in ("basic_gained_court_position_effect", "basic_revoked_court_position_effect",
                     "basic_invalidated_court_position_effect"):
            self.assertIn(f"{hook} = yes", p)

    def test_candidate_score_uses_vanilla_values(self):
        p = positions()["hearsay_foreign_agent_court_position"]
        self.assertIn("add = court_position_candidate_aptitude_value", p)
        self.assertNotRegex(p, r"ai_candidate_score = \{\s*value = intrigue")

    def test_agent_shows_benefits(self):
        p = positions()["hearsay_foreign_agent_court_position"]
        for n in (2, 4, 6, 8, 10):
            self.assertIn(f"enemy_hostile_scheme_success_chance_add = -{n}", p)
        self.assertIn("custom_scaling_employer_modifier_description = {", p)
        self.assertNotIn("custom_employer_modifier_description", p)
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for level, cut in zip(("terrible", "poor", "average", "good", "excellent"), AGENT_CUTS):
            self.assertIn(f"hearsay_foreign_agent_discovery_{level}", p)
            line = yml.split(f" hearsay_foreign_agent_discovery_{level}:")[1].splitlines()[0]
            self.assertIn(f"-{cut}%", line)
            self.assertIn(f"+{SPY_SPEED * cut}#!", line)
        self.assertIn(f"-{AGENT_CUTS[0]}% to -{AGENT_CUTS[-1]}%", yml.split(" hearsay_foreign_agent_discovery_range:")[1].splitlines()[0])

    def test_task_flavor_text(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        desc = yml.split(" task_hearsay_gather_intel_desc:")[1].splitlines()[0]
        self.assertGreater(len(desc), 200)
        self.assertNotIn("Never gives certainty", yml)

    def test_task_icon_exists_and_is_not_find_secrets(self):
        game = pathlib.Path.home() / ".local/share/Steam/steamapps/common/Crusader Kings III/game"
        icon = (ROOT / "common/council_tasks/hearsay_council_tasks.txt").read_text(encoding="utf-8-sig")
        icon = icon.split('icon = "')[1].split('"')[0]
        self.assertNotIn("find_secrets", icon)
        self.assertTrue((game / icon).is_file())

    def test_agent_icon_is_sealed_letters(self):
        G = pathlib.Path.home() / ".local/share/Steam/steamapps/common/Crusader Kings III/game/gfx/interface/icons/court_position_types"
        ours = (ROOT / "gfx/interface/icons/court_position_types/hearsay_foreign_agent_court_position.dds").read_bytes()
        self.assertEqual(ours, (G / "translator_court_position.dds").read_bytes())

    def test_effect_desc_like_vanilla(self):
        t = tasks()["task_hearsay_gather_intel"]
        ed = t[t.index("effect_desc = {"):t.index("is_shown = {")]
        for key in ("hearsay_intel_effect_at_100", "hearsay_intel_effect_risk", "hearsay_intel_effect_lying_low",
                    "council_task_possible_side_effects",
                    "hearsay_intel_side_agent_caught", "hearsay_intel_side_spymaster_caught"):
            self.assertIn(f"desc = {key}", ed)
        for k in range(1, 6):
            self.assertIn(f"desc = hearsay_intel_report_{k}", ed)
        self.assertNotIn("hearsay_intel_cruel_target_trigger", ed)
        self.assertRegex(ed, r"has_agent_trigger = yes \} \}\s*desc = hearsay_intel_side_agent_caught")
        self.assertRegex(ed, r"has_agent_trigger = no \} \}\s*desc = hearsay_intel_side_spymaster_caught")
        # What follows from being caught belongs in the events, not among the side effects.
        for gone in ("opinion", "pause", "prestige"):
            self.assertNotIn(f"hearsay_intel_side_{gone}", ed)
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        self.assertIn("SCOPE.ScriptValue('hearsay_intel_catch_pct')", yml)
        self.assertNotIn("Plant ears", yml)

    def test_catch_pct_needs_no_root(self):
        body = values()["hearsay_intel_catch_pct"]
        self.assertIn("scope:councillor.liege.hearsay_intel_spy_level", body)
        self.assertNotIn("hearsay_intel_has_agent_trigger", body)

    # --- skill-based side effects, vanilla style ---
    def test_side_effect_pool(self):
        oa = on_actions()["hearsay_intel_monthly"]
        self.assertIn("random_events = {", oa)
        self.assertIn("chance_to_happen = 10", oa)
        for ev in ("hearsay.0031", "hearsay.0032", "hearsay.0033"):
            self.assertIn(f"= {ev}", oa)

    def test_side_effect_events_gated_by_skill(self):
        ev = _blocks("events/hearsay_intel_events.txt")
        for e in ("hearsay.0031", "hearsay.0032"):
            self.assertIn("intrigue > mediocre_skill_rating", ev[e])
            self.assertIn("offset = inverted_mediocre_skill_rating", ev[e])
        self.assertIn("intrigue < high_skill_rating", ev["hearsay.0033"])
        self.assertIn("offset = inverted_high_skill_rating", ev["hearsay.0033"])
        for e in ("hearsay.0031", "hearsay.0032", "hearsay.0033"):
            self.assertIn("NOT = { has_variable = hearsay_intel_side_effect_cd }", ev[e])
            self.assertIn("NOT = { has_variable = hearsay_intel_lying_low }", ev[e])
            self.assertIn("name = hearsay_intel_side_effect_cd", ev[e])
        self.assertIn("reveal_to = root", ev["hearsay.0031"])
        self.assertIn("hearsay_set_cert_at_least_effect = { LEVEL = 3 }", ev["hearsay.0032"])
        self.assertIn("remove_short_term_gold = minor_gold_value", ev["hearsay.0033"])

    def test_side_effect_lines_match_gates(self):
        t = tasks()["task_hearsay_gather_intel"]
        ed = t[t.index("effect_desc = {"):t.index("is_shown = {")]
        self.assertRegex(ed, r"scope:councillor\.intrigue > mediocre_skill_rating\s*\}\s*desc = hearsay_intel_side_secret")
        self.assertRegex(ed, r"scope:councillor\.intrigue > mediocre_skill_rating\s*\}\s*desc = hearsay_intel_side_family")
        self.assertRegex(ed, r"scope:councillor\.intrigue < high_skill_rating\s*\}\s*desc = hearsay_intel_side_bribes")
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for key, color in (("hearsay_intel_side_secret", "#P"), ("hearsay_intel_side_family", "#P"), ("hearsay_intel_side_bribes", "#N")):
            self.assertIn(color, yml.split(f" {key}:")[1].splitlines()[0])
        for e in ("hearsay.0031", "hearsay.0032", "hearsay.0033"):
            self.assertIn(f" {e}.desc:", yml)


if __name__ == "__main__":
    unittest.main()
