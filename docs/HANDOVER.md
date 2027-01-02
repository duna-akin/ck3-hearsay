# Hearsay — Handover

Hearsay is a Crusader Kings III mod that gives the player imperfect knowledge of other characters. Skills show as
letter-grade ranges, and foreign army strength shows as estimates. Knowledge improves through rumors, contact,
war and a spymaster task. Read this file first, then the specs in `docs/superpowers/specs/` for the reasoning
behind each feature.

## Status (2027-01-02)

| Version | What | State |
|---|---|---|
| 1.0.0 | Skills as letter-grade ranges (certainty system) | on `main`, pushed |
| 1.1.0 | Military intelligence (strength estimates, K format, declare-war UI) | on `main`, pushed |
| 1.2.0 | Gather Intelligence spymaster task, Foreign Agent position, side effects | on `main`, pushed |
| 1.2.1 | Battles teach about every enemy ruler, side totals in K | on `main`, pushed |
| 1.3.0 | Hidden traits and personalities, revealed in layers | on `main`, pushed |
| 1.3.1 | Character search and skill sorting cannot reveal what is hidden | on `main`, pushed |
| 1.3.2 | The same for the marriage and concubine windows; sorting by a skill keeps strangers, at the bottom; no tooltip or list prints true values | on `main`, pushed |
| 1.4.0 | Hidden wealth and number of traits, the colored map of Gather Intelligence, the Foreign Spy, meeting guests at activities | on `main`, pushed; seen in game except for the list under "Open items" |
| 1.5.0 | Skills of all who serve the player as letters, Gather Intelligence only in diplomatic range | on `main`, pushed |
| 1.6.0 | Personal modifiers hidden below a Reliable account | on `main`, pushed; seen in game |
| 1.6.0 | Newcomers at court become known with time | on `main`, pushed; seen in game without the other mods |
| 1.6.1 | Gold in the declare war window and the skill of foreign spymasters no longer leak; builds for Steam | on `main`, pushed; seen in game without the other mods |
| 1.7.0 | Traits of the body hidden until the player has met them or heard talk; spies report on the family | on `main`, pushed; seen in game without the other mods |
| 1.7.0 | Two more levels: known by reputation, confidant | on `main`, pushed; seen in game without the other mods |
| 1.7.0 | Opinions between strangers hidden; half the chance of being caught spying | on `main`, pushed; seen in game without other mods |
| 1.7.0 | Rumor scenes with choices, other rumors as messages; spying again when there is someone new | on `main`, pushed; seen in game without the other mods |

- Repo: `~/.local/share/Paradox Interactive/Crusader Kings III/mod/hearsay/`, remote
  `git@github.com:duna-akin/ck3-hearsay.git`.
- Two launcher entries, both outside the repo, both at `version="1.7.0"` and both called "Hearsay" (the launcher takes the name from
  `descriptor.mod` in the folder). Tell them apart by the directory in the upload window:
  - `../hearsay.mod`, directory `mod/hearsay`: this repo, for the author's playset. Never upload it: the launcher sends the whole
    folder, with `.git`, the notes and the windows of other mods.
  - `../hearsay_steam.mod`, directory `mod/hearsay_steam`: the release, the only one to upload.

## Environment

- Game: CK3 1.21.2 (All Under Heaven DLC), Linux, Steam.
  - Vanilla files: `~/.local/share/Steam/steamapps/common/Crusader Kings III/game/`
  - Workshop: `~/.local/share/Steam/steamapps/workshop/content/1158310/<id>/`
  - Logs: `~/.local/share/Paradox Interactive/Crusader Kings III/logs/error.log`
- The generators and `check_gui_bases.py` read the playset active in the launcher. Switch back to "IHC  new" before running
  them, or they build for the wrong mods.
- Playset: "IHC  new" (two spaces), 166 mods with Hearsay, read from the launcher DB by `tools/playset.py`. The tools leave
  Hearsay out of that list and add this repo, so they work the same while it is switched off there. A save made without
  Hearsay only loses the weekly event, which the next quarterly pulse starts again.
  - IHC - Mega Compatch (3828582426) is at position 162. Hearsay is last, at 165.
  - More Interactive Vassals (2712590542) supplies the base of our declare-war GUI.
- Player's game: Wáng Shí Xiāng, ruler of the celestial realm Guó of Shí. He is independent, not a Tang vassal.
  - The celestial spymaster is called the Grand Censor (key `councillor_spymaster`).
- Never edit Workshop files. Override them by copying into this mod.

## How knowledge works (the core model)

Both scales are stored on the observed character as variables and read through script values. The player is
`global_var:hearsay_player`. If that variable is missing, every value reads as fully known, so the mod fails safe.

**Skill certainty:** `var:hearsay_cert`, read through the value `hearsay_cert`.
- Levels: 0 Unknown, 1 Faint rumor, 2 Rumored, 2.5 Known by reputation, 3 Reliable account, 3.5 Confidant, 4 Known.
  - The halves came later; between the old numbers they need no change in saves.
  - 2.5: how they act before others (`MANNER`) and one letter for the best of the five skills (`hearsay_best_skill`).
  - 3.5: a sign on each letter for its lowest and highest point (`mark_of` in `tools/hearsay_ranges.py`). Friends and lovers
    (`hearsay_confide_effect`, weekly) and whoever was at court for four times as long as a reliable account takes. Never from spies, rumors or
    activities, and never lost. The player chose all this.
- Range width per level is in `tools/hearsay_ranges.py`, using grades F, D, C, B, A, S.
- Only `hearsay_set_cert_at_least_effect = { LEVEL = N }` (raise-only) may write it. `tools/lint.py`
  enforces this through `CERT_WRITERS`.

- Known live, without a stored value: close family, spouses and liege are 4 (`hearsay_auto_known_trigger`); direct vassals, and
  councillors who are not at court, are 3 (`hearsay_well_known_trigger`): every trait, and one letter per skill. 4 is
  never stored, so it ends with the relation (a former spouse becomes 3); a 4 in saves from before 1.5 is read as 3.
- Courtiers and guests become known with time, in office or not: `hearsay_acquaint_effect`, run by the weekly ticker, adds the
  player's diplomacy (5 to 20) to `var:hearsay_acquaintance`. The first week gives 1, 260 gives 2, 520 gives 3: a year with a
  diplomacy of 10. The game's `days_since_joined_court` is no help: it is 0 for all at game start, starts again when a guest is
  recruited, and is always huge for guests. The court someone starts with or already had as an heir is 3 at once
  (`hearsay_start_effect`, where the ticker starts).
- Aptitude for an office (court positions, tax collectors, regents) shows "?" below 3, without its points and without the
  effects of a picked candidate. A tooltip widget ignores its own `visible`: use `tooltip_visible` on what carries it.
  The bonuses of whoever holds an office stay visible, and so does the aptitude that events name for the people they offer.
- The player's rule: people are known by letter, but the results of their work are seen. So these stay visible: the advantage
  of whoever leads an army of the player (`HearsayAdvantageFlag`), efficiency of governors and the teacher badge from a
  Reliable account on, aptitude for court positions with its points, effects of council tasks (they name the share of the skill), and the
  order of candidates.

**Military level:** `var:hearsay_mil`, read through the value `hearsay_mil_level`.
- Levels: 0 Unknown, 1 a faint estimate, 2 an estimate, 3 good intelligence, 4 exact.
- 4 is never stored. It comes from `hearsay_mil_auto_exact_trigger`: true for the player, the player's
  vassals-or-below, and the player's lieges.
- Range ratios and the per-character offset `var:hearsay_mil_u` are in `tools/hearsay_mil.py`.
- Writers are limited to `MIL_WRITERS`: `hearsay_set_mil_at_least_effect` (caps at 3),
  `hearsay_mil_inherit_effect`, and `hearsay_mil_baseline_migrate_effect` (the one-time v1.2 lowering).

**Baseline:** `hearsay_refresh_effect` in `common/scripted_effects/hearsay_effects.txt` sets the starting
knowledge:

| Who | Skill certainty | Military |
|---|---|---|
| Rulers in the same top realm | 2 | 2 (was 3 before v1.2) |
| Neighbouring top lieges | 1 | 1 |
| Own top liege | 1 | — |

**Hooks** (`common/on_action/hearsay_on_actions.txt`):
- `hearsay_start_effect` runs on game start, on the player's quarterly pulse and on player change. It runs the
  refresh and the guarded one-time migration (`global_var:hearsay_v12_migrated`), and starts the weekly ticker
  event `hearsay.9000`.
- Other hooks: death, leaving court, and combat end (battles raise military knowledge of the enemy).

**Meeting people at an activity** (`hearsay_attendance_effect`, weekly):
- Whoever is there (state `passive` or `active`, not `travel`) is at least known by name and goes on the global list
  `hearsay_company`.
- When the activity is over, the host and 2-6 others (`hearsay_company_size`, by diplomacy) become one step better known, up to
  a Reliable account, and one toast names them. Exact knowledge stays for family and liege. Before 1.4 everyone at
  an activity became Known at once; what old saves learned that way stays.
- The activity itself carries the mark `hearsay_company_noted`, so a tour with several stops counts once. An heir starts
  with an empty list.

## Features and where they live

**Skills (v1)**
- `localization/replace/english/hearsay_skill_l_english.yml` (about 3000 lines) is **generated** by
  `tools/gen_loc.py`. It overrides the shared skill loc keys so every skill number goes through the certainty
  ranges.
- Rumors (`hearsay_rumor_roll_effect`): a 35% chance a month, 90 days apart, half of them reports on forces.
  - Nothing to decide: a message (`hearsay_send_rumor_effect`). The player wanted popups only for decisions.
  - Scenes with a choice: `events/hearsay_tale_events.txt`, picked by the on_action `hearsay_tales`; at most one a year, each at most
    once in ten years. If none fits, its fallback sends the message.
  - Rumors are always true, also what others say of the player (`hearsay.0061`). False ones are an idea for later (issue #6).

**Opinions**
- Below Rumored neither side's opinion of the other shows, only a "?". Theirs shows all the same once the player is Illustrious
  (`hearsay_famous_trigger`): they have heard of the player. The player's view of them does not.
- Display only: the game counts with the true opinion. The player chose this over a counterweight on the real number.
- Rules in `tools/masks.py` (`THINKER`, `OFFERS`). The color of the number is hidden with it. Offers hide the number but keep the total.
- Opinions of a third person, such as their liege, stay.
- The game's sort by opinion follows the truth, so it is offered only to a famous player; for others the finder and the marriage
  windows have a button of their own beside the skills (`gen_sort.BUTTONS`): those whose opinion is known first.

**Military (v1.1)**
- `tools/gen_mil.py` generates:
  - `common/script_values/` range values;
  - `common/customizable_localization/hearsay_mil_loc.txt`, the `HearsayMil*` custom loc;
  - `localization/replace/english/zzz_hearsay_mil_lines_l_english.yml`;
  - the GUI copies under `gui/`, built from the winning base files listed in `tools/gui_bases.json` (SHA-pinned)
    plus anchored regex patches in `tools/gui_patches.py`.
- Ranges use K format: under 1000 plain, 1000–9999 one decimal K, 10000 and up whole K. War-overview side
  totals use the same format through `HearsayMilAttackers` / `HearsayMilDefenders`.
- Reports on forces are messages, see the rumors above.

**Gather Intelligence (v1.2)**
- Council task `task_hearsay_gather_intel` (`common/council_tasks/hearsay_council_tasks.txt`):
  - a spymaster county task aimed at the county's holder (including fellow vassals);
  - the player only (`is_shown` liege `is_ai = no`, `ai_will_do = 0`).
- Five reports, each skipped if it would teach nothing. Nothing is stored: `hearsay_intel_step_N_useful_trigger` asks
  whether there is still someone to learn about, so a ruler can be spied on again once they have a new heir or councillor.
  Of the vassals five well known ones are enough. Saves from before 1.7 may still hold an unused `hearsay_intel_step`.
  1. Military → 2
  2. Ruler skills → 3
  3. Councillors and primary heir → 3, close family and consorts at the same court → 2, for the sake of marriages. The side
     effect Learn of Their Family raises spouses and children to 3.
  4. Up to 5 strongest landed vassals still below 3 → 3
  5. Military → 3
- When nothing is left, the task switches the spymaster to Disrupt Schemes, from either the bar finish or the
  monthly check.
- Pace: 15 + spymaster intrigue − 4 × guard + 2 × spy level per month, minimum 5, out of 100
  per report. The spy level (`hearsay_intel_spy_level`) is 1 + the aptitude level of the Foreign Spy (1–5), 0 with none.
  A spy who speaks the ruler's language adds 3, one who shares their culture 3 more (`hearsay_intel_spy_blends_in`).
  The progress tooltip has a line for each part.
- Guard (`hearsay_intel_guard`): 1 for a target with a spymaster, 2 from intrigue 13 (grade B). Tooltips show what it does,
  so it tells no more than a faint rumor.
- Discovery: a monthly roll of half of (5 + guard − spy level), at least 0.5%. Halved before 1.7: over all five
  reports it was 74% without a spy, now 48% (average spy 23%).
  - The live percentage shows in the task tooltip through `SCOPE.ScriptValue('hearsay_intel_catch_pct')`.
  - When caught: −25 opinion (`hearsay_caught_spying_opinion`, decays over 5 years) and the network lies low
    for 3 months (`var:hearsay_intel_lying_low` on the player; no progress and no rolls).
  - The Foreign Spy is caught. With no available spy the spymaster is caught instead, with the same two outcomes.
  - Target is sadistic, callous, paranoid, vengeful or wrathful (`hearsay_intel_cruel_target_trigger`) → imprisoned:
    the spy `hearsay.0022`, the spymaster `hearsay.0024`. Someone landed, or the player's consort, heir or close family
    (`hearsay_intel_noble_captive_trigger`), gets house arrest instead: the spy `hearsay.0026`, the spymaster
    `hearsay.0025`. The game then takes the post or the council seat from them by itself; `fire_councillor` would make
    them resent the player.
  - Otherwise sent home with `hearsay_disgraced_agent_modifier` (−2 intrigue, 5 years): the spy `hearsay.0023`,
    the spymaster `hearsay.0021`.
  - A caught spymaster also costs `minor_prestige_loss` (75 prestige); a caught spy does not.
  - The tooltip only says who is caught. The events tell what follows from it (opinion, pause, prestige, prison): the player
    wants no consequences among the side effects.
- Side effects, the vanilla way:
  - Each month, `random_events` rolls with `chance_to_happen = 10`, and there is a 365-day cooldown
    (`var:hearsay_intel_side_effect_cd`).
  - Good, for intrigue > `mediocre_skill_rating` (8): `hearsay.0031` Uncover a Secret; `hearsay.0032` Learn of
    Their Family (spouses and children → certainty 3).
  - Bad, for intrigue < `high_skill_rating` (15): `hearsay.0033` Wasted Bribes.
  - Each is weighted with `compare_modifier`, exactly like vanilla chancellor and spymaster tasks.
- Foreign Spy court position (`common/court_positions/types/hearsay_court_positions.txt`; called Foreign Agent before 1.4.0,
  and the keys still say so, as saves store them):
  - player only;
  - only an unlanded courtier of the player, both to be listed and to stay in office;
  - aptitude as vanilla does it: intrigue gives at most 50, traits the rest (deceitful, schemer, shrewd… against honest,
    trusting, craven… and looks that people remember);
  - uses the vanilla validity trigger and hooks, and vanilla candidate scoring;
  - Translator's sealed-letters icon, copied under our key;
  - shows "Initial Enemy Hostile Scheme Success Chance −2…−10%" and "Chance of discovery while gathering
    intelligence −0.5…−2.5%" and "Monthly progress +2…+10" per aptitude level, through `custom_scaling_employer_modifier_description`.
- The county is picked in the game's own picker, recolored: one color for how much there is to learn and how great the ruler is
  (`hearsay_intel_worth`: reports left × (rank + 2) / 5; green five, red one, grey nothing to learn).
  The hover text of a county says why it has its color (`hearsay_intel_loc.txt`), only while that map is shown.
  `tools/gen_intel_map.py` writes the map mode and the paintings.
  - The picker shows the map mode `council_county_task` for each county task without a mode of its own (binary, function
    at 0x3381a10). `zz_hearsay_map_modes.txt` redefines that mode with `color_mode = baronies`, so that it shows the title
    colors of the baronies. It must sort after `map_modes.txt`: the last definition counts.
  - The `_show` state of `potential_task_location_window` runs a scripted GUI that sets those title colors. It runs twice per
    opening; one painting takes less than 0.1 s.
  - 22 other tasks of the playset show the same mode. The window knows its task only by name, which chooses the painting:
    `map` (ours), `abroad` (copies of Fabricate Claim), `de_jure` (Convince De Jure), `realm` (all others, such as the
    kurultai tasks or KEI's Accept Culture). They use the game's colors, but mark the whole realm, or everything outside it,
    where the game marks only the counties that can be picked. The hover text still says which ones can.
  - `SetMapMode` does nothing while a county is picked (`CanChangeMapMode` is false), so the map cannot be switched there.
  - The colors stay in the save. Three other mods of the playset paint the same baronies. Better Goods Map paints again when
    `bgm_painted` is missing, so we clear it. SOTC paints each time it is opened. KEI CAFG paints on a click only: a map of
    it that was open before the picker shows our colors until its button is clicked again.
- Formulas are mirrored in `tools/hearsay_intel.py`; the tests compare its constants with the script.

**Hidden traits (v1.3)**, design in `docs/superpowers/specs/2026-12-26-hearsay-traits-design.md`
- Traits reuse skill certainty: renown at 1, upbringing at 2, manner at 2.5, nature at 3. The body needs `hearsay_looks` instead: 1 for what is
  striking (giant, leper, a great beauty), 2 for the rest. That is the certainty, but at least 2 for anyone the player has met.
  - Met (`hearsay_met_trigger`): courtiers, guests and prisoners live, and whoever has `hearsay_seen`. The weekly event sets that
    for them and for everyone at the same activity, so that it outlasts the meeting. Direct vassals, family and the liege
    are at 3 or 4 anyway. Battles and other rulers of the realm do not count, and portraits stay. The player chose this.
- The lists `BODY`, `STRIKING`, `RENOWN`, `MANNER` and `NATURE` are in `tools/hearsay_traits.py`; `tools/gen_layers.py` writes the triggers and the number of
  traits shown. A trait in no list (also any that a mod adds) is upbringing, so it is never plain by mistake.
  - Body is only what one could see. Renown is only what the whole world talks about, scandals included. Habits,
    lifestyles, exam degrees and unseen illnesses are upbringing. The player chose this.
- `hearsay_trait_hidden_trigger` is the rule. Custom locs (root = character, `scope:trait`) bring it to the GUI, which only
  checks whether they are empty: `HearsayTraitVeil` hides, `HearsayTraitMark` draws the "?" (personality, childhood,
  education) and gives its tooltip, `HearsayTraitGone` drops the icon.
- `gui/!!!!!!!!!!!!!!!!_hearsay_types.gui` is generated by `tools/gen_traits.py`. It holds patched copies of the GUI types in
  `TYPES` and `MASKED`; bases are pinned per type in `tools/gui_type_bases.json`. The first definition of a type counts,
  hence the name.
- Personal modifiers follow the same rule as personality (certainty 3): `MODIFIERS` in `tools/gui_patches.py` hides the icons, their
  number and the open list in the character window, and shows one "?" for everyone, also for those without any. They are not
  sorted by kind: the GUI knows only name and icon, and there are some 6500 of them. Those of counties and houses stay visible.
- Only personality, childhood and education traits keep a "?". Any other hidden trait is not drawn (`HearsayTraitGone`),
  so that nobody can count them. `tools/trait_rows.py` turns the rows of traits into `flowcontainer`s that skip
  hidden icons (a `fixedgridbox` leaves a gap; a `dynamicgridbox` puts the icon after a hidden one on top of the first,
  seen in game), and sizes the row by `hearsay_traits_shown`, not by the true
  number. Below certainty 2 that is one for the education plus the listed traits that they have.
- The "?" is drawn beneath the real icon, so a failed condition looks like the unmodded game.
- `tools/hearsay_traits.py` holds one line of hearsay per personality trait. A rumor taking certainty from 2 to 2.5 or 3
  tells one of them.
- Searching by a trait and sorting by a skill: the engine uses the truth and scripts cannot change that.
  - Rule: no script may run per stranger. The list can hold everyone alive; an earlier version that did froze the game.
  - In the character finder and the marriage and concubine windows (class `Search` in `tools/gui_patches.py`) the skill
    buttons only set a GUI variable (best first, worst first, off). The engine's list keeps the order of its sort menu
    and is never sorted by skill, as that would show the truth among strangers. The engine still applies every filter.
  - Our grid has as many rows as the engine's. The script value `hearsay_<kind>_row` (`tools/gen_sort.py`) gives the
    place in the engine's list that a row shows: first those heard of, sorted (known exactly, then by the middle of the
    range), then everyone else in the engine's order. Each row is the engine's own item, as only that can be clicked.
  - To know who heard of is in the list, an empty widget per person is made, `CHUNK` at a time; only those with
    `hearsay_cert` run a script. No GUI function tells whether someone is in a list. Another skill reuses the result.
  - The steps run on GUI variables: `_ready` (list settled), `_trait` (a hidden trait is searched for), `_at` (last part
    looked at), `_found` (all looked at). A change of the list's size, ends or order starts over.
  - A search by hidden traits shows only those known well enough. The dead hold no variables and count as strangers.
  - Windows are of two kinds with separate variables, as both can be open: `finder` and `picker`. To cover another
    picking window, give its GUI file `Search("picker").patches(...)`, as `matchmaker()` does.
  - Sorts by military strength, alliance power or the sum of all skills are left out (`CLOSED_SORTS`).
  - Other windows using the search widget cannot search for hidden traits (`HearsayTraitSearch`). The sexuality
    filter is hidden everywhere.
  - Other lists using the shared rows keep the engine's order and veil strangers while sorted by a skill. The
    chosen character above the list is exempt (`CHOSEN_ROW`).
  - `CHARACTER_<SKILL>` texts show the grade too (vanilla printed the true skill in the title window).
- True values printed by the game or another mod (skills, prowess, personality, strength, and breakdowns that name
  traits or exact skills) are replaced by the rules in `tools/masks.py`:
  - in texts: `zzz_hearsay_masked_lines_l_english.yml`, made by `gen_traits.py masked`;
  - in GUI types: `MASKED` in `gen_traits.py`. A type that uses `@constants` of its file needs the whole file instead;
  - in whole windows: entries with `masked` in `gui_patches.PATCHES`.
  - sums that show what a payer has (ransoms, demanded payments): `PAID`, each with a custom loc that knows who pays.
  - `tools/tests/test_masks.py` scans every live window and text of the playset. After a mod update, a failure there
    names the new leak. Windows that only show people the player always knows are listed in `OWN_PEOPLE`.
  - An opinion line names a trait only when `HearsayTraitSeen` says that they have it and the player knows it.
  - Views the engine calls general or attraction opinion ("Sadistic: -10") carry the bare trait name, so no text can mask
    them. The whole breakdown of the player's opinion of someone is hidden until their nature is known; the total stays.
  - Another mod can define a type or template ahead of the window that Hearsay patches, and the game then ignores our change.
    `test_no_changed_type_is_shadowed` finds that; the fix is an entry in `gen_traits.TYPES`.
  - Other mods also show values that they work out from skills or traits: the teacher badge and education bar of Child
    Education QoL, governor efficiency, strengths in the Social Relations window. `test_masks.py` cannot find new ones.
- Accepted leaks (the player chose to keep army sizes on the map exact and prestige, piety and influence visible): the order of
  the ledger and herd leaderboard when sorted by wealth, taxes of single holdings and titles, prices and refusals in
  interactions, strength totals of houses, faiths and confederations, a commander's traits on the army tooltip, presets
  with a trait outside the finder, skill sorting in windows with their own row layout, the vassal stance filter, interaction
  acceptance reasons, conditions such as "has the trait", event text that names a trait.
- Harmless lines in `error.log`: `'merit' (hbox)` in our types file (copied unchanged from IHC), and `hearsay_row`, `hearsay_place`
  and `hearsay_candidate` "used but never set" (the GUI sets them).

**Hidden wealth (v1.4)**
- Wealth follows military intelligence: `hearsay_wealth_level` is `hearsay_mil_level`, but 4 (exact) for the player's own
  court and spouses too. There is no new variable and no new task; Gather Intelligence steps 1 and 5 teach both.
  - 0: `?`, not even a debt. 1: a word ("Poor", "Debt"). Meeting someone or a rumor about their character does not
    change this; reports on forces, wars and Gather Intelligence do. The landless of other courts stay `?`.
    2-3: a range and the monthly balance as a range.
- `tools/gen_wealth.py` writes `hearsay_wealth_values.txt`, `hearsay_wealth_loc.txt` and `hearsay_wealth_l_english.yml`.
  Words and their limits are in `KINDS`. Per kind: `Hearsay<Kind>Amount` (the cell), `Hearsay<Kind>` (the tooltip),
  `Hearsay<Kind>Month` (the balance).
- The place inside the range is a shuffled `hearsay_mil_u`, as army sizes on the map would otherwise give it away.
- `masks.py` puts them into windows and texts. It also covers the sign checks (`GetTreasury < 0` picks a red text) and
  hides the income icon of religious heads. GUI checks use `HearsayWealthExactFlag`.
- Rejected by the player as too complicated for now: false rumors and uncertain scheme odds.

## Workflow

```bash
cd tools && python3 -m unittest discover -s tests   # 186 tests
python3 tools/lint.py                               # BOMs, writer whitelists, structure
python3 tools/check_gui_bases.py                    # after game/mod updates: are GUI bases unchanged and still winning?
python3 tools/gen_mil.py [values|loc|lines|quality|gui]   # regenerate military files; gui: all window copies
python3 tools/gen_wealth.py                         # regenerate wealth files
python3 tools/gen_layers.py                         # regenerate the trait layers (after a change of the lists or the playset)
python3 tools/gen_intel_map.py                      # regenerate the map of Gather Intelligence
python3 tools/gen_traits.py [types|lines|masked|rumors]   # regenerate the GUI types, hidden-trait files, masked texts
python3 tools/gen_sort.py                           # regenerate searching by trait and sorting by skill
python3 tools/gen_loc.py                            # regenerate the skill loc replace file
python3 tools/release.py <folder>                   # build both mods for Steam, see below
```

- Every `common/` and `events/` file needs exactly one UTF-8 BOM. Loc files start with BOM + `l_english:`.
- Mods of the collection that the author switches off go in `playset.SWITCHED_OFF`, so that the patch still fits the whole collection.
- Generated files are committed. Never hand-edit them; change the generator and regenerate.
- After a game or mod update, run `check_gui_bases.py`. If it fails, run `gen_mil.py gui` or, for a GUI type, `gen_traits.py types`;
  review the diff, then commit.
- Every in-game check costs the player a restart. Batch changes, ask for specific screenshots, then read
  `error.log` yourself (filter out the `ME_GetNomadicCouncilName` noise from another mod).
- A second copy of the game can be tested without the player: sealed with `bwrap` (own user folder, no network, game and mods
  read-only), on an `Xvfb` display, driven with XTest. It needs 8 GB of memory, so never beside the player's own game, and
  has no DLC. With the whole playset, start it without `-debug_mode` (which then reads all files once per mod) and lay tiny
  textures over the models of the mods.
- The repo holds the version for the author's playset, the Immersive Historical Collection (IHC): many windows are adapted
  copies of other mods. `release.py <folder>` builds the two mods for Steam from the last commit, runs all checks, and ships
  no tools or notes:
  - `hearsay`: made from the game alone. It regenerates `gui/` and `localization/replace/` with `HEARSAY_PLAIN=1`
    (`playset.PLAIN`). What exists only in mods is listed in `FROM_MODS` (`gui_patches.py`, `gen_traits.py`).
  - `hearsay_ihc`: every file of the repo that differs from it, so both together are the repo. A window only the plain version
    replaces (knights) gets the form of the collection back. Rebuild it after each update of the collection.
  - `release.py --hearsay ../hearsay_steam` builds the first one alone, whatever the playset. The launcher keeps the Steam id in its
    database and in `hearsay_steam.mod`, so keep that file, and upload the rebuilt folder as an update.
  - The player sees only the playset version: look at the plain one in the sealed game (`MOD=<folder>/hearsay`).
- Development docs: specs, plans, and spike results (in the v1.2 plan) are in `docs/superpowers/`.

## Engine lessons learned (hard-won; trust these)

1. **GUI `MakeScope.ScriptValue` can disagree with loc.** For unknown rulers, `hearsay_mil_level` read 4 through
   GUI `MakeScope.ScriptValue` while the custom loc path read 0. The GUI asks for exact strength and wealth through flags:
   `Not( StringIsEmpty( X.Custom('HearsayMilExactFlag') ) )`. In loc, `SCOPE.ScriptValue` inside a council
   task's `effect_desc` works and carries the task scopes, as vanilla Find Secrets does.
2. **GUI `And`/`Or` do not short-circuit.** Touching a missing scope (for example the top liege of an
   independent ruler) makes the whole expression fail, and a failed `visible` shows the widget. Move such logic
   into a custom loc with a script trigger (`HearsayMilDwExactFlag`).
3. **Localization replace order.** Replace files are ordered by their path inside the mod, then by mod. The
   last one wins. MIV's `localization/replace/english/interactive_replace_*` beat our file until we renamed it
   to `zzz_hearsay_mil_lines_*`. `tools/playset.py` (`loc_index`) models this order.
4. **Council tasks.** These facts were confirmed in a spike:
   - A county task (`task_type_county`, `county_target = all`) works on foreign counties.
   - In `monthly_on_action`, root = the liege and `scope:county` and `scope:councillor` exist.
   - `on_finish_task_county` has `scope:county.holder`, and `restart_on_finish` works.
   - `scope:councillor = { set_council_task = { task_type = task_disrupt_schemes } }` ends our task cleanly.
   - Vanilla guards `scope:county` in `progress`, because progress is evaluated before a county is picked.
     Always add `exists = scope:county`.
   - There is no effect to change task progress.
   - Only `potential_county` stops a running task. `valid_county` is checked only when the player picks a
     county.
5. **Removing a council task key breaks saves.** A save where a councillor was on that task fails with
   "Failed to read key reference" and the council seat is lost. Never ship and then remove task keys.
6. **Court positions.**
   - The icon is `gfx/interface/icons/court_position_types/<position_key>.dds`.
   - `aptitude:<position>` on the holder gives a level from 0 to 4.
   - `ai_candidate_score` has no plain character root, so use `court_position_candidate_score_base_value` and
     `court_position_candidate_aptitude_value`.
   - Use `base_court_position_validity_trigger = { EMPLOYER = scope:liege }` plus the `basic_*_court_position_effect`
     hooks.
7. **Vanilla side-effect pattern.** In the task's `monthly_on_action`:
   - `random_events` with `chance_to_happen` and a `0` weight entry;
   - the events gate on `skill > mediocre_skill_rating` (good) or `< high_skill_rating` (bad);
   - weights use `compare_modifier` with offset `inverted_*_skill_rating`;
   - a cooldown variable is set in `immediate`;
   - the tooltip lists the same gates as `triggered_desc` lines under `council_task_possible_side_effects`.
8. **Script values.**
   - Inside `every_x = { }` within a script value, `add` counts toward the total.
   - Use `every_`, not `random_`.
   - `scope:x.some_value` evaluates the value with that scope as root.
   - `min`/`max` act as running clamps.
9. **Celestial government** keeps `councillor_spymaster`, renamed through desc keys. The ministry seats are
   extra.
10. **UI sizes.** The character window strength cell is 72px wide. Long ranges overflow, so we use a small icon,
    shrink-to-fit text and K format.
11. **GUI load order.** The first definition of a type or template counts. Files load by name, those of a folder before its
    subfolders; of files with the same path only the last mod's is read.
12. **Toasts.** The title is one line; a whole sentence is shrunk and cut off. Put it in `desc`, with
    `type = event_toast_text_good|neutral|bad`.
13. **A repeating event keeps its scopes.** Saved scopes and lists made with `add_to_list` travel on with `trigger_event`. Use
    `add_to_temporary_list`, and save a scope right before it is needed.
14. **Console.** `run file.txt` runs effects from the folder `run` of the user folder. `scripted_tests` freezes the game.

## Player's preferences (design feedback received)

- Match vanilla presentation exactly:
  - Court positions show what the current holder gives at their aptitude, not formulas.
  - Council task tooltips follow the Find Secrets / Bestow Royal Favor layout: "At 100%", a chance line, and
    possible side effects in green and red by skill.
  - Read the vanilla code before designing anything similar.
- Flavor matters, but tooltips must be short and informative. Put flavor in event text and letters.
- Icons must match what the role actually does. A violent icon (dagger, sword) only suits a role that does
  violent work. The Foreign Spy gathers information, so it uses sealed letters.
- The declare-war screen must look balanced: mirror the player's box rather than shrinking the enemy's.
- Text must never overflow its cell. Use K for big numbers.
- Never reveal hidden values through UI side channels (ratios, scales, exact breakdowns).
- Main purposes: planning wars, then marriages.
- Commits: Conventional Commits, subject line only, no body or trailers. Prefer several small commits. Merge or
  push only when the player says so.

## Open items

- Release on Steam: Hearsay 1.7.0 is built in `../hearsay_steam`, seen in game without other mods on 2027-01-02, and the pictures are new.
  The text is `docs/steam_page.txt`. Uploaded on 2027-01-02: https://steamcommunity.com/sharedfiles/filedetails/?id=3868890155
  For an update the upload window must show mod ID 3868890155 (type it in if it is empty, or Steam makes a second item), and the
  description is sent again each time. Steam must be logged in, or the launcher says "Unknown error from Steam".
- The IHC patch builds again (`release.py <folder>`), but is not published: first ask the authors of the windows in it, then add
  its link to both pages. It was compared file by file, not run as a mod of its own.
- Not yet seen in game: the maps of the kurultai tasks and of the real Convince De Jure (both need a DLC; stand-in tasks
  worked), prisoners in the outliner.
