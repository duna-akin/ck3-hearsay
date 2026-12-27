"""Rules that replace true values printed by the game or another mod with what the player knows.

A value counts as printed when it stands alone in brackets: "[Character.GetProwess|0]". They are used on GUI files
(gui_patches.PATCHES) and on texts (gen_traits.build_masked_lines). tests/test_masks.py looks for values left over.
"""
import re

# A character in a text: "Character", "enemy", "ROOT.Char", "EventWindowData.GetPortraitCharacter('left_portrait')".
WHO = r"(?P<who>(?!GetPlayer\b)[A-Za-z_]\w*(?:\.\w+(?:\((?:[^()'\"\[\]]|'[^']*')*\))?)*?)"


def number(who: str, value: str) -> str:
    return f"FixedPointToInt( {who}.MakeScope.ScriptValue( '{value}' ) )"


def exact(who: str) -> str:
    """Their skills are known to the point."""
    return f"GreaterThanOrEqualTo_int32( {number(who, 'hearsay_state')}, '(int32)24' )"


def nature_known(who: str) -> str:
    """No trait of theirs is hidden any more."""
    return f"StringIsEmpty( {who}.Custom('HearsayNatureVeil') )"


def strength_known(who: str) -> str:
    return f"Not( StringIsEmpty( {who}.Custom('HearsayMilExactFlag') ) )"


def leaf(who: str, skill: str, kind: str) -> str:
    """The range as gen_loc.py writes it: kind V for the number, W for the tooltip."""
    return f"Localize( Concatenate( 'HSY_{kind}', IntToString( {number(who, 'hearsay_code_' + skill)} ) ) )"


def skill_text(who: str, skill: str) -> str:
    return f"[Select_CString( {exact(who)}, IntToString( {number(who, 'hearsay_skill_' + skill)} ), {leaf(who, skill, 'V')} )]"


def _either(known: str, call: str, otherwise: str) -> str:
    return f"[Select_CString( {known}, {call}, {otherwise} )]"


HIDDEN = "Localize( 'hearsay_breakdown_hidden' )"
UNKNOWN = "Localize( 'hearsay_mil_unknown' )"
# Breakdowns that name traits, and those that also give the exact skill.
OF_TRAITS = "GetDreadBreakdown|Get(?:Piety|Prestige|Influence)TooltipWithBalance|GetKnightEffectivenessBreakdown"
OF_SKILLS = r"GetCommanderAdvantageDesc|GetCommanderLeadingOwnAdvantageDesc\( GetPlayer \)|GetGovernorEfficiencyBreakdown"
OWNER = r"(?P<owner>\w+Window)\.(?P<call>GetMilitaryStrengthTooltip|GetCharacterMilitaryStrengthTooltip)\(\s*(?P<who>Character)\.Self\s*\)"


# What someone thinks of a third person, or the player of anyone: the engine writes plain trait names ("Sadistic: -10")
# into it, which no text key can replace. What others think of the player names the player's traits only.
OPINION_OF = (r"(?P<call>\w+(?:\.\w+)*\.GetOpinionBreakdownText)\(\s*(?P<who>(?!GetPlayer\b)\w+(?:\.\w+)*?)(?P<self>(?:\.Self)?)\s*\)")


def _character(who: str) -> str:
    return "CharacterListItem.GetCharacter" if who == "CharacterListItem" else who


RULES = [(re.compile(r"\[" + regex + r"(?:\|[^\[\]]*)?\]"), repl) for regex, repl in (
    (WHO + r"\.GetSkill\(\s*'(?P<skill>\w+)'\s*\)", lambda m: skill_text(m["who"], m["skill"])),
    (WHO + r"\.GetSkillWithLevel\(\s*'(?P<skill>\w+)'\s*\)", lambda m: _either(
        exact(m["who"]), f"{m['who']}.GetSkillWithLevel('{m['skill']}')", leaf(m["who"], m["skill"], "V"))),
    (WHO + r"\.GetProwess", lambda m: skill_text(m["who"], "prowess")),
    (WHO + r"\.GetProwessBreakdown", lambda m: _either(
        exact(m["who"]), f"{m['who']}.GetProwessBreakdown", leaf(m["who"], "prowess", "W"))),
    (WHO + r"\.GetCommanderAdvantage", lambda m: _either(
        exact(m["who"]), f"IntToString( {m['who']}.GetCommanderAdvantage )", UNKNOWN)),
    # Governor efficiency comes from skills; the engine picks its colour in one text that every window uses.
    (r"(?P<value>SelectLocalization\(\s*LessThanOrEqualTo_CFixedPoint\(\s*Character\.MakeScope(?:\(\))?"
     r"\.ScriptValue\(\s*'governor_efficiency_presented'[^\[\]|]*\))",
     lambda m: f"[SelectLocalization( {exact('Character')}, {m['value']}, 'hearsay_mil_unknown' )]"),
    # Strengths that Social Relations Expanded adds up itself.
    (r"(?P<value>Character\.MakeScope\.ScriptValue\(\s*'esr_dip_(?:rival|coalition_side)_strength_value'\s*\))", lambda m: _either(
        strength_known("Character"), f"IntToString( FixedPointToInt( {m['value']} ) )", UNKNOWN)),
    (OPINION_OF, lambda m: _either(nature_known(m["who"]), f"{m['call']}( {m['who']}{m['self']} )", HIDDEN)),
    (r"CharacterWindow\.GetCachedMilitaryStrengthText", lambda m: "[CharacterWindow.GetCharacter.Custom('HearsayMilStrength')]"),
    (WHO + r"(?<!Window)\.Get(?:Current|Max)?MilitaryStrength(?:Text|WithoutHires)?",
     lambda m: f"[{_character(m['who'])}.Custom('HearsayMilStrength')]"),
    (r"\w+Window\.GetMilitaryStrength\(\s*(?P<who>Character)\.Self\s*\)", lambda m: f"[{m['who']}.Custom('HearsayMilStrength')]"),
    (r"(?P<who>CharacterListItem)\.GetMilitaryStrengthTooltip", lambda m: _either(
        strength_known(_character(m["who"])), f"{m['who']}.GetMilitaryStrengthTooltip",
        f"{_character(m['who'])}.Custom('HearsayMilQuality')")),
    (OWNER, lambda m: _either(strength_known(m["who"]), f"{m['owner']}.{m['call']}( {m['who']}.Self )",
                              f"{m['who']}.Custom('HearsayMilQuality')")),
    (WHO + r"\.GetAIPersonality", lambda m: f"[{m['who']}.Custom('HearsayPersonalityLink')]"),
    (WHO + r"\.GetAIPersonalityNoTooltip", lambda m: f"[{m['who']}.Custom('HearsayPersonality')]"),
    (WHO + rf"\.(?P<call>{OF_TRAITS})", lambda m: _either(nature_known(m["who"]), f"{m['who']}.{m['call']}", HIDDEN)),
    # Their gold and what they earn stay known; only what it comes from is hidden.
    (WHO + r"\.(?P<call>GetGoldTooltipWithBalance|GetBalanceBreakdown)", lambda m: _either(
        nature_known(m["who"]), f"{m['who']}.{m['call']}", f"{m['who']}.Custom('HearsayGold')")),
    (WHO + rf"\.(?P<call>{OF_SKILLS})", lambda m: _either(exact(m["who"]), f"{m['who']}.{m['call']}", HIDDEN)),
)]


def mask(text: str) -> str:
    for regex, repl in RULES:
        text = regex.sub(repl, text)
    return text


# "Drunkard (sin): -10" in an opinion. Whoever the engine calls CHARACTER there, the trait is named only if they have it
# and the player knows it.
TRAIT_NAME = "TRAIT.GetName( CHARACTER.Self )"
TRAIT_SEEN = "GuiScope.SetRoot( CHARACTER.MakeScope ).AddScope( 'trait', TRAIT.MakeScope ).Custom('HearsayTraitSeen')"
# Lines that name a trait of a character: views on it in an opinion, and why someone may have no children.
TRAIT_LINES = re.compile(r"OPINION_REASON_\w*(?:VIEW_ON\w*TRAIT|VIRTUOUS_TRAIT|SINFUL_TRAIT)|BLOCKER_TRAIT_BLOCKING_CHILDREN")


def mask_trait(text: str) -> str:
    unnamed = "hearsay_trait_unnamed_is" if f" is [{TRAIT_NAME}" in text else "hearsay_trait_unnamed"
    return text.replace(
        f"[{TRAIT_NAME}|L]",
        f"[Select_CString( StringIsEmpty( {TRAIT_SEEN} ), Localize( '{unnamed}' ), {TRAIT_NAME} )|L]")


def build_lines(index: dict, done: set) -> dict[str, str]:
    """Every text of the playset that prints a true value, except those other generators write (`done`)."""
    out = {}
    for key, (text, _) in sorted(index.items()):
        new = mask_trait(text) if TRAIT_LINES.fullmatch(key) else mask(text)
        if new != text and key not in done:
            out[key] = new
    return out
