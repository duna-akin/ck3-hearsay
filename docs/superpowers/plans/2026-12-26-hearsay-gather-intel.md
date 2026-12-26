# Hearsay Gather Intelligence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A spymaster council task that, aimed at a county, gradually reveals its holder's army and people, with a Foreign Agent court position and a risk of being caught.

**Architecture:** A county-target council task modelled on vanilla `task_fabricate_claim` drives five reveal steps stored on the target; each finished bar applies the next useful step through Hearsay's existing certainty/military writers. A monthly on_action rolls discovery; consequences depend on the Foreign Agent position and the target's traits. Formulas live in hand-written script values mirrored by a small Python module for tests.

**Tech Stack:** CK3 1.21 script (council tasks, court positions, script values, events, loc), Python 3 stdlib tests (`unittest`), existing `tools/lint.py`.

**Spec:** `docs/superpowers/specs/2026-12-26-hearsay-gather-intel-design.md`

## Global Constraints

- Every `.txt` under `common/` and `events/` starts with exactly one UTF-8 BOM; every loc file starts with BOM + `l_english:` (lint enforces).
- Only `CERT_WRITERS` may write `hearsay_cert`; only `MIL_WRITERS` may write `hearsay_mil`/`hearsay_mil_u` (lint enforces). New writers must be added to the tuple in `tools/lint.py`.
- No new files under `gui/`.
- The task caps at certainty 3 and military level 3 (the existing setters already clamp military to 3; certainty raises use `LEVEL = 3`).
- Target = `scope:county.holder`; never the player, the player's vassals-or-below, or the player's lieges (`hearsay_mil_auto_exact_trigger = no`).
- AI never uses the task (`ai_will_do` 0) and never sees the position (`is_shown` requires `is_ai = no`).
- Pace: ~3–6 months per step for intrigue 10 vs 10. Discovery: base 3%, clamp 1–8%.
- Commits: single-line Conventional Commits, `git commit -m "type: short description"`, no body or trailers.
- Test command for every task: `cd tools && python3 -m unittest discover -s tests` and `python3 tools/lint.py` (both from the mod root).
- Release version 1.2.0 in `descriptor.mod` and the launcher file `../hearsay.mod` (outside the repo, not committed).

## Review Focus

1. Target changes mid-task (holder dies, county changes hands, holder becomes the player's vassal or liege): the task must follow the county's new holder or stop cleanly, never apply a step to the wrong person or to an exact-by-rule character.
2. Foreign Agent slot filled by someone unavailable (imprisoned, travelling, a child) or empty: counts as "no agent" — nameless informants, higher chance, nobody named punished.
3. Target with no spymaster, no council, no heir, or no landed vassals: formulas treat missing skill as 0; those steps are skipped, never stall the bar.
4. Everything already known (all steps useless): the county shows as invalid with a reason; a task that runs out of steps mid-way returns the spymaster to a vanilla task.
5. Existing save with fellow vassals at military 3: the migration runs once, lowers only same-top-realm rulers who are not exact by rule, and never touches anyone else.

Tests pinning each line: 1 → Task 3 `test_potential_county_rule`, Task 2 `test_target_trigger`; 2 → Task 4 `test_agent_must_be_available`; 3 → Task 2 `test_steps_skip_missing_people`, `test_formulas_handle_missing_spymaster`; 4 → Task 3 `test_valid_county_needs_work`, `test_task_ends_when_done`; 5 → Task 5 `test_migration_once_and_scoped`.

---

### Task 1: In-game feasibility spike

**Files:**
- Create (throwaway, removed in Task 2): `common/council_tasks/hearsay_spike_tasks.txt`, `common/court_positions/types/hearsay_spike_positions.txt`, `common/on_action/hearsay_spike_on_actions.txt`, `localization/english/hearsay_spike_l_english.yml`
- Modify: this plan's "Spike results" section

**Interfaces:**
- Produces: confirmed (or corrected) facts for Tasks 3–4: county task visibility for `councillor_spymaster` in a celestial council, `monthly_on_action` scopes, how a percentage task ends (`potential_county` false and/or `set_council_task`), court position visibility in the player's court.

- [ ] **Step 1: Write the spike files**

`task_hearsay_spike`: `position = councillor_spymaster`, `task_type = task_type_county`, `county_target = all`, `task_progress = task_progress_percentage`, `restart_on_finish = yes`, `skill = intrigue`, asset = the vanilla find-secrets icon set, `progress = { value = 50 }`, `potential_county = { scope:county.holder = { NOT = { has_variable = hearsay_spike_done } } }`, `on_finish_task_county` sends a toast naming `scope:county.holder` and sets `hearsay_spike_done` on the holder, then (second finish only, guarded by a variable on the liege) runs `scope:councillor = { set_council_task = { task_type = task_disrupt_schemes } }`. `monthly_on_action = hearsay_spike_monthly`: toast "monthly: [county.GetName] / [councillor.GetName]" using `scope:county` and `scope:councillor`. `ai_will_do = { value = 0 }`.
`hearsay_spike_agent_court_position`: copy of `master_assassin_court_position`'s required fields (sort_order, `max_available_positions = 1`, `skill = intrigue`, opinion, aptitude breakpoints, aptitude = intrigue-based, `is_shown = { is_ai = no }`, `valid_position = { }`, salary like the cheapest vanilla position). Loc for every key.

- [ ] **Step 2: Lint**

Run: `python3 tools/lint.py`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add common localization
git commit -m "chore: add gather intelligence spike"
```

- [ ] **Step 4: Player checks in game (restart required)**

Ask the player to: assign the spymaster the spike task on a foreign county (one held by a fellow vassal and one by a foreign king); watch for the monthly toast; wait for two finishes (~4 months); open the court positions and try to appoint the spike agent. Then read `error.log` for `hearsay`/`spike` lines.
Expected: task listed, foreign counties selectable, monthly toast shows county and councillor names, first finish toast names the holder, the task stops or switches to Disrupt Schemes, position listed and fillable.

- [ ] **Step 5: Record results**

Fill "Spike results" below with what happened per check, and any correction to Tasks 3–4 (as a Ruling in the ledger). Commit:

```bash
git add docs/superpowers/plans/2026-12-26-hearsay-gather-intel.md
git commit -m "chore: record gather intelligence spike results"
```

---

### Task 2: Formulas, target rule and reveal steps

**Files:**
- Delete: the four spike files from Task 1
- Create: `tools/hearsay_intel.py`, `common/script_values/hearsay_intel_values.txt`, `common/scripted_effects/hearsay_intel_effects.txt`, `localization/english/hearsay_intel_l_english.yml`, `tools/tests/test_intel.py`
- Modify: `common/scripted_triggers/hearsay_triggers.txt`

**Interfaces:**
- Consumes: `hearsay_set_cert_at_least_effect = { LEVEL }`, `hearsay_set_mil_at_least_effect = { LEVEL }`, `hearsay_cert` (value, root = character), `hearsay_mil_level` (value), `hearsay_mil_auto_exact_trigger`, `global_var:hearsay_player`.
- Produces:
  - Python: `PROGRESS_BASE = 15`, `PROGRESS_MIN = 5`, `CATCH_BASE = 3`, `CATCH_NO_AGENT = 2`, `CATCH_MIN = 1`, `CATCH_MAX = 8`, `MAIN_VASSALS = 5`; `monthly_progress(spymaster_intrigue: int, target_spymaster_intrigue: int, lying_low: bool) -> float` = 0 if lying low else max(PROGRESS_MIN, 15 + s − t/2); `catch_pct(agent_intrigue: int | None, target_spymaster_intrigue: int) -> float` = clamp(3 + t/5 − a/5 + (2 if agent is None), 1, 8) with a = 0 when None; `months_per_step(s, t) -> float` = 100 / monthly_progress(s, t, False).
  - Script values (scopes as in county tasks: `scope:councillor`, `scope:county`): `hearsay_intel_target_spymaster_intrigue`, `hearsay_intel_monthly_progress`, `hearsay_intel_agent_intrigue` (root = player; 0 if no available agent), `hearsay_intel_catch_pct`; `hearsay_intel_next_step` (root = target): first k in (`var:hearsay_intel_step` or 0)+1 … 5 whose `hearsay_intel_step_<k>_useful_trigger` holds, else 0.
  - Triggers: `hearsay_intel_target_trigger` (root = character: landed, not the player, `hearsay_mil_auto_exact_trigger = no`), `hearsay_intel_step_1_useful_trigger` … `_5_` (root = target), `hearsay_intel_has_agent_trigger` (root = player: `court_position:hearsay_foreign_agent_court_position ?= { is_available_adult = yes }`).
  - Effects (root = target): `hearsay_intel_apply_step_effect` — applies step `hearsay_intel_next_step`, stores it in `hearsay_intel_step`, sends the player a toast with the step's loc key `hearsay_intel_step_<k>_toast`.

- [ ] **Step 1: Write the failing tests in `tools/tests/test_intel.py`**

```python
def test_progress_pace(self):
    self.assertAlmostEqual(months_per_step(10, 10), 5.0)
    self.assertLess(months_per_step(20, 10), months_per_step(10, 10))
    self.assertEqual(monthly_progress(10, 10, True), 0)
    self.assertEqual(monthly_progress(0, 40, False), PROGRESS_MIN)

def test_catch_chance(self):
    self.assertEqual(catch_pct(10, 10), 3)
    self.assertEqual(catch_pct(20, 5), 1)      # good agent vs weak spymaster
    self.assertEqual(catch_pct(None, 10), 7)   # nameless informants
    self.assertEqual(catch_pct(None, 30), 8)   # cap

def test_script_values_match_mirror(self):
    body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))
    self.assertIn(f"add = {PROGRESS_BASE}", body["hearsay_intel_monthly_progress"])
    self.assertIn(f"min = {PROGRESS_MIN}", body["hearsay_intel_monthly_progress"])
    self.assertIn(f"min = {CATCH_MIN}", body["hearsay_intel_catch_pct"])
    self.assertIn(f"max = {CATCH_MAX}", body["hearsay_intel_catch_pct"])

def test_formulas_handle_missing_spymaster(self):
    body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))["hearsay_intel_target_spymaster_intrigue"]
    self.assertIn("cp:councillor_spymaster ?=", body)

def test_target_trigger(self):
    body = triggers()["hearsay_intel_target_trigger"]
    self.assertIn("hearsay_mil_auto_exact_trigger = no", body)
    self.assertIn("is_landed = yes", body)

def test_steps_order_and_levels(self):
    eff = effects()["hearsay_intel_apply_step_effect"]
    for k, needle in ((1, "hearsay_set_mil_at_least_effect = { LEVEL = 2 }"),
                      (2, "hearsay_set_cert_at_least_effect = { LEVEL = 3 }"),
                      (5, "hearsay_set_mil_at_least_effect = { LEVEL = 3 }")):
        self.assertIn(needle, eff)
    self.assertIn("every_councillor", eff)
    self.assertIn("primary_heir", eff)
    self.assertIn(f"max = {MAIN_VASSALS}", eff)
    self.assertIn("order_by = current_military_strength", eff)

def test_steps_skip_missing_people(self):
    t = triggers()
    self.assertIn("any_councillor", t["hearsay_intel_step_3_useful_trigger"])
    self.assertIn("any_vassal", t["hearsay_intel_step_4_useful_trigger"])
    nxt = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))["hearsay_intel_next_step"]
    for k in range(1, 6):
        self.assertIn(f"hearsay_intel_step_{k}_useful_trigger = yes", nxt)

def test_toast_keys_defined(self):
    yml = (ROOT / "localization/english/hearsay_intel_l_english.yml").read_text(encoding="utf-8")
    for k in range(1, 6):
        self.assertIn(f" hearsay_intel_step_{k}_toast:", yml)

def test_spike_removed(self):
    self.assertEqual(list(ROOT.rglob("hearsay_spike*")), [])
```

- [ ] **Step 2: Run, expect failures**

Run: `cd tools && python3 -m unittest tests.test_intel -v`
Expected: FAIL / ImportError (module and files missing).

- [ ] **Step 3: Implement** `tools/hearsay_intel.py` (constants and three functions above), the script values, triggers, effect and loc. Step usefulness: 1 → `hearsay_mil_level < 2`; 2 → `hearsay_cert < 3`; 3 → `OR = { any_councillor = { hearsay_cert < 3 } primary_heir ?= { hearsay_cert < 3 } }`; 4 → `any_vassal = { is_landed = yes hearsay_cert < 3 }`; 5 → `hearsay_mil_level < 3`. Step 4 uses `ordered_vassal = { limit = { is_landed = yes } order_by = current_military_strength max = 5 check_range_bounds = no … }`. Toasts are sent from `global_var:hearsay_player` with `left_icon` = the target, wording in Hearsay's voice ("Your agent reports from [target]: an estimate of their host."). Delete the spike files.

- [ ] **Step 4: Run tests and lint**

Run: `cd tools && python3 -m unittest discover -s tests && cd .. && python3 tools/lint.py`
Expected: all OK, `OK`.

- [ ] **Step 5: Commit**

```bash
git add -A common localization tools
git commit -m "feat: add gather intelligence steps and formulas"
```

---

### Task 3: The council task

**Files:**
- Create: `common/council_tasks/hearsay_council_tasks.txt`
- Modify: `localization/english/hearsay_intel_l_english.yml`, `tools/tests/test_intel.py`

**Interfaces:**
- Consumes: Task 2 values/triggers/effect; spike results (how the task ends).
- Produces: `task_hearsay_gather_intel` (`position = councillor_spymaster`); player variable `hearsay_intel_lying_low` (read here, set in Task 4).

- [ ] **Step 1: Write the failing tests**

```python
def test_task_shape(self):
    t = tasks()["task_hearsay_gather_intel"]
    for needle in ("position = councillor_spymaster", "task_type = task_type_county",
                   "county_target = all", "task_progress = task_progress_percentage",
                   "restart_on_finish = yes", "skill = intrigue", "monthly_on_action = hearsay_intel_monthly"):
        self.assertIn(needle, t)
    self.assertRegex(t, r"ai_will_do = \{\s*value = 0\s*\}")

def test_potential_county_rule(self):
    t = tasks()["task_hearsay_gather_intel"]
    self.assertIn("scope:county.holder = { hearsay_intel_target_trigger = yes }", t)

def test_valid_county_needs_work(self):
    t = tasks()["task_hearsay_gather_intel"]
    self.assertIn("hearsay_intel_next_step > 0", t)

def test_progress_uses_value_and_lying_low(self):
    t = tasks()["task_hearsay_gather_intel"]
    self.assertIn("hearsay_intel_monthly_progress", t)
    body = lint.top_level_blocks(VALUES.read_text(encoding="utf-8"))["hearsay_intel_monthly_progress"]
    self.assertIn("has_variable = hearsay_intel_lying_low", body)

def test_task_ends_when_done(self):
    t = tasks()["task_hearsay_gather_intel"]
    self.assertIn("hearsay_intel_apply_step_effect = yes", t)
    self.assertIn("task_disrupt_schemes", t)   # or the spike-confirmed ending
```

- [ ] **Step 2: Run, expect failures** — `cd tools && python3 -m unittest tests.test_intel -v` → FAIL (file missing).

- [ ] **Step 3: Implement** the task from `task_fabricate_claim`'s skeleton: `potential_county` (target rule, plus `scope:county = { is_landless_type_title = no }`), `valid_county` (`scope:county.holder = { hearsay_intel_next_step > 0 }` with a loc failure reason), `progress = { value = hearsay_intel_monthly_progress }` with desc lines, `on_finish_task_county` (holder: apply step; if `hearsay_intel_next_step = 0` afterwards, end the task as the spike showed), `effect_desc` naming the target and the next step, assets reusing the vanilla find-secrets icons, loc (`task_hearsay_gather_intel`, `_desc`, effect descs, failure reason).

- [ ] **Step 4: Run tests and lint** — Expected: all OK.

- [ ] **Step 5: Commit**

```bash
git add common localization tools
git commit -m "feat: add gather intelligence council task"
```

---

### Task 4: Foreign Agent and discovery

**Files:**
- Create: `common/court_positions/types/hearsay_court_positions.txt`, `common/opinion_modifiers/hearsay_opinion_modifiers.txt`, `common/modifiers/hearsay_modifiers.txt`, `events/hearsay_intel_events.txt`
- Modify: `common/on_action/hearsay_on_actions.txt`, `common/scripted_effects/hearsay_intel_effects.txt`, `localization/english/hearsay_intel_l_english.yml`, `tools/tests/test_intel.py`

**Interfaces:**
- Consumes: `hearsay_intel_catch_pct`, `hearsay_intel_has_agent_trigger`, task scopes in `monthly_on_action` (root = liege, `scope:councillor`, `scope:county`).
- Produces: `hearsay_foreign_agent_court_position`; on_action `hearsay_intel_monthly`; effect `hearsay_intel_discovered_effect` (root = player, `scope:county`); events `hearsay.0021` (informants caught), `hearsay.0022` (agent imprisoned), `hearsay.0023` (agent expelled); opinion modifier `hearsay_caught_spying_opinion` (−25, 5 years); character modifier `hearsay_disgraced_agent_modifier` (5 years).

- [ ] **Step 1: Write the failing tests**

```python
def test_position_player_only(self):
    p = positions()["hearsay_foreign_agent_court_position"]
    self.assertIn("max_available_positions = 1", p)
    self.assertIn("skill = intrigue", p)
    self.assertIn("is_ai = no", p)

def test_agent_must_be_available(self):
    self.assertIn("is_available_adult = yes", triggers()["hearsay_intel_has_agent_trigger"])

def test_monthly_roll(self):
    oa = on_actions()["hearsay_intel_monthly"]
    self.assertIn("NOT = { has_variable = hearsay_intel_lying_low }", oa)
    self.assertIn("hearsay_intel_catch_pct", oa)
    self.assertIn("hearsay_intel_discovered_effect = yes", oa)

def test_discovery_consequences(self):
    eff = effects()["hearsay_intel_discovered_effect"]
    self.assertIn("hearsay_caught_spying_opinion", eff)
    self.assertRegex(eff, r"name = hearsay_intel_lying_low\s+value = yes\s+months = 3")
    for trait in ("sadistic", "callous", "paranoid", "vengeful", "wrathful"):
        self.assertIn(f"has_trait = {trait}", eff)
    for ev in ("hearsay.0021", "hearsay.0022", "hearsay.0023"):
        self.assertIn(ev, eff)
    self.assertIn("imprison", lint.top_level_blocks((ROOT / "events/hearsay_intel_events.txt").read_text(encoding="utf-8"))["hearsay.0022"])
```

- [ ] **Step 2: Run, expect failures.**

- [ ] **Step 3: Implement.** Position modelled on `master_assassin_court_position` (aptitude from intrigue, cheapest-tier salary, `is_shown = { is_ai = no }`, loc name "Foreign Agent" and description). Monthly on_action: trigger not lying low; `random = { chance = hearsay_intel_catch_pct hearsay_intel_discovered_effect = yes }`. Discovery effect: opinion on `scope:county.holder` towards the player; lying-low variable (3 months); then no agent → `hearsay.0021`; agent and target has any listed trait → `hearsay.0022` (target imprisons the agent; remove from the position if still held); else → `hearsay.0023` (agent gets the modifier). Events: `theme = intrigue`, target and agent portraits, one option each, text saying why ("A cruel ruler…"). Loc for all keys.

- [ ] **Step 4: Run tests and lint** — all OK.

- [ ] **Step 5: Commit**

```bash
git add common events localization tools
git commit -m "feat: add foreign agent and discovery"
```

---

### Task 5: Fellow-vassal baseline, migration, release

**Files:**
- Modify: `common/scripted_effects/hearsay_effects.txt`, `tools/lint.py`, `tools/tests/test_script.py`, `tools/tests/test_intel.py`, `descriptor.mod`, `../hearsay.mod` (not committed)

**Interfaces:**
- Consumes: `hearsay_refresh_effect`, `hearsay_start_effect`.
- Produces: `hearsay_mil_baseline_migrate_effect` (root = player; added to `MIL_WRITERS`), global flag `hearsay_v12_migrated`.

- [ ] **Step 1: Write the failing tests**

```python
# test_script.py: update existing
def test_mil_baseline_in_refresh(self):
    body = blocks("common/scripted_effects/hearsay_effects.txt")["hearsay_refresh_effect"]
    self.assertIn("hearsay_set_mil_at_least_effect = { LEVEL = 2 }", body)
    self.assertNotIn("hearsay_set_mil_at_least_effect = { LEVEL = 3 }", body)
    # (neighbour line regex unchanged)

def test_release_version(self):
    self.assertIn('version="1.2.0"', (ROOT / "descriptor.mod").read_text())
    self.assertIn('version="1.2.0"', (ROOT.parent / "hearsay.mod").read_text())

# test_intel.py
def test_migration_once_and_scoped(self):
    eff = effects()["hearsay_mil_baseline_migrate_effect"]
    self.assertIn("every_vassal_or_below", eff)
    self.assertIn("hearsay_mil_auto_exact_trigger = no", eff)
    self.assertIn("var:hearsay_mil = 3", eff)
    self.assertIn("value = 2", eff)
    start = effects()["hearsay_start_effect"]
    self.assertIn("NOT = { exists = global_var:hearsay_v12_migrated }", start)
    self.assertIn("hearsay_mil_baseline_migrate_effect = yes", start)
    self.assertIn("hearsay_mil_baseline_migrate_effect", lint.MIL_WRITERS)
```

Also update `test_mil_written_only_in_setter` to the new `MIL_WRITERS` tuple.

- [ ] **Step 2: Run, expect failures.**

- [ ] **Step 3: Implement.** Baseline LEVEL 3 → 2 for same-top-realm landed rulers. Migration effect (root = player): `top_liege = { every_vassal_or_below = { limit = { is_landed = yes has_variable = hearsay_mil var:hearsay_mil = 3 hearsay_mil_auto_exact_trigger = no } set_variable = { name = hearsay_mil value = 2 } } }`; called from `hearsay_start_effect` once, guarded by and then setting `global_var:hearsay_v12_migrated`. Add the effect to `MIL_WRITERS`. Versions to 1.2.0.

- [ ] **Step 4: Run tests and lint** — all OK.

- [ ] **Step 5: Commit**

```bash
git add common tools descriptor.mod
git commit -m "feat: weaken fellow-vassal baseline and release v1.2"
```

- [ ] **Step 6: In-game check with the player (after the final review)**

Restart; aim the spymaster at a fellow vassal's county and a foreign king's county; confirm the target name in the task description, the bar's ETA (~3–6 months), a step toast and the matching improvement (range narrows / skills firm up); appoint a Foreign Agent; confirm fellow vassals now show "an estimate". Read `error.log` for new hearsay errors.

---

## Spike results

Player is independent (Guó of Shí); tested on Chiefdom of Guizhou, held by Queen Lúlù of Wu.

1. Task visible under the celestial spymaster seat (Grand Censor); foreign county selectable; description shown. PASS
2. `monthly_on_action`: root = liege, `scope:county` and `scope:councillor` both valid (toast "SPIKE monthly: Chiefdom of Guizhou / Fúróng"). PASS
3. `on_finish_task_county`: `scope:county.holder` valid; `restart_on_finish = yes` restarts the bar (2 months left again). PASS
4. `scope:councillor = { set_council_task = { task_type = task_disrupt_schemes } }` from `on_finish_task_county` ends our task; the spymaster switched to Disrupt Schemes. PASS
5. Court position with `is_shown = { is_ai = no }` shows in the celestial court and can be filled. PASS. Its icon shows "?": icons are `gfx/interface/icons/court_position_types/<position key>.dds`.
6. error.log: no spike or hearsay lines.
