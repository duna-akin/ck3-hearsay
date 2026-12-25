# Hearsay: imperfect knowledge of rivals' military strength (design)

## Intent

Judging a rival is too easy: the player sees every realm's exact military strength, so wars
are predictable ("you know exactly what's coming"). The player should instead work from
estimates whose quality depends on **military intelligence** about that realm, which improves
through proximity, war and reports, and later through a dedicated spymaster task.

Builds on Hearsay v1 (skills): same mod, same repo, same principles (vague but always true,
ranges only narrow, player's knowledge only, AI unaffected). Read
`docs/superpowers/specs/2026-12-25-hearsay-design.md` and the "Spike results" section of
`docs/superpowers/plans/2026-12-25-hearsay-v1.md` first; their findings apply here
(nested loc keys lose the data context; script `.txt` need a BOM; hooks must not run outside
a real game; the engine's `debug_log` only prints in debug mode).

## Scope (player's choice: "A")

- **In:** the realm military strength number ("12.4K") and the exact strength comparison
  (ratio icon, ratio bar, ratio and breakdown tooltips) wherever the player judges a rival:
  1. Every localization line that prints `GetMilitaryStrengthText` (about 42 vanilla keys:
     the realm tooltip when hovering a realm on the map, call-to-arms and alliance texts,
     great holy war, contracts, migration, etc.).
  2. The declare-war window (`gui/interaction_declare_war.gui`).
  3. The war overview windows (`gui/window_war_overview.gui`,
     `gui/window_war_declared_overview.gui`).
  4. **The character window** (player's choice: patch it). The viewed ruler's strength is drawn
     by `[CharacterWindow.GetCachedMilitaryStrengthText]` in IHC - Mega Compatch's merged
     `3828582426/gui/window_character.gui` (line ~6548) and
     `3828582426/gui/more_family_relations_window_character.gui` (line ~803). Hearsay ships
     copies of IHC's current versions with only those lines (and their tooltips) changed.
     Hearsay loads last (position 160), so its copies win.
  5. The character finder/list strength column (`gui/shared/lists.gui:~2059`,
     `Character.GetCurrentMilitaryStrength`; no enabled mod overrides `shared/lists.gui`).
  6. **Exact troop counts and army composition next to the comparison** in the declare-war
     and war overview windows (`hbox_soldiers_and_quality_small`: soldier totals and the
     regiment-list tooltip, bound to `CharacterItem.GetComposition` /
     `GetLeftSideComposition` / `GetRightSideComposition`): shown as ranges and as an
     army-quality report (below) at the same intelligence level (Claude's call: leaving
     exact counts beside a range would defeat the feature).
- **Out (later projects):** army sizes on the map and in army tooltips (project "B",
  fog of war for armies); the outliner, ledger, marriage interaction, title claimants,
  confederation and dynastic cycle windows, the army composition row in the interaction
  confirmation window (`interaction_templates.gui:~4274`) and the hostage interaction reasons
  (accepted leaks for now; the outliner and ledger are already overridden by 2–3 enabled
  mods); the spymaster "Assess Military Strength" task
  (next project, see below).

## Military intelligence (player's choice: separate from knowing the ruler)

A per-ruler level, independent of the v1 skill certainty:

| Level | Meaning | Shown (example, true value 12,400) |
|-------|---------|------------------------------------|
| 0 | Unknown | `?` |
| 1 | Faint estimate | e.g. `8.2K–21K` (high/low ratio 2.5) |
| 2 | Estimate | e.g. `9.6K–15K` (ratio 1.6) |
| 3 | Good intelligence | e.g. `11K–14K` (ratio 1.25) |
| 4 | Exact | `12.4K` (vanilla text) |

Sources (v1 of this feature):

- **Automatic exact (live):** the player, and characters in the player's own realm below
  the player (vassals and below), and the player's liege chain (top liege included) when the
  player is a vassal. (You know your own levies and your liege's call-up.)
- **Baseline (stored, refreshed with the existing quarterly refresh):** other rulers inside
  the player's top realm: level 3. Independent rulers whose realms border the player's top
  realm: level 1. Everyone else: 0.
- **War:** while at war with a ruler (either side, as war leader or participant), that
  ruler and their war allies are at least level 2; after a battle against their troops,
  level 3. Knowledge gained in war stays after the war.
- **Military reports (events):** a new flavor of the existing rumor roll for rulers only
  (a returning soldier, a merchant who saw the levies muster, a letter). Raises the target
  ruler one level, at most to 3. Shares the existing roll budget (no extra event spam).
- **Never exact for foreign rulers** except through the automatic set; level 4 is reserved
  for "my own realm" (and, later, perhaps the spymaster task at full success).

Succession: military intelligence is the realm's, not the person's.
- The player's heir keeps it unchanged (no downgrade), since generals, spies and records
  carry over.
- When a **foreign** ruler dies, their primary heir inherits the player's intelligence level
  on that realm and the same random position `u` (Claude's call, from "the realm's, not the
  person's"): otherwise an enemy king dying mid-war resets his son to `?` and the range jumps.
  Needs a death/succession hook that copies level and `u` to the primary heir (never lowering
  what the heir already has). The future spymaster task writes to the same per-ruler storage.

## Display rules

- **Always true:** the true current strength lies inside the range.
- **Not centered:** each ruler gets one fixed random position `u ∈ [0, 1]`;
  `low = S · R^(-u)`, `high = low · R` (R from the table). Using the same `u` for every level
  makes narrower ranges nest inside wider ones automatically (only narrows, never jumps).
- **Follows the realm:** computed from the current strength, so it moves as armies grow or
  die.
- **Rounding outward:** low rounded down, high rounded up, to the same short style vanilla
  uses (`8.2K`, `21K`, `950`); rounding must never break "always true".
- **Comparison widgets:** when the other side is not level 4, the exact ratio icon, ratio
  bar and the ratio/breakdown tooltips are replaced by the two strengths as text
  (`Their strength: 8.2K–21K · Ours: 12.4K`) plus the intelligence level in words. When the
  other side is level 4 (own realm, e.g. a civil war), vanilla display stays.
- **Allies:** a side's total is the sum of members; when any member is below level 4, the
  side's total is shown as a range from the sum of the members' lows to the sum of their
  highs (still always true).

## Army quality reports (player approved this exact sketch)

Shown wherever the strength range appears (character window, declare-war, war overview, map
realm tooltip), replacing the vanilla regiment list for any ruler below level 4. Grouped by
men-at-arms **base type** (heavy infantry, heavy cavalry, light cavalry, archers, pikemen,
skirmishers, archer cavalry, siege, camel, elephant, gunpowder), never cultural unit names.

```
Unknown       Nothing is known of their forces.

Faint         Said to be mostly levies, with some heavy cavalry.

Estimate      Trained soldiers: 20–40% of the host.
              Fields: heavy cavalry, archers, pikemen.

Good intel    Levies: 6.5K–8K
              Heavy cavalry: 800–1.1K · Archers: 400–600 · Pikemen: 300–450

Exact         (vanilla full breakdown; own realm)
```

- Faint: one qualitative phrase for the levy/trained mix (bands of the men-at-arms share,
  e.g. "mostly levies" / "a mix of levies and trained soldiers" / "known for trained
  soldiers") plus the largest base type when it is notable.
- Estimate: the men-at-arms share as a range (same `u`/ratio rules applied to the share, or
  fixed 20-point bands that contain the truth), and the base types fielded, largest first,
  without numbers.
- Good: levies and each base type as soldier ranges (ratio 1.25 rules, outward rounding).
- Always true and only narrows, like the strength range.
- Script can read `levy_size`, `current_military_strength` and per-base-type soldiers
  (`number_maa_soldiers_of_base_type` / `max_number_maa_soldiers_of_base_type`, used as
  comparisons in vanilla; `every_maa_regiment`). Whether per-type counts are available as
  values or only as threshold comparisons is to be confirmed in the spike; banding through
  comparisons is the fallback and is enough for every level above.

## Keeping the overridden windows in sync

Every GUI file Hearsay ships is a copy of the currently winning version (IHC for the
character windows, More Interactive Vassals for declare-war, vanilla for the war overviews and
`shared/lists.gui`). A tool (`tools/check_gui_bases.py`) records each base file's hash at merge
time and reports when the base has changed (game or mod update), so the copy can be re-merged.
Run it during the usual "did any mod update?" checks.

## Approaches considered

1. **Loc replacement for the ~42 text lines + full-file overrides of the three war
   windows (chosen).** Text lines reuse the v1 technique (top-level data expression,
   plain-text leaves). Ranges are computed in script values (script can read
   `current_military_strength`/`max_military_strength`), which is simpler than v1's
   generated tables. The three windows need GUI file overrides: the war overview pair is
   overridden by no enabled mod; the declare-war window is overridden by
   **More Interactive Vassals (2712590542)**, so our copy must start from that mod's
   version (which currently wins) and keep its changes, and must load after it.
2. **Loc only, no GUI files.** Covers the map realm tooltip and other texts, but the
   declare-war comparison bar/ratio (the main "judging a rival" screen) would still leak.
   Rejected: misses the core moment.
3. **Override GUI types instead of windows.** The comparison widgets are inline in each
   window, not shared types. Not possible.

## Constraints and risks

- GUI overrides are the first in this mod. A GUI edit crashed the game earlier in this
  playset (a `dynamicgridbox` swap). Keep window edits minimal (visibility toggles and text
  swaps on existing widgets, no structural changes), and **spike first** with one small edit
  in the war overview before touching the declare-war window.
- Each overridden window must be re-merged when the game or More Interactive Vassals
  updates it. Record the base version (file hash or game version) in a header comment.
- The ~42 loc keys belong to various vanilla files; check every one against enabled mods
  (a mod that also replaces a key wins or loses by load order). Generate the replacements
  from the winning text, swapping only the strength call. Each key uses its own scope name
  (`Character`, `recipient`, `second`, `task_contract_target`, ...); the replacement must
  keep that scope.
- Verify in the spike that `current_military_strength` (script) equals what
  `GetMilitaryStrengthText` shows; if not, find the matching value (`max_military_strength`
  or a sum) before building.
- Performance: the range is computed per widget per frame; keep script values cheap (one
  variable lookup plus arithmetic; no list iteration).
- Event budget: military reports share the existing rumor roll (at most one rumor a month,
  90-day cooldown).
- All hooks follow the v1 rule: nothing runs without a real game and a set
  `global_var:hearsay_player`.

## Next project (player's idea, not in this scope)

**Spymaster task "Assess Military Strength":** a council task targeting a realm; while
running, the spymaster's intrigue periodically raises that ruler's military intelligence
(up to level 3, perhaps 4 on a critical success). Becomes the main deliberate way to get
good intelligence. This design keeps the level API (`hearsay_set_mil_at_least_effect`) so
the task can plug in.

## Decided

- Scope A; separate military intelligence; levels 0–4 as above; ranges by ratio with one
  random `u` per ruler; heirs keep military intelligence.
- Military reports share the rumor roll; war contact raises intelligence.
- GUI overrides for the three war windows are accepted for this feature (player chose A
  knowing it needs window patches).
- The character window is patched too (player's choice), via copies of IHC's merged files,
  kept in sync with `tools/check_gui_bases.py`.
- Army quality reports as sketched above (player: "That is perfect").

## Left to the builder

- Exact list of loc keys and how they are generated (tooling like v1's `gen_loc.py`).
- Storage names (prefix `hearsay_mil`), how war contact is detected (on_actions for war
  start/join and combat end), and how ally totals are summed in script.
- Event wording (period-appropriate, short, both Chinese and Western courts plausible).
- Rounding implementation in script/loc.
- How the comparison text is laid out inside the existing widgets, within the "minimal
  edits" rule.
