"""Gather Intelligence formulas, mirrored by common/script_values/hearsay_intel_values.txt."""

PROGRESS_BASE = 15  # monthly progress before skills (a step is 100)
PROGRESS_MIN = 5  # never slower than 20 months a step (except while lying low)
CATCH_BASE = 5  # monthly discovery chance with no Foreign Agent, percent
AGENT_CUTS = (1, 2, 3, 4, 5)  # cut by the agent's aptitude level (terrible .. excellent)
CATCH_MIN = 1
CATCH_MAX = 8
MAIN_VASSALS = 5  # step 4 covers this many of the target's strongest landed vassals


def monthly_progress(spymaster_intrigue: int, target_spymaster_intrigue: int, lying_low: bool) -> float:
    if lying_low:
        return 0
    return max(PROGRESS_MIN, PROGRESS_BASE + spymaster_intrigue - target_spymaster_intrigue / 2)


def catch_pct(agent_level: int | None, target_spymaster_intrigue: int) -> float:
    """agent_level: the Foreign Agent's aptitude level 0-4, or None with no available agent."""
    cut = 0 if agent_level is None else AGENT_CUTS[agent_level]
    return min(CATCH_MAX, max(CATCH_MIN, CATCH_BASE + target_spymaster_intrigue / 5 - cut))


def months_per_step(spymaster_intrigue: int, target_spymaster_intrigue: int) -> float:
    return 100 / monthly_progress(spymaster_intrigue, target_spymaster_intrigue, False)
