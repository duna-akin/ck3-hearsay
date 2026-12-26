"""Anchored patches that turn winning GUI files into Hearsay's copies.

Each patch is (regex, expected_count, replacement). The replacement is a re.sub template
(\\g<0>, \\1 ...). A regex that matches a different number of times than expected raises
AnchorError naming the file and the anchor, and nothing is written.
"""
import pathlib
import re


class AnchorError(Exception):
    pass


def lvl(char: str) -> str:
    """GUI expression: the player knows this character's military exactly."""
    # Custom loc, not ScriptValue: in game the GUI ScriptValue read 4 for unknown rulers.
    return f"Not( StringIsEmpty( {char}.Custom('HearsayMilExactFlag') ) )"


def side_exact(war: str, side: str) -> str:
    return (f"GreaterThanOrEqualTo_int32( FixedPointToInt( {war}.MakeScope.ScriptValue( 'hearsay_mil_{side}_exact' ) ), "
            "'(int32)1' )")


def side_range(war: str, side: str) -> str:
    return f"{war}.Custom('HearsayMil{side.capitalize()}')"


def estimate_text(visible: str, text: str, tooltip: str = "", margin_left: int = 0) -> str:
    """A text widget shown instead of an exact soldier box when the player only has an estimate."""
    tip = f'\n\ttooltip = "[{tooltip}]"' if tooltip else ""
    margin = f"\tmargin_left = {margin_left}\n" if margin_left else ""
    return (
        "text_single = {\n" + margin +
        f'\tvisible = "[{visible}]"\n'
        f'\ttext = "[{text}]"{tip}\n'
        '\tdefault_format = "#high"\n'
        "\talign = center|nobaseline\n"
        "\tlayoutpolicy_vertical = expanding\n"
        "}\n"
    )


def guard_box(datacontext_regex: str, visible: str, sibling: str) -> tuple[str, int, str]:
    """Hide an hbox_soldiers_and_quality_small (found by its first datacontext) unless exact,
    with a sibling estimate widget placed before it."""
    regex = r"(hbox_soldiers_and_quality_small = \{)(\s*\n\s*datacontext = \"\[" + datacontext_regex + r"\]\")"
    repl = sibling.replace("\\", "\\\\") + r'\1' + f'\n\tvisible = "[{visible}]"'.replace("\\", "\\\\") + r"\2"
    return regex, 1, repl


def add_visible(anchor_regex: str, visible: str, count: int = 1) -> tuple[str, int, str]:
    return anchor_regex, count, r"\g<0>" + f'\n\tvisible = "[{visible}]"'.replace("\\", "\\\\")


# --- expressions ---
CW = "CharacterWindow.GetCharacter"
DEF = "DeclareWarInteractionWindow.GetDefenderCharacter.GetCharacter"
TOP = "DeclareWarInteractionWindow.GetDefenderTopLiegeCharacter.GetCharacter"
ATT = "DeclareWarInteractionWindow.GetAttackerCharacter.GetCharacter"
MIGHT_JOIN = "DeclareWarInteractionWindow.DefenderTopLiegeMightJoinLater"
# Defender and (if any) top liege known exactly, decided in custom loc: GUI And/Or do not
# short-circuit, and touching a missing top liege made the whole condition fail (shown by default).
DW_EXACT = f"Not( StringIsEmpty( {DEF}.Custom('HearsayMilDwExactFlag') ) )"
WO = "WarOverviewWindow.GetWar"
LEFT_IS_ATT = "WarOverviewWindow.IsLeftSideAttacker"
LEFT_EXACT = (f"Or( And( {LEFT_IS_ATT}, {side_exact(WO, 'attackers')} ), "
              f"And( Not( {LEFT_IS_ATT} ), {side_exact(WO, 'defenders')} ) )")
RIGHT_EXACT = (f"Or( And( {LEFT_IS_ATT}, {side_exact(WO, 'defenders')} ), "
               f"And( Not( {LEFT_IS_ATT} ), {side_exact(WO, 'attackers')} ) )")
LEFT_RANGE = f"Select_CString( {LEFT_IS_ATT}, {side_range(WO, 'attackers')}, {side_range(WO, 'defenders')} )"
RIGHT_RANGE = f"Select_CString( {LEFT_IS_ATT}, {side_range(WO, 'defenders')}, {side_range(WO, 'attackers')} )"
WP = "WarParticipantItem.GetCharacter"
WD = "WarDeclaredOverviewWindow.GetWar"
COMPARE = f"Select_CString( {DW_EXACT}, DeclareWarInteractionWindow.GetMilitaryStrength, {DEF}.Custom('HearsayMilIntelLine') )"
# Defender box content for an estimate, styled like hbox_soldiers_and_quality_small (our side).
DW_ESTIMATE = (
    'hbox = {\n\tname = "hearsay_enemy_estimate"\n'
    f'\tvisible = "[Not( {lvl(DEF)} )]"\n'
    f'\ttooltip = "[{DEF}.Custom(\'HearsayMilQuality\')]"\n'
    '\tspacing = 3\n\tlayoutpolicy_vertical = expanding\n'
    '\ticon = {\n\t\ttexture = "gfx/interface/icons/icon_soldier.dds"\n\t\tsize = { 30 30 }\n\t}\n'
    f'\ttext_single = {{\n\t\ttext = "[{DEF}.Custom(\'HearsayMilStrength\')]"\n'
    '\t\tdefault_format = "#high"\n\t\talign = left|nobaseline\n\t\tusing = Font_Size_Medium\n\t}\n'
    '\texpand = {}\n}\n'
)
# Keeps the gap of the hidden balance icon so the two boxes stay apart.
DW_SPACER = (
    'widget = {\n\tname = "hearsay_balance_spacer"\n'
    f'\tvisible = "[Not( {DW_EXACT} )]"\n\tsize = {{ 60 60 }}\n}}\n'
)

# The strength cell is 72 wide. An estimate gets a 20px icon and a text that shrinks to fit;
# exact numbers keep the vanilla 30px icon and text.
CW_EXACT = lvl(CW)
CW_ESTIMATE_ICON = (
    'icon = {\n\tname = "icon_combat_strength_estimate"\n'
    f'\tvisible = "[Not( {CW_EXACT} )]"\n'
    '\tsize = { 20 20 }\n\ttexture = "gfx/interface/icons/icon_soldier.dds"\n}\n'
)
CW_ESTIMATE_TEXT = (
    'text_single = {\n\tname = "military_total_strength_estimate"\n'
    f'\tvisible = "[Not( {CW_EXACT} )]"\n'
    f'\ttext = "[{CW}.Custom(\'HearsayMilStrength\')]"\n'
    '\tdefault_format = "#high"\n\talign = center|nobaseline\n'
    '\tfontsize_min = 10\n\tmax_width = 49\n}\n'
)

CHARACTER_WINDOW = [
    (r'name = "icon_combat_strength"', 1,
     'name = "icon_combat_strength"\n' + f'\tvisible = "[{CW_EXACT}]"'.replace("\\", "\\\\")),
    (r'(text_single = \{)(\s*\n\s*name = "military_total_strength")', 1,
     lambda m: CW_ESTIMATE_ICON + CW_ESTIMATE_TEXT + m.group(1) + f'\n\tvisible = "[{CW_EXACT}]"' + m.group(2)),
    (r'text = "\[CharacterWindow\.GetCachedMilitaryStrengthText\]"', 1,
     f'text = "[{CW}.Custom(\'HearsayMilStrength\')]"'),
    (r'visible = "\[NotEqualTo_int32\(CharacterWindow\.GetMaxSoldiers, \'\(int32\)0\'\)\]"', 1,
     f'visible = "[And( NotEqualTo_int32(CharacterWindow.GetMaxSoldiers, \'(int32)0\'), {lvl(CW)} )]"'),
]

# The expanded trait list also prints each trait's name under its icon.
_VEIL = "GuiScope.SetRoot( Character.MakeScope ).AddScope( 'trait', Trait.MakeScope ).Custom('HearsayTraitVeil')"
TRAIT_NAMES = [
    (r'text = "\[Trait\.GetNameNoTooltip\(Character\.Self\)\]"', 2,
     f"text = \"[Select_CString( StringIsEmpty( {_VEIL} ), Trait.GetNameNoTooltip(Character.Self), "
     "Localize('hearsay_trait_unknown_name') )]\""),
]

PATCHES = {
    # our path: (base mod hint for humans, patches)
    "gui/window_character.gui": CHARACTER_WINDOW + TRAIT_NAMES,
    "gui/more_family_relations_window_character.gui": CHARACTER_WINDOW,
    "gui/shared/lists.gui": [
        (r'text = "\[Character\.GetCurrentMilitaryStrength\]"(\s*\n\s*)tooltip = "\[CharacterListItem\.GetMilitaryStrengthTooltip\]"', 1,
         "text = \"[Character.Custom('HearsayMilStrength')]\"\\1tooltip = \"[Select_CString( "
         + lvl("Character") + ", CharacterListItem.GetMilitaryStrengthTooltip, Character.Custom('HearsayMilQuality') )]\""),
    ],
    "gui/interaction_declare_war.gui": [
        guard_box(r"DeclareWarInteractionWindow\.GetDefenderCharacter", lvl(DEF), DW_ESTIMATE),
        (r'frame = "\[GuiMilitaryStrength\.GetFrame\]"\s*\n\s*\}', 1, lambda m: m.group(0) + "\n" + DW_SPACER),
        guard_box(r"DeclareWarInteractionWindow\.GetDefenderTopLiegeCharacter", f"Or( Not( {MIGHT_JOIN} ), {lvl(TOP)} )",
                  estimate_text(f"And( {MIGHT_JOIN}, Not( {lvl(TOP)} ) )", f"{TOP}.Custom('HearsayMilStrength')", f"{TOP}.Custom('HearsayMilQuality')")),
        (r'(name = "miv_defender_(?:answering|withheld|betraying)"\s*\n\s*visible = "\[)(.*?)(\]")', 3,
         lambda m: f"{m.group(1)}And( {lvl(DEF)}, {m.group(2)} ){m.group(3)}"),
        add_visible(r'name = "icon_strength_balance"', DW_EXACT),
        (r'text = "\[DeclareWarInteractionWindow\.GetMilitaryStrength\]"', 1,
         (f'text = "[{COMPARE}]"\n' + f'\ttooltip = "[{DEF}.Custom(\'HearsayMilQuality\')]"').replace("\\", "\\\\")),
        (r"declare_war_progressbar = \{\}", 1, f'declare_war_progressbar = {{ visible = "[{DW_EXACT}]" }}'),
    ],
    "gui/window_war_overview.gui": [
        guard_box(r"WarOverviewWindow\.GetLeftSideComposition", LEFT_EXACT,
                  estimate_text(f"Not( {LEFT_EXACT} )", LEFT_RANGE, margin_left=7)),  # in line with the label above
        guard_box(r"WarOverviewWindow\.GetRightSideComposition", RIGHT_EXACT,
                  estimate_text(f"Not( {RIGHT_EXACT} )", RIGHT_RANGE, margin_left=7)),
        (guard_box(r"WarParticipantItem\.GetComposition", lvl(WP),
                   estimate_text(f"Not( {lvl(WP)} )", f"{WP}.Custom('HearsayMilStrength')", f"{WP}.Custom('HearsayMilQuality')"))[0], 2,
         guard_box(r"WarParticipantItem\.GetComposition", lvl(WP),
                   estimate_text(f"Not( {lvl(WP)} )", f"{WP}.Custom('HearsayMilStrength')", f"{WP}.Custom('HearsayMilQuality')"))[2]),
        add_visible(r'name = "icon_strength_balance"', f"And( {LEFT_EXACT}, {RIGHT_EXACT} )"),
    ],
    "gui/window_war_declared_overview.gui": [
        (r'(strength_balance = \{)(\s*\n\s*name = "strength_balance")', 1,
         r"\1" + f'\n\tvisible = "[And( {side_exact(WD, "attackers")}, {side_exact(WD, "defenders")} )]"' + r"\2"),
    ],
}

# Raw strength bindings that stay unguarded on purpose (the player's own side).
ALLOWED_RAW: dict[str, tuple[str, ...]] = {}


def apply(base: pathlib.Path, patches, out: pathlib.Path, header: str = "") -> str:
    text = base.read_text(encoding="utf-8-sig")
    for regex, count, repl in patches:
        found = len(re.findall(regex, text))
        if found != count:
            raise AnchorError(f"{base}: anchor {regex!r} matched {found} times, expected {count}")
        text = re.sub(regex, repl, text)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\ufeff" + header + text, encoding="utf-8")
    return text
