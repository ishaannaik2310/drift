---
name: DRIFT — Hallmark Furrow Light Survey
description: Cool light survey paper (oklch(97.2% 0.005 230) / #F3F6F9), crisp white record sheets (#FFFFFF), generated topographic isolines, moulded tangerine keys, forest-green verification chips, and lifted 3D partition chamber.
theme: hallmark/furrow (cool light paper variant)
colors:
  paper: "oklch(97.2% 0.005 230)"
  paper-2: "oklch(99.8% 0.002 230)"
  paper-3: "oklch(93.5% 0.008 230)"
  ink: "oklch(18% 0.012 240)"
  ink-2: "oklch(28% 0.012 240)"
  muted: "oklch(44% 0.014 235)"
  rule: "oklch(89% 0.009 230)"
  accent: "oklch(70% 0.19 40)"
  accent-ink: "oklch(16% 0.012 240)"
  green: "oklch(43% 0.125 155)"
  contour: "oklch(58% 0.05 55)"
  water: "oklch(56% 0.07 232)"
  hedge: "oklch(48% 0.10 155)"
typography:
  sans: "\"Segoe UI Variable Display\", \"Segoe UI\", system-ui, sans-serif"
  mono: "\"Cascadia Mono\", \"Consolas\", monospace"
radii:
  chip: "4px"
  control: "8px"
  card: "12px"
  entry: "16px"
---

# Design System: DRIFT — Hallmark Furrow Light Survey

Adapted from **`nutlope/hallmark` — `Furrow`** alongside `impeccable`, `anti-slop`, `stageshow`, and `dimensional-drawing`:

- **Light Survey Canvas & Borderless Rule Hierarchy:** Built on bright cool architectural paper (`--color-paper`) and pure white (`--color-paper-2`) without warm cream/beige casts or stacked white box clutter. Ranked passages, verdicts, comparisons, and RAG Lab charts open directly onto ruled `2px` ink headers and `1px` hairlines.
- **Generated Topographic Survey Map (`initSurveyMap`):** Draws sienna marching-contour isolines, a slate partition stream, green dotted perimeter boundaries, and release contour markers (`4.2.0`, `5.0.0`, `5.2.0`) behind `.stage-band` on load/resize, fading smoothly into open left copy and hiding cleanly on narrow screens.
- **Tactile Tangerine Keys & Grass-Green In-Date Signals:** Primary actions use high-contrast deep charcoal ink over moulded tangerine (`--color-accent`), paired with forest-green verified badges and calm outline secondary presets.
- **Lifted Smooth 3D Hardware Chamber (`createPartitionStage`):** Housed in a smooth `16px`-rounded dark instrument block (`#181A1F` range) that contrasts crisp tangerine active slabs (`5.0.0`), green verified slabs (`4.2.0`), Z-axis CAD `Δz` ordinate ticks, and clear stepped leader callouts (`LOCK 5.0.0`, `VERIFIED 4.2.0`, `4.2.0 to 5.0.0`, `R1 CROSS-LEAK`) without crowding text.
- **Verification Gates:** Passes `sloplint --scope app --genre modern-minimal` (`0 FAIL`, `0 REFLEX`), `impeccable detect --json` (`[]` on desktop and mobile), and strict CSP compliance.
