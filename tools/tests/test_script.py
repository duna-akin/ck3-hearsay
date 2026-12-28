import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_loc  # noqa: E402
import lint  # noqa: E402

ROOT = lint.ROOT


def blocks(rel):
    return lint.top_level_blocks((ROOT / rel).read_text(encoding="utf-8"))


class TestScript(unittest.TestCase):
    def test_lint_rejects_double_bom(self):
        bad = [p for p in lint.lint() if "BOM" in p]
        self.assertEqual(bad, [])
        for path in list(lint.script_files()) + list(lint.loc_files()):
            raw = path.read_bytes()
            self.assertFalse(raw.startswith(b"\xef\xbb\xbf\xef\xbb\xbf"), path)

    def test_known_state_codes_resolve_to_defined_empty_keys(self):
        keys = gen_loc.build()
        for state in range(240, 246):
            for frame in range(10):
                code = gen_loc.display_code(state, frame, 14)
                self.assertEqual(keys.get(f"HSY_V{code}"), "", (state, frame))
                self.assertEqual(keys.get(f"HSY_W{code}"), "", (state, frame))
        self.assertIn("Min_int32( Add_int32( FixedPointToInt", keys["SKILL_ITEM_VALUE"])

    def test_death_stores_auto_known_before_succession(self):
        oa = blocks("common/on_action/hearsay_on_actions.txt")
        self.assertIn("hearsay_on_death", oa.get("on_death", ""))
        self.assertIn("hearsay_store_known_effect", oa["hearsay_on_death"])
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        self.assertIn("hearsay_store_known_effect", effects["hearsay_refresh_effect"])

    def test_vassals_and_council_are_known_by_letter(self):
        """Vassals and landed councillors: a Reliable account, live. Family and liege stay exact."""
        trig = blocks("common/scripted_triggers/hearsay_triggers.txt")
        exact, well = trig["hearsay_auto_known_trigger"], trig["hearsay_well_known_trigger"]
        store = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_store_known_effect"]
        self.assertIn("is_vassal_of", well)
        self.assertIn("every_vassal = { hearsay_set_cert_at_least_effect = { LEVEL = 3 } }", store)
        # A seat on the council does not make a newcomer at court better known.
        self.assertRegex(well, r"is_councillor_of = global_var:hearsay_player\s*NOT = \{ is_courtier_of = global_var:hearsay_player \}")
        self.assertRegex(store, r"every_councillor = \{\s*limit = \{ NOT = \{ is_courtier_of = scope:hearsay_self \} \}")
        for check in ("is_close_family_of", "is_spouse_of"):
            self.assertIn(check, exact)
        cert = blocks("common/script_values/hearsay_values.txt")["hearsay_cert"]
        self.assertRegex(cert, r"hearsay_well_known_trigger = yes[^=]*AND = \{[^{}]*\}\s*\}\s*\}\s*value = 3")
        self.assertLess(cert.index("hearsay_auto_known_trigger"), cert.index("hearsay_well_known_trigger"))

    def test_newcomers_become_known_with_time(self):
        """Guests and new courtiers: a faint rumor first, more every week they are there, the faster the higher the diplomacy."""
        effects = {k: re.sub(r"#.*", "", v) for k, v in blocks("common/scripted_effects/hearsay_effects.txt").items()}
        values = blocks("common/script_values/hearsay_values.txt")
        acquaint = effects["hearsay_acquaint_effect"]
        self.assertRegex(acquaint, r"every_courtier_or_guest = \{\s*limit = \{ hearsay_cert < 3\.5 \}")
        self.assertRegex(acquaint, r"(?s)hearsay_acquaintance >= 2080.*LEVEL = 3\.5.*hearsay_acquaintance >= 520.*LEVEL = 3 .*"
                                   r"hearsay_acquaintance >= 390.*LEVEL = 2\.5.*hearsay_acquaintance >= 260.*LEVEL = 2.*LEVEL = 1")
        low, high = (int(re.search(rf"{end} = (\d+)", values["hearsay_acquaintance"])[1]) for end in ("min", "max"))
        self.assertEqual([520 / week for week in (high, 10, low)], [26, 52, 104])  # weeks: half a year, one, two
        self.assertIn("hearsay_acquaint_effect = yes", blocks("events/hearsay_ticker_events.txt")["hearsay.9000"])
        # Being at court alone makes nobody known: neither live, nor when what is known gets stored, nor by leaving.
        self.assertNotIn("guest", blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_well_known_trigger"])
        self.assertNotRegex(effects["hearsay_store_known_effect"], r"every_(courtier|\w*guest)")
        self.assertNotIn("on_leave_court", blocks("common/on_action/hearsay_on_actions.txt"))
        # The court someone starts with, or already had as an heir, is no court of strangers. Newcomers of the last ruler stay so.
        self.assertRegex(effects["hearsay_start_effect"],
                         r"NOT = \{ has_variable = hearsay_ticker \}[\s\S]*every_courtier_or_guest = \{\s*"
                         r"limit = \{ NOT = \{ has_variable = hearsay_acquaintance \} \}\s*hearsay_set_cert_at_least_effect = \{ LEVEL = 3 \}")

    def test_who_becomes_a_confidant(self):
        """Friends, lovers and those long at court. Neither spies nor rumors get that far, and it is never forgotten."""
        effects = {k: re.sub(r"#.*", "", v) for k, v in blocks("common/scripted_effects/hearsay_effects.txt").items()}
        confide = effects["hearsay_confide_effect"]
        self.assertEqual(set(re.findall(r"type = (\w+)", confide)), {"friend", "best_friend", "lover", "soulmate"})
        self.assertRegex(confide, r"every_relation = \{[\s\S]*hearsay_set_cert_at_least_effect = \{ LEVEL = 3\.5 \}")
        self.assertIn("hearsay_confide_effect = yes", blocks("events/hearsay_ticker_events.txt")["hearsay.9000"])
        self.assertEqual(re.findall(r"LEVEL = ([\d.]+)", effects["hearsay_raise_cert_effect"]), ["1", "2", "2.5", "3"])
        writers = [p.name for p in [*(ROOT / "common").rglob("*.txt"), *(ROOT / "events").rglob("*.txt")]
                   if "LEVEL = 3.5" in p.read_text(encoding="utf-8-sig")]
        self.assertEqual(writers, ["hearsay_effects.txt"])

    def test_exact_knowledge_is_never_stored(self):
        """Exact comes from the live relation alone. Old saves hold a 4, which must count as 3 from the first moment."""
        values = blocks("common/script_values/hearsay_values.txt")["hearsay_cert"]
        self.assertLess(values.index("hearsay_auto_known_trigger"), values.index("var:hearsay_cert"))
        self.assertRegex(values, r"var:hearsay_cert >= 3\s*\}\s*\}\s*\}\s*value = 3")
        self.assertRegex(values, r"var:hearsay_cert = 3\.5\s*\}\s*value = 3\.5")
        # Nor may that 4 keep an old friend from becoming a confidant.
        setter = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_set_cert_at_least_effect"]
        self.assertRegex(setter, r"var:hearsay_cert >= 4\s*\}\s*set_variable = \{\s*name = hearsay_cert\s+value = 3\s*\}")
        for path in (ROOT / "common").rglob("*.txt"):
            self.assertNotIn("hearsay_set_cert_at_least_effect = { LEVEL = 4 }", path.read_text(encoding="utf-8-sig"), path.name)

    def test_game_start_needs_no_root(self):
        """on_game_start_after_lobby has no root: with it, the player stayed unset and everything was shown."""
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        for name in ("hearsay_start_effect", "hearsay_refresh_effect", "hearsay_store_known_effect",
                     "hearsay_mil_baseline_migrate_effect", "hearsay_set_cert_at_least_effect",
                     "hearsay_set_mil_at_least_effect", "hearsay_assign_offsets_effect"):
            self.assertNotRegex(re.sub(r"#.*", "", effects[name]), r"\broot\b", name)

    def test_player_change_guarded(self):
        body = blocks("common/on_action/hearsay_on_actions.txt")["hearsay_on_player_change"]
        self.assertRegex(body, r"exists\s*=\s*scope:previous_player_character")
        self.assertRegex(body, r"NOT\s*=\s*\{\s*scope:previous_player_character\s*=\s*root\s*\}")

    def test_player_change_does_nothing_without_real_previous_character(self):
        body = blocks("common/on_action/hearsay_on_actions.txt")["hearsay_on_player_change"]
        guard_start = body.index("scope:previous_player_character = root")
        self.assertEqual(body.count("hearsay_start_effect"), 1)
        self.assertGreater(body.index("hearsay_start_effect"), guard_start)
        depth_at_start = body[:body.index("hearsay_start_effect")].count("{") - body[:body.index("hearsay_start_effect")].count("}")
        self.assertGreaterEqual(depth_at_start, 2, "hearsay_start_effect must sit inside the guard's if block")

    def test_ticker_weekly_with_monthly_rumor_roll(self):
        body = blocks("events/hearsay_ticker_events.txt")["hearsay.9000"]
        self.assertRegex(body, r"id\s*=\s*hearsay\.9000\s+days\s*=\s*7\b")
        roll = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_rumor_roll_effect"]
        self.assertIn("hearsay_rumor_month", roll)

    def test_company_at_an_activity(self):
        effects = {k: re.sub(r"#.*", "", v) for k, v in blocks("common/scripted_effects/hearsay_effects.txt").items()}
        note, learn = effects["hearsay_attendance_effect"], effects["hearsay_company_learn_effect"]
        # Neither the player nor the guest counts while still on the road.
        self.assertEqual(note.count("NOT = { has_activity_state = travel }"), 2)
        self.assertEqual(re.findall(r"LEVEL = (\d)", note), ["1"])
        # The last activity is settled before the next one is noted.
        self.assertLess(note.index("hearsay_company_learn_effect"), note.index("every_attending_character"))
        self.assertIn("count = hearsay_company_size", learn)
        self.assertTrue(learn.rstrip().rstrip("}").rstrip().endswith("hearsay_company_forget_effect = yes"))
        self.assertIn("clear_saved_scope = hearsay_met\n", learn)
        meet = effects["hearsay_company_meet_effect"]
        self.assertIn("hearsay_raise_cert_effect = yes", meet)  # one step, never exact
        self.assertIn("remove_list_global_variable", meet)
        for body in (note, learn, meet):
            self.assertNotIn("hearsay_mil", body.replace("hearsay_mil_learned_tt", ""))  # no army, no wealth
        self.assertIn("hearsay_cert < 3", blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_company_candidate_trigger"])
        change = blocks("common/on_action/hearsay_on_actions.txt")["hearsay_on_player_change"]
        self.assertIn("hearsay_company_forget_effect = yes", change)
        texts = (ROOT / "localization/english/hearsay_l_english.yml").read_text(encoding="utf-8")
        # One sentence for each number of people: the host and as many others as hearsay_company_size allows.
        most = int(re.search(r"max = (\d+)", blocks("common/script_values/hearsay_values.txt")["hearsay_company_size"])[1]) + 1
        self.assertEqual(re.findall(r"COUNT = (\d)", learn), [str(n) for n in range(1, most + 1)])
        for n in range(1, most + 1):
            self.assertIn(f" hearsay_met_{n}_toast_desc: ", texts)

    def test_no_debug_logging_shipped(self):
        for path in lint.script_files():
            self.assertNotIn("debug_log", path.read_text(encoding="utf-8"), path)

    def test_release_version(self):
        self.assertIn('version="1.6.1"', (ROOT / "descriptor.mod").read_text())
        launcher = ROOT.parent / "hearsay.mod"
        if launcher.exists():  # not while building a release
            self.assertIn('version="1.6.1"', launcher.read_text())

    # --- military intelligence ---
    def test_mil_written_only_in_setter(self):
        self.assertEqual([x for x in lint.lint() if "hearsay_mil" in x], [])
        self.assertEqual(lint.MIL_WRITERS, ("hearsay_set_mil_at_least_effect", "hearsay_mil_inherit_effect",
                                            "hearsay_mil_baseline_migrate_effect"))

    def test_mil_setter_clamps_to_3(self):
        body = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_set_mil_at_least_effect"]
        self.assertRegex(body, r"name = hearsay_mil\s+value = \{\s*value = \$LEVEL\$\s+max = 3\s*\}")
        self.assertIn("hearsay_assign_offsets_effect = yes", body)
        self.assertRegex(body, r"name = hearsay_mil_u\s+value = \{ integer_range = \{ min = 0 max = 10 \} \}")

    def test_mil_level_value(self):
        body = blocks("common/script_values/hearsay_values.txt")["hearsay_mil_level"]
        self.assertIn("NOT = { exists = global_var:hearsay_player }", body)
        self.assertIn("hearsay_mil_auto_exact_trigger = yes", body)
        self.assertRegex(body, r"is_alive = yes.*\s*has_variable = hearsay_mil")
        self.assertIn("value = var:hearsay_mil", body)
        trig = blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_mil_auto_exact_trigger"]
        self.assertIn("is_vassal_or_below_of = global_var:hearsay_player", trig)
        self.assertIn("global_var:hearsay_player = { is_vassal_or_below_of = prev }", trig)

    def test_mil_baseline_in_refresh(self):
        body = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_refresh_effect"]
        self.assertIn("hearsay_set_mil_at_least_effect = { LEVEL = 2 }", body)
        self.assertNotIn("hearsay_set_mil_at_least_effect = { LEVEL = 3 }", body)
        self.assertRegex(
            body,
            r"every_neighboring_and_across_water_top_liege_realm_owner = \{\s*hearsay_set_cert_at_least_effect = \{ LEVEL = 1 \}\s*hearsay_set_mil_at_least_effect = \{ LEVEL = 1 \}",
        )

    def test_war_contact_weekly(self):
        ticker = blocks("events/hearsay_ticker_events.txt")["hearsay.9000"]
        self.assertIn("hearsay_mil_war_contact_effect = yes", ticker)
        body = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_mil_war_contact_effect"]
        self.assertIn("every_character_war", body)
        self.assertIn("is_attacker = root", body)
        self.assertRegex(body, r"every_war_defender = \{ hearsay_set_mil_at_least_effect = \{ LEVEL = 2 \} \}")
        self.assertRegex(body, r"every_war_attacker = \{ hearsay_set_mil_at_least_effect = \{ LEVEL = 2 \} \}")

    def test_battle_hook(self):
        oa = blocks("common/on_action/hearsay_on_actions.txt")
        self.assertIn("hearsay_on_combat_end", oa["on_combat_end_winner"])
        self.assertIn("hearsay_on_combat_end", oa["on_combat_end_loser"])
        body = oa["hearsay_on_combat_end"]
        # Every ruler on either side counts, not only the one leading it.
        self.assertIn("any_side_participant = { this = global_var:hearsay_player }", body)
        self.assertRegex(body, r"enemy_side = \{\s*every_side_participant = \{ hearsay_set_mil_at_least_effect = \{ LEVEL = 3 \} \}")
        self.assertNotIn("side_primary_participant", body)

    def test_foreign_succession_copy(self):
        oa = blocks("common/on_action/hearsay_on_actions.txt")
        self.assertIn("hearsay_mil_on_death", oa["on_death"])
        body = oa["hearsay_mil_on_death"]
        for needed in (
            "exists = global_var:hearsay_player",
            "has_variable = hearsay_mil",
            "exists = primary_heir",
            "NOT = { this = global_var:hearsay_player }",
            "hearsay_mil_level < scope:hearsay_dead_ruler.var:hearsay_mil",
            "hearsay_mil_inherit_effect = yes",
        ):
            self.assertIn(needed, body)
        eff = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_mil_inherit_effect"]
        u_at = eff.index("name = hearsay_mil_u")
        set_at = eff.index("hearsay_set_mil_at_least_effect")
        self.assertLess(u_at, set_at)

    # --- military reports ---
    def test_mil_events_defined(self):
        ev = blocks("events/hearsay_mil_events.txt")
        for eid in ("hearsay.0011", "hearsay.0012", "hearsay.0013"):
            self.assertIn(eid, ev)
            self.assertIn("scope:hearsay_subject = { hearsay_raise_mil_effect = yes }", ev[eid])
            self.assertIn("custom_tooltip = hearsay_mil_learned_tt", ev[eid])
        self.assertIn("right_portrait", ev["hearsay.0013"])
        self.assertIn("scope:hearsay_messenger", ev["hearsay.0013"])
        raise_ = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_raise_mil_effect"]
        self.assertIn("hearsay_set_mil_at_least_effect = { LEVEL = 3 }", raise_)
        self.assertNotIn("LEVEL = 4", raise_)

    def test_roll_shares_budget(self):
        eff = blocks("common/scripted_effects/hearsay_effects.txt")
        roll = eff["hearsay_rumor_roll_effect"]
        for gate in ("hearsay_rumor_cd", "hearsay_rumor_month", "chance = 20", "every_character_war"):
            self.assertIn(gate, roll)
        self.assertRegex(roll, r"50 = \{\s*trigger = \{ any_in_list = \{ list = hearsay_report_pool hearsay_mil_candidate_trigger = yes \} \}")
        # The weekly ticker triggers itself, so it would carry a permanent list, or an earlier subject, for good.
        self.assertNotIn("add_to_list", roll)
        for pool, (merchant, traveler, letter) in {"report": (12, 11, 13), "rumor": (1, 2, 3)}.items():
            self.assertRegex(roll, rf"random_in_list = \{{\s*list = hearsay_{pool}_pool\s*limit = \{{ hearsay_\w+_candidate_trigger = yes \}}\s*"
                             r"save_scope_as = hearsay_subject\s*root = \{ hearsay_send_rumor_effect = \{ "
                             rf"MERCHANT = hearsay\.{merchant:04} TRAVELER = hearsay\.{traveler:04} LETTER = hearsay\.{letter:04} \}} \}}")
        self.assertIn("days = 90", eff["hearsay_send_rumor_effect"])
        trig = blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_mil_candidate_trigger"]
        self.assertIn("hearsay_mil_level < 3", trig)
        self.assertIn("is_landed = yes", trig)

    def test_tracking_add_has_no_linear_scan(self):
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        self.assertNotIn("is_target_in_global_variable_list", effects["hearsay_set_cert_at_least_effect"])
        self.assertIn("add_to_global_variable_list", effects["hearsay_assign_offsets_effect"])


if __name__ == "__main__":
    unittest.main()
