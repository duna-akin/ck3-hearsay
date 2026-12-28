"""Generates localization/replace/english/hearsay_skill_l_english.yml.

All data access happens in the two top-level keys (nested keys lose the GUI data context). They
compute an integer display code from the character's packed knowledge state (script value
hearsay_state), the skill's icon frame and its grade, then show the plain-text leaf key
HSY_V<code> (cell) or HSY_W<code> (tooltip).
"""

import itertools
import pathlib

import masks
from gen_sort import SKILLS
from hearsay_ranges import (CONFIDANT, GRADES, KNOWN, MARKS, RELIABLE, effective_offsets, grade_range, mark_of, mark_words,
                            range_text, range_words)

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "localization" / "replace" / "english" / "hearsay_skill_l_english.yml"

# As packed by hearsay_state: certainty * 60 + offsets (0-5), and at 2.5 the best skill * 6.
STATES = [s + o for s in (0, 60, 120, *range(150, RELIABLE, 6), RELIABLE, CONFIDANT) for o in range(6)]
MAX_FRAME = 9
FRAMES = range(MAX_FRAME + 1)
SKILL_NAMES = {1: "Diplomacy", 2: "Martial", 3: "Stewardship", 4: "Intrigue", 5: "Learning", 6: "Prowess"}
SOURCES = {1: "a faint rumor", 2: "rumor", 2.5: "common talk", 3: "a reliable account", 3.5: "their own confidences"}

STATE = masks.number("Character", "hearsay_state")
EXACT = masks.exact("Character")
FRAME = "Min_int32( SkillItem.GetFrame, '(int32)9' )"
GRADE = ("Min_int32( Divide_int32( Max_int32( Subtract_int32( SkillItem.GetValue, '(int32)1' ), '(int32)0' ), "
         "'(int32)4' ), '(int32)5' )")
# Where in the letter (hearsay_ranges.mark_of), told of confidants only: six states each.
MARK = (f"Min_int32( Subtract_int32( Max_int32( Subtract_int32( SkillItem.GetValue, '(int32)1' ), '(int32)0' ), "
        f"Multiply_int32( {GRADE}, '(int32)4' ) ), '(int32)3' )")
MARKED_STATE = (f"Add_int32( {STATE}, Select_int32( GreaterThanOrEqualTo_int32( {STATE}, '(int32){CONFIDANT}' ), "
                f"Multiply_int32( {MARK}, '(int32)6' ), '(int32)0' ) )")
# Known states are clamped to the first, whose leaves are empty: the exact branch shows the number,
# and the vague branch must still resolve to a defined key because both arguments are evaluated.
CLAMPED_STATE = f"Min_int32( {MARKED_STATE}, '(int32){KNOWN}' )"
CODE = (f"IntToString( Add_int32( Multiply_int32( Add_int32( Multiply_int32( {CLAMPED_STATE}, '(int32)10' ), {FRAME} ), "
        f"'(int32)6' ), {GRADE} ) )")


def gui_grade(value: int) -> int:
    """Python mirror of GRADE."""
    return min(max(value - 1, 0) // 4, 5)


def display_code(state: int, frame: int, value: int) -> int:
    """Python mirror of CODE."""
    if state >= CONFIDANT:
        state = min(state + 6 * mark_of(value), KNOWN)
    return (state * 10 + min(frame, MAX_FRAME)) * 6 + gui_grade(value)


def unpack(state: int) -> tuple[float, int, int, int]:
    """Certainty, best skill (frame - 1; told at 2.5 only) and the two offsets."""
    cert = state // 30 / 2 if state < CONFIDANT else 3.5
    best = (state - 150) // 6 if cert == 2.5 else 0
    return cert, best, state % 6 // 2, state % 2


def _leaves(state: int, frame: int, grade: int, mark: int = 1) -> tuple[str, str]:
    cert, best, o3, b = unpack(state)
    header = f"#T {SKILL_NAMES[frame]}#!\\n" if frame in SKILL_NAMES else ""
    if cert == 0:
        return ("#DIE1 #weak ?#!#!",
                f"{header}You know nothing reliable of this person's abilities.\\n"
                "#weak Spend time with them, or wait for word to reach your court.#!")
    sources = f"\\nYour sources: {SOURCES[cert]}."
    if cert == 3.5:
        return range_text(grade, grade, MARKS[mark]), f"{header}You know them to be {mark_words(grade, mark)}.{sources}"
    famed = cert == 2.5 and frame == best + 1
    low, high = (grade, grade) if famed else grade_range(grade, cert, *effective_offsets(o3, b, frame))
    return (range_text(low, high),
            f"{header}{'What they are best known for. ' * famed}Said to be {range_words(low, high)}.{sources}"
            + ("\\n#weak Spend time with them to learn more.#!" if cert < 3 else ""))


def build() -> dict[str, str]:
    keys = {
        "SKILL_ITEM_VALUE": (f"[Select_CString( {EXACT}, IntToString( SkillItem.GetValue ), "
                             f"Localize( Concatenate( 'HSY_V', {CODE} ) ) )]"),
        "SKILL_ITEM_TOOLTIP": (f"[Select_CString( {EXACT}, SkillItem.GetSkillBreakdownTooltip, "
                               f"Localize( Concatenate( 'HSY_W', {CODE} ) ) )]"
                               f"[Select_CString( {EXACT}, Concatenate( Localize( 'HEARSAY_TT_EFFECTS' ), "
                               "SkillItem.GetSkillEffects ), '' )]"),
        "HEARSAY_TT_EFFECTS": "\\n\\n#S Effects:#!\\n",
    }
    # Vanilla prints the true skill here (title window, tournaments).
    for skill in SKILLS:
        value, code = (f"IntToString( FixedPointToInt( Character.MakeScope.ScriptValue( 'hearsay_{v}_{skill}' ) ) )"
                       for v in ("skill", "code"))
        keys[f"CHARACTER_{skill.upper()}"] = (
            f"[Select_CString( {EXACT}, {value}, Localize( Concatenate( 'HSY_V', {code} ) ) )]")
    for state, frame, grade in itertools.product(STATES, FRAMES, range(len(GRADES))):
        for mark in range(len(MARKS) if state >= CONFIDANT else 1):
            code = ((state + 6 * mark) * 10 + frame) * 6 + grade
            keys[f"HSY_V{code}"], keys[f"HSY_W{code}"] = _leaves(state, frame, grade, mark)
    for frame, grade in itertools.product(FRAMES, range(len(GRADES))):
        code = (KNOWN * 10 + frame) * 6 + grade
        keys[f"HSY_V{code}"], keys[f"HSY_W{code}"] = "", ""
    return keys


def main() -> pathlib.Path:
    lines = ["\ufeffl_english:", " # GENERATED by tools/gen_loc.py, do not edit"]
    lines += [f' {key}: "{text}"' for key, text in build().items()]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return OUT


if __name__ == "__main__":
    print(main())
