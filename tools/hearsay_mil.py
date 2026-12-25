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
    return round_down_2sf(s * factor_low(level, u)), round_up_2sf(s * factor_high(level, u))


def fmt_short(n: int) -> str:
    return str(int(n))
