import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_traits  # noqa: E402
import lint  # noqa: E402
import playset  # noqa: E402
import trait_rows  # noqa: E402
import gen_layers  # noqa: E402
from hearsay_traits import BODY, MANNER, NATURE, RENOWN, RUMORS, STRIKING  # noqa: E402

ROOT = lint.ROOT
LISTS = {"body": BODY, "striking": STRIKING, "manner": MANNER, "nature": NATURE, "renown": RENOWN}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8-sig")


def blocks(rel):
    return lint.top_level_blocks(read(rel))


class TestTraits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trig = blocks(gen_layers.TRIGGERS)
        cls.layers = {n: trig[f"hearsay_trait_{n}_trigger"] for n in LISTS}
        cls.rest = trig["hearsay_trait_upbringing_trigger"]
        cls.traits = gen_layers.traits()

    def layer_of(self, trait):
        category = self.traits[trait]
        found = [n for n, body in self.layers.items()
                 if re.search(rf"this = trait:{trait}\b", body)
                 or (category and re.search(rf"has_trait_category = {category}\b", body))] or ["upbringing"]
        # The nature is every personality trait but those of the manner.
        self.assertIn("hearsay_trait_manner_trigger = no", self.layers["nature"])
        return ["manner"] if found == ["nature", "manner"] or found == ["manner", "nature"] else found

    def test_named_traits_exist(self):
        for body in self.layers.values():
            for t in re.findall(r"trait:(\w+)", body):
                self.assertIn(t, self.traits)

    def test_no_trait_in_two_layers(self):
        self.assertEqual([t for t in self.traits if len(self.layer_of(t)) > 1], [])
        # The shortcut for the most common categories holds only while nothing of them is listed.
        shortcut = re.findall(r"has_trait_category = (\w+)", self.rest)
        self.assertEqual([t for names in LISTS.values() for t in names if self.traits.get(t) in shortcut], [])
        for name in LISTS:
            self.assertIn(f"hearsay_trait_{name}_trigger = yes", self.rest.split("NOR = {")[1])

    def test_unlisted_traits_do_not_show_by_sight(self):
        seen = [t for t in self.traits if self.layer_of(t)[0] in ("body", "striking")]
        self.assertEqual(sorted(seen), sorted(t for t in BODY + STRIKING if t in self.traits))

    def test_expected_layers(self):
        for trait, layer in {
            "deceitful": ["nature"], "ambitious": ["nature"], "brave": ["manner"], "bossy": ["manner"], "lunatic_1": ["nature"],
            "education_martial_3": ["upbringing"], "intellect_good_3": ["upbringing"], "reaver": ["upbringing"],
            "drunkard": ["upbringing"], "lifestyle_hunter": ["upbringing"], "lifestyle_traveler": ["upbringing"],
            "confucian_education": ["upbringing"], "exam_degree_s": ["upbringing"], "cancer": ["upbringing"],
            "crusader_king": ["renown"], "murderer": ["renown"], "saint": ["renown"],
            "ansf_secret_witch": ["nature"],
            "beauty_good_2": ["body"], "scarred": ["body"], "strong": ["body"], "wounded_1": ["body"],
            "giant": ["striking"], "dwarf": ["striking"], "leper": ["striking"], "blind": ["striking"], "one_legged": ["striking"],
            "disfigured": ["striking"], "beauty_good_3": ["striking"], "beauty_bad_3": ["striking"],
        }.items():
            if not (playset.PLAIN and trait in ("exam_degree_s", "ansf_secret_witch")):  # from mods
                self.assertEqual(self.layer_of(trait), layer, trait)

    def test_veil_rules(self):
        hidden = blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_trait_hidden_trigger"]
        self.assertRegex(hidden, r"^\s*exists = this\s+exists = scope:trait\s+OR = \{")
        self.assertEqual(re.findall(r"AND = \{\s*hearsay_trait_(\w+)_trigger = yes\s+(\w+) < ([\d.]+)\s*\}", hidden),
                         [("nature", "hearsay_cert", "3"), ("manner", "hearsay_cert", "2.5"), ("upbringing", "hearsay_cert", "2"), ("renown", "hearsay_cert", "1"),
                          ("body", "hearsay_looks", "2"), ("striking", "hearsay_looks", "1")])
        loc = blocks("common/customizable_localization/hearsay_trait_loc.txt")
        for name, rule in (("Veil", "hearsay_trait_hidden_trigger = yes"), ("Gone", "hearsay_trait_hidden_trigger = yes"),
                           ("Seen", r"has_trait = scope:trait\s+hearsay_trait_hidden_trigger = no")):
            self.assertRegex(loc[f"HearsayTrait{name}"], rule + r"(?s:.)*localization_key = hearsay_veil_flag\s*\}\s*"
                                                         r"text = \{\s*fallback = yes\s+localization_key = hearsay_veil_none")
        self.assertRegex(loc["HearsayTraitMark"], r"hearsay_trait_hidden_trigger = yes\s.*personality\s.*childhood\s.*\}\s*localization_key = hearsay_veil_nature\b(?s:.)*"
                               r"education \}\s*hearsay_cert < 2\s*\}\s*localization_key = hearsay_veil_upbringing\b".replace(".*", r"(?s:.)*?"))
        self.assertIn(' hearsay_veil_none: ""', read("localization/english/hearsay_traits_l_english.yml"))

    def test_opposites_are_in_one_layer(self):
        """Else the lack of one that is known by now would hint at the other."""
        texts = "".join(f.read_text(encoding="utf-8-sig") for f in sorted((playset.GAME / "common/traits").glob("*.txt")))
        pairs = [(a, b) for a, body in lint.top_level_blocks(texts).items() if self.traits.get(a) == "personality"
                 for m in re.findall(r"\bopposites = \{([^{}]*)\}", body) for b in m.split() if b in self.traits]
        self.assertGreater(len(pairs), 20)
        self.assertEqual([p for p in pairs if (p[0] in MANNER) != (p[1] in MANNER)], [])

    def test_who_was_met_is_known_by_sight(self):
        """Meeting someone shows their body, and nothing else about them."""
        looks = blocks("common/script_values/hearsay_values.txt")["hearsay_looks"]
        self.assertRegex(looks, r"^\s*value = hearsay_cert\s+if = \{\s*limit = \{ hearsay_met_trigger = yes \}\s*min = 2\s*\}")
        met = blocks("common/scripted_triggers/hearsay_triggers.txt")["hearsay_met_trigger"]
        for way in ("is_courtier_of = global_var:hearsay_player", "is_foreign_court_or_pool_guest_of = global_var:hearsay_player",
                    "is_imprisoned_by = global_var:hearsay_player", "has_variable = hearsay_seen"):
            self.assertIn(way, met)
        effects = blocks("common/scripted_effects/hearsay_effects.txt")
        # Remembered after they have left the court, the dungeon or the activity.
        self.assertRegex(effects["hearsay_acquaint_effect"], r"(?s)every_courtier_or_guest = .*name = hearsay_seen.*every_prisoner = .*name = hearsay_seen")
        self.assertIn("name = hearsay_seen", effects["hearsay_attendance_effect"])

    def test_only_personality_and_education_keep_a_question_mark(self):
        gone = blocks("common/customizable_localization/hearsay_trait_loc.txt")["HearsayTraitGone"]
        self.assertEqual(re.findall(r"has_trait_category = (\w+)", gone), ["personality", "childhood", "education"])
        # HearsayTraitMark asks for the certainty of their layer.
        layers = {"childhood": ["manner"], "education": ["upbringing"]}
        self.assertEqual([t for t, c in self.traits.items() if self.layer_of(t) != layers.get(c, self.layer_of(t))], [])

    def test_size_of_the_row_counts_only_drawn_traits(self):
        value = blocks(gen_layers.VALUES)["hearsay_traits_shown"]
        self.assertEqual(re.findall(r"has_trait = (\w+)", value), [t for t in BODY + STRIKING + RENOWN + NATURE if t in self.traits])
        text = read(gen_traits.TYPES_FILE)
        for name in ("hbox_traits_list", "hbox_traits_list_small"):
            row = gen_traits.extract_type(text, name)
            self.assertNotIn("GetDataModelSize(TraitArrays.GetTraits)", row.replace(trait_rows.SHOWN, ""))
            self.assertNotIn("IsDataModelEmpty( TraitArrays.GetTraits )", row)

    def test_no_row_of_traits_leaves_a_gap(self):
        for rel, path in gen_traits.gui_files():
            if any(w in rel for w in ("multiplayer_lobby", "ruler_designer")):
                continue
            ours = ROOT / rel
            text = (ours if ours.exists() else path).read_text(encoding="utf-8-sig", errors="replace")
            # The slots of these rows are said in the words of a flowcontainer now.
            for m in trait_rows.SLOT_BLOCK.finditer(text):
                if "edu_qol_traits" not in rel:
                    self.assertNotRegex(m["body"], "horizontalslots|verticalslots|datamodel_wrap", rel)
            # A grid either leaves a gap for a hidden icon or puts the next one on top of the first.
            for m in re.finditer(r"\b(fixedgridbox|dynamicgridbox)\s*(?:=\s*)?\{", text):
                try:
                    body = text[m.end():trait_rows.block_end(text, m.end())]
                except (IndexError, ValueError):
                    continue
                direct = trait_rows._direct(body)
                if "CommanderTraits" in direct and m[1] == "dynamicgridbox":
                    continue  # hidden all or none
                if "icon_trait" in body and re.search(rf'datamodel = "\[{trait_rows.MODELS}\]"', direct):
                    # An unpatched type may remain only where ours, defined first, replaces it.
                    self.assertIn("edu_qol_traits", rel, f"{rel}: {text[:m.start()].count(chr(10)) + 1}")

    def test_closing_gaps(self):
        grid = """fixedgridbox = {
	name = "traits"
	datamodel = "[TraitArrays.GetTraits]"
	flipdirection = yes
	addcolumn = 30
	addrow = 28
	%s
	item = { icon_trait = { visible = "[Trait.IsValid]" } }
}"""
        def row(slots):
            out = trait_rows.close_gaps(grid % slots)
            self.assertEqual(out.count("{"), out.count("}"))
            self.assertNotRegex(out, "gridbox =|addcolumn|flipdirection|slots = |datamodel_wrap")
            self.assertEqual(out.count("ignoreinvisible = yes"), 1)
            self.assertIn("size = { 30 28 }", out)
            self.assertIn(trait_rows.DRAWN, out)
            return out
        one = row("maxhorizontalslots = 8\n\tmaxverticalslots = 1")
        self.assertIn("(int32)8'", one)
        self.assertNotIn("wrap_count", one)
        two = row("datamodel_wrap = 7\n\tmaxverticalslots = 2")
        self.assertIn("wrap_count = 7", two)
        self.assertIn("(int32)14'", two)
        sized = row("size = { 150 35 }\n\tmaxhorizontalslots = 5\n\tmaxverticalslots = 1")
        self.assertTrue(sized.startswith("widget = {"))
        self.assertLess(sized.index("size = { 150 35 }"), sized.index("flowcontainer = {"))
        block = row('block "gridbox_items" { min_width = 210 datamodel_wrap = 7 maxverticalslots = 2 }')
        self.assertIn('block "gridbox_items" { min_width = 210 wrap_count = 7 }', block)
        self.assertIn(f'block "{trait_rows.CAP}" {{ visible', block)
        # Sized by the number of drawn icons: a limit would count the hidden ones.
        self.assertNotIn("GetIndexInDataModel", row(f'visible = "[LessThanOrEqualTo_int32({trait_rows.SHOWN}, 5)]"\n\tmaxhorizontalslots = 5\n\tmaxverticalslots = 1'))
        change = trait_rows.slot_overrides('blockoverride "gridbox_items" { datamodel_wrap = 4 maxverticalslots = 2 } '
                                           'blockoverride "horizontal_slots" { maxhorizontalslots = 6 }')
        self.assertIn("wrap_count = 4", change)
        self.assertEqual(re.findall(r"\(int32\)(\d+)", change), ["8", "6"])
        self.assertNotIn("horizontal_slots", change)
        hbox = trait_rows.close_gaps("""hbox = {
	datamodel = "[CharacterListItem.GetTraits]"
	item = { icon_trait = { visible = "[Trait.IsValid]" blockoverride "x" { visible = no } } }
}""")
        self.assertIn("ignoreinvisible = yes", hbox)
        self.assertIn(f'visible = "[And( Trait.IsValid, {trait_rows.DRAWN} )]"', hbox)

    def test_ledger_does_not_tell_the_kind_of_education(self):
        self.assertNotIn('visible = "[Character.HasTrait( Trait.Self )]"', read("gui/window_ledger.gui"))

    def test_custom_loc_keys_defined(self):
        defined = set()
        for f in lint.loc_files():
            defined.update(re.findall(r"^ ([\w.]+):", f.read_text(encoding="utf-8"), re.M))
        for name in ("hearsay_trait_loc.txt", "hearsay_rumor_loc.txt"):
            for key in re.findall(r"localization_key = (\w+)", read("common/customizable_localization/" + name)):
                self.assertIn(key, defined)

    def test_every_personality_has_a_rumor_that_does_not_name_it(self):
        vanilla = gen_layers.traits([playset.GAME])
        self.assertEqual(set(RUMORS), {t for t, c in vanilla.items() if c == "personality"})
        for trait, line in RUMORS.items():
            self.assertNotIn(trait, line.lower(), trait)

    def test_rumor_only_hints_when_it_reveals(self):
        effect = blocks("common/scripted_effects/hearsay_rumor_effects.txt")["hearsay_pick_rumor_effect"]
        # Only a trait that this very rumor brings to light.
        manner, nature = effect.split("limit = { hearsay_cert = 2 }")[1].split("limit = { hearsay_cert = 2.5 }")
        self.assertEqual(set(re.findall(r"has_trait = (\w+)", manner)), set(RUMORS) & set(MANNER))
        self.assertEqual(set(re.findall(r"has_trait = (\w+)", nature)), set(RUMORS) - set(MANNER))
        ev, texts = blocks("events/hearsay_rumor_events.txt"), read("localization/english/hearsay_l_english.yml")
        hint = blocks("common/customizable_localization/hearsay_trait_loc.txt")["HearsayRumorHint"]
        self.assertEqual(re.findall(r"localization_key = hearsay_hint_(\w+)", hint), ["nature", *gen_traits.gen_loc.SKILLS])
        for e in ("hearsay.0001", "hearsay.0002", "hearsay.0003"):
            self.assertIn("hearsay_pick_rumor_effect = yes", ev[e])
            self.assertRegex(texts, rf"(?m)^ {e}\.desc: .*\[hearsay_subject\.Custom\('HearsayRumorHint'\)\]\"$")
            self.assertRegex(ev[e], r"hearsay_raise_cert_effect = yes\s+if = \{\s*limit = \{ has_variable = hearsay_rumor \}\s*remove_variable")

    def test_types_file_sorts_first(self):
        self.assertTrue(all(gen_traits.TYPES_FILE < rel for rel, _ in gen_traits.gui_files()))

    def test_unknown_icon_lies_beneath_and_wraps_all_variants(self):
        text = gen_traits.extract_type(read(gen_traits.TYPES_FILE), "icon_trait")
        self.assertLess(text.index("hearsay_unknown_trait"), text.index("hearsay_known_trait"))
        known = text[text.index("hearsay_known_trait"):]
        self.assertEqual(known.count("trait_icon_base = {"), 4)
        self.assertTrue((ROOT / gen_traits.ICON).exists())
        self.assertEqual(text.count("{"), text.count("}"))

    def test_no_raw_personality_left(self):
        text = read(gen_traits.TYPES_FILE)
        self.assertNotIn("GetAIPersonality", text)
        self.assertEqual(text.count("Custom('HearsayPersonality')"), 2 if playset.PLAIN else 7)
        for name in ("GetSexualityFrame",):
            for m in re.finditer(name, text):
                self.assertIn("HearsayNatureVeil", text[max(0, m.start() - 400): m.start()])
        self.assertNotIn('text = "[Trait.GetNameNoTooltip(Character.Self)]"', read("gui/window_character.gui"))

    def test_search_cannot_reveal_hidden_traits(self):
        text = read(gen_traits.TYPES_FILE)
        search = gen_traits.extract_type(text, "window_character_filter")
        self.assertRegex(search, r'enabled = "\[Or\( PatternItem\.IsSelected, Not\( PatternItem\.IsTrait \) \)\]"')
        self.assertEqual(search.count("hearsay_trait_search_closed"), 1)
        self.assertEqual(search.count('text = "[PatternItem.GetType]"'), 9)
        self.assertIn("Localize('sexuality_filter')", gen_traits.extract_type(text, "filter_item"))

    def test_generated_files_are_current(self):
        types, _ = gen_traits.build_types()
        effect, custom, keys = gen_traits.build_rumors()
        for rel, text in (
            *gen_layers.files().items(),
            (gen_traits.TYPES_FILE, types),
            ("common/scripted_effects/hearsay_rumor_effects.txt", effect),
            ("common/customizable_localization/hearsay_rumor_loc.txt", custom),
            ("localization/english/hearsay_rumor_lines_l_english.yml", gen_traits.yml(keys)),
            ("localization/replace/english/zzz_hearsay_trait_lines_l_english.yml", gen_traits.yml(gen_traits.build_lines())),
        ):
            self.assertEqual(read(rel), text, rel)
        self.assertEqual(gen_traits.type_problems(), [])


if __name__ == "__main__":
    unittest.main()
