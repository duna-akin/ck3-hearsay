# Hearsay v1.3: hidden traits

**Why:** we should not know what kind of person a ruler is until we spy on them, hear rumors or meet them.
The player picked revealing in layers and left the design choices to the builder.

## Layers (reuse skill certainty, no new knowledge storage)

| Certainty | Newly visible |
|---|---|
| 0 Unknown | What anyone can see: body, beauty, wounds, visible illness, anything uncategorised |
| 1 Faint rumor | Renown: fame, lifestyle and court traits |
| 2 Rumored | Upbringing: education, commander traits, natural intelligence |
| 3 Reliable account | Nature: personality, childhood traits, troubles of the mind, fertility, personality summary, sexuality |

The player, their family, court and vassals are always fully known (certainty 4), as with skills.

## Decisions

- A hidden trait shows as a drained "?" medallion. Its tooltip says which kind of thing is unknown and what
  would reveal it. The number of hidden traits is visible; that is accepted, and invites curiosity.
- The personality summary beside a name becomes how well we know them: "A stranger", "Known by name",
  "Known by repute", then the real summary.
- Rumors reveal character in prose. The rumor that completes a reliable account hints at one real personality
  trait instead of naming it.
- Opinion breakdowns say that natures agree or clash, without naming the traits. The engine gives those lines no
  character to test, so this applies to everyone.

## Approaches

1. **Shared trait icon (chosen).** GUI types are first-definition-wins, so one early file replaces the type
   `icon_trait` for almost every window. Rules live in script (`GuiScope...Custom('HearsayTraitVeil')`).
2. Dynamic names and icons in the trait definitions: would cover text too, but means copying hundreds of traits
   from about 30 mods, and effects would still show.
3. Patching each window: many more GUI copies to maintain.

**Fails open:** a GUI condition that errors is treated as visible, so the "?" is drawn beneath the real icon.

## Accepted leaks (non-goals)

Sorting the character finder by skill, its vassal stance filter, reasons in interaction acceptance ("Is Greedy"), event text, and skill or
trait comparisons made by vanilla triggers.
