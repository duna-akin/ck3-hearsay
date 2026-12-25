"""Letter-grade range logic for Hearsay. Drives tools/gen_loc.py."""

GRADES = ["F", "D", "C", "B", "A", "S"]
GRADE_BOUNDS = [(None, 4), (5, 8), (9, 12), (13, 16), (17, 20), (21, None)]
GRADE_FORMATS = ["weak", "weak", None, "P", "color_goldy_yellow", "color_porple"]
GRADE_WORDS = ["Terrible", "Poor", "Average", "Good", "Excellent", "Exceptional"]
SPAN = {1: 3, 2: 2, 3: 1}
TOP = len(GRADES) - 1


def grade_of(value: int) -> int:
    for index, (_, high) in enumerate(GRADE_BOUNDS):
        if high is None or value <= high:
            return index
    raise AssertionError("unreachable")


def effective_offsets(o3: int, b: int, frame: int) -> tuple[int, int]:
    return (o3 + frame) % 3, (b + frame) % 2


def grade_range(grade: int, cert: int, o3e: int, be: int) -> tuple[int, int]:
    span = SPAN[cert]
    # Offsets of the true grade inside the span, chosen so narrower ranges nest in wider ones.
    offset = {3: o3e, 2: (o3e // 2) if o3e != 1 else be, 1: 0}[span]
    low, high = grade - offset, grade - offset + span - 1
    if high > TOP:
        low, high = low - (high - TOP), TOP
    if low < 0:
        low, high = 0, high - low
    return low, high


def _letter(index: int) -> str:
    fmt = GRADE_FORMATS[index]
    return GRADES[index] if fmt is None else f"#{fmt} {GRADES[index]}#!"


def range_text(low: int, high: int) -> str:
    # Size 14 (vanilla format DIE1) and a hyphen keep the range inside the skill cells.
    inner = _letter(low) if low == high else f"{_letter(low)}-{_letter(high)}"
    return f"#DIE1 {inner}#!"


def range_words(low: int, high: int) -> str:
    if low == high:
        return GRADE_WORDS[low]
    return f"between {GRADE_WORDS[low]} and {GRADE_WORDS[high]}"
