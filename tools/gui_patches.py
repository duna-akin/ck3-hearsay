"""Anchored patches that turn winning GUI files into Hearsay's copies.

Each patch is (regex, expected_count, replacement). The replacement is a re.sub template
(\\g<0>, \\1 ...). A regex that matches a different number of times than expected raises
AnchorError naming the file and the anchor, and nothing is written.
"""
import pathlib
import re

import masks
import playset
from trait_rows import VEIL, close_gaps, slot_overrides
from gen_sort import BUTTONS, CHUNK, SKILLS, SORTED


class AnchorError(Exception):
    pass


# GUI expression: the player knows this character's military exactly.
lvl = masks.strength_known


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


def guard_box(datacontext_regex: str, visible: str, sibling: str, count: int = 1) -> tuple[str, int, str]:
    """Hide an hbox_soldiers_and_quality_small (found by its first datacontext) unless exact,
    with a sibling estimate widget placed before it."""
    regex = r"(hbox_soldiers_and_quality_small = \{)(\s*\n\s*datacontext = \"\[" + datacontext_regex + r"\]\")"
    repl = sibling.replace("\\", "\\\\") + r'\1' + f'\n\tvisible = "[{visible}]"'.replace("\\", "\\\\") + r"\2"
    return regex, count, repl


def add_visible(anchor_regex: str, visible: str) -> tuple[str, int, str]:
    return anchor_regex, 1, r"\g<0>" + f'\n\tvisible = "[{visible}]"'.replace("\\", "\\\\")


# --- expressions ---
CW = "CharacterWindow.GetCharacter"
DEF = "DeclareWarInteractionWindow.GetDefenderCharacter.GetCharacter"
TOP = "DeclareWarInteractionWindow.GetDefenderTopLiegeCharacter.GetCharacter"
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

STATS_BAR = [
    (r'name = "icon_combat_strength"', 1,
     'name = "icon_combat_strength"\n' + f'\tvisible = "[{CW_EXACT}]"'.replace("\\", "\\\\")),
    (r'(text_single = \{)(\s*\n\s*name = "military_total_strength")', 1,
     lambda m: CW_ESTIMATE_ICON + CW_ESTIMATE_TEXT + m.group(1) + f'\n\tvisible = "[{CW_EXACT}]"' + m.group(2)),
    (r'visible = "\[NotEqualTo_int32\(CharacterWindow\.GetMaxSoldiers, \'\(int32\)0\'\)\]"', 1,
     f'visible = "[And( NotEqualTo_int32(CharacterWindow.GetMaxSoldiers, \'(int32)0\'), {lvl(CW)} )]"'),
]

# The expanded trait list also prints each trait's name under its icon.
TRAIT_NAMES = [
    (r'text = "\[Trait\.GetNameNoTooltip\(Character\.Self\)\]"', 2,
     f"text = \"[Select_CString( StringIsEmpty( {VEIL} ), Trait.GetNameNoTooltip(Character.Self), "
     "Localize('hearsay_trait_unknown_name') )]\""),
]

# The list is being sorted by one of the skills.
# Personal modifiers: which ones and how many. The open list stays open when another person is shown.
CW_NATURE = masks.nature_known(CW)
MODIFIERS = [
    (r'(onclick = "\[CharacterWindow\.ToggleExpandedModifiers\]"\s*\n\s*tooltip = )"CHARACTER_WINDOW_MODIFIERS"', 1, lambda m:
     f"""{m[1]}"[SelectLocalization( {CW_NATURE}, 'CHARACTER_WINDOW_MODIFIERS', 'hearsay_modifiers_unknown' )]\""""),
    (r'fixedgridbox = \{(\s*\n\s*)(?=name = "modifiers_grid")', 1, lambda m: f"""widget = {{
\t\t\t\t\t\t\t\t\tvisible = "[Not( {CW_NATURE} )]"
\t\t\t\t\t\t\t\t\tsize = {{ 46 46 }}

\t\t\t\t\t\t\t\t\ticon = {{
\t\t\t\t\t\t\t\t\t\tparentanchor = center
\t\t\t\t\t\t\t\t\t\tsize = {{ 36 36 }}
\t\t\t\t\t\t\t\t\t\ttexture = "gfx/interface/icons/hearsay/unknown_trait.dds"
\t\t\t\t\t\t\t\t\t}}
\t\t\t\t\t\t\t\t}}

\t\t\t\t\t\t\t\tfixedgridbox = {{{m[1]}visible = "[{CW_NATURE}]"{m[1]}"""),
    (r'visible = "\[CharacterWindow\.IsExtraModifiersNumberShown\]"', 1,
     lambda m: f'visible = "[And( {CW_NATURE}, CharacterWindow.IsExtraModifiersNumberShown )]"'),
    (r'(text = "MODIFIERS"\s*\n\s*\})\s*\n\n\t+vbox = \{(\s*\n\s*)(?=layoutpolicy_horizontal = expanding\s*\n\s*datamodel = "\[CharacterWindow\.GetTimedModifiers\]")',
     1, lambda m: f"""{m[1]}

\t\t\t\ttext_multi = {{
\t\t\t\t\tvisible = "[Not( {CW_NATURE} )]"
\t\t\t\t\tlayoutpolicy_horizontal = expanding
\t\t\t\t\tautoresize = yes
\t\t\t\t\tmax_width = 500
\t\t\t\t\ttext = "hearsay_modifiers_unknown"
\t\t\t\t}}

\t\t\t\tvbox = {{{m[2]}visible = "[{CW_NATURE}]"{m[2]}"""),
]
SKILL_SORT = f"Or{len(SKILLS)}( " + ", ".join(
    f"CharacterSelectionList.IsSortingBySkill('(int32){i}')" for i in range(len(SKILLS))) + " )"

PLAYER = "GuiScope.SetRoot( GetPlayer.MakeScope )"
BUILDING = "CharacterSelectionList.IsBuildingList"
SHOWN = "IntToString( CharacterSelectionList.NumberOfShownCharacters )"


def flag(name: str) -> str:
    return f"GetVariableSystem.Exists( '{name}' )"


def run(gui: str, scope: str = "") -> str:
    return f"GetScriptedGui('{gui}').Execute( {PLAYER}{scope}.End )"


def watcher(visible: str, *start: str, context: str = "", wait: float = 0, midway: str = "", finish: tuple = (), also: str = "") -> str:
    """An empty widget that acts each time `visible` turns true, or `wait` seconds after.

    Without visible_at_creation = no, _show does not run for a widget created visible. The wait has two steps so
    that at least two frames pass, however slow they are; `midway` runs between them. `also` names a state that
    does the same as _show, for items: whether _show runs when only a parent is shown again is not certain.
    """
    lines = "".join(f'\t\ton_start = "[{s}]"\n' for s in start)
    end = "".join(f'\t\ton_finish = "[{s}]"\n' for s in finish)
    half = f'\t\ton_start = "[{midway}]"\n' if midway else ""
    if wait:
        states = (f"\tstate = {{\n\t\tname = _show\n\t\tnext = hearsay_wait\n\t\tduration = {wait / 2}\n{lines}\t}}\n"
                  f"\tstate = {{\n\t\tname = hearsay_wait\n\t\tduration = {wait / 2}\n{half}{end}\t}}\n")
    else:
        states = "".join(f"\tstate = {{\n\t\tname = {n}\n{lines}\t}}\n" for n in ("_show", also) if n)
    data = f'\tdatacontext = "[{context}]"\n' if context else ""
    return (f'widget = {{\n\tsize = {{ 0 0 }}\n{data}\tvisible_at_creation = no\n\tvisible = "[{visible}]"\n{states}}}\n')


def each(visible: str, model: str, item: str) -> str:
    """An item for each member of an engine list."""
    shown = f'\tvisible_at_creation = no\n\tvisible = "[{visible}]"\n' if visible else ""
    return (f'widget = {{\n\tsize = {{ 0 0 }}\n{shown}\tvbox = {{\n\t\tdatamodel = "[{model}]"\n'
            f"\t\titem = {{\n{item}\t\t}}\n\t}}\n}}\n")


# Sorts that would rank everyone by what is hidden, with no belief of our own to offer instead.
CLOSED_SORTS = ("SORT_MILITARY_STRENGTH", "CHARACTER_SORT_ALL_SKILLS", "ALLIANCE_POWER_SORT")
# The game may still sort by what everyone thinks of the player when their fame has told them.
FAMOUS = "StringIsEmpty( GetPlayer.Custom('HearsayFameVeil') )"
SORT_OPTIONS = ('blockoverride "sort_dropdown" {\n\tdropdown_sort_characterlist = {\n\t\tblockoverride "hearsay_sort_option" {\n'
                f'\t\t\tvisible = "[And( Or( {FAMOUS}, Not( EqualTo_string( CharacterListSortItem.GetName, Localize(\'SORT_OPINION\') ) ) ), '
                f'Not( Or{len(CLOSED_SORTS)}( '
                + ", ".join(f"EqualTo_string( CharacterListSortItem.GetName, Localize('{key}') )" for key in CLOSED_SORTS)
                + ' ) ) )]"\n\t\t}\n\t}\n}\n')

PEOPLE = "CharacterSelectionList.GetList"
# The engine numbers its sorts, skills first. There are fewer than this.
OTHER_SORTS = 40


def count_text(visible: str, key: str) -> str:
    return (f'\t\ttext_single = {{\n\t\t\tvisible = "[{visible}]"\n\t\t\ttext = "{key}"\n'
            '\t\t\talign = center|nobaseline\n\t\t\tdefault_format = "#low"\n\t\t}\n')


def var(name: str) -> str:
    """A number kept on the player by the scripted GUIs."""
    return f"FixedPointToInt( GetPlayer.MakeScope.Var('{name}').GetValue )"


SIZE = f"GetDataModelSize( {PEOPLE} )"


class Search:
    """Search by trait and sort by skill as the player knows them, for the windows of one kind (gen_sort.KINDS).

    Costs nothing per stranger but one empty widget, once: the engine's list can hold tens of thousands.
    """

    def __init__(self, kind: str):
        self.kind = kind
        self.ready, self.trait, self.found, self.skill, self.at = (
            f"hearsay_{kind}_{n}" for n in ("ready", "trait", "found", "skill", "at"))
        self.shown, self.start = var(f"hearsay_{kind}_shown"), var(f"hearsay_{kind}_from")
        self.restart = [f"GetVariableSystem.Clear( '{n}' )" for n in (self.ready, self.found)]
        # Our own grid replaces the engine's once the list is ready; never a glimpse of who has a hidden trait.
        self.ours = f"Or( {flag(self.skill)}, {flag(self.trait)} )"
        self.engines = f"Not( Or( {flag(self.trait)}, And( {flag(self.skill)}, {flag(self.found)} ) ) )"
        self.empty = f"And3( {flag(self.trait)}, {flag(self.found)}, EqualTo_int32( {self.shown}, '(int32)0' ) )"

    def sorting(self, skill: str, direction: str) -> str:
        return f"GetVariableSystem.HasValue( '{self.skill}', '{skill}_{direction}' )"

    def _changed(self, name: str, value: str) -> str:
        """Start over when `value` is not what it was."""
        key = f"hearsay_{self.kind}_{name}"
        return watcher(f"Not( GetVariableSystem.HasValue( '{key}', {value} ) )",
                       f"GetVariableSystem.Set( '{key}', {value} )", *self.restart)

    def steps(self) -> str:
        kind, ready, trait, found = self.kind, self.ready, self.trait, self.found
        walking = f"And4( Not( {BUILDING} ), {flag(ready)}, Not( {flag(found)} ), {self.ours} )"
        at = f"IntToString( {self.start} )"
        looked = f"GetVariableSystem.HasValue( '{self.at}', {at} )"
        more = f"LessThan_int32( {self.start}, {SIZE} )"
        start = f"Min_int32( {self.start}, {SIZE} )"
        chunk = f"DataModelSubSpan( {PEOPLE}, {start}, Min_int32( Subtract_int32( {SIZE}, {start} ), '(int32){CHUNK}' ) )"
        spot = ".AddScope( 'hearsay_place', MakeScopeValue( IntToFixedPoint( PdxGuiWidget.GetIndexInDataModel ) ) )"
        who = "UIntToString( CharacterListItem.GetCharacter.GetID )"
        return "".join((
            "# Hearsay: search by trait and sort by skill as the player knows them (tools/gui_patches.py)\n",
            # 1. Start over whenever the engine's list may have changed: its size, its order or its ends.
            watcher(BUILDING, *self.restart),
            self._changed("size", SHOWN),
            each("", f"DataModelFirst( {PEOPLE}, Min_int32( '(int32)1', {SIZE} ) )", self._changed("first", who)),
            each("", f"DataModelLast( {PEOPLE}, Min_int32( '(int32)1', {SIZE} ) )", self._changed("last", who)),
            watcher("CharacterSelectionList.GetSortOrder", *self.restart),
            watcher("Not( CharacterSelectionList.GetSortOrder )", *self.restart),
            # Another sort picked from the menu ends the one by skill.
            *(watcher(f"CharacterSelectionList.IsSortingBySkill('(int32){i}')",
                      f"GetVariableSystem.Clear( '{self.skill}' )", *self.restart) for i in range(OTHER_SORTS)),
            watcher(f"And( Not( {BUILDING} ), Not( {flag(ready)} ) )", run(f"hearsay_{kind}_begin"), wait=0.04,
                    finish=(f"GetVariableSystem.Clear( '{trait}' )", f"GetVariableSystem.Clear( '{self.at}' )",
                            f"GetVariableSystem.Set( '{ready}', 'yes' )")),
            # 2. Which traits are searched for?
            # On the item itself, with the flag in its own condition: an unselected trait must never count.
            each("", "CharacterSelectionList.GetMatchedPatterns", watcher(
                f"And3( {flag(ready)}, PatternItem.IsTrait, PatternItem.IsSelected )",
                f"GetVariableSystem.Set( '{trait}', 'yes' )",
                run(f"hearsay_{kind}_trait", ".AddScope( 'trait', PatternItem.GetTrait.MakeScope )"))),
            # 3. Find those heard of among the people who passed the filters, some at a time so that nothing freezes.
            # Only they run a script. The next step waits until the last has moved on.
            each(walking, chunk, watcher(
                "Character.MakeScope.Var('hearsay_cert').IsSet",
                run(f"hearsay_{kind}_found", ".AddScope( 'hearsay_candidate', Character.MakeScope )" + spot),
                context="CharacterListItem.GetCharacter", also=f"hearsay_{kind}_collect")),
            watcher(f"And3( {walking}, {more}, Not( {looked} ) )", wait=0.02,
                    midway=f"PdxGuiTriggerAllAnimations('hearsay_{kind}_collect')",
                    finish=(f"GetVariableSystem.Set( '{self.at}', {at} )",)),
            watcher(f"And3( {walking}, {more}, {looked} )", run(f"hearsay_{kind}_step")),
            watcher(f"And( {walking}, Not( {more} ) )", f"GetVariableSystem.Set( '{found}', 'yes' )"),
            # 4. Sort them. Another skill needs only this step.
            watcher(f"And( {flag(found)}, Not( {flag(self.skill)} ) )", run(f"hearsay_{kind}_sort_none")),
            *(watcher(f"And( {flag(found)}, {self.sorting(skill, direction)} )", run(f"hearsay_{kind}_sort_{skill}_{direction}"))
              for skill in BUTTONS for direction in ("desc", "asc")),
        ))

    def grid(self, cell: tuple[int, int], row: str) -> str:
        """As many rows as the engine's grid, each with the engine's own item, as only that can be clicked.

        Without datamodel_reuse_widgets: whether a row used again learns its new number is not known.
        """
        number = "MakeScopeValue( IntToFixedPoint( PdxGuiWidget.GetIndexInDataModel ) )"
        spot = f"FixedPointToInt( {PLAYER}.AddScope( 'hearsay_row', {number} ).ScriptValue( 'hearsay_{self.kind}_row' ) )"
        spot = f"Min_int32( {spot}, Subtract_int32( {SIZE}, '(int32)1' ) )"
        rows = f"Select_int32( {flag(self.trait)}, Min_int32( {self.shown}, {SIZE} ), {SIZE} )"
        return (f'fixedgridbox = {{\n\tname = "hearsay_{self.kind}_grid"\n\taddcolumn = {cell[0]}\n\taddrow = {cell[1]}\n'
                f'\tdatamodel = "[DataModelFirst( {PEOPLE}, {rows} )]"\n'
                f'\tvisible = "[And3( Not( {BUILDING} ), {self.ours}, {flag(self.found)} )]"\n'
                f'\titem = {{\n\t\twidget = {{\n\t\t\tsize = {{ {cell[0]} {cell[1]} }}\n\t\t\tvbox = {{\n'
                f"\t\t\t\tdatamodel = \"[DataModelSubSpan( {PEOPLE}, {spot}, '(int32)1' )]\"\n"
                f"\t\t\t\titem = {{\n{row}\t\t\t\t}}\n\t\t\t}}\n\t\t}}\n\t}}\n}}\n")

    def buttons(self) -> str:
        """The skill buttons: best first, worst first, then back to the sort of the menu. The engine never sorts by skill."""
        out = 'blockoverride "skill_sort_buttons" {\n\thbox = {\n'
        for frame, skill in enumerate(BUTTONS):  # frame 0 = opinion, the skills after it
            down, up = self.sorting(skill, "desc"), self.sorting(skill, "asc")
            out += f"\t\twidget = {{\n\t\t\tsize = {{ 32 32 }}\n" + ("" if frame else f'\t\t\tvisible = "[Not( {FAMOUS} )]"\n')
            icon = (f'texture = "gfx/interface/icons/icon_skills.dds"\n\t\t\t\t\tsize = {{ 32 32 }}\n'
                    f"\t\t\t\t\tframesize = {{ 60 60 }}\n\t\t\t\t\tframe = {frame}" if frame else
                    'texture = "gfx/interface/icons/icon_opinion.dds"\n\t\t\t\t\tparentanchor = center\n\t\t\t\t\tsize = { 24 24 }')
            tip = f"SORT_BY_{skill.upper()}" if frame else "hearsay_sort_by_opinion"
            for visible, click, arrow in (
                    (f"Not( Or( {down}, {up} ) )", f"GetVariableSystem.Set( '{self.skill}', '{skill}_desc' )", 0),
                    (down, f"GetVariableSystem.Set( '{self.skill}', '{skill}_asc' )", 1),
                    (up, f"GetVariableSystem.Clear( '{self.skill}' )", 2)):
                out += (f'\t\t\tbutton_standard_hover = {{\n\t\t\t\tsize = {{ 32 32 }}\n\t\t\t\tvisible = "[{visible}]"\n'
                        f"\t\t\t\ticon = {{\n\t\t\t\t\t{icon}\n\t\t\t\t}}\n"
                        f'\t\t\t\tonclick = "[{click}]"\n\t\t\t\ttooltip = "{tip}"\n\t\t\t\tusing = tooltip_ne\n'
                        + (f"\t\t\t\tskillitem_sort_icon = {{ frame = {arrow} }}\n" if arrow else "") + "\t\t\t}\n")
            out += "\t\t}\n"
        return out + "\t}\n}\n"

    def note(self) -> str:
        return (f'\ttext_single = {{\n\t\tvisible = "[{self.ours}]"\n'
                f"\t\ttext = \"[SelectLocalization( {flag(self.trait)}, 'hearsay_search_note', 'hearsay_sort_note' )]\"\n"
                '\t\tdefault_format = "#low"\n\t}\n')

    def count(self) -> str:
        return ('blockoverride "character_count" {\n\thbox = {\n\t\tlayoutpolicy_horizontal = growing\n\t\tmargin = { 25 5 }\n'
                "\t\tmargin_bottom = 8\n\t\tspacing = 5\n\t\texpand = {}\n"
                "\t\twidget = {\n\t\t\tsize = { 20 15 }\n\t\t\twarning_icon = {\n\t\t\t\tsize = { 25 25 }\n"
                '\t\t\t\tvisible = "[Not( CharacterSelectionList.IsAllDefault )]"\n\t\t\t\ttooltip = "CHARACTER_FINDER_FILTER_SET"\n'
                "\t\t\t\tposition = { -3 -5 }\n\t\t\t}\n\t\t}\n"
                + count_text(f"Not( {flag(self.trait)} )", "CHARACTER_FINDER_COUNT")
                + count_text(flag(self.trait), f"hearsay_{self.kind}_people") + "\t}\n}\n")

    def trait_search(self) -> str:
        """Hidden traits may be searched for here: a click starts the search over at once."""
        clicks = (f"GetVariableSystem.Set( '{self.trait}', 'yes' )", *self.restart)
        return ('blockoverride "hearsay_trait_search" {}\nblockoverride "hearsay_trait_search_type" {\n'
                '\ttext = "[PatternItem.GetType]"\n}\nblockoverride "hearsay_trait_search_click" {\n'
                + "".join(f'\tonclick = "[{s}]"\n' for s in clicks) + "}\n")

    def patches(self, context: str, cell: tuple[int, int], row: str) -> list:
        """What every window needs. `context` = its CharacterSelectionList, when the window itself has none."""
        steps = self.steps()
        if context:
            steps = f'widget = {{\n\tsize = {{ 0 0 }}\n\tdatacontext = "[{context}]"\n{steps}}}\n'
        end = f'\n\t\ton_start = "[{run(f"hearsay_{self.kind}_begin")}]"'
        return [
            (r"(name = _show\s*\n\s*using = Animation_FadeIn_Quick)", 1,
             lambda m: m.group(1) + "".join(
                 f'\n\t\ton_start = "[{s}]"' for s in (f"GetVariableSystem.Clear( '{self.skill}' )", *self.restart))),
            (r"(name = _hide\s*\n\s*using = Animation_FadeOut_Quick)", 1, lambda m: m.group(1) + end),
            (r"\n\tvbox = \{\s*\n\s*using = Window_Margins", 1, lambda m: "\n" + steps + m.group(0)),
            (r'visible = "\[Not\(CharacterSelectionList\.IsBuildingList\)\]"', 1,
             f'visible = "[And( Not( {BUILDING} ), {self.engines} )]"'),
            (r'blockoverride "container_implementation" \{', 1, lambda m:
             self.count() + SORT_OPTIONS + self.buttons() + m.group(0) + "\n" + self.grid(cell, row)),
            (r"\n\twindow_character_filter = \{", 1, lambda m: m.group(0) + "\n" + self.trait_search()),
        ]


# The finder's narrower name: it overrides this block in its own window.
def _row_name(visible: str, key: str) -> str:
    return (f'\ttext_single = {{\n\t\tvisible = "[{visible}]"\n\t\tusing = Font_Size_Medium\n\t\talign = nobaseline\n'
            f'\t\ttext = "{key}"\n\t\tfontsize_min = 14\n\t\tmax_width = 300\n\t}}\n')


RELATED = "And( Character.HasRelationTo( GetPlayer ), Not( Character.IsPlayer ) )"
ROW_NAME = ("\nhbox = {\n\tmargin_left = 3\n\tlayoutpolicy_horizontal = expanding\n"
            + _row_name(RELATED, "CHARACTER_FINDER_NAME_RELATION") + _row_name(f"Not( {RELATED} )", "CHARACTER_FINDER_NAME")
            + "\texpand = {}\n}\n")


FINDER_ROW = ("\t\t\t\t\twidget_character_list_item_finder = {\n\t\t\t\t\t\tsize = { 630 94 }\n"
              f'\t\t\t\t\t\tblockoverride "character_name_relationship" {{{ROW_NAME}}}\n\t\t\t\t\t}}\n')
FINDER_SEARCH = Search("finder")
FINDER = FINDER_SEARCH.patches("", (630, 92), FINDER_ROW) + [
    (r'visible = "\[Not\( CharacterSelectionList\.HasItems \)\]"', 1,
     f'visible = "[Or( Not( CharacterSelectionList.HasItems ), {FINDER_SEARCH.empty} )]"'),
    (r'blockoverride "character_count" \{', 1, lambda m:
     'blockoverride "special_character" {\n' + FINDER_SEARCH.note() + "}\n" + m.group(0)),
]


PICKER_SEARCH = Search("picker")
UNVEILED = 'blockoverride "hearsay_sort_stranger" { visible = no } blockoverride "hearsay_sort_known" {}'


def picker_row(size: tuple[int, int]) -> str:
    return f"\t\t\t\t\twidget_character_list_item = {{\n\t\t\t\t\t\tsize = {{ {size[0]} {size[1]} }}\n\t\t\t\t\t}}\n"


# The chosen character is shown above the list with the same row type and must never be veiled.
CHOSEN_ROW = [
    (r'(TopCharacterItem\]"\s*\n\s*layoutpolicy_horizontal = expanding(?:\s*\n\s*margin_\w+ = \d+)*'
     r'\s*\n\s*widget_character_list_item = \{)', 1,
     r"\1 " + UNVEILED),
]



def matchmaker(cell: tuple[int, int], row: tuple[int, int]) -> list:
    return CHOSEN_ROW + PICKER_SEARCH.patches("MatchmakerInteractionWindow.GetCharacterList", cell, picker_row(row)) + [
        (r'blockoverride "special_character" \{', 1, lambda m: m.group(0) + "\n" + PICKER_SEARCH.note()),
    ]


MARRIAGE = matchmaker((630, 110), (630, 110)) + [
    (r'visible = "\[And\( (IsDataModelEmpty\( CharacterSelectionList\.GetList \)), '
     r'Not\( MatchmakerInteractionWindow\.HasTopCharacterItem \) \)\]"', 1,
     lambda m: f'visible = "[Or( And( {m.group(1)}, Not( MatchmakerInteractionWindow.HasTopCharacterItem ) ), '
               f'{PICKER_SEARCH.empty} )]"'),
    # The strength of the allies a marriage would bring.
    (r'text = "\[Character\.GetMilitaryStrengthText\]"', 2, "text = \"[Character.Custom('HearsayMilStrength')]\""),
    (r"max_width = 75", 1, "max_width = 110\n\t\t\t\tfontsize_min = 12"),
]
CONCUBINE = matchmaker((667, 100), (640, 110)) + [
    (r'blockoverride "special_character" \{', 1, lambda m:
     'blockoverride "scrollbox_empty_visibility" {\n\tlayoutpolicy_vertical = expanding\n'
     f'\tvisible = "[Or( IsDataModelEmpty( {PEOPLE} ), {PICKER_SEARCH.empty} )]"\n\ttext = "NO_CHARACTERS_TO_SELECT"\n}}\n'
     + m.group(0)),
]

def masked(text: str) -> str:
    """Only the rules of masks.py."""
    new = masks.mask(text)
    if new == text:
        raise AnchorError("nothing left to mask")
    return new


def box(who: str):
    """Before a box with exact soldiers: hide it unless exact, and show an estimate instead."""
    return lambda m: (estimate_text(f"Not( {lvl(who)} )", f"{who}.Custom('HearsayMilStrength')", f"{who}.Custom('HearsayMilQuality')")
                      + m.group(0) + f'\n\tvisible = "[{lvl(who)}]"')


PICKED = "CharacterListItem.GetCharacter"
CLAIMANT = "Character"  # the row's datacontext
# A "?" here would tell which education they have.
EDUCATION_SLOTS = [
    (r'visible = "\[Character\.HasTrait\( Trait\.Self \)\]"', 2,
     f'visible = "[And( Character.HasTrait( Trait.Self ), StringIsEmpty( {VEIL} ) )]"'),
]

# The window for picking a county knows its task only by name.
def picking(task: str) -> str:
    return f"EqualTo_string( PotentialTaskLocationWindow.GetTaskType.GetName, Localize('{task}') )"


# It paints the map for its task (tools/gen_intel_map.py), and explains the colors of ours.
PAINTING = "'hearsay_intel_paint_realm'"
for _task, _painting in (("task_fabricate_claim", "abroad"), ("task_convince_dejure", "de_jure"), ("task_hearsay_gather_intel", "map")):
    PAINTING = f"Select_CString( {picking(_task)}, 'hearsay_intel_paint_{_painting}', {PAINTING} )"
INTEL_MAP = [
    (r'(name = "potential_task_location_window"\s*\n\s*size = \{ 100% 100% \}\n\n\tstate = \{\n\t\tname = _show\n)', 1,
     "\\1" + f"""\t\ton_start = "[GetScriptedGui( {PAINTING} ).Execute( GuiScope.SetRoot( GetPlayer.MakeScope ).End )]"\n"""),
    (r'(text = "COUNCIL_WINDOW_MAP_INSTRUCTION"[^{}]*\{ 50 4 \}\n\t\t\})', 1, "\\1" + f"""

\t\ttext_label_center = {{
\t\t\tvisible = "[{picking('task_hearsay_gather_intel')}]"
\t\t\ttext = "hearsay_intel_map_legend"
\t\t\tparentanchor = hcenter
\t\t\talign = nobaseline|hcenter
\t\t\tmargin = {{ 50 4 }}
\t\t}}"""),
]

# Windows that only exist in mods; the release leaves them out.
FROM_MODS = {"gui/00_esr_portrait_opinion.gui", "gui/00_sotc_story_list.gui", "gui/multie_window.gui",
             "gui/shared/00_miv_cooltip.gui", "gui/shared/RewReg_cooltip.gui", "gui/sotc_curia_window.gui"}
# More Interactive Vassals tells how many of a defender's vassals will answer.
MIV_VASSALS = [
    (r'(name = "miv_defender_(?:answering|withheld|betraying)"\s*\n\s*visible = "\[)(.*?)(\]")', 3,
     lambda m: f"{m.group(1)}And( {lvl(DEF)}, {m.group(2)} ){m.group(3)}"),
]

def balance(who: str, start: str) -> str:
    """The game's comparison of strength only when the truth is known, else the estimate."""
    return (estimate_text(f"Not( {lvl(who)} )", f"{who}.Custom('HearsayMilStrength')", f"{who}.Custom('HearsayMilQuality')")
            + start + '\n\tblockoverride "StrengthBalanceVisible" {\n\t\tvisible = '
            f'"[And( GuiMilitaryStrength.ShouldShow, {lvl(who)} )]"\n\t}}')


PATCHES = {
    "gui/window_council.gui": INTEL_MAP + [
        masked,
        (r'"\[GuiCouncilPosition\.GetSkillModifierForTask\(CouncilTaskType\.Self\)\|\+=\]"', 1, '"SKILL_ITEM_VALUE"'),
    ],
    "gui/window_create_accolade.gui": [masked],  # own knights
    "gui/window_army_select_commander.gui": [
        masked,
        close_gaps,
        (r'"\[CharacterListItem\.GetInt\(\'\'\)\]"', 1, lambda m: '"' + masks.either(
            masks.exact("Character"), "IntToString( CharacterListItem.GetInt('') )", masks.leaf("Character", "martial", "V")) + '"'),
    ],
    # Windows that print true values of people who may be strangers.
    "gui/00_esr_portrait_opinion.gui": [masked],  # the player's own opinion, next to a portrait
    "gui/multie_window.gui": [masked],
    "gui/shared/cooltip.gui": [masked],  # templates: the hover text of an army and of an opinion
    "gui/shared/00_miv_cooltip.gui": [masked],  # the same hover text of an opinion
    "gui/shared/RewReg_cooltip.gui": [masked],  # opinions of a liege or regent
    "gui/sotc_curia_window.gui": [masked, close_gaps],
    "gui/window_intrigue_potential_faction_member.gui": [masked],
    "gui/window_accolade.gui": [masked],
    "gui/window_domicile.gui": [masked],  # the estate or camp of anyone
    "gui/window_migration.gui": [masked, close_gaps],
    "gui/window_title.gui": [masked] + [
        (r'(name = "holder_treasury"[^{}]*?max_width = 70)', 1, r"\1\n\tfontsize_min = 10"),
    ],
    "gui/window_army.gui": [masked, close_gaps],
    "gui/window_battle_summary.gui": [masked],
    "gui/window_combat.gui": [masked, close_gaps],
    "gui/window_ledger.gui": [masked, close_gaps] + EDUCATION_SLOTS + [
        (rf'hbox_soldiers_and_quality_ledger = \{{(?=\s*\n\s*datacontext = "\[LedgerWarItem\.Get{side.title()}Composition\]")', 1,
         estimate_text(f"Not( {side_exact('War', side)} )", side_range("War", side)).replace("\tlayoutpolicy_vertical = expanding\n", "")  # level with the shield
         + f'\\g<0>\n\tvisible = "[{side_exact("War", side)}]"')
        for side in ("attackers", "defenders")
    ] + [
        # A word such as "Modest" would touch the monthly balance beside it.
        (r'(?<=text = "\[Character\.Custom\(\'HearsayTreasuryAmount\'\)\]"\n)(\t+)(?=default_format = "#clickable")', 1,
         r"\1margin_right = 6\n\1fontsize_min = 10\n\1"),
    ],
    # Only the rows of traits.
    **{f"gui/{name}.gui": [close_gaps] for name in (
        "00_sotc_story_list",
        "window_activity_guest_list",
        "window_hired_troops_detail",
        "window_organization",
        "window_situation_list",
        "window_title_election",
        "window_trade",
        "window_travel_planner",
    )},
    "gui/window_ghw.gui": [
        (r'hbox_soldiers_and_quality_small = \{(?=\s*\n\s*datacontext = "\[GreatHolyWarWindow)', 2, box("Character")),
    ],
    "gui/window_the_great_steppe.gui": [
        (r'hbox = \{(?=\s*\n\s*datacontext = "\[HerdLeaderboard\.GetArmyComposition)', 1, box("CharacterListItem.GetCharacter")),
        masked,
    ],
    "gui/window_artifact_details.gui": [
        (r"GreaterThan_int32\(ArmyComposition\.GetCurrentNumberOfSoldiers, '\(int32\)0' \)", 1,
         lambda m: f"And3( {m.group(0)}, ClaimantEntry.IsCharacter, {lvl('ClaimantEntry.GetCharacter')} )"),
    ],
    "gui/window_title_claimants.gui": [
        (r'strength_balance = \{(?=\s*\n\s*name = "strength_balance"\s*\n\s*datacontext = "\[GuiClaimant)', 1, lambda m: balance(CLAIMANT, m.group(0))),
    ],
    "gui/window_character_finder.gui": FINDER,
    "gui/interaction_marriage.gui": MARRIAGE + [slot_overrides, masked],
    "gui/window_court.gui": [slot_overrides],
    "gui/window_kill_list.gui": [slot_overrides],
    "gui/interaction_concubine.gui": CONCUBINE + [close_gaps],
    "gui/interaction_templates.gui": CHOSEN_ROW + [close_gaps] + [
        # The strength of whoever is picked, as when calling an ally to war.
        (r'visible = "\[CharacterInteractionConfirmationWindow\.GetInteraction\.ShowsMilitaryStrength\]"(?=\s*\n\s*datacontext)', 1,
         f'visible = "[And( CharacterInteractionConfirmationWindow.GetInteraction.ShowsMilitaryStrength, {lvl(PICKED)} )]"'),
        (r"### ITEM MILITARY ###", 1, lambda m: m.group(0) + "\n" + estimate_text(
            f"And( CharacterInteractionConfirmationWindow.GetInteraction.ShowsMilitaryStrength, Not( {lvl(PICKED)} ) )",
            f"{PICKED}.Custom('HearsayMilStrength')", f"{PICKED}.Custom('HearsayMilQuality')")),
        # An ally to be won by a marriage.
        (r'strength_balance = \{(?=\s*\n\s*datacontext = "\[AllianceInfo)', 1, lambda m: balance("AllianceInfo.GetCharacter", m.group(0))),
    ],
    "gui/window_appoint_tax_collector.gui": [masked, close_gaps],
    "gui/window_court_position_appoint.gui": [masked, close_gaps],
    "gui/window_court_positions.gui": [masked],
    "gui/window_diarchy.gui": [masked],
    "gui/window_character.gui": TRAIT_NAMES + MODIFIERS + [masked, close_gaps],
    "gui/shared/lists.gui": [
        close_gaps,
        (r'text = "\[Character\.GetCurrentMilitaryStrength\]"(\s*\n\s*)tooltip = "\[CharacterListItem\.GetMilitaryStrengthTooltip\]"', 1,
         "text = \"[Character.Custom('HearsayMilStrength')]\"\\1tooltip = \"[Select_CString( "
         + lvl("Character") + ", CharacterListItem.GetMilitaryStrengthTooltip, Character.Custom('HearsayMilQuality') )]\""),
    ],
    "gui/interaction_declare_war.gui": [
        masked,  # their gold
        guard_box(r"DeclareWarInteractionWindow\.GetDefenderCharacter", lvl(DEF), DW_ESTIMATE),
        (r'frame = "\[GuiMilitaryStrength\.GetFrame\]"\s*\n\s*\}', 1, lambda m: m.group(0) + "\n" + DW_SPACER),
        guard_box(r"DeclareWarInteractionWindow\.GetDefenderTopLiegeCharacter", f"Or( Not( {MIGHT_JOIN} ), {lvl(TOP)} )",
                  estimate_text(f"And( {MIGHT_JOIN}, Not( {lvl(TOP)} ) )", f"{TOP}.Custom('HearsayMilStrength')", f"{TOP}.Custom('HearsayMilQuality')")),
        *([] if playset.PLAIN else MIV_VASSALS),
        add_visible(r'name = "icon_strength_balance"', DW_EXACT),
        (r'text = "\[DeclareWarInteractionWindow\.GetMilitaryStrength\]"', 1,
         (f'text = "[{COMPARE}]"\n' + f'\ttooltip = "[{DEF}.Custom(\'HearsayMilQuality\')]"').replace("\\", "\\\\")),
        (r"declare_war_progressbar = \{\}", 1, f'declare_war_progressbar = {{ visible = "[{DW_EXACT}]" }}'),
    ],
    "gui/window_war_overview.gui": [
        close_gaps,
        guard_box(r"WarOverviewWindow\.GetLeftSideComposition", LEFT_EXACT,
                  estimate_text(f"Not( {LEFT_EXACT} )", LEFT_RANGE, margin_left=7)),  # in line with the label above
        guard_box(r"WarOverviewWindow\.GetRightSideComposition", RIGHT_EXACT,
                  estimate_text(f"Not( {RIGHT_EXACT} )", RIGHT_RANGE, margin_left=7)),
        guard_box(r"WarParticipantItem\.GetComposition", lvl(WP),
                  estimate_text(f"Not( {lvl(WP)} )", f"{WP}.Custom('HearsayMilStrength')", f"{WP}.Custom('HearsayMilQuality')"), 2),
        add_visible(r'name = "icon_strength_balance"', f"And( {LEFT_EXACT}, {RIGHT_EXACT} )"),
    ],
    "gui/window_war_declared_overview.gui": [
        (r'(strength_balance = \{)(\s*\n\s*name = "strength_balance")', 1,
         r"\1" + f'\n\tvisible = "[And( {side_exact(WD, "attackers")}, {side_exact(WD, "defenders")} )]"' + r"\2"),
    ],
}
if playset.PLAIN:
    PATCHES = {rel: patches for rel, patches in PATCHES.items() if rel not in FROM_MODS}
    PATCHES["gui/window_knights.gui"] = [masked]  # a mod replaces it in the author's playset


def apply(base: pathlib.Path, patches, out: pathlib.Path, header: str = "") -> str:
    text = base.read_text(encoding="utf-8-sig")
    for patch in patches:
        if callable(patch):
            text = patch(text)
            continue
        regex, count, repl = patch
        found = len(re.findall(regex, text))
        if found != count:
            raise AnchorError(f"{base}: anchor {regex!r} matched {found} times, expected {count}")
        text = re.sub(regex, repl, text)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\ufeff" + header + text, encoding="utf-8")
    return text
