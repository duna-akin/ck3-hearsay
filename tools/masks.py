"""Rules that replace true values printed by the game or another mod with what the player knows.

A value counts as printed when it stands alone in brackets: "[Character.GetProwess|0]". They are used on GUI files
(gui_patches.PATCHES) and on texts (build_lines). tests/test_masks.py looks for values left over.
"""
import re

from hearsay_ranges import KNOWN, RELIABLE

# A character in a text: "Character", "enemy", "ROOT.Char", "EventWindowData.GetPortraitCharacter('left_portrait')".
WHO = r"(?P<who>(?!GetPlayer\b)[A-Za-z_]\w*(?:\.\w+(?:\((?:[^()'\"\[\]]|'[^']*')*\))?)*?)"


def number(who: str, value: str) -> str:
    return f"FixedPointToInt( {who}.MakeScope.ScriptValue( '{value}' ) )"


def exact(who: str) -> str:
    """Their skills are known to the point."""
    return f"GreaterThanOrEqualTo_int32( {number(who, 'hearsay_state')}, '(int32){KNOWN}' )"


def well_known(who: str) -> str:
    """At least a Reliable account of them, as of all who serve the player."""
    return f"GreaterThanOrEqualTo_int32( {number(who, 'hearsay_state')}, '(int32){RELIABLE}' )"


def advantage_known(who: str) -> str:
    return f"Not( StringIsEmpty( {who}.Custom('HearsayAdvantageFlag') ) )"


def nature_known(who: str) -> str:
    """No trait of theirs is hidden any more."""
    return f"StringIsEmpty( {who}.Custom('HearsayNatureVeil') )"


def opinion_known(who: str) -> str:
    """What they think of the player: known of whoever is Rumored, and to a player whose fame has reached them."""
    return f"StringIsEmpty( {who}.Custom('HearsayOpinionVeil') )"


def regard_known(who: str) -> str:
    """The player has heard enough of them to think something of them."""
    return f"StringIsEmpty( {who}.Custom('HearsayRegardVeil') )"


def strength_known(who: str) -> str:
    """Custom loc, not ScriptValue: in game the GUI ScriptValue read 4 for unknown rulers."""
    return f"Not( StringIsEmpty( {who}.Custom('HearsayMilExactFlag') ) )"


def leaf(who: str, skill: str, kind: str) -> str:
    """The range as gen_loc.py writes it: kind V for the number, W for the tooltip."""
    return f"Localize( Concatenate( 'HSY_{kind}', IntToString( {number(who, 'hearsay_code_' + skill)} ) ) )"


def skill_text(who: str, skill: str) -> str:
    return f"[Select_CString( {exact(who)}, IntToString( {number(who, 'hearsay_skill_' + skill)} ), {leaf(who, skill, 'V')} )]"


def either(known: str, call: str, otherwise: str) -> str:
    return f"[Select_CString( {known}, {call}, {otherwise} )]"


def wealth_known(who: str) -> str:
    return f"Not( StringIsEmpty( {who}.Custom('HearsayWealthExactFlag') ) )"


# Items of windows and the player's own top bar have getters of the same names.
PERSON = r"(?!(?!CharacterItem\.)\w+Item\.|InGameTopbar\.)" + WHO
DOMICILE = r"(?P<who>(?!GetPlayer\b)(?:\w+\.)*?(?:Get)?Domicile)"
AMOUNTS = {
    "GetGold": "HearsayGoldAmount",
    "GetTreasury": "HearsayTreasuryAmount",
    "GetCurrency('barter_goods')": "HearsayBarterAmount",
    "GetBalance": "HearsayGoldMonth",
    "GetTreasuryBalance": "HearsayTreasuryMonth",
    "GetHerdAndRaisedHorde": "HearsayHordeAmount",
}


def _owner(who: str) -> str:
    """Whose domicile it is."""
    return who.removesuffix(".GetDomicile") if who.endswith(".GetDomicile") else f"{who}.GetOwner"


# Script values that tell how much of a sum someone can pay ("40/100"), so what they have, and the custom loc that is empty
# unless the player knows it. Where the text gives no character of the value, the payer is the recipient.
PAID = {
    "current_situation_gold_ransom": "HearsayRansomExactFlag",
    "unop_current_situation_gold_increased_ransom": "HearsayRansomExactFlag",
    "better_outliner_total_current_ransom_value": "HearsayRansomsExactFlag",
    "golden_obligation_value_check_current_situation": "HearsayWealthExactFlag",
    "demand_payment_current_gold_value": "HearsayWealthExactFlag",
    "demand_payment_gold_to_pay": "HearsayWealthExactFlag",
    "hth_gold_amount": "HearsayWealthExactFlag",
}


def _paid(m) -> str:
    who = re.search(r"([\w.]+)\.MakeScope", m["value"])
    return either(f"Not( StringIsEmpty( {who[1] if who else 'recipient'}.Custom('{PAID[m['name']]}') ) )",
                   f"IntToString( FixedPointToInt( {m['value']} ) )", UNKNOWN)


def _wealth_tip(m, custom: str) -> str:
    who = _owner(m["who"]) if m["who"].endswith("Domicile") else m["who"]
    return either(wealth_known(who), f"{m['who']}.{m['call']}", f"{who}.Custom('{custom}')")


def _sign(m) -> str:
    """Unless their wealth is exact, treat the amount as positive: the text itself tells of debt."""
    who = _owner(m["who"]) if m["who"].endswith("Domicile") else _character(m["who"])
    if m["sign"] == "GreaterThanOrEqualTo":
        return f"Or( {m[0]}, StringIsEmpty( {who}.Custom('HearsayWealthExactFlag') ) )"
    return f"And( {m[0]}, {wealth_known(who)} )"


HIDDEN = "Localize( 'hearsay_breakdown_hidden' )"
HIDDEN_SKILLS = "Localize( 'hearsay_breakdown_skills' )"
UNKNOWN = "Localize( 'hearsay_mil_unknown' )"
# Breakdowns that name traits, and those that also give the exact skill.
OF_TRAITS = "GetDreadBreakdown|Get(?:Piety|Prestige|Influence)TooltipWithBalance|GetKnightEffectivenessBreakdown"
OF_SKILLS = r"GetCommanderAdvantageDesc|GetCommanderLeadingOwnAdvantageDesc\( GetPlayer \)|GetGovernorEfficiencyBreakdown"
OWNER = r"(?P<owner>\w+Window)\.(?P<call>GetMilitaryStrengthTooltip|GetCharacterMilitaryStrengthTooltip)\(\s*(?P<who>Character)\.Self\s*\)"


# What someone thinks of a third person, or the player of anyone: the engine writes plain trait names ("Sadistic: -10")
# into it, which no text key can replace. What others think of the player names the player's traits only.
OPINION_OF = (r"(?P<call>\w+(?:\.\w+)*\.GetOpinionBreakdownText)\(\s*(?P<who>(?!GetPlayer\b)\w+(?:\.\w+)*?)(?P<self>(?:\.Self)?)\s*\)")


# Those who think something of the player. `recipient` and ROOT.Char are the player's own vassals, priest and physician there.
THINKER = r"(?!recipient\b|ROOT\.Char\b)" + WHO
OF_US = r"\(\s*GetPlayer\s*\)"


def _tint(known: str, opinion: str) -> str:
    """The color of an opinion, or that of none."""
    return f"GetOpinionTint( Select_int32( {known}, {opinion}, '(int32)0' ) )"


# Without a color of its own: the color of the opinion lies on it.
NO_OPINION = "hearsay_opinion_unknown"


def _opinion_of_us(m) -> str:
    if m["who"] == "Character":  # a text of its own keeps the sign
        return f"[SelectLocalization( {opinion_known('Character')}, 'hearsay_opinion_of_us', '{NO_OPINION}' )]"
    return either(opinion_known(m["who"]), f"IntToString( {m['who']}.GetOpinionOf( GetPlayer ) )", UNKNOWN)


# Lines of offers and schemes that print an opinion as $VALUE$: whose, and what the player must know for it.
OFFERS = {
    **{key: ("CHARACTER", opinion_known) for key in (
        "AI_OPINION_REASON", "AI_OPINION_REASON_ACTOR", "AI_OPINION_REASON_LIEGE", "AI_OPINION_REASON_SPOUSE", "AI_SPOUSE_OPINION")},
    "AI_SIMPLE_OPINION_REASON": ("recipient", opinion_known),
    "MIGRATION_INTERACTION_OPINION_ACCEPTANCE": ("recipient", opinion_known),
    "ACTIVITY_GUEST_OPINION_REASON": ("ROOT.Char", opinion_known),
    "SCHEME_BEFRIEND_THEIR_OPINION": ("target", opinion_known),
    "SCHEME_MY_OPINION_OF_TARGET": ("target", regard_known),
}


def mask_offer(key: str, text: str) -> str:
    """The number only: the total stays, so that marriages can still be planned."""
    who, known = OFFERS[key]
    return re.sub(r"\$VALUE\|([^$]+)\$", lambda m: either(known(who), f"'$VALUE|{m[1]}q$'", UNKNOWN), text)


def _known_tip(m, who: str) -> str:
    return f'{m["before"]}{m["tab"]}tooltip_visible = "[{nature_known(who)}]"\n{m["tab"]}'


def _character(who: str) -> str:
    return f"{who}.GetCharacter" if who in ("CharacterListItem", "CharacterItem") else who


RULES = [(re.compile(r"\[" + regex + r"(?:\|[^\[\]]*)?\]"), repl) for regex, repl in (
    (WHO + r"\.GetSkill\(\s*'(?P<skill>\w+)'\s*\)", lambda m: skill_text(m["who"], m["skill"])),
    (WHO + r"\.GetSkillWithLevel\(\s*'(?P<skill>\w+)'\s*\)", lambda m: either(
        exact(m["who"]), f"{m['who']}.GetSkillWithLevel('{m['skill']}')", leaf(m["who"], m["skill"], "V"))),
    (WHO + r"\.GetProwess", lambda m: skill_text(m["who"], "prowess")),
    (WHO + r"\.GetProwessBreakdown", lambda m: either(
        exact(m["who"]), f"{m['who']}.GetProwessBreakdown", leaf(m["who"], "prowess", "W"))),
    (WHO + r"\.GetCommanderAdvantage", lambda m: either(
        advantage_known(m["who"]), f"IntToString( {m['who']}.GetCommanderAdvantage )", UNKNOWN)),
    # Governor efficiency comes from skills; the engine picks its colour in one text that every window uses.
    (r"(?P<value>SelectLocalization\(\s*LessThanOrEqualTo_CFixedPoint\(\s*Character\.MakeScope(?:\(\))?"
     r"\.ScriptValue\(\s*'governor_efficiency_presented'[^\[\]|]*\))",
     lambda m: f"[SelectLocalization( {well_known('Character')}, {m['value']}, 'hearsay_mil_unknown' )]"),
    # Strengths that Social Relations Expanded adds up itself.
    (r"(?P<value>Character\.MakeScope\.ScriptValue\(\s*'esr_dip_(?:rival|coalition_side)_strength_value'\s*\))", lambda m: either(
        strength_known("Character"), f"IntToString( FixedPointToInt( {m['value']} ) )", UNKNOWN)),
    (OPINION_OF, lambda m: either(nature_known(m["who"]), f"{m['call']}( {m['who']}{m['self']} )", HIDDEN)),
    (THINKER + r"\.GetOpinionOf" + OF_US, _opinion_of_us),
    (THINKER + r"\.GetOpinionBreakdownText" + OF_US, lambda m: either(
        opinion_known(m["who"]), f"{m['who']}.GetOpinionBreakdownText( GetPlayer )", "Localize( 'hearsay_opinion_hidden' )")),
    (r"GetPlayer\.GetOpinionOf\(\s*(?P<who>Character)\.Self\s*\)", lambda m:
     f"[SelectLocalization( {regard_known('Character')}, 'hearsay_opinion_of_them', '{NO_OPINION}' )]"),
    (r"CharacterWindow\.GetCachedMilitaryStrengthText", lambda m: "[CharacterWindow.GetCharacter.Custom('HearsayMilStrength')]"),
    (WHO + r"(?<!Window)\.Get(?:Current|Max)?MilitaryStrength(?:Text|WithoutHires)?",
     lambda m: f"[{_character(m['who'])}.Custom('HearsayMilStrength')]"),
    (r"\w+Window\.GetMilitaryStrength\(\s*(?P<who>Character)\.Self\s*\)", lambda m: f"[{m['who']}.Custom('HearsayMilStrength')]"),
    (r"(?P<who>CharacterListItem)\.GetMilitaryStrengthTooltip", lambda m: either(
        strength_known(_character(m["who"])), f"{m['who']}.GetMilitaryStrengthTooltip",
        f"{_character(m['who'])}.Custom('HearsayMilQuality')")),
    (OWNER, lambda m: either(strength_known(m["who"]), f"{m['owner']}.{m['call']}( {m['who']}.Self )",
                              f"{m['who']}.Custom('HearsayMilQuality')")),
    (WHO + r"\.GetAIPersonality", lambda m: f"[{m['who']}.Custom('HearsayPersonalityLink')]"),
    (WHO + r"\.GetAIPersonalityNoTooltip", lambda m: f"[{m['who']}.Custom('HearsayPersonality')]"),
    (WHO + rf"\.(?P<call>{OF_TRAITS})", lambda m: either(nature_known(m["who"]), f"{m['who']}.{m['call']}", HIDDEN)),
    # What their gold comes from names traits, so both must be known.
    (PERSON + r"\.(?P<call>GetGoldTooltipWithBalance|GetBalanceBreakdown)", lambda m: either(
        f"And( {wealth_known(m['who'])}, {nature_known(m['who'])} )", f"{m['who']}.{m['call']}", f"{m['who']}.Custom('HearsayGold')")),
    (PERSON + r"\.(?P<call>GetTreasuryTooltipWithBalance)", lambda m: _wealth_tip(m, "HearsayTreasury")),
    (PERSON + r"\.(?P<call>GetBarterGoodsTooltipWithBalance)", lambda m: _wealth_tip(m, "HearsayBarter")),
    (DOMICILE + r"\.(?P<call>GetHerdBreakdown|GetHerdResourceTooltip)", lambda m: _wealth_tip(m, "HearsayHerd")),
    (DOMICILE + r"\.(?P<call>GetGoldResourceTooltip)", lambda m: _wealth_tip(m, "HearsayGold")),
    (PERSON + r"\.(?P<call>" + "|".join(map(re.escape, AMOUNTS)) + ")",
     lambda m: f"[{_character(m['who'])}.Custom('{AMOUNTS[m['call']]}')]"),
    (r"(?P<value>[^\[\]|]*\.ScriptValue\(\s*'(?P<name>" + "|".join(PAID) + r")'\s*\))", _paid),
    (DOMICILE + r"\.GetHerd", lambda m: f"[{_owner(m['who'])}.Custom('HearsayHerdAmount')]"),
    # Aptitude for an office: the word, and the effects of whoever is picked, as their size tells the same.
    (r"(?P<call>(?:\w+\.)+Get(?:AptitudeTextFor|TaxCollectorAptitudeTextFor|DiarchAptitudeText)\(\s*(?P<who>\w+(?:\.\w+)*?)\.Self\s*\))",
     lambda m: either(nature_known(m["who"]), m["call"], UNKNOWN)),
    (r"CourtPosition\.GetAptitudeText", lambda m: either(
        nature_known("CourtPosition.GetEmployee"), "CourtPosition.GetAptitudeText", UNKNOWN).replace("]", "|V]")),
    (r"CharacterListItem\.GetText\( 'aptitude_label' \)", lambda m: either(
        nature_known("CharacterListItem.GetCharacter"), "CharacterListItem.GetText( 'aptitude_label' )", UNKNOWN)),
    (r"AppointCourtPositionView\.GetLiegeModifierForSelectedEmployee", lambda m: either(
        nature_known("Character"), "AppointCourtPositionView.GetLiegeModifierForSelectedEmployee", "Localize( 'hearsay_aptitude_unknown' )")),
    (r"AppointCourtPositionView\.GetLiegeCourtModifierForPositionType\( AppointCourtPositionView\.GetSelectedCharacter\.Self \)", lambda m: either(
        nature_known("AppointCourtPositionView.GetSelectedCharacter"), m[0].strip("[]"), UNKNOWN)),
    (WHO + rf"\.(?P<call>{OF_SKILLS})", lambda m: either(exact(m["who"]), f"{m['who']}.{m['call']}", HIDDEN_SKILLS)),
)] + [
    # The color of an opinion, also inside other calls.
    (re.compile(r"(?<![\w.])" + THINKER + r"\.GetOpinionOfTint" + OF_US),
     lambda m: _tint(opinion_known(m["who"]), f"{m['who']}.GetOpinionOf( GetPlayer )")),
    (re.compile(r"(?<![\w.])GetPlayer\.GetOpinionOfTint\(\s*(?P<who>Character)\.Self\s*\)"),
     lambda m: _tint(regard_known("Character"), "GetPlayer.GetOpinionOf( Character.Self )")),
    (re.compile(r'(?<=tooltip = ")\[SkillItem\.GetSkillBreakdownTooltip\](?=")'), "SKILL_ITEM_TOOLTIP"),
    # A row that only names the personality.
    (re.compile(r"""(?<=raw_text = ")\[Character\.Custom\('HearsayPersonalityLink'\)\](?=")"""), lambda m:
     either(nature_known("Character"), "Character.GetAIPersonality", "Character.Custom('HearsayPersonality')")),
    # The points behind an aptitude: a tooltip widget, switched off where it hangs.
    (re.compile(r"""^(?![^\n]*tooltip_visible)(?P<before>[^\n]*\n)(?P<tab>[ \t]*)(?=tooltipwidget = \{\s*\w+ = \{\s*(?:blockoverride "breakdown_datacontext"\s*\{\s*)?"""
                r"""datacontext = "\[(?:AppointCourtPositionView\.GetAptitudeTooltip|(?P<post>CourtPosition)\.GetAptitudeTooltip|DiarchyWindow\.GetDiarchAptitudeTooltip)\b)""", re.M),
     lambda m: _known_tip(m, "CourtPosition.GetEmployee" if m["post"] else "Character")),
    (re.compile(r"(?P<before>GetTaxCollectorAptitudeTooltipFor\((?:(?!tooltip_visible)[^{}])*\n)(?P<tab>[ \t]*)(?=tooltipwidget = \{)"),
     lambda m: _known_tip(m, "Character")),
    # The sign of their gold decides which of two texts is shown, or how pale it is.
    (re.compile(r"(?<![\w.])(?P<sign>GreaterThanOrEqualTo|LessThan|EqualTo)_CFixedPoint\(\s*" + PERSON
                + r"\.(?:GetGold|GetTreasury|GetBalance|GetGoldResource|GetHerdResource),\s*'\(CFixedPoint\)0'\s*\)"
                  r"(?!, (?:Not\( )?StringIsEmpty)"), _sign),
    (re.compile(r'(?<=text = ")DOMICILE_RESOURCE_(?:GOLD|HERD)_BALANCE(?=")'), lambda m:
     f"[SelectLocalization( {wealth_known('Domicile.GetOwner')}, '{m[0]}', 'hearsay_mil_unknown' )]"),
    (re.compile(r'(name = "religious_head_info"\s*\n\s*visible = "\[)Character\.IsReligiousHead(?=\]")'),
     lambda m: f"{m[1]}And( Character.IsReligiousHead, {wealth_known('Character')} )"),
    # A word or a range is wider than most amounts.
    (re.compile(r'(name = "total_(?:gold|herd|barter_goods)"[^{}]*fontsize_min = )12\b'), r"\g<1>10"),
    (re.compile(r"""max_width = 50(\s*\n\s*)(?=text = "\[Character\.Custom\('HearsayTreasuryAmount'\)\]")"""),
     r"max_width = 50\g<1>fontsize_min = 10\g<1>"),
]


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
        new = mask_trait(text) if TRAIT_LINES.fullmatch(key) else mask_offer(key, text) if key in OFFERS else mask(text)
        if new != text and key not in done:
            out[key] = new
    return out
