# Hearsay: Gather Intelligence (spymaster task) — design

## Intent

Hearsay hides rivals' skills and army strength behind levels of certainty. So far the player only
learns passively: court, family, marriages, wars, battles, rumors. This adds one deliberate tool:
point your spymaster at a ruler and, over months, learn about their realm. It exists mostly to plan
wars (foreign, and wars against fellow vassals under the same liege), and secondly to vet marriages.

## Goals

- A spymaster council task, **Gather Intelligence**, aimed at a county. The target is **the holder
  of that county**, not their top liege: a vassal planning a war on a neighbouring fellow vassal
  spies on that vassal.
- The task reveals in a fixed order, one step per completed progress bar:
  1. Army: rough estimate (military level at least 2, "an estimate").
  2. The target's skills (certainty at least 3, "Reliable account").
  3. Their council and primary heir (certainty at least 3).
  4. Their main vassals (certainty at least 3).
  5. Army: better estimate (military level 3, "good intelligence").
- A step that would teach nothing new is skipped and costs no time.
- Never certainty: the task caps at certainty 3 and military level 3. Exact knowledge still needs
  real contact (court, vassalage, battle).
- Pace from your spymaster's intrigue; the target's spymaster pushes back.
- Risk: the operation can be discovered. Who suffers depends on whether you appointed an agent, and
  what happens to the agent depends on the target's personality.
- New court position **Foreign Agent**: the person your spymaster actually sends.
- Fellow vassals start at "an estimate" (level 2) of each other's armies instead of "good
  intelligence" (level 3), so the task matters for internal wars too.

## Non-goals

- No new GUI files. Everything goes through council task, court position, event and loc systems.
- AI rulers do not use the task or the position.
- No decay of knowledge over time (unchanged from v1).
- No spying on yourself, your vassals or your lieges (their armies are already exact).

## Anti-goals

- A task that teaches everything about everyone: the other knowledge sources must stay useful.
  One target at a time, slow, capped below certainty.
- Leaking exact numbers through task tooltips or reports (reports name what you learned in
  Hearsay's own words, never the hidden values).

## Approaches considered

- **A. Council task with a county target** (chosen). Copies vanilla `task_fabricate_claim`:
  `task_type = task_type_county`, `county_target = all`, `task_progress = task_progress_percentage`,
  `restart_on_finish = yes`, `progress = {}`, `on_finish_task_county`, `monthly_on_action`. Gets the
  map county picker, progress bar and monthly hook for free; touches no GUI. Cost: you pick a county,
  not a ruler; the spymaster cannot disrupt schemes at the same time.
- **B. "Send Foreign Agent" character interaction.** Targets the ruler directly but has no progress
  bar without new GUI, and sidelines the spymaster. Rejected.
- **C. Hostile scheme "Gather Intelligence".** Free discovery/agents/phases, but scheme agents replace
  the Foreign Agent position and it uses a scheme slot. Rejected.

The player picked A.

## Design

### Target

- `scope:county.holder`. Valid when the holder is not the player, not a vassal-or-below of the
  player, and not one of the player's lieges (`hearsay_mil_auto_exact_trigger = no`).
- The task's description names the target before the player confirms.
- Steps done are stored **on the target** (e.g. `var:hearsay_intel_step`), so switching away and back
  resumes at the next step; only the current bar's partial progress is lost.

### Steps

| Step | Who | Raises to |
|---|---|---|
| 1 | target | military level 2 |
| 2 | target | skill certainty 3 |
| 3 | target's councillors and primary heir | certainty 3 |
| 4 | up to 5 of the target's direct landed vassals, strongest first (`current_military_strength`) | certainty 3 |
| 5 | target | military level 3 |

Raises go through the existing writers only (`hearsay_set_mil_at_least_effect`,
`hearsay_set_cert_at_least_effect`), so the lint rule on writers still holds. A step is skipped when
every character it covers is already at or above its level (or there is nobody, e.g. no council).
After step 5 (or when nothing is left), the task ends: the spymaster is put back on a vanilla task
with `set_council_task` (the builder picks which; Disrupt Schemes is the obvious default).

### Pace

- One bar per step. Target: about **3–6 months per step** for an average spymaster (intrigue ~10)
  against an average target spymaster. Better spymaster faster; a strong target spymaster slower;
  never stops entirely except while lying low (below).
- The builder fits the `progress` formula to that target, using `task_fabricate_claim` as the model.

### Discovery

- Monthly roll while the task runs. Base **2–4%**, about **1%** for a good agent against a weak
  target spymaster, capped at **8%**. Agent intrigue lowers it; target spymaster intrigue raises it;
  no agent appointed raises it.
- **On discovery** (all cases): opinion modifier on the target towards the player (caught spying,
  around -25 for 5 years), and the network **lies low for 3 months** (progress 0). *Builder's note:
  the engine has no effect to reduce a council task's progress; lying low is the cost of losing the
  step's progress.*
- **No agent appointed**: nameless informants are caught; nothing else.
- **Agent appointed**: the agent is caught.
  - Target has any of `sadistic`, `callous`, `paranoid`, `vengeful`, `wrathful`: the target
    imprisons the agent (normal prison rules afterwards: ransom, torture, execution, release).
  - Otherwise: the agent is expelled home with a temporary "Disgraced agent" modifier (a few years;
    builder picks the penalty, e.g. intrigue and prestige).
  - An event tells the player what happened and why ("a cruel man…" / "she sent them home").

### Foreign Agent court position

- One slot, small salary (in line with minor vanilla positions), aptitude from intrigue.
- Shown only to the player (`is_ai = no` in `is_shown`), for every government the player can have,
  including celestial courts. *Spike: confirm it appears in the player's celestial court.*
- Effect: lowers the discovery chance (above). Holds no other bonus.

### Reports

- Each finished step: a short message, "Your agent reports from <target>: …", naming what was learned
  in Hearsay's words (e.g. "an estimate of their host", "a reliable account of their council").
- Discovery: an event (theme intrigue), as above.

### Starting knowledge change (fellow vassals)

- `hearsay_refresh_effect`: landed rulers of the player's top realm get military level **2** (was 3).
  Skills stay at certainty 2.
- One-time migration for existing saves (the player's current game is in this situation): on first
  load after the update, rulers of the player's top realm at military level 3 drop to 2, unless they
  are exact by rule. *My call: battle-earned 3s on fellow vassals are rare; losing them is cheaper than
  leaving the change invisible in the current game.* The migration needs its own writer effect added
  to the lint whitelist.

## Smaller calls (mine, from the builder read-through)

- No discovery rolls while lying low.
- If the target dies or loses the county mid-task, the task follows the county's new holder, who
  starts at step 1 (the existing heir inheritance of military knowledge still applies).
- The lying-low marker lives on the player; the agent is the holder of the Foreign Agent position at
  the moment of the roll.
- A caught agent who is imprisoned abroad loses the position if the engine does not remove them; the
  slot can then be refilled.
- Release as v1.2.0.

## Left to the builder

- Exact `progress` and discovery formulas (within the numbers above).
- Message wording, event text, modifier values.
- Which vanilla task the spymaster returns to.
- Task icon (reuse a vanilla spymaster icon).

## Risks to spike first

1. A county-target spymaster task appears in the council window, accepts foreign counties, and its
   `progress`/`on_finish_task_county`/`monthly_on_action` fire.
2. `set_council_task` from script ends the task cleanly.
3. The Foreign Agent position shows in the player's celestial court and can be filled.
