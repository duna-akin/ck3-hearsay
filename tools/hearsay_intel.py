"""Gather Intelligence formulas, mirrored by common/script_values/hearsay_intel_values.txt."""

PROGRESS_BASE = 15  # monthly progress before skills (a step is 100)
PROGRESS_MIN = 5  # never slower than 20 months a step (except while lying low)
CATCH_BASE = 2.5  # monthly discovery chance with no Foreign Spy, percent
GUARD_SLOWS = 4  # monthly progress lost to an ordinary spymaster of theirs; a watchful one takes twice as much
WATCHFUL = 13  # intrigue from which their spymaster is watchful: grade B, so it tells no more than a faint rumor
GUARD_CATCHES = 0.5  # added for an ordinary spymaster of theirs; a watchful one adds twice as much
AGENT_CUTS = (0.5, 1, 1.5, 2, 2.5)  # cut by the spy's aptitude level (terrible .. excellent)
SPY_LANGUAGE = SPY_CULTURE = 3  # monthly progress for a spy who speaks the ruler's language / shares their culture
SPY_SPEED = 2  # monthly progress a spy adds per level, so 2-10
CATCH_MIN = 0.5
MAIN_VASSALS = 5  # step 4 covers this many of the target's strongest landed vassals


def guard(their_intrigue: int | None) -> int:
    """How well the target's spymaster guards them: 0 without one, 1 ordinary, 2 watchful."""
    return 0 if their_intrigue is None else 1 + (their_intrigue >= WATCHFUL)


def monthly_progress(spymaster_intrigue: int, their_intrigue: int | None, lying_low: bool,
                     agent_level: int | None = None) -> float:
    if lying_low:
        return 0
    spy = 0 if agent_level is None else SPY_SPEED * (agent_level + 1)
    return max(PROGRESS_MIN, PROGRESS_BASE + spymaster_intrigue + spy - GUARD_SLOWS * guard(their_intrigue))


def catch_pct(agent_level: int | None, their_intrigue: int | None) -> float:
    """agent_level: the Foreign Spy's aptitude level 0-4, or None with no available spy."""
    cut = 0 if agent_level is None else AGENT_CUTS[agent_level]
    return max(CATCH_MIN, CATCH_BASE + GUARD_CATCHES * guard(their_intrigue) - cut)


def months_per_step(spymaster_intrigue: int, their_intrigue: int | None) -> float:
    return 100 / monthly_progress(spymaster_intrigue, their_intrigue, False)
