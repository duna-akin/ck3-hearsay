# Hearsay: imperfect knowledge of other characters (v1 design)

## Intent

The player should not have perfect information about every character in the world.
Two goals, equally weighted:

- **Flavor:** you come to know people the way a medieval ruler would: through rumors,
  travelers' accounts, letters, meeting them in person, and time spent near them.
- **Challenge and realism:** choosing a spouse, councillor or war target means working
  from what you have heard, not from exact numbers. Knowledge improves over time.

Inspired by obfusCKate (Workshop 2874007571), which does not work with the player's
playset: it is built for game version 1.14 and replaces 51 whole vanilla files (47 of
them GUI), 22 of which clash with enabled mods. Hearsay must avoid that design.

v1 is deliberately small: **skills only**.

## Target environment

- Crusader Kings III 1.21.2 (All Under Heaven), Linux.
- Active playset "IHC", about 160 enabled mods, with IHC - Mega Compatch (3828582426)
  near the bottom. IHC merges many mods' GUI edits into its own copies of vanilla GUI
  files (including `window_character.gui`).
- Local mod folder: `~/.local/share/Paradox Interactive/Crusader Kings III/mod/hearsay/`
  (this repo), with a `hearsay.mod` descriptor next to it in `mod/` once built.
- Vanilla game files: `~/.local/share/Steam/steamapps/common/Crusader Kings III/game/`.
- Workshop mods: `~/.local/share/Steam/steamapps/workshop/content/1158310/<id>/`.
- Logs: `~/.local/share/Paradox Interactive/Crusader Kings III/logs/` (`error.log`,
  `game.log`). GUI and localization are not reliably hot-reloaded; test after a restart.
- Only the player can test in game. Each in-game test costs the player a restart, so
  batch changes and make each test request specific.

## Goals (v1)

1. Skill numbers (diplomacy, martial, stewardship, intrigue, learning, prowess) shown
   through the shared localization key `SKILL_ITEM_VALUE` depend on what the player
   knows about that character:
   - **Known:** exact number, as now.
   - **Faint rumor / Rumored / Reliable account:** a letter-grade range that is
     broader the less certain the player is, and always true (see Display).
   - **Unknown:** `?`.
2. The skill tooltip `SKILL_ITEM_TOOLTIP` (breakdown + effects) is replaced for rumored
   and unknown characters by a short text saying what the player knows and how to learn
   more. Known characters keep the vanilla tooltip.
3. Knowledge comes from these v1 sources:
   - **Automatically known (live check, no storage):** the player themself; close family
     (parents, children, siblings, spouses, grandparents, grandchildren); everyone in the
     player's court (courtiers and guests); the player's direct vassals; the player's
     liege; the player's councillors.
   - **Automatic baseline certainty (live check):** other landed rulers inside the
     player's top liege's realm start at **Rumored**; independent rulers whose realms
     border the player's top realm, and the player's top liege, start at **Faint rumor**.
     Stored knowledge can raise someone above their baseline, never lower them below it.
   - **Learned, stored:** characters the player has learned about through events or
     meetings (below). Stored knowledge never decays in v1.
   - **Once known, stays known:** someone who was automatically known (e.g. a courtier)
     keeps known status after they leave court / stop being a vassal.
   - **Rumor events:** periodically, the player hears a rumor about a character they
     don't know well; that character's certainty rises one step (Unknown → Faint rumor →
     Rumored → Reliable account). Rumors never make someone Known; only meeting does. Flavored text (a merchant, a
     pilgrim, a letter from a vassal or courtier) that names the person and hints at their
     strongest skill. Candidates should be people the player plausibly cares about:
     rulers within diplomatic range, their heirs and spouses, and unmarried adult nobles
     at nearby courts (marriage prospects).
   - **Meeting in person:** characters who attend the same activity (feast, hunt,
     pilgrimage, tournament, etc.) as the player become known when it ends.
     *(Changed in 1.4: the host and a few guests, one step per activity, never exact.)*
4. **Succession (player's choice: secondhand inheritance).** When the player continues
   as an heir, everyone the previous character knew (stored or automatically known at
   the moment of death) becomes a **Reliable account** for the heir; lower certainty
   levels carry over unchanged. The heir's own automatic known/baseline sets apply as
   usual. The heir does not inherit "Known" status directly. Knowledge belongs to the played character, so a succession
   hook must copy it across with that downgrade.
5. **Single-player only** (Claude's call). Knowledge is tracked for the played character
   only; no per-player multiplayer handling.
6. The AI is unaffected. AI characters keep perfect information; only what the player
   sees changes.

## Display (player's choice: letter-grade ranges, in the style of obfusCKate)

Grades follow vanilla `NCharacter.SKILL_LEVELS_VALUES` (4/8/12/16):

| Grade | Skill | Vanilla level | Color |
|-------|-------|---------------|-------|
| F | 0–4 | terrible | grey |
| D | 5–8 | poor | grey |
| C | 9–12 | average | default |
| B | 13–16 | good | green |
| A | 17–20 | excellent | gold |
| S | 21+ | beyond excellent (player's choice) | purple/bright |

Certainty levels and what they show:

| Certainty | Shown | Span |
|-----------|-------|------|
| Unknown | `?` | — |
| Faint rumor | e.g. `D–B` | 3 grades |
| Rumored | e.g. `C–B` | 2 grades |
| Reliable account | e.g. `B` | 1 grade |
| Known | e.g. `14` | exact |

Rules:

- **Always true:** the character's real grade is always inside the shown range.
- **Not centered on the truth:** each character gets a random but fixed position of
  their true grade within the span (per character, ideally per skill), so the middle
  of the range never gives the answer away.
- **Only narrows:** when certainty rises, the new, narrower range lies inside the old
  one. It never jumps.
- **Follows the character:** the range is computed from the current skill value, so it
  stays true when skills change (aging, education, traits).
- **Clamped at the ends:** a range never goes below F or above S (a faint rumor about a
  legendary general shows `A–S`).
- Ranges are at most 3 characters (`D–B`), which fits the 32 px list cell
  (`widget_skill_item_no_icon`). Builder confirms in the first in-game test.
- **Tooltip** (rumored levels) names the range in words and the certainty, e.g.
  "Said to be between Average and Good (C–B). Your sources: hearsay." plus a line on
  how to learn more (meet them in person). Unknown: "You know nothing reliable of
  [name]."
- Prior art: obfusCKate's
  `localization/english/replace/gui/000_obf_character_window_l_english.yml` already
  bands `SkillItem.GetValue` with `SelectLocalization` and `*_int32` comparisons inside
  a localization key (game version 1.14), which supports the technical approach.

## Non-goals (v1)

- Traits, armies, scheme odds, wealth, opinions. Later versions.
- Prowess and other numbers drawn directly via `Character.GetSkill(...)` in about 11
  windows (knights, accolades, some tooltips). They stay visible in v1.
- Other known leaks accepted for v1: character finder sort-by-skill ordering,
  interaction acceptance breakdowns, councillor task effectiveness numbers.
- `skill_icon_label_vertical` draws `[SkillItem.GetValue]` directly, but its only use
  is the council task window (the player's own councillors, always known). Not a leak.
- Rumors that are false. (Possible later: false rumored *traits* only.)
- Knowledge decay, spymaster "investigate" task or interaction, correspondence
  interactions. Possible v2.
- Game rule toggle. Disabling the mod is the off switch.
- Non-English localization.

## Anti-goals (a failure even if it works)

- Editing or overriding **any GUI file** (ours or someone else's). This is the core
  reason for this design; it is what broke obfusCKate and what crashed the game earlier
  in this playset.
- Editing any Workshop mod's files.
- Changing gameplay numbers, AI behavior, or the outcome of anything. Display and
  player knowledge only.
- A noticeable slowdown in character lists (the knowledge check runs for every skill of
  every visible row) or monthly ticks (the stored-knowledge pulse).
- Event spam: rumor events should feel occasional (order of a few per year at most).

## Approaches considered

1. **Replace the `SKILL_ITEM_VALUE` / `SKILL_ITEM_TOOLTIP` localization text (chosen).**
   Vanilla defines `SKILL_ITEM_VALUE: "[SkillItem.GetValue]"`, and that key is the
   only thing drawing skill numbers in the character window (including IHC's merged
   one), character lists and finder (`shared/lists.gui`), `shared/misc_components.gui`
   (council, appointments) and the tax collector window. No enabled mod redefines either
   key. Our version checks the player's knowledge of the character in context and shows
   the exact number, the rumored value, or `?`. Touches no GUI file and survives IHC
   updates.
2. **Redefine the shared skill GUI types** (`widget_skill_item_no_icon`,
   `skill_icon_label`, …) in an early-sorting types file (GUI types are
   first-definition-wins; IHC already does this in
   `!!!!!!!!!_ihc121_merged_gui_types.gui`). Covers lists but not the character window,
   which draws skills inline, so it would also need IHC's merged `window_character.gui`
   edited. Fallback only, if approach 1 is technically impossible.
3. **Override whole windows like obfusCKate.** Rejected: fragile, clashes with IHC,
   breaks on every update.

The player chose approach 1.

## Key technical risk (verify first)

It is unverified that, inside a localization string used by a GUI widget, the text can
(a) resolve the `Character` in the widget's data context, (b) call a scripted GUI
check such as
`GetScriptedGui('hearsay_knows').IsShown( GuiScope.SetRoot( GetPlayer.MakeScope ).AddScope( 'target', Character.MakeScope ).End )`,
and (c) branch on it (e.g. `SelectLocalization`) and on `SkillItem.GetValue` bands.
The first build step must be a minimal in-game test of exactly this, across the
character window and a character list. If it fails in a way that can't be worked around
(e.g. `Character` isn't reachable from `SkillItem` contexts), stop and report back
before switching to approach 2.

## Decided

- Approach 1; vague-but-true display as letter-grade ranges; skills only; player
  knowledge only.
- Succession: the heir inherits the predecessor's Known characters as Reliable
  accounts; other certainty levels carry over unchanged.
- Name: **Hearsay** (builder's call, made by Claude).
- Local mod in this git repo; commits are single-line Conventional Commits with no body
  or attribution lines.
- Localization override goes in `localization/replace/english/` with UTF-8 BOM.

## Left to the builder

- How stored knowledge is represented (e.g. variable lists of knowers on the target
  character vs. lists on the player), as long as list lookups stay cheap.
- Exact triggers and on_actions used for activity attendance and the "once known, stays
  known" capture (event-driven vs. a periodic pulse).
- Rumor event frequency, candidate selection details, and wording (period-appropriate,
  short, in the style of vanilla events).
- How "strongest skill" is picked for the rumor hint.
- File layout and naming inside the mod (prefix everything `hearsay_`).
- Debug aids (e.g. a debug-only decision to dump the player's knowledge), removed or
  hidden before handing over.
