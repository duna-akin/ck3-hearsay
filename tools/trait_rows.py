"""Rows of trait icons that leave no gap for a hidden trait, so that nobody can count them.

Most unknown traits are not drawn at all; only a personality and an education keep a "?" (HearsayTraitGone).
A fixedgridbox places icons by their number, so a gap would tell of a hidden one: it becomes a dynamicgridbox,
which skips what is invisible.
"""
import re

GONE = "GuiScope.SetRoot( Character.MakeScope ).AddScope( 'trait', Trait.MakeScope ).Custom('HearsayTraitGone')"
DRAWN = f"StringIsEmpty( {GONE} )"
MODELS = (r"(?:TraitArrays\.GetTraits|CharacterListItem\.GetTraits|Character\.GetTraitsForCharacter"
          r"|MatchOffer\.GetInheritableTraitItems|\w+\.Get(?:Left|Right)?CommanderTraits)")
BOX = re.compile(r"\b(?P<kind>fixedgridbox|dynamicgridbox|flowcontainer|hbox|overlappingitembox)(?P<open>\s*\{|\s*=\s*\{)")


def _end(text: str, start: int) -> int:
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


def _row(kind: str, body: str) -> str | None:
    direct = _direct(body)
    if not re.search(rf'datamodel = "\[{MODELS}\]"', direct):
        return None
    item = re.search(r"\bitem = \{", direct)
    if not item:
        return None
    end = _end(body, item.end())
    inner = body[item.end():end - 1].strip()
    if "icon_trait" not in inner:
        return None
    head, tail = body[:item.start()], body[end:]
    if kind == "fixedgridbox":
        size = [re.search(rf"\b{p} = (\d+)", direct)[1] for p in ("addcolumn", "addrow")]
        inner = f'widget = {{\nsize = {{ {size[0]} {size[1]} }}\nvisible = "[{DRAWN}]"\n{inner}\n}}'
        rest = re.compile(r"[ \t]*\b(?:addcolumn|addrow|datamodel_reuse_widgets) = \w+[ \t]*\n")
        head, tail = rest.sub("", head), rest.sub("", tail)
        head, tail = (re.sub(r"\bmin_width = (\d+)", r"minimumsize = { \1 -1 }", t) for t in (head, tail))
    else:
        inner = _show_if_drawn(inner)
    skip = "" if re.search(r"\bignoreinvisible = yes", direct) else "\nignoreinvisible = yes"
    return f"{skip}{head}item = {{\n{inner}\n}}{tail}"


def close_gaps(text: str) -> str:
    out, at, found = [], 0, 0
    for m in BOX.finditer(text):
        if m.start() < at or "#" in text[text.rfind("\n", 0, m.start()) + 1:m.start()]:
            continue
        end = _end(text, m.end())
        new = _row(m["kind"], text[m.end():end - 1])
        if new is None:
            continue
        kind = "dynamicgridbox" if m["kind"] == "fixedgridbox" else m["kind"]
        out += [text[at:m.start()], kind, m["open"], new, "}"]
        at, found = end, found + 1
    if not found:
        raise ValueError("no row of traits found")
    return "".join(out) + text[at:]


# How many traits are drawn: sizing the row by the true number would tell it.
SHOWN = ("Select_int32( StringIsEmpty( Character.Custom('HearsayNatureVeil') ), GetDataModelSize(TraitArrays.GetTraits), "
         "FixedPointToInt( Character.MakeScope.ScriptValue('hearsay_traits_shown') ) )")


def size_by_shown(text: str) -> str:
    text = text.replace("GetDataModelSize(TraitArrays.GetTraits)", SHOWN)
    return text.replace("Not(IsDataModelEmpty( TraitArrays.GetTraits ))", f"GreaterThan_int32( {SHOWN}, '(int32)0' )")
