#!/usr/bin/env python3
"""Rumors: short messages when there is nothing to decide, rare scenes when there is."""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import lint  # noqa: E402

ROOT = lint.ROOT

EVENTS = "events/hearsay_tale_events.txt"
TEXTS = (ROOT / "localization/english/hearsay_tales_l_english.yml").read_text(encoding="utf-8-sig")
FEARED, ADMIRED, MOCKED = (("sadistic", "wrathful", "vengeful", "callous"), ("brave", "generous", "just", "compassionate"),
                           ("craven", "gluttonous", "greedy", "lazy", "lustful"))


def blocks(rel):
    return lint.top_level_blocks((ROOT / rel).read_text(encoding="utf-8"))


def options(event: str) -> list[str]:
    return event.split("\toption = {")[1:]


class TestTales(unittest.TestCase):
    def setUp(self):
        self.tales = blocks(EVENTS)
        self.effects = blocks("common/scripted_effects/hearsay_effects.txt")
        self.hooks = blocks("common/on_action/hearsay_on_actions.txt")

    def test_a_scene_is_rare_and_does_not_repeat_soon(self):
        listed = re.findall(r"\d+ = (hearsay\.\d+)", self.hooks["hearsay_tales"])
        self.assertEqual(sorted(listed), sorted(self.tales))
        for name, tale in self.tales.items():
            self.assertRegex(tale, r"cooldown = \{ years = 10 \}", name)
            self.assertRegex(tale, r"immediate = \{\s*hearsay_begin_tale_effect = ", name)
        self.assertRegex(self.effects["hearsay_begin_tale_effect"], r"name = hearsay_tale_cd\s+value = yes\s+years = 1\s")
        self.assertRegex(self.effects["hearsay_rumor_roll_effect"], r"limit = \{ NOT = \{ has_variable = hearsay_tale_cd \} \}\s*"
                                                                    r"trigger_event = \{ on_action = hearsay_tales \}")

    def test_no_rumor_is_lost_when_no_scene_fits(self):
        self.assertIn("fallback = hearsay_talk", self.hooks["hearsay_tales"])
        self.assertIn("hearsay_send_rumor_effect = { KIND = rumor LEARN = hearsay_raise_cert_effect }", self.hooks["hearsay_talk"])

    def test_every_scene_is_a_choice(self):
        for name, tale in self.tales.items():
            found = options(tale)
            self.assertGreaterEqual(len(found), 3, name)
            self.assertTrue(any("hearsay_hear" in o for o in found) and any("hearsay_hear" not in o for o in found), name)
            # Hearing more is never free, and only offered when there is more to hear than usual.
            for o in found:
                if "hearsay_hear_more_effect" in o:
                    self.assertRegex(o, r"remove_short_term_gold|duel = ", name)
                    self.assertIn("trigger = { scope:hearsay_subject = { hearsay_cert < 2.5 } }", o, name)
            self.assertTrue(any("remove_short_term_gold" not in o and "trigger = {" not in o for o in found), name)

    def test_scenes_and_messages_teach_at_most_a_reliable_account(self):
        once, more = self.effects["hearsay_hear_effect"], self.effects["hearsay_hear_more_effect"]
        self.assertEqual(once.count("hearsay_raise_cert_effect = yes"), 1)
        self.assertEqual(more.count("hearsay_raise_cert_effect = yes"), 2)
        for name, tale in self.tales.items():
            self.assertNotIn("hearsay_set_cert", tale, name)

    def test_the_teller_leaves_again(self):
        for name, tale in self.tales.items():
            self.assertRegex(tale, r"after = \{\s*scope:hearsay_teller = \{ silent_disappearance_effect = yes \}\s*\}", name)

    def test_what_they_say_of_you_is_true(self):
        tale = self.tales["hearsay.0061"]
        told = re.findall(r"trigger = \{ has_trait = (\w+) \}\s*desc = hearsay\.0061\.(\w+)", tale)
        self.assertEqual([t for t, _ in told], [*FEARED, *ADMIRED, *MOCKED])
        self.assertTrue(all(t == key for t, key in told))
        triggers = blocks("common/scripted_triggers/hearsay_triggers.txt")
        for name, traits in (("feared", FEARED), ("admired", ADMIRED), ("mocked", MOCKED)):
            self.assertEqual(tuple(re.findall(r"has_trait = (\w+)", triggers[f"hearsay_{name}_trigger"])), traits)

    def test_a_suitor_courts_someone_who_can_marry(self):
        self.assertRegex(self.tales["hearsay.0053"], r"can_marry_trigger = yes\s+is_betrothed = no")

    def test_messages_name_the_source_and_keep_the_hint(self):
        self.assertIn("days = 90", self.effects["hearsay_send_rumor_effect"])
        for kind in ("rumor", "report"):
            for source in ("merchant", "traveler", "letter"):
                self.assertRegex(TEXTS, rf"(?m)^ hearsay_{kind}_{source}_toast: \"")
                line = re.search(rf"(?m)^ hearsay_{kind}_{source}_toast_desc: \"(.*)\"$", TEXTS)[1]
                self.assertIn("[hearsay_subject.GetTitledFirstName]", line)
                self.assertEqual("[hearsay_subject.Custom('HearsayRumorHint')]" in line, kind == "rumor")
                self.assertEqual("hearsay_messenger" in line, source == "letter")


if __name__ == "__main__":
    unittest.main()
