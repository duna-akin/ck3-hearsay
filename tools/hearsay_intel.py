"""Gather Intelligence formulas, mirrored by common/script_values/hearsay_intel_values.txt."""

PROGRESS_BASE = 15  # monthly progress before skills (a step is 100)
PROGRESS_MIN = 5  # never slower than 20 months a step (except while lying low)
CATCH_BASE = 3  # monthly discovery chance, percent
CATCH_NO_AGENT = 2  # extra when no Foreign Agent is available
CATCH_MIN = 1
CATCH_MAX = 8
MAIN_VASSALS = 5  # step 4 covers this many of the target's strongest landed vassals


def monthly_progress(spymaster_intrigue: int, target_spymaster_intrigue: int, lying_low: bool) -> float:
    if lying_low:
        return 0
    return max(PROGRESS_MIN, PROGRESS_BASE + spymaster_intrigue - target_spymaster_intrigue / 2)


def catch_pct(agent_intrigue: int | None, target_spymaster_intrigue: int) -> float:
    a = 0 if agent_intrigue is None else agent_intrigue
    pct = CATCH_BASE + target_spymaster_intrigue / 5 - a / 5 + (CATCH_NO_AGENT if agent_intrigue is None else 0)
    return min(CATCH_MAX, max(CATCH_MIN, pct))


def months_per_step(spymaster_intrigue: int, target_spymaster_intrigue: int) -> float:
    return 100 / monthly_progress(spymaster_intrigue, target_spymaster_intrigue, False)
