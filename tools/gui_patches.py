"""Anchored patches that turn winning GUI files into Hearsay's copies.

Each patch is (regex, expected_count, replacement). The replacement is a re.sub template
(\\g<0>, \\1 ...). A regex that matches a different number of times than expected raises
AnchorError naming the file and the anchor, and nothing is written.
"""
import pathlib
import re

from gen_sort import SKILLS, lists, place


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

# The list is being sorted by one of the five skills.
SKILL_SORT = f"Or{len(SKILLS)}( " + ", ".join(
    f"CharacterSelectionList.IsSortingBySkill('(int32){i}')" for i in range(len(SKILLS))) + " )"

PLAYER = "GuiScope.SetRoot( GetPlayer.MakeScope )"
BUILDING = "CharacterSelectionList.IsBuildingList"
SHOWN = "IntToString( CharacterSelectionList.NumberOfShownCharacters )"


def flag(name: str) -> str:
    return f"GetVariableSystem.Exists( '{name}' )"


def run(gui: str, scope: str = "") -> str:
    return f"GetScriptedGui('{gui}').Execute( {PLAYER}{scope}.End )"


def watcher(visible: str, *start: str, context: str = "", wait: float = 0, midway: str = "", finish: tuple = (), also: str = "",
            also_run: tuple = ()) -> str:
    """An empty widget that acts each time `visible` turns true, or `wait` seconds after.

    Without visible_at_creation = no, _show does not run for a widget created visible. The wait has two steps so
    that at least two frames pass, however slow they are; `midway` runs between them. `also` names a state that
    does the same as _show, for items: whether _show runs when only a parent is shown again is not certain. `also_run` runs in that state only.
    """
    lines = "".join(f'\t\ton_start = "[{s}]"\n' for s in start)
    extra = "".join(f'\t\ton_start = "[{s}]"\n' for s in also_run)
    end = "".join(f'\t\ton_finish = "[{s}]"\n' for s in finish)
    half = f'\t\ton_start = "[{midway}]"\n' if midway else ""
    if wait:
        states = (f"\tstate = {{\n\t\tname = _show\n\t\tnext = hearsay_wait\n\t\tduration = {wait / 2}\n{lines}\t}}\n"
                  f"\tstate = {{\n\t\tname = hearsay_wait\n\t\tduration = {wait / 2}\n{half}{end}\t}}\n")
    else:
        states = "".join(f"\tstate = {{\n\t\tname = {n}\n{lines}{more}\t}}\n" for n, more in (("_show", ""), (also, extra)) if n)
    data = f'\tdatacontext = "[{context}]"\n' if context else ""
    return (f'widget = {{\n\tsize = {{ 0 0 }}\n{data}\tvisible_at_creation = no\n\tvisible = "[{visible}]"\n{states}}}\n')


def each(visible: str, model: str, item: str) -> str:
    """An item for each member of an engine list."""
    shown = f'\tvisible_at_creation = no\n\tvisible = "[{visible}]"\n' if visible else ""
    return (f'widget = {{\n\tsize = {{ 0 0 }}\n{shown}\tvbox = {{\n\t\tdatamodel = "[{model}]"\n'
            f"\t\titem = {{\n{item}\t\t}}\n\t}}\n}}\n")


# Sorts that would rank everyone by what is hidden, with no belief of our own to offer instead.
CLOSED_SORTS = ("SORT_MILITARY_STRENGTH", "CHARACTER_SORT_ALL_SKILLS", "ALLIANCE_POWER_SORT")
SORT_OPTIONS = ('blockoverride "sort_dropdown" {\n\tdropdown_sort_characterlist = {\n\t\tblockoverride "hearsay_sort_option" {\n'
                f'\t\t\tvisible = "[Not( Or{len(CLOSED_SORTS)}( '
                + ", ".join(f"EqualTo_string( CharacterListSortItem.GetName, Localize('{key}') )" for key in CLOSED_SORTS)
                + ' ) )]"\n\t\t}\n\t}\n}\n')

PEOPLE = "CharacterSelectionList.GetList"


def count_text(visible: str, key: str) -> str:
    return (f'\t\ttext_single = {{\n\t\t\tvisible = "[{visible}]"\n\t\t\ttext = "{key}"\n'
            '\t\t\talign = center|nobaseline\n\t\t\tdefault_format = "#low"\n\t\t}\n')


class Search:
    """Search by trait and sort by skill as the player knows them, for the windows of one kind (gen_sort.KINDS)."""

    def __init__(self, kind: str):
        self.kind = kind
        self.lists = lists(kind)
        self.ready, self.trait, self.found = (f"hearsay_{kind}_{n}" for n in ("ready", "trait", "found"))
        self.restart = [f"GetVariableSystem.Clear( '{n}' )" for n in (self.ready, self.found)]
        # Our own list replaces the engine's while a hidden trait is searched for or a skill sorts it.
        self.ours = f"Or( {SKILL_SORT}, {flag(self.trait)} )"
        self.ascending = f"And( {SKILL_SORT}, CharacterSelectionList.GetSortOrder )"
        self.empty = (f"And3( {self.ours}, {flag(self.found)}, "
                      f"IsDataModelEmpty( GetPlayer.MakeScope.GetList('{self.lists['desc']}') ) )")

    def _changed(self, name: str, value: str) -> str:
        """Start over when `value` is not what it was."""
        key = f"hearsay_{self.kind}_{name}"
        return watcher(f"Not( GetVariableSystem.HasValue( '{key}', {value} ) )",
                       f"GetVariableSystem.Set( '{key}', {value} )", *self.restart)

    def steps(self) -> str:
        kind, ready, trait, found = self.kind, self.ready, self.trait, self.found
        collect = f"And4( Not( {BUILDING} ), {flag(ready)}, Not( {flag(found)} ), {self.ours} )"
        spot = ".AddScope( 'hearsay_place', MakeScopeValue( IntToFixedPoint( PdxGuiWidget.GetIndexInDataModel ) ) )"
        who = "UIntToString( CharacterListItem.GetCharacter.GetID )"
        return "".join((
            "# Hearsay: search by trait and sort by skill as the player knows them (tools/gui_patches.py)\n",
            # 1. Start over whenever the engine's list may have changed: its size, its order or its ends.
            watcher(BUILDING, *self.restart),
            self._changed("count", SHOWN),
            each("", f"DataModelFirst( {PEOPLE}, Min_int32( '(int32)1', GetDataModelSize( {PEOPLE} ) ) )",
                 self._changed("first", who)),
            each("", f"DataModelLast( {PEOPLE}, Min_int32( '(int32)1', GetDataModelSize( {PEOPLE} ) ) )",
                 self._changed("last", who)),
            watcher("CharacterSelectionList.GetSortOrder", *self.restart),
            watcher("Not( CharacterSelectionList.GetSortOrder )", *self.restart),
            *(watcher(f"CharacterSelectionList.IsSortingBySkill('(int32){i}')", *self.restart) for i in range(len(SKILLS))),
            watcher(f"Not( {SKILL_SORT} )", *self.restart),
            watcher(f"And( Not( {BUILDING} ), Not( {flag(ready)} ) )", run(f"hearsay_{kind}_begin"), wait=0.04,
                    finish=(f"GetVariableSystem.Clear( '{trait}' )", f"GetVariableSystem.Set( '{ready}', 'yes' )")),
            # 2. Which hidden traits are searched for?
            # On the item itself, with the flag in its own condition: an unselected trait must never count.
            each("", "CharacterSelectionList.GetMatchedPatterns", watcher(
                f"And3( {flag(ready)}, PatternItem.IsTrait, PatternItem.IsSelected )",
                "GetVariableSystem.Set( Select_CString( StringIsEmpty( " + PLAYER + ".AddScope( 'trait', "
                "PatternItem.GetTrait.MakeScope ).Custom('HearsayTraitSearch') ), "
                f"'hearsay_open_trait', '{trait}' ), 'yes' )",
                run(f"hearsay_{kind}_trait", ".AddScope( 'trait', PatternItem.GetTrait.MakeScope )"))),
            # 3. Collect everyone who passed the filters.
            each(collect, PEOPLE, watcher(
                "Character.IsValid", run(f"hearsay_{kind}_found", ".AddScope( 'hearsay_candidate', Character.MakeScope )" + spot),
                context="CharacterListItem.GetCharacter", also=f"hearsay_{kind}_collect",
                also_run=(run("hearsay_finder_found_dead", ".AddScope( 'hearsay_candidate', Character.MakeScope )"),)
                if kind == "finder" else ())),
            watcher(collect, wait=0.2, midway=f"PdxGuiTriggerAllAnimations('hearsay_{kind}_collect')",
                    finish=(f"GetVariableSystem.Set( '{found}', 'yes' )",)),
            # 4. Make the list to show.
            watcher(f"And( {flag(found)}, Not( {SKILL_SORT} ) )", run(f"hearsay_{kind}_sort_none")),
            *(watcher(f"And( {flag(found)}, CharacterSelectionList.IsSortingBySkill('(int32){i}') )",
                      run(f"hearsay_{kind}_sort_{skill}")) for i, skill in enumerate(SKILLS)),
        ))

    def grids(self, cell: tuple[int, int], item: str) -> str:
        return "".join(
            f'fixedgridbox = {{\n\tname = "{name}"\n\taddcolumn = {cell[0]}\n\taddrow = {cell[1]}\n'
            f"\tdatamodel_reuse_widgets = yes\n\tdatamodel = \"[GetPlayer.MakeScope.GetList('{name}')]\"\n"
            f'\tvisible = "[And3( {self.ours}, {flag(self.found)}, {order} )]"\n\titem = {{\n{item}\t}}\n}}\n'
            for name, order in ((self.lists["desc"], f"Not( {self.ascending} )"), (self.lists["asc"], self.ascending)))

    def note(self) -> str:
        return (f'\ttext_single = {{\n\t\tvisible = "[{self.ours}]"\n'
                f"\t\ttext = \"[SelectLocalization( {SKILL_SORT}, 'hearsay_sort_note', 'hearsay_search_note' )]\"\n"
                '\t\tdefault_format = "#low"\n\t}\n')

    def count(self) -> str:
        return ('blockoverride "character_count" {\n\thbox = {\n\t\tlayoutpolicy_horizontal = growing\n\t\tmargin = { 25 5 }\n'
                "\t\tmargin_bottom = 8\n\t\tspacing = 5\n\t\texpand = {}\n"
                "\t\twidget = {\n\t\t\tsize = { 20 15 }\n\t\t\twarning_icon = {\n\t\t\t\tsize = { 25 25 }\n"
                '\t\t\t\tvisible = "[Not( CharacterSelectionList.IsAllDefault )]"\n\t\t\t\ttooltip = "CHARACTER_FINDER_FILTER_SET"\n'
                "\t\t\t\tposition = { -3 -5 }\n\t\t\t}\n\t\t}\n"
                + count_text(f"Not( {self.ours} )", "CHARACTER_FINDER_COUNT")
                + count_text(self.ours, f"hearsay_{self.kind}_count") + "\t}\n}\n")

    def trait_search(self) -> str:
        """Hidden traits may be searched for here: a click starts the search over at once."""
        clicks = (f"GetVariableSystem.Set( '{self.trait}', 'yes' )", *self.restart)
        return ('blockoverride "hearsay_trait_search" {}\nblockoverride "hearsay_trait_search_type" {\n'
                '\ttext = "[PatternItem.GetType]"\n}\nblockoverride "hearsay_trait_search_click" {\n'
                + "".join(f'\tonclick = "[{s}]"\n' for s in clicks) + "}\n")

    def patches(self, context: str, cell: tuple[int, int], item: str) -> list:
        """What every window needs. `context` = its CharacterSelectionList, when the window itself has none."""
        steps = self.steps()
        if context:
            steps = f'widget = {{\n\tsize = {{ 0 0 }}\n\tdatacontext = "[{context}]"\n{steps}}}\n'
        end = f'\n\t\ton_start = "[{run(f"hearsay_{self.kind}_begin")}]"'
        return [
            (r"(name = _show\s*\n\s*using = Animation_FadeIn_Quick)", 1,
             lambda m: m.group(1) + "".join(f'\n\t\ton_start = "[{s}]"' for s in self.restart)),
            (r"(name = _hide\s*\n\s*using = Animation_FadeOut_Quick)", 1, lambda m: m.group(1) + end),
            (r"\n\tvbox = \{\s*\n\s*using = Window_Margins", 1, lambda m: "\n" + steps + m.group(0)),
            (r'visible = "\[Not\(CharacterSelectionList\.IsBuildingList\)\]"', 1,
             f'visible = "[And( Not( {BUILDING} ), Not( {self.ours} ) )]"'),
            (r'blockoverride "container_implementation" \{', 1, lambda m:
             self.count() + SORT_OPTIONS + m.group(0) + "\n" + self.grids(cell, item)),
            (r"\n\twindow_character_filter = \{", 1, lambda m: m.group(0) + "\n" + self.trait_search()),
        ]


FINDER_SEARCH = Search("finder")
FINDER = FINDER_SEARCH.patches("", (630, 92), "\t\thearsay_known_list_item = {\n\t\t\tsize = { 630 94 }\n\t\t}\n") + [
    (r'visible = "\[Not\( CharacterSelectionList\.HasItems \)\]"', 1,
     f'visible = "[Or( Not( CharacterSelectionList.HasItems ), {FINDER_SEARCH.empty} )]"'),
    (r'blockoverride "character_count" \{', 1, lambda m:
     'blockoverride "special_character" {\n' + FINDER_SEARCH.note() + "}\n" + m.group(0)),
]


PICKER_SEARCH = Search("picker")
UNVEILED = 'blockoverride "hearsay_sort_stranger" { visible = no } blockoverride "hearsay_sort_known" {}'


def picker_row(size: tuple[int, int]) -> str:
    """The engine's own row for someone in our list, taken from their place in the engine's list.

    Only such a row can be clicked. Should the place be out of date, the row stays empty rather than show another.
    """
    spot = f"FixedPointToInt( Scope.GetCharacter.MakeScope.Var('{place('picker')}').GetValue )"
    size_of = f"GetDataModelSize( {PEOPLE} )"
    model = (f"DataModelSkipFirst( DataModelFirst( {PEOPLE}, Min_int32( Add_int32( {spot}, '(int32)1' ), {size_of} ) ), "
             f"Min_int32( {spot}, {size_of} ) )")
    return (f'\t\twidget = {{\n\t\t\tsize = {{ {size[0]} {size[1]} }}\n\t\t\tvbox = {{\n\t\t\t\tdatamodel = "[{model}]"\n'
            "\t\t\t\titem = {\n\t\t\t\t\twidget_character_list_item = {\n"
            f"\t\t\t\t\t\tsize = {{ {size[0]} {size[1]} }}\n"
            '\t\t\t\t\t\tvisible = "[ObjectsEqual( Scope.GetCharacter, CharacterListItem.GetCharacter )]"\n'
            # Strangers stand last in no telling order, so there is nothing to veil.
            f"\t\t\t\t\t\t{UNVEILED}\n"
            "\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t}\n\t\t}\n")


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

PATCHES = {
    "gui/window_character_finder.gui": FINDER,
    "gui/interaction_marriage.gui": MARRIAGE,
    "gui/interaction_concubine.gui": CONCUBINE,
    "gui/interaction_templates.gui": CHOSEN_ROW,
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
