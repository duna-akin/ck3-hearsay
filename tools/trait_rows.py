"""Rows of trait icons that leave no gap for a hidden trait, so that nobody can count them.

Most unknown traits are not drawn at all; only a personality and an education keep a "?" (HearsayTraitGone).
A fixedgridbox places icons by their number, so a gap would tell of a hidden one. A dynamicgridbox puts the icon after
a hidden one back on the first place, on top of what is there (seen in game). So a row becomes a flowcontainer, which
vanilla uses for lists with hidden items. Only rows of commander traits stay grids: those are hidden all or none.
"""
import re

VEIL, GONE, MARK = (f"GuiScope.SetRoot( Character.MakeScope ).AddScope( 'trait', Trait.MakeScope ).Custom('HearsayTrait{n}')"
                    for n in ("Veil", "Gone", "Mark"))
DRAWN = f"StringIsEmpty( {GONE} )"
MODELS = (r"(?:TraitArrays\.GetTraits|CharacterListItem\.GetTraits|Character\.GetTraitsForCharacter"
          r"|MatchOffer\.GetInheritableTraitItems|\w+\.Get(?:Left|Right)?CommanderTraits)")
BOX = re.compile(r"\b(?P<kind>fixedgridbox|dynamicgridbox|flowcontainer|hbox|overlappingitembox)(?P<open>\s*\{|\s*=\s*\{)")


def block_end(text: str, start: int) -> int:
    """Index after the brace that closes the block whose content starts at start."""
    depth, i = 1, start
    while depth:
        c = text[i]
        if c == '"':
            i = text.index('"', i + 1)
        elif c == "#":
            i = text.index("\n", i)
        elif c in "{}":
            depth += 1 if c == "{" else -1
        i += 1
    return i


def _direct(body: str) -> str:
    """body with everything inside nested blocks blanked, positions kept."""
    out, depth, i = list(body), 0, 0
    while i < len(body):
        c, j = body[i], i + 1
        if c == '"':
            j = body.index('"', i + 1) + 1
        elif c == "#":
            j = body.find("\n", i) if "\n" in body[i:] else len(body)
        elif c == "}":
            depth -= 1
        if depth or c == "#":
            out[i:j] = [x if x == "\n" else " " for x in body[i:j]]
        if c == "{":
            depth += 1
        i = j
    return "".join(out)


def _show_if_drawn(widget: str) -> str:
    """widget: `name = { ... }`. Adds the condition to its own visibility."""
    start = widget.index("{") + 1
    body = widget[start:-1]
    direct = _direct(body)
    old = re.search(r'\bvisible = "\[(.*?)\]"', direct)
    if old:
        return widget[:start] + body[:old.start()] + f'visible = "[And( {old[1]}, {DRAWN} )]"' + body[old.end():] + "}"
    contexts = list(re.finditer(r'datacontext = "[^"]*"', direct))
    at = contexts[-1].end() if contexts else 0  # the condition needs the character and the trait
    return widget[:start] + body[:at] + f'\nvisible = "[{DRAWN}]"' + body[at:] + "}"


def _row(kind: str, body: str) -> tuple[str, str] | None:
    """The new kind of container and what is in it."""
    direct = _direct(body)
    if not re.search(rf'datamodel = "\[{MODELS}\]"', direct):
        return None
    item = re.search(r"\bitem = \{", direct)
    if not item:
        return None
    end = block_end(body, item.end())
    inner = body[item.end():end - 1].strip()
    if "icon_trait" not in inner:
        return None
    head, tail = body[:item.start()], body[end:]
    skip = "" if re.search(r"\bignoreinvisible = yes", direct) else "\nignoreinvisible = yes"
    if kind != "fixedgridbox":
        return kind, f"{skip}{head}item = {{\n{_show_if_drawn(inner)}\n}}{tail}"
    size = [re.search(rf"\b{p} = (\d+)", direct)[1] for p in ("addcolumn", "addrow")]
    if "CommanderTraits" in direct:
        visible = f'visible = "[{DRAWN}]"'
        head, tail = (re.sub(r"[ \t]*\b(?:addcolumn|addrow|datamodel_reuse_widgets) = \w+[ \t]*\n", "", t) for t in (head, tail))
        return "dynamicgridbox", f"{skip}{head}item = {{\nwidget = {{\nsize = {{ {size[0]} {size[1]} }}\n{visible}\n{inner}\n}}\n}}{tail}"

    blocks = list(SLOT_BLOCK.finditer(head + tail))
    cols, rows = _slots(head + tail)
    # A row whose size follows the number of drawn icons needs no limit, and its limit would count hidden ones.
    limit = cols * rows if cols and rows and "GetDataModelSize(" not in direct else None
    visible = f'visible = "[{_shown(limit)}]"'
    wrap = f"\nwrap_count = {cols}" if cols and rows != 1 else ""
    if blocks:
        visible = f'block "{CAP}" {{ {visible} }}'
        if blocks[0]["name"] == "gridbox_items":
            wrap = ""  # windows change it through the block
    head, tail = (SLOT.sub("", SLOT_BLOCK.sub(_container_block, t)) for t in (head, tail))
    item = f"item = {{\nwidget = {{\nsize = {{ {size[0]} {size[1]} }}\n{visible}\n{inner}\n}}\n}}"
    if not re.search(r"(?<!\w)size = \{", direct):
        return "flowcontainer", f"{skip}{wrap}{head}{item}{tail}"
    # A flowcontainer is as large as its icons; the box keeps the size of the row.
    model = re.search(r'datamodel = "[^"]*"', head)[0]
    return "widget", (head.replace(model, "") + f"flowcontainer = {{{skip}{wrap}\n{model}\n{item}\n}}" + tail)


SLOT = re.compile(r"[ \t]*\b(?:addcolumn|addrow|datamodel_reuse_widgets|datamodel_wrap|maxhorizontalslots|maxverticalslots"
                  r"|flipdirection|setitemsizefromcell) = \w+[ \t]*\n?")
SLOT_BLOCK = re.compile(r'\b(?P<how>block|blockoverride)\s+"(?P<name>horizontal_slots|gridbox_items)"\s*\{(?P<body>[^{}]*)\}')
CAP = "hearsay_trait_cap"


def _slots(text: str) -> tuple[int | None, int | None]:
    cols = [int(n) for n in re.findall(r"\b(?:datamodel_wrap|maxhorizontalslots) = (\d+)", text)]
    rows = re.search(r"\bmaxverticalslots = (\d+)", text)
    return min(cols, default=None), int(rows[1]) if rows else None


def _shown(limit: int | None) -> str:
    return f"And( LessThan_int32( PdxGuiWidget.GetIndexInDataModel, '(int32){limit}' ), {DRAWN} )" if limit else DRAWN


def _container_block(m) -> str:
    """The slots of a row that windows may change, in the words of a flowcontainer."""
    if m["name"] == "horizontal_slots":
        return ""
    return f'{m["how"]} "{m["name"]}" {{ {SLOT.sub("", m["body"]).strip()} wrap_count = {_slots(m["body"])[0]} }}'


def slot_overrides(text: str) -> str:
    """Where a window changes the slots of a row."""
    def change(m):
        if m["how"] == "block":
            return m[0]
        cols, rows = _slots(m["body"])
        rows = 1 if m["name"] == "horizontal_slots" else rows
        cap = f'blockoverride "{CAP}" {{ visible = "[{_shown(cols * rows)}]" }}'
        return "\n".join(filter(None, (_container_block(m), cap)))
    return SLOT_BLOCK.sub(change, text)


def close_gaps(text: str) -> str:
    out, at, found = [], 0, 0
    for m in BOX.finditer(text):
        if m.start() < at or "#" in text[text.rfind("\n", 0, m.start()) + 1:m.start()]:
            continue
        end = block_end(text, m.end())
        new = _row(m["kind"], text[m.end():end - 1])
        if new is None:
            continue
        out += [text[at:m.start()], new[0], m["open"], new[1], "}"]
        at, found = end, found + 1
    if not found:
        raise ValueError("no row of traits found")
    return slot_overrides("".join(out) + text[at:])


# How many traits are drawn: sizing the row by the true number would tell it.
SHOWN = ("Select_int32( StringIsEmpty( Character.Custom('HearsayNatureVeil') ), GetDataModelSize(TraitArrays.GetTraits), "
         "FixedPointToInt( Character.MakeScope.ScriptValue('hearsay_traits_shown') ) )")


def size_by_shown(text: str) -> str:
    text = text.replace("GetDataModelSize(TraitArrays.GetTraits)", SHOWN)
    return text.replace("Not(IsDataModelEmpty( TraitArrays.GetTraits ))", f"GreaterThan_int32( {SHOWN}, '(int32)0' )")
