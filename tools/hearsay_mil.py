"""Military-intelligence range logic (Python mirror of the generated script values)."""
import math

RATIOS = {1: 2.5, 2: 1.6, 3: 1.25}
U_STEPS = 11  # var:hearsay_mil_u is an int 0..10 meaning u/10


def _floor3(x: float) -> float:
    return math.floor(round(x * 1000, 6)) / 1000


def _ceil3(x: float) -> float:
    return math.ceil(round(x * 1000, 6)) / 1000


def factor_low(level: int, u: int) -> float:
    """R^(-u), rounded down to 3 decimals so the low bound never rises above the truth."""
    return _floor3(RATIOS[level] ** (-u / 10))


def factor_high(level: int, u: int) -> float:
    """R^(1-u), rounded up to 3 decimals so the high bound never drops below the truth."""
    return _ceil3(RATIOS[level] ** (1 - u / 10))


def _unit(v: float) -> int:
    for limit, unit in ((100000, 10000), (10000, 1000), (1000, 100), (100, 10)):
        if v >= limit:
            return unit
    return 1


def round_down_2sf(n: float) -> int:
    unit = _unit(n)
    return int(math.floor(n / unit) * unit)


def round_up_2sf(n: float) -> int:
    unit = _unit(n)
    return int(math.ceil(round(n / unit, 9)) * unit)


def mil_range(s: int, level: int, u: int) -> tuple[int, int]:
    """Bounds rounded outward to a unit chosen from the true value s (2 significant figures of s)."""
    unit = _unit(s)
    low = math.floor(s * factor_low(level, u) / unit) * unit
    high = math.ceil(round(s * factor_high(level, u) / unit, 9)) * unit
    return int(low), int(high)


def fmt_short(n: int) -> str:
    return str(int(n))


def fmt_range(low: int, high: int) -> str:
    """Display form of a range, mirrored by HearsayMilStrength: plain below 1000; else one shared K,
    0.1K steps below 10K, 1K steps above. Low rounds down and high up, so the range stays true."""
    if high < 1000:
        return f"{int(low)}-{int(high)}"
    if high >= 10000:
        return f"{math.floor(low / 1000)}-{math.ceil(round(high / 1000, 9))}K"
    a = math.floor(round(low / 100, 9)) / 10
    b = math.ceil(round(high / 100, 9)) / 10
    return f"{a:g}-{b:g}K"


# Army quality thresholds (shared with the generated script values and custom localization).
MIX_LOW = 15  # men-at-arms share below this: "mostly levies"
MIX_HIGH = 40  # up to this: "a mix"; above: "known for their trained soldiers"
SOME_MIN_PCT = 10  # largest type mentioned when it is at least this share of the host
BAND = 20  # width of the men-at-arms share band at Estimate level
MIX_PHRASES = (
    "Said to be mostly levies",
    "Said to field a mix of levies and trained soldiers",
    "Said to be known for their trained soldiers",
)


def maa_share(others: int, counts: dict[str, int]) -> float:
    total = others + sum(counts.values())
    return 100 * sum(counts.values()) / total if total else 0.0


def faint_phrase(others: int, counts: dict[str, int]) -> str:
    share = maa_share(others, counts)
    phrase = MIX_PHRASES[0] if share < MIX_LOW else MIX_PHRASES[1] if share <= MIX_HIGH else MIX_PHRASES[2]
    total = others + sum(counts.values())
    if counts:
        top = max(counts, key=lambda t: counts[t])
        if counts[top] > 0 and counts[top] * 100 >= SOME_MIN_PCT * total:
            phrase += f", with some {top}"
    return phrase + "."


def share_band(share: float) -> tuple[int, int]:
    lo = min(int(share // BAND) * BAND, 100 - BAND)
    return lo, lo + BAND
