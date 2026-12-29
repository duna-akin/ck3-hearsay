import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lint  # noqa: E402
from hearsay_ranges import SPAN, grade_of  # noqa: E402
from hearsay_intel import (  # noqa: E402
    AGENT_CUTS, CATCH_BASE, CATCH_MIN, GUARD_SLOWS, MAIN_VASSALS, PROGRESS_BASE, PROGRESS_MIN,
    SPY_CULTURE, SPY_LANGUAGE, SPY_SPEED, WATCHFUL,
    catch_pct, guard, monthly_progress, months_per_step,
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
        self.assertAlmostEqual(months_per_step(9, 10), 5.0)
        self.assertLess(months_per_step(20, 10), months_per_step(10, 10))
        self.assertEqual(monthly_progress(10, 10, True), 0)
        self.assertEqual(monthly_progress(0, 40, False), 7)
        self.assertGreaterEqual(PROGRESS_BASE - 2 * GUARD_SLOWS, PROGRESS_MIN)
        self.assertEqual([monthly_progress(10, 10, False, n) for n in (None, 0, 2, 4)], [21, 23, 27, 31])
        self.assertEqual(monthly_progress(10, 10, True, 4), 0)

    def test_catch_chance(self):
        self.assertEqual(catch_pct(None, 10), 3)   # nameless informants
        self.assertEqual(catch_pct(None, 30), 3.5)   # against a watchful spymaster
        self.assertEqual(catch_pct(2, 10), 1.5)    # average agent
        self.assertEqual(catch_pct(4, 10), 0.5)    # excellent agent
        self.assertEqual(catch_pct(4, None), 0.5)    # floor
        self.assertEqual(AGENT_CUTS, (0.5, 1, 1.5, 2, 2.5))

    def test_script_values_match_mirror(self):
        body = values()
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn(f"value = {PROGRESS_BASE}", t)
        self.assertIn(f"min = {PROGRESS_MIN}", t)
        self.assertRegex(t, rf"hearsay_intel_has_agent_trigger = yes \}} \}}\s*add = \{{\s*"
                            rf"value = scope:councillor_liege\.hearsay_intel_spy_level\s*multiply = {SPY_SPEED}\s*desc = hearsay_intel_progress_spy")
        # Counted in whole levels and halved at the end; the tooltip shows the half percents.
        self.assertRegex(body["hearsay_intel_catch_pct"], rf"value = {2 * CATCH_BASE:g}\s+add = hearsay_intel_guard\s+"
                         rf"subtract = scope:councillor\.liege\.hearsay_intel_spy_level\s+multiply = 0\.5\s+min = {CATCH_MIN}\s")
        self.assertIn("SCOPE.ScriptValue('hearsay_intel_catch_pct')|1]", (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8"))
        self.assertIn("add = aptitude:hearsay_foreign_agent_court_position", body["hearsay_intel_spy_level"])

    def test_their_spymaster_tells_no_more_than_a_faint_rumor(self):
        """The tooltip names what guards them, so it may only tell F-C from B-S, the width of a faint rumor."""
        grades = {level: {grade_of(i) for i in range(41) if guard(i) == level} for level in (1, 2)}
        self.assertEqual(grades, {1: {0, 1, 2}, 2: {3, 4, 5}})
        self.assertEqual(SPAN[1], 3)
        self.assertEqual(guard(None), 0)
        body = values()["hearsay_intel_guard"]
        self.assertIn(f"intrigue >= {WATCHFUL}", body)
        task = tasks()["task_hearsay_gather_intel"]
        self.assertRegex(task, rf"value = hearsay_intel_guard\s*multiply = -{GUARD_SLOWS}\s*desc = hearsay_intel_progress_theirs")
        self.assertIn("add = hearsay_intel_guard", values()["hearsay_intel_catch_pct"])
        for text in (task, *values().values()):  # their skill itself is never added to anything
            self.assertNotRegex(text, r"(value|add) = \S*councillor_spymaster\.intrigue")

    def test_formulas_handle_missing_spymaster(self):
        self.assertIn("cp:councillor_spymaster ?=", values()["hearsay_intel_guard"])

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
        # The third report also brings talk of the family at their court: those one could marry.
        for kin in ("close_family_member", "consort"):
            self.assertRegex(t["hearsay_intel_step_3_useful_trigger"], rf"any_{kin} = \{{\s*is_courtier_of = prev\s+is_adult = yes\s+hearsay_cert < 2\s*\}}")
            self.assertRegex(effects()["hearsay_intel_apply_step_effect"],
                             rf"every_{kin} = \{{\s*limit = \{{\s*is_courtier_of = scope:hearsay_intel_target\s+hearsay_cert < 2\s*\}}\s*"
                             r"hearsay_set_cert_at_least_effect = \{ LEVEL = 2 \}")
        self.assertIn("any_vassal", t["hearsay_intel_step_4_useful_trigger"])

    def test_a_ruler_can_be_spied_on_again_for_new_people(self):
        """Nothing is remembered of past reports: each opens whenever someone is unknown, and closes once it has taught them."""
        for path in [*(ROOT / "common").rglob("*.txt"), *(ROOT / "events").rglob("*.txt")]:
            self.assertNotRegex(path.read_text(encoding="utf-8-sig"), r"hearsay_intel_step(_done)?\b", path.name)
        # Of many vassals only the mightiest are of interest: a few well known ones are enough, else it would never close.
        self.assertRegex(triggers()["hearsay_intel_step_4_useful_trigger"],
                         rf"any_vassal = \{{\s*is_landed = yes\s+hearsay_cert < 3\s*\}}\s*any_vassal = \{{\s*count < {MAIN_VASSALS}\s+"
                         r"is_landed = yes\s+hearsay_cert >= 3\s*\}")
        nxt = values()["hearsay_intel_next_step"]
        self.assertEqual(re.findall(r"step_(\d)_useful", nxt), list("12345"))

    def test_the_next_report_asks_each_condition(self):
        nxt = values()["hearsay_intel_next_step"]
        for k in range(1, 6):
            self.assertIn(f"hearsay_intel_step_{k}_useful_trigger = yes", nxt)

    def test_messages(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for k in range(1, 6):
            self.assertIn(f" hearsay_intel_report_{k}:", yml)
        for name in ("hearsay_intel_report_effect", "hearsay_intel_done_effect"):
            title, desc = re.search(r"title = (\w+)\s+desc = ([\w$]+)", effects()[name]).groups()
            self.assertIn(f" {title}:", yml)
            self.assertIn(f" {desc.replace('$STEP$', '1')}:", yml)

    # --- the council task ---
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

    def test_only_in_diplomatic_range(self):
        """The task asks for it by itself, so the game's own text names the reason; the map leaves the rest grey."""
        self.assertIn("scope:county.holder = { in_diplomatic_range = scope:councillor_liege }",
                      tasks()["task_hearsay_gather_intel"])
        paint = _blocks("common/scripted_guis/hearsay_intel_guis.txt")["hearsay_intel_paint_map"]
        self.assertRegex(paint, r"in_diplomatic_range = root\s*hearsay_intel_target_trigger = yes")

    def test_valid_county_needs_work(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("hearsay_intel_next_step > 0", t)

    def test_progress_uses_value_and_lying_low(self):
        t = tasks()["task_hearsay_gather_intel"]
        self.assertIn("has_variable = hearsay_intel_lying_low", t)
        for key in ("hearsay_intel_progress_base", "SCALED_COUNCILLOR_INTRIGUE_VALUE",
                    "hearsay_intel_progress_theirs", "hearsay_intel_progress_lying_low"):
            self.assertIn(f"desc = {key}", t)

    def test_task_loc(self):
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for key in ("task_hearsay_gather_intel", "hearsay_intel_effect_at_100",
                    "hearsay_intel_nothing_left"):
            self.assertIn(f" {key}:", yml)

    # --- Foreign Spy and discovery ---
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
        cruel = triggers()["hearsay_intel_cruel_target_trigger"]
        for trait in ("sadistic", "callous", "paranoid", "vengeful", "wrathful"):
            self.assertIn(f"has_trait = {trait}", cruel)

    def test_what_happens_to_the_caught(self):
        eff, caught = effects()["hearsay_intel_discovered_effect"], effects()["hearsay_intel_caught_effect"]
        # One rule for the Foreign Spy and the spymaster: a cruel ruler keeps them, but nobody close to the player in a dungeon.
        self.assertRegex(caught, r"(?s)cruel_target_trigger = no \}\s*\}\s*trigger_event = \$EXPELLED\$.*"
                                 r"noble_captive_trigger = yes \}\s*\}\s*trigger_event = \$HOUSE_ARREST\$.*"
                                 r"else = \{ trigger_event = \$DUNGEON\$ \}")
        spy, spymaster = (dict(re.findall(r"(\w+) = (hearsay\.\d+)", call))
                          for call in re.findall(r"hearsay_intel_caught_effect = \{(.*?)\}", eff))
        self.assertLess(eff.index("type = hearsay_foreign_agent_court_position"), eff.index(spy["DUNGEON"]))
        self.assertLess(eff.index("scope:councillor = { save_scope_as"), eff.index(spymaster["DUNGEON"]))
        events = _blocks("events/hearsay_intel_events.txt")
        yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
        for who in (spy, spymaster):
            for fate, done in (("EXPELLED", "add_character_modifier"), ("HOUSE_ARREST", "type = house_arrest"), ("DUNGEON", "type = dungeon")):
                event = events[who[fate]]
                happens, told = event.split("option = {")
                self.assertIn(done, happens)
                for part in ("hearsay_caught_spying_opinion", done, "hearsay_intel_lying_low_tt"):
                    self.assertIn(part, told)
                self.assertEqual("add_prestige = minor_prestige_loss" in told, who is spymaster)
                # The game itself takes the post from a prisoner, without hard feelings.
                self.assertNotRegex(event, r"revoke_court_position|fire_councillor")
                for part in ("t", "desc", "a"):
                    self.assertIn(f" {who[fate]}.{part}: ", yml)
        self.assertNotRegex(yml, r"(?i)foreign agent|our agent|your agent")

    def test_opinion_and_modifier(self):
        op = _blocks("common/opinion_modifiers/hearsay_opinion_modifiers.txt")["hearsay_caught_spying_opinion"]
        self.assertIn("opinion = -25", op)
        self.assertIn("years = 5", op)
        mod = _blocks("common/modifiers/hearsay_modifiers.txt")["hearsay_disgraced_agent_modifier"]
        self.assertIn("intrigue = -2", mod)

    # --- fellow-vassal baseline migration ---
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

    # --- edge cases ---
    def test_target_spymaster_guards_county(self):
        self.assertIn("exists = scope:county", values()["hearsay_intel_guard"])

    def test_task_ends_when_nothing_is_left(self):
        self.assertIn("set_council_task = { task_type = task_disrupt_schemes }", effects()["hearsay_intel_done_effect"])
        done = r"limit = \{ scope:county\.holder = \{ hearsay_intel_next_step = 0 \} \}\s+%s"
        self.assertRegex(on_actions()["hearsay_intel_monthly"], done % "hearsay_intel_done_effect = yes")
        self.assertRegex(tasks()["task_hearsay_gather_intel"], done % r"scope:councillor_liege = \{ hearsay_intel_done_effect = yes \}")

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
        for n, (level, cut) in enumerate(zip(("terrible", "poor", "average", "good", "excellent"), AGENT_CUTS), 1):
            self.assertIn(f"hearsay_foreign_agent_discovery_{level}", p)
            line = yml.split(f" hearsay_foreign_agent_discovery_{level}:")[1].splitlines()[0]
            self.assertIn(f"-{cut}%", line)
            self.assertIn(f"+{SPY_SPEED * n}#!", line)
        self.assertIn(f"-{AGENT_CUTS[0]}% to -{AGENT_CUTS[-1]}%", yml.split(" hearsay_foreign_agent_discovery_range:")[1].splitlines()[0])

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
