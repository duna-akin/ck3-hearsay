import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import gen_traits  # noqa: E402
import lint  # noqa: E402
import playset  # noqa: E402
from hearsay_traits import RUMORS  # noqa: E402

ROOT = lint.ROOT
LAYERS = ("nature", "upbringing", "renown")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8-sig")


def blocks(rel):
    return lint.top_level_blocks(read(rel))


def traits(dirs):
    """trait key -> category (None when it has none); later definitions win."""
    out = {}
    for d in dirs:
        for f in sorted((d / "common/traits").glob("*.txt")) if (d / "common/traits").exists() else []:
            for name, body in lint.top_level_blocks(f.read_text(encoding="utf-8-sig", errors="replace")).items():
                m = re.search(r"\bcategory\s*=\s*(\w+)", body)
                out[name] = m.group(1) if m else None
    return out


class TestTraits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        trig = blocks("common/scripted_triggers/hearsay_triggers.txt")
        cls.layers = {n: trig[f"hearsay_trait_{n}_trigger"] for n in LAYERS}
        cls.traits = traits(playset.game_and_mod_dirs())

    def layer_of(self, trait):
        category = self.traits[trait]
        return [n for n, body in self.layers.items()
                if re.search(rf"this = trait:{trait}\b", body)
                or (category and re.search(rf"has_trait_category = {category}\b", body))]

    def test_named_traits_exist(self):
        for body in self.layers.values():
            for t in re.findall(r"trait:(\w+)", body):
                self.assertIn(t, self.traits)

    def test_no_trait_in_two_layers(self):
        self.assertEqual([t for t in self.traits if len(self.layer_of(t)) > 1], [])

    def test_expected_layers(self):
        for trait, layer in {
            "brave": ["nature"], "bossy": ["nature"], "lunatic_1": ["nature"],
            "education_martial_3": ["upbringing"], "intellect_good_3": ["upbringing"], "reaver": ["upbringing"],
            "drunkard": ["renown"], "lifestyle_hunter": ["renown"],
            "beauty_good_3": [], "scarred": [], "leper": [], "giant": [], "wounded_1": [],
        }.items():
            self.assertEqual(self.layer_of(trait), layer, trait)

    def test_veil_rules(self):
        body = blocks("common/customizable_localization/hearsay_trait_loc.txt")["HearsayTraitVeil"]
        for layer, need in (("nature", 3), ("upbringing", 2), ("renown", 1)):
            self.assertRegex(body, rf"exists = this\s+exists = scope:trait\s+hearsay_trait_{layer}_trigger = yes\s+"
                                   rf"hearsay_cert < {need}\s*\}}\s*localization_key = hearsay_veil_{layer}\b")
        self.assertRegex(body, r"fallback = yes\s+localization_key = hearsay_veil_none")
        self.assertIn(' hearsay_veil_none: ""', read("localization/english/hearsay_traits_l_english.yml"))

    def test_custom_loc_keys_defined(self):
        defined = set()
        for f in lint.loc_files():
            defined.update(re.findall(r"^ ([\w.]+):", f.read_text(encoding="utf-8"), re.M))
        for name in ("hearsay_trait_loc.txt", "hearsay_rumor_loc.txt"):
            for key in re.findall(r"localization_key = (\w+)", read("common/customizable_localization/" + name)):
                self.assertIn(key, defined)

    def test_every_personality_has_a_rumor_that_does_not_name_it(self):
        vanilla = traits([playset.GAME])
        self.assertEqual(set(RUMORS), {t for t, c in vanilla.items() if c == "personality"})
        for trait, line in RUMORS.items():
            self.assertNotIn(trait, line.lower(), trait)

    def test_rumor_only_hints_when_it_reveals(self):
        effect = blocks("common/scripted_effects/hearsay_rumor_effects.txt")["hearsay_pick_rumor_effect"]
        self.assertIn("limit = { hearsay_cert = 2 }", effect)
        ev = blocks("events/hearsay_rumor_events.txt")
        for e in ("hearsay.0001", "hearsay.0002", "hearsay.0003"):
            self.assertIn("hearsay_pick_rumor_effect = yes", ev[e])
            self.assertLess(ev[e].index("hearsay_rumor_nature"), ev[e].index("hearsay_hint_diplomacy"))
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
        self.assertEqual(text.count("Custom('HearsayPersonality')"), 2)
        for name in ("GetSexualityFrame",):
            for m in re.finditer(name, text):
                self.assertIn("HearsayNatureVeil", text[max(0, m.start() - 400): m.start()])
        self.assertNotIn('text = "[Trait.GetNameNoTooltip(Character.Self)]"', read("gui/window_character.gui"))

    def test_search_cannot_reveal_hidden_traits(self):
        body = blocks("common/customizable_localization/hearsay_trait_loc.txt")["HearsayTraitSearch"]
        for layer in LAYERS:
            self.assertIn(f"hearsay_trait_{layer}_trigger = yes", body)
        text = read(gen_traits.TYPES_FILE)
        search = gen_traits.extract_type(text, "window_character_filter")
        self.assertRegex(search, r'enabled = "\[Or3\( PatternItem\.IsSelected, Not\( PatternItem\.IsTrait \), .*HearsayTraitSearch')
        self.assertEqual(search.count("hearsay_trait_search_closed"), 1)
        self.assertEqual(search.count('text = "[PatternItem.GetType]"'), 9)
        self.assertIn("Localize('sexuality_filter')", gen_traits.extract_type(text, "filter_item"))

    def test_generated_files_are_current(self):
        types, _ = gen_traits.build_types()
        effect, custom, keys = gen_traits.build_rumors()
        for rel, text in (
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
