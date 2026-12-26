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
