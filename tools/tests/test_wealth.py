import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_wealth  # noqa: E402
import lint  # noqa: E402
import masks  # noqa: E402

ROOT = lint.ROOT
CUSTOM, KEYS = gen_wealth.build_loc()
TEXT = re.compile(r"text = \{\s*(?:trigger = \{ (?P<trigger>[^\n]*) \}|fallback = yes)\s*localization_key = (?P<key>\w+)")


def branches(name: str) -> list[tuple[str, str]]:
    body = lint.top_level_blocks(CUSTOM)[name]
    return [(m["trigger"] or "", m["key"]) for m in TEXT.finditer(body)]


class TestWealth(unittest.TestCase):
    def test_files_are_up_to_date(self):
        for rel, text in (
            ("common/script_values/hearsay_wealth_values.txt", gen_wealth.build_values()),
            ("common/customizable_localization/hearsay_wealth_loc.txt", CUSTOM),
            ("localization/english/hearsay_wealth_l_english.yml", gen_wealth.yml(KEYS)),
        ):
            self.assertEqual((ROOT / rel).read_text(encoding="utf-8"), "\ufeff" + text, rel)

    def test_every_name_is_defined(self):
        values = lint.top_level_blocks(gen_wealth.build_values())
        names = lint.top_level_blocks(CUSTOM)
        for key in re.findall(r"localization_key = (\w+)", CUSTOM):
            self.assertIn(key, {**KEYS, "hearsay_mil_unknown": ""})
        for text in KEYS.values():
            for used in re.findall(r"ScriptValue\('(\w+)'\)", text):
                self.assertIn(used, values)
            for used in re.findall(r"Custom\('(\w+)'\)", text):
                self.assertIn(used, {**names, "HearsayMilLevelName": ""})
            for used in re.findall(r"\$(\w+)\$", text):
                self.assertIn(used, KEYS)
        for used in {*masks.AMOUNTS.values(), "HearsayGold", "HearsayTreasury", "HearsayHerd", "HearsayBarter", "HearsayHerdAmount",
                     "HearsayWealthExactFlag", *masks.PAID.values()}:
            self.assertIn(used, names)
        triggers = lint.top_level_blocks((ROOT / "common/scripted_triggers/hearsay_triggers.txt").read_text(encoding="utf-8-sig"))
        for used in ("hearsay_wealth_own_trigger", "hearsay_ransom_known_trigger"):
            self.assertIn(used, triggers)

    def test_exact_amounts_need_exact_knowledge(self):
        for name in lint.top_level_blocks(CUSTOM):
            for trigger, key in branches(name):
                if masks.mask(KEYS.get(key, "")) != KEYS.get(key, ""):
                    self.assertTrue(key.endswith("_exact"), key)
                if key.endswith("_exact"):
                    self.assertEqual(trigger, "hearsay_wealth_level >= 4", key)

    def test_ranges_need_an_estimate(self):
        for kind in gen_wealth.KINDS:
            rows = branches(f"Hearsay{kind.name.title()}Amount")
            self.assertEqual(rows[-1], ("", f"hearsay_w_{kind.name}_about"))
            self.assertEqual(rows[-2], ("hearsay_wealth_level <= 1", f"hearsay_w_{kind.name}_word_{len(kind.words) - 1}"))
            starts = [start for start, _ in kind.words]
            self.assertEqual(starts, sorted(starts, reverse=True))
            self.assertEqual(starts[-1], 0)

    def test_nothing_is_told_of_a_stranger(self):
        """Not even a word, and not the debt either: checked before anything that depends on the amount."""
        for kind in gen_wealth.KINDS:
            big = f"Hearsay{kind.name.title()}"
            self.assertEqual(branches(f"{big}Amount")[1], ("hearsay_wealth_level <= 0", "hearsay_mil_unknown"))
            self.assertEqual(branches(big)[1], ("hearsay_wealth_level <= 0", f"hearsay_w_{kind.name}_tip_unknown"))
            self.assertNotRegex(KEYS[f"hearsay_w_{kind.name}_tip_unknown"], "Range|Amount|Month|Get")
        self.assertEqual(branches("HearsayGoldAmount")[2], ("gold < 0", "hearsay_w_debt"))

    def test_position_differs_from_the_army_range(self):
        shuffled = [(gen_wealth.U_MULTIPLY * u + gen_wealth.U_ADD) % gen_wealth.U_COUNT for u in range(gen_wealth.U_COUNT)]
        self.assertEqual(sorted(shuffled), list(range(gen_wealth.U_COUNT)))
        self.assertLessEqual(sum(u == s for u, s in enumerate(shuffled)), 1)

    def test_masks(self):
        known = masks.wealth_known("Character")
        self.assertEqual(masks.mask("[Character.GetGold|0]"), "[Character.Custom('HearsayGoldAmount')]")
        self.assertEqual(masks.mask("[Character.GetDomicile.GetHerd|0]"), "[Character.Custom('HearsayHerdAmount')]")
        self.assertEqual(masks.mask("[Domicile.GetHerd|0]"), "[Domicile.GetOwner.Custom('HearsayHerdAmount')]")
        self.assertIn(known, masks.mask("[Character.GetTreasuryTooltipWithBalance]"))
        self.assertIn(masks.nature_known("Character"), masks.mask("[Character.GetGoldTooltipWithBalance]"))
        positive = masks.mask("[GreaterThanOrEqualTo_CFixedPoint(Character.GetTreasury, '(CFixedPoint)0')]")
        negative = masks.mask("[LessThan_CFixedPoint(Character.GetTreasury, '(CFixedPoint)0')]")
        self.assertRegex(positive, r"^\[Or\( .*StringIsEmpty")
        self.assertRegex(negative, r"^\[And\( .*Not\( StringIsEmpty")
        for text in (positive, negative):
            self.assertEqual(masks.mask(text), text)
            self.assertEqual(text.count("("), text.count(")"))
        for own in ("[GetPlayer.GetGold|0]", "[InGameTopbar.GetTreasuryBalance|=1]", "[GetPlayer.GetDomicile.GetHerd|0]",
                    "[MyRealmWindowVassalItem.GetHerdBreakdown]", "[CharacterItem.GetGold|0]",
                    "[LessThan_CFixedPoint(GetPlayer.GetGold, '(CFixedPoint)0')]"):
            self.assertEqual(masks.mask(own), own)

    def test_a_payment_does_not_tell_what_the_payer_has(self):
        for text, flag in (
            ("[recipient.MakeScope.ScriptValue('current_situation_gold_ransom')|0]", "recipient.Custom('HearsayRansomExactFlag')"),
            ("[GetPlayer.MakeScope.ScriptValue('better_outliner_total_current_ransom_value')|0]",
             "GetPlayer.Custom('HearsayRansomsExactFlag')"),
            ("[GuiScope.SetRoot( recipient.MakeScope ).AddScope( 'actor', actor.MakeScope )"
             ".ScriptValue( 'golden_obligation_value_check_current_situation' )|0]", "recipient.Custom('HearsayWealthExactFlag')"),
            ("[SCOPE.ScriptValue('demand_payment_current_gold_value')|0]", "recipient.Custom('HearsayWealthExactFlag')"),
            ("[GetPlayer.GetDynasty.GetDynast.MakeScope.ScriptValue('hth_gold_amount')]",
             "GetPlayer.GetDynasty.GetDynast.Custom('HearsayWealthExactFlag')"),
        ):
            masked = masks.mask(text)
            self.assertIn(f"Not( StringIsEmpty( {flag} ) )", masked)
            self.assertEqual(masks.mask(masked), masked)
            self.assertEqual(masked.count("("), masked.count(")"))
        price = "[recipient.MakeScope.ScriptValue('ransom_cost_value')|0]"
        self.assertEqual(masks.mask(price), price)


if __name__ == "__main__":
    unittest.main()
