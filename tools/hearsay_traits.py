"""What people say about each personality trait. The rumor that completes a reliable account picks one
of the subject's own traits and hints at it, never naming it."""

_S = "[ROOT.Char.GetSheHe]"
_SU = "[ROOT.Char.GetSheHe|U]"
_H = "[ROOT.Char.GetHerHis]"
_HU = "[ROOT.Char.GetHerHis|U]"
_M = "[ROOT.Char.GetHerHim]"

RUMORS = {
    "lustful": f"There is laughter about whose chamber door creaks at night, and how often it is {_H} own.",
    "chaste": f"Many have tried to turn {_H} head, it is said, and all of them slept alone.",
    "gluttonous": f"The kitchens at {_H} court are said to work through the night, and mostly for one table.",
    "temperate": f"At feasts {_S} is said to nurse a single cup until the candles are out.",
    "greedy": f"{_SU} is said to know the weight of every coin that leaves {_H} hand, and to grieve for each.",
    "generous": f"Beggars are said to know the way to {_H} gate, for no one leaves it with empty hands.",
    "lazy": f"Petitioners are told to come back tomorrow. It is said they have been told so all year.",
    "diligent": f"The lamp in {_H} study is said to be the last put out and the first one lit.",
    "wrathful": f"Servants are said to listen at the door before entering, to hear what is being broken.",
    "calm": f"A messenger once brought {_M} terrible news, they say, and {_S} thanked him and finished the meal.",
    "patient": f"{_SU} is said to have waited ten years to settle a small matter, and to have settled it well.",
    "impatient": f"It is said no envoy has ever finished a speech in {_H} hall.",
    "arrogant": f"Those who flatter {_M} are said to do well, though {_S} only calls it honesty.",
    "humble": f"A guest once took {_M} for a servant, they say, and was brought wine without a word.",
    "deceitful": f"Two men swear {_S} promised each of them the same thing. Both still believe it.",
    "honest": f"Ask {_M} a question, people warn, only if the answer can be borne.",
    "craven": f"When the hunting horns sound, {_S} is said to remember some urgent letter.",
    "brave": f"Old soldiers say {_S} walks toward the noise when others look for the door.",
    "shy": f"{_SU} is said to know every quiet stair in the castle, and to use them when guests arrive.",
    "gregarious": f"Strangers sit down at {_H} table, they say, and get up as old friends.",
    "ambitious": f"{_SU} is said to keep a map with no borders drawn on it, only plans.",
    "content": f"Asked what more {_S} wanted, they say, {_S} looked about and could not think of anything.",
    "arbitrary": f"Two thieves came before {_M} on one morning, it is said. One was hanged and one was hired.",
    "just": f"Even those who lost their case are said to leave {_H} court without complaint.",
    "cynical": f"{_SU} is said to count the rafters during prayers.",
    "zealous": f"The stones before {_H} place of prayer are said to be worn smooth by one pair of knees.",
    "paranoid": f"The locks in {_H} chambers are said to be changed each month, and the locksmith too.",
    "trusting": f"{_SU} is said to have lent a horse to a man who had stolen the last one.",
    "compassionate": f"{_SU} is said to have sat all night beside a dying groom whose name few others knew.",
    "callous": f"They say a village sent word that it was starving, and {_S} asked only about the rents.",
    "sadistic": f"The dungeon is said to be the one part of the castle {_S} visits for pleasure.",
    "stubborn": f"{_HU} council is said to have given up arguing years ago. The river moved first.",
    "fickle": f"Orders from {_H} hall are said to be best left a day, in case new ones follow.",
    "eccentric": f"{_SU} is said to hold long talks with someone in the garden. No one else has met them.",
    "vengeful": f"They say {_S} keeps a list, and that the names on it are only ever crossed out once.",
    "forgiving": f"A man who once betrayed {_M} is said to dine at {_H} table still.",
}

# --- What tells of each trait (gen_layers.py writes the triggers) ---
# Whatever is in no list needs talk of them (certainty 2), so that a trait added by a mod is never plain by mistake.


def _levels(name: str, *levels) -> list[str]:
    return [f"{name}_{n}" for n in levels]


# Plain for whoever has met them, else a matter of talk (certainty 2).
BODY = [
    *_levels("beauty_bad", 1, 2), *_levels("beauty_good", 1, 2),
    *_levels("physique_bad", 1, 2, 3), *_levels("physique_good", 1, 2, 3), "strong", "weak", "spindly",
    "hunchbacked", "clubfooted", "clubfooted_timur", "scaly", "albino", "lisping", "stuttering",
    *_levels("wounded", 1, 2, 3), "maimed", "scarred", "one_eyed", "clouded_eyes",
    "infirm", "incapable", "pregnant", "beardless_eunuch",
    "great_pox", "smallpox", "measles", "bubonic_plague", "ergotism",
    "hmr_bad_teeth", "hmr_jaundice", "hmr_scrofula", "hmr_goitre", "hmr_palsy", "hmr_dropsy", "hmr_canker_face",
]

# So striking that it is told of them everywhere: a faint rumor tells it to those who never met them.
STRIKING = [
    "giant", "dwarf", "leper", "blind", "one_legged", "disfigured", "beauty_bad_3", "beauty_good_3", "eoe_beauty_good_4",
]

# How they act before others, with the category childhood: known by reputation (certainty 2.5). Every other personality trait,
# also one that a mod adds, is part of the nature. Opposites belong together, or the lack of one would hint at the other.
MANNER = [
    "gluttonous", "temperate", "greedy", "generous", "lazy", "diligent", "wrathful", "calm", "patient", "impatient",
    "arrogant", "humble", "craven", "brave", "shy", "gregarious", "arbitrary", "just", "stubborn", "fickle", "eccentric",
]

# Who they are, besides the rest of the category personality: needs a reliable account.
NATURE = [
    "depressed_1", "depressed_genetic", "lunatic_1", "lunatic_genetic", "possessed_1", "possessed_genetic",
    "impotent", "infertile", "fecund",
    # Secrets that a mod marks with a trait.
    *(f"ansf_secret_{s}" for s in ("witch", "deviant", "cannibal", "sodomite", "incestuous")),
]

# What the whole world talks about: great deeds, high office, birth and open scandal. A faint rumor tells it.
RENOWN = [
    # deeds
    "crusader_king", "faith_warrior", "legend", "viking", "conqueror", "rd_gpt_conqueror", "greatest_of_khans", "paragon",
    "despoiler_of_byzantium", "campeador", "restitutor_orbis", "legendary_knight", "berserker", "shieldmaiden",
    "iauh_warlord_trait", "iauh_restorer", "peasant_leader", "populist_leader", "adventurer", "varangian",
    # holiness
    "saint", "savior", "saoshyant", "divine_blood", "chakravarti", "reincarnation", "blood_of_prophet", "sayyid",
    "heresiarch", "excommunicated", "hamimist_prophet", "kaduist_prophet", "ME_ismaili_mahdi", "ME_zakarawayhist_mahdi",
    "ME_jayshanist_mahdi", "me_twelver_mahdi",
    # office and standing
    "cleric", "devoted", "order_member", "augustus", "former_emperor", "eunuch_1", "governor", "concubine", "concubine_elevated",
    "sotc_cardinal", "sotc_cardinal_bishop", "sotc_inquisitor", "sotc_grand_inquisitor",
    "tao_sebastokrator", "tao_kaisar", "tao_panhypersebastos", "tao_protosebastos", "tao_sebastos", "tao_nobelissimos",
    "tao_kouropalates",
    # birth
    "born_in_the_purple", "true_heir_of_genghis", "bastard", "legitimized_bastard", "bastard_founder", "disputed_heritage",
    "disinherited",
    # scandal
    "murderer", *_levels("kinslayer", 1, 2, 3), "adulterer", "fornicator", "incestuous", "sodomite", "deviant",
    "cannibal", "witch", "denounced", "oathbreaker", "decadent",
]
