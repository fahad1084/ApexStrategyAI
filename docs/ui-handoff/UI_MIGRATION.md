# ApexStrategy AI — UI migration brief for the coding agent

You are restyling an existing, working project so that it matches the approved prototype.
This document tells you what to take from the prototype and what you must leave alone.

**Files supplied with this brief**

| File | Use |
|---|---|
| `UI_MIGRATION.md` | This brief. Follow it. |
| `apexstrategy-prototype.html` | The approved prototype. Open it in a browser and read its source: it is the visual source of truth. |
| `assets/logo-mark.svg` | Full-colour logo mark for dark backgrounds (top bar, landing). |
| `assets/logo-mark-on-light.svg` | Logo mark for white or light backgrounds (documents, exports). |
| `assets/logo-mono.svg` | Single-colour mark using `currentColor` (on gold tiles, buttons). |
| `assets/logo-animated.svg` | Self-contained animated intro (draw, start-line pop, lapping car). |
| `assets/loader.svg` | Self-contained looping loader. |
| `assets/app-icon.svg` | App icon source (gold tile with navy mark). |
| `assets/favicon-16.png`, `favicon-32.png`, `apple-touch-icon.png` (180), `icon-192.png`, `icon-512.png` | Ready-made favicons and app icons. |

Copy the `assets/` files into the project's public or static assets folder. Inline the SVG markup
in components where it must follow theme tokens (section 7); use the files directly elsewhere.

---

## 1. Scope and hard rules

**This is a presentation-layer change only.**

Do:
- Change styles, design tokens, fonts, layout, markup structure of UI components, and animations.
- Add the logo, loader and splash.
- Add purely presentational components (Card, ProvenanceBadge, TyreChip, StintBar, etc.).

Do not:
- Change backend code, API routes, request or response shapes, database, or ML code.
- Change business logic, calculations, state management, data fetching, routing paths, or validation rules.
- Rename or remove props, hooks, stores, services, environment variables or `data-testid` attributes.
- Copy the prototype's JavaScript logic or its numbers. The prototype runs on synthetic data and a
  simplified formula. The real project's logic and data are correct by definition.
- Add screens or controls that have no working feature behind them (see section 9).

If a visual change seems to require a logic change, stop and report it instead of making it.

**Working method**
1. Read the project first: framework, styling approach (CSS Modules, Tailwind, styled-components,
   plain CSS), chart library, router, component tree. Adapt this brief to what exists. Do not
   switch styling approach or chart library.
2. Create a branch. Commit in the order given in section 10.
3. Run the existing tests, type-check and lint after every step. They must stay green.
   Update snapshot tests only where the change is purely visual, and say so.
4. Finish with the checklist in section 11 and a short report of anything you could not map.

---

## 2. Design tokens

Single dark theme called **Podium**: deep navy with gold. There is no light theme.
Put these in one global file (for example `src/styles/tokens.css`) and reference them everywhere.
Never hard-code a colour in a component.

```css
:root {
  color-scheme: dark;

  /* surfaces and text */
  --bg: #0B1026;        /* page */
  --surface: #131A3A;   /* cards, inputs */
  --sunk: #080C1D;      /* wells, table hover, code blocks */
  --ink: #F3F0E6;       /* primary text */
  --ink2: #A3A9C4;      /* secondary text, axis labels */
  --line: #283058;      /* borders, grid lines */

  /* brand */
  --accent: #E3B755;    /* gold */
  --accent2: #F6E2A6;   /* pale gold */
  --on-accent: #0B1026; /* text on gold */

  /* data provenance (section 5) */
  --pred: #8FC7FF;      /* model predictions */
  --sim: #FF9F6B;       /* simulated results */

  /* status */
  --good: #63DDB0;
  --bad: #FF7A7A;

  /* tyre compounds */
  --soft: #FF5A5A;
  --med: #F2C230;
  --hard: #F3F0E6;
  --on-soft: #0B1026;
  --on-tyre: #0B1026;

  /* chart series (drivers, plans), in this order */
  --c1: #8FC7FF;
  --c2: #E3B755;
  --c3: #63DDB0;
  --c4: #D8A6FF;

  /* type */
  --display: "Saira Condensed", "Arial Narrow", sans-serif;
  --body: "Barlow", system-ui, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, monospace;
}

body {
  margin: 0;
  color: var(--ink);
  font: 16px/1.5 var(--body);
  background:
    radial-gradient(1000px 500px at 50% -15%, rgb(227 183 85 / .14), transparent 65%),
    var(--bg);
  background-repeat: no-repeat;
}
```

Fonts (Google Fonts): Saira Condensed 500/600/700, Barlow 400/500/600, IBM Plex Mono 400/500/600.

### Type scale
| Role | Font | Size / weight | Notes |
|---|---|---|---|
| h1 | display | 36px / 600 | letter-spacing .03em, line-height 1.15 |
| h2 (card title) | display | 22px / 600 | letter-spacing .03em |
| h3 | display | 18px / 600 | |
| Body | body | 16px / 400 | |
| Small / helper | body | 13–14px | colour `--ink2` |
| Label (eyebrow) | body | 11px / 600 | uppercase, letter-spacing .08em, `--ink2` |
| Numbers, lap times, tables of figures | mono | inherit | always `font-variant-numeric: tabular-nums` |
| Stat value | display | 30px / 600 | colour `--accent2` |
| Prediction readout | mono | clamp(36px, 7vw, 56px) / 600 | colour `--pred` |
| Landing headline | display | clamp(46px, 8vw, 92px) | line-height .92, second line in `--accent` |

### Spacing and shape
- Page container: max-width 1240px, side padding `clamp(16px, 3vw, 28px)`, 48px bottom padding.
- Gap between cards and sections: 18px. Use flex or grid with `gap`, not margins.
- Card: radius 22px, padding 24px, 1px `--line` border, background `--surface`,
  `box-shadow: inset 0 1px 0 rgb(246 226 166 / .14)`, inner gap 12px.
- Inputs and selects: radius 10px, 1px `--line` border, `--surface` background, padding 6px 8px.
- Buttons: pill (radius 999px), padding 7px 14px, 600 14px body font.
- Stat strip and stint bars: radius 22px and 999px respectively.
- Focus: `outline: 2px solid var(--accent); outline-offset: 2px` on `:focus-visible` for every control.

---

## 3. App shell

**Top bar** (flex, wraps): logo lockup on the left (links to the landing page), then the
context selectors pushed right (`margin-left: auto`): Season, Race, Driver. Each selector has an
11px uppercase label above it. Keep whatever state and handlers the selectors already use.

**Navigation**: one horizontal row of text tabs under the top bar.
- Container: `display:flex; gap:4px; overflow-x:auto; justify-content: safe center;
  border-bottom: 1px solid var(--line); margin-bottom: 20px`.
- Tab: display font, 16px / 600, padding 8px 10px, colour `--ink2`, no background,
  `border-bottom: 2px solid transparent; margin-bottom: -1px`.
- Hover: colour `--ink`. Active (`aria-current="page"`): colour `--accent`, bottom border `--accent`.
- On narrow screens the row scrolls sideways; it never wraps and the page never scrolls sideways.

**Landing page**: the top bar shows only the logo there; tabs and context selectors are hidden.

---

## 4. Components

Build these as small presentational components and reuse them. Names are suggestions.

### Card
Structure: header row (`h2` on the left, optional badge or action on the right, wraps), then content.
The `h2` in a card header has a 36px × 2px gold bar under it (`::after`, margin-top 6px).

### Buttons
- Default: `--surface` background, 1px `--line` border, `--ink` text. Hover: border `--ink`.
- Primary: `background: linear-gradient(180deg, var(--accent2), var(--accent))`, text `--on-accent`, no border.
- Small: padding 3px 8px, 12px.
- Large (landing only): 16px, padding 11px 20px.

### Stat strip
A grid `repeat(auto-fit, minmax(140px, 1fr))` with 1px gaps showing `--line` between cells, one
outer border, radius 22px, `overflow:hidden`. Each cell: `--surface`, padding 12px 14px, a label,
then the value.

### ProvenanceBadge — required on every data panel
Every card that shows data carries exactly one of these in its header. This is the most important
rule in the design: a viewer must never mistake a simulated or predicted number for a measured one.

| Badge | Meaning | Text colour | Icon (16×10px, left of text) |
|---|---|---|---|
| ACTUAL | historical data | `--ink` | solid filled block |
| PREDICTED | model output | `--pred` | 2px dashed outline, empty |
| SIMULATED | simulator output | `--sim` | diagonal hatch (`repeating-linear-gradient(135deg, var(--sim) 0 2px, transparent 2px 5px)`) with 1px border |

Text: 11px / 600, uppercase, letter-spacing .07em. The distinction never relies on colour alone.

### TyreChip
22px circle, `--surface` fill, 3px ring in the compound colour (`--soft` / `--med` / `--hard`),
letter S / M / H centred in mono 11px / 600. Give it a `title` with the full compound name.

### StintBar and LapAxis
- Bar: `display:flex; height:30px; gap:2px; background: var(--ink); border-radius:999px; overflow:hidden`.
- One segment per stint with `flex: <lap count> 1 0`, background = compound colour, text = compound
  letter and lap count (for example `M 21`) in mono 12px / 600. Text colour `--on-soft` on soft,
  `--on-tyre` on medium and hard.
- Under the bar, a lap axis: five mono 11px labels spread with `justify-content: space-between`
  (Lap 1, ¼, ½, ¾, last lap).
- When several bars are stacked (driver comparison, strategy plans), use a two-column grid:
  `64px` label column, bar column. All bars share one axis so laps line up vertically.

### Tables
`border-collapse: collapse`, 14px, cells padded 6px 10px with a 1px `--line` bottom border.
Headers: 11px uppercase, letter-spacing .07em, `--ink2`, sticky top. Numeric columns right-aligned
in mono. Row hover: `--sunk` background. Wrap every table in an `overflow-x:auto` container;
long tables also get `max-height: 330px; overflow-y:auto`.

### Charts
Keep the project's existing chart library and data. Restyle to match:
- Grid lines `--line`; axis and tick text mono 11px in `--ink2`; no chart border or background.
- Line width 2px, round joins. Break the line across pit laps instead of joining over the gap.
- Series colours from `--c1`…`--c4` in order (drivers, strategy plans).
- **Actual** = solid line in `--ink` (or the driver's series colour). **Predicted** = dashed line
  (`6 4`) in `--pred`, hollow circle markers. Reference lines (zero, perfect prediction) = 1.5px `--ink2`.
- Lap-time axes are formatted `m:ss.s`; tooltips `m:ss.sss`. Axis titles state units ("Lap", "Lap time", "Gap (s)").
- Legend sits above the chart as a wrapped row of line or dot swatches with labels.
- Tooltip: `--ink` background, `--bg` text, mono 12px, radius 4px, padding 6px 8px, with a vertical
  cursor line in `--ink2`.

### State components
- **Note**: 3px left border `--sim`, `--sunk` background, padding 10px 12px. Used for assumptions and demo notices.
- **Error**: same shape with `--bad` border and bold `--bad` first line. Text says what went wrong and what to do.
- **Empty**: 1px dashed `--line` border, radius 6px, padding 22px, centred `--ink2` text that says what will appear and how to make it appear.
- **Skeleton**: `--sunk` blocks, radius 3px, pulsing (section 6).
- **Status pill**: mono 12px / 600, radius 999px, 1px border in current colour, 8px dot before the text.
  Healthy `--good`, failing `--bad`, unknown `--ink2`.

---

## 5. Screens

Restyle the screens the project already has. For each one, keep its existing data, handlers and
routes; change only layout and styling to match the prototype screen of the same name.

| Screen | Layout to match |
|---|---|
| Landing | Two-column hero (logo lockup, eyebrow, headline, lead paragraph, two buttons / circuit card with two example stint bars). Three linked feature cards. "How it works" row of five numbered steps with a 3px gold top border. Tech-stack chips. |
| Overview | Title row with race name and primary button to the simulator. Stat strip. "Race pace" card: legend, lap chart, stint bar with lap axis. Two cards below: saved comparisons (table or empty state) and next steps. |
| Race explorer | One card with driver toggles, "hide pit laps" checkbox, lap chart, stacked stint bars. Below, two cards side by side: stint summary table and scrollable lap table. |
| Race replay | Two columns: circuit map card, running-order card (clock, table, play/pause, speed). Full-width "Lap axis" card with a scrubber above each driver's stint bar. |
| Lap-time prediction | Two columns, 370px form card and a flexible result card. Result card states: empty, loading, error, validation error, result (large readout, typical error, tyre-age chart, nearest actual laps). |
| Strategy simulator | Two columns, 370px left (Plans card, Assumptions card with sliders) and flexible right (timeline, projected result with breakdown table and explanation, gap chart, stint pace chart). |
| Model evaluation | Notice, six-cell metric strip, two charts side by side (predicted vs actual scatter, error by lap), full-width actual-vs-predicted chart, then compound table and limitations list. |
| Architecture | Health card and endpoint contract side by side, layered view, class diagram, sequence diagram, decisions table. |
| Brand | Animated logo hero, app icon sizes, mark sizes, lockups, loader. |

Two-column layouts collapse to one column below 900px. Card grids use
`repeat(auto-fit, minmax(min(100%, 360px), 1fr))`.

---

## 6. Animations

Wrap every animation in `@media (prefers-reduced-motion: no-preference)`. With reduced motion,
nothing moves and everything is visible in its final state.

| Name | Where | Spec |
|---|---|---|
| Rise | Direct children of a screen | `opacity 0 → 1`, `translateY(10px) → 0`, 0.4s `cubic-bezier(.2,.7,.2,1)`, fill both. Stagger 60ms per child, capped at 240ms. |
| Stint grow | Stint bar segments | `scaleX(0) → 1`, origin left, 0.6s `cubic-bezier(.2,.7,.2,1)`, delay 0.2s. |
| Line draw | Solid chart lines | Path with `pathLength="1"`; `stroke-dasharray:1; stroke-dashoffset: 1 → 0`, 1s ease-out, delay 0.15s. |
| Fade in | Dashed lines, chart dots | `opacity 0 → 1`, 0.7s ease-out, delay 0.3s. |
| Count-up | Prediction readout | 600ms, ease-out cubic, from (value − 1.2 s) to the value, when a new result arrives. |
| Flash | "Plan X is N s faster" sentence | Only when the fastest plan changes: background `--accent` and text `--on-accent` fading to normal over 0.9s. |
| Controls | Buttons, tabs, inputs, cards | `transition: background-color .15s, color .15s, border-color .15s, transform .12s, box-shadow .15s`. |
| Press | Buttons | `:active { transform: scale(.96) }`. |
| Primary hover | Primary buttons | `translateY(-1px)` and `box-shadow: 0 3px 10px rgb(0 0 0 / .18)`. |
| Card hover | Landing feature cards | `translateY(-3px)`, border `--accent`. |
| Row hover | Table rows | background `--sunk`, 0.12s. |
| Skeleton pulse | Loading blocks | opacity 1 ↔ 0.4, 1s, infinite alternate. |
| Tooltip | Chart tooltip | fade in 0.12s. |
| Status pulse | Dot in a healthy status pill | opacity pulse 1.2s infinite alternate. |
| Landing headline | Landing h1 | Rise, 0.7s. |

**When the entrance animations play.** Rise, stint grow, line draw and fade in play when the user
changes screen, race or driver, and when a new prediction result arrives. They must **not** replay
on every re-render. In particular, dragging an assumption slider updates the charts instantly with
no draw animation. Implement this with a key or flag tied to route and context, not to data.

---

## 7. Logo: "Circuit A"

A fictional circuit drawn as a letter A, with a start line. Use the SVG below exactly; do not redraw it.
All versions use a 120 × 120 viewBox.

```html
<!-- once, near the top of the document -->
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <linearGradient id="gLogo" gradientUnits="userSpaceOnUse" x1="0" y1="120" x2="120" y2="0">
      <stop offset="0" style="stop-color:var(--accent)"/>
      <stop offset="1" style="stop-color:var(--accent2)"/>
    </linearGradient>
  </defs>
</svg>
```

Circuit path (starts at the start line), referred to below as `LP`:

```
M60 91L36 101C24 106 13 98 19 84L41 35C45 25 51 18 60 18C69 18 75 25 79 35L101 84C107 98 96 106 84 101Z
```

| Version | Markup |
|---|---|
| Full-colour mark | `<path d="LP" fill="none" stroke="url(#gLogo)" stroke-width="11" stroke-linejoin="round"/>` plus start line `<path d="M60 81V101" stroke="currentColor" stroke-width="6" stroke-linecap="round"/>` |
| Mono mark (on gold) | `LP` with `stroke="currentColor" stroke-width="12"`, plus `<circle cx="60" cy="18" r="9" fill="currentColor"/>`. No start line. |
| App icon tile | Rounded square, `linear-gradient(135deg, var(--accent), var(--accent2))`, mono mark in `--on-accent` at 72% of the tile. Corner radius about 25% of the tile. Sizes 512, 180, 32, 16 px. |
| Wordmark | "Apex**Strategy** AI", display font 700, letter-spacing .02em; "Strategy" in `--accent`. A normal space separates the three words. |
| Top-bar lockup | 30px mark + wordmark at 24px, 8px gap. |

**Animated logo** (landing, Brand page, splash):
1. The circuit draws: `pathLength="1"`, dashoffset 1 → 0, 1.8s `cubic-bezier(.3,.7,.2,1)`, delay 0.3s.
2. The start line pops: `scale(0) → 1`, origin `60px 91px`, 0.5s `cubic-bezier(.2,1.6,.4,1)`, delay 1.9s.
3. A car laps forever: `<circle r="5" fill="var(--ink)">` with
   `<animateMotion dur="3s" begin="2.2s" repeatCount="indefinite" path="LP"/>`.

**Loader** (use wherever the app waits on the API): the circuit in `--line` at stroke-width 11, and a
`--accent2` dot `r="9"` lapping it with `animateMotion dur="1.4s" repeatCount="indefinite"`. Under
40px, use stroke-width 14 and `r="13"`. Put a short label beneath it ("Estimating lap time…").
Wrap in `role="status"`. With reduced motion, show the dot static at `cx="60" cy="18"`.

**Splash** (first load only): full-screen `--bg` overlay with the animated logo at 150px above the
wordmark; circuit draw shortened to 1.2s. Fade out at 1.7s over 0.45s and remove from the DOM at
2.2s. `pointer-events:none`. Skip it entirely with reduced motion. It must never delay data loading.

Wire the supplied favicons and app icons into `index.html` (`<link rel="icon">` for 16 and 32 px, `apple-touch-icon` for 180 px) and into the web manifest if the project has one (192 and 512 px).

Rules: keep clear space around the mark equal to the track width; never stretch, rotate or recolour
it outside the gold gradient, all-`--on-accent`, or all-`--ink`.

---

## 8. Responsive and accessibility

- Works from 360px wide. The page body never scrolls horizontally; only tables, diagrams and the tab row scroll inside their own containers.
- Every flex or grid child holding text, a table or a chart needs `min-width: 0`.
- Charts re-measure on resize; keep text at a readable size instead of scaling the whole SVG down.
- All controls reachable by keyboard with a visible focus ring. Real `<button>`, `<a>`, `<label>` elements.
- Every form control has a visible label. Icon-only buttons have `aria-label`.
- Charts have `role="img"` and an `aria-label`. Loading regions use `aria-busy` or `role="status"`.
- Body text contrast at least 4.5:1 against its background. `--ink2` on `--surface` passes; do not go dimmer.

---

## 9. What not to carry over from the prototype

The prototype contains demo scaffolding. Leave these out of the real app:

- The **"Demo data · illustrative results"** badge and all "synthetic / fictional" notices. Show them
  only if the real app is actually running on demo data.
- The **"Prototype only · preview a state"** and **"simulate a response"** dropdowns. Real loading,
  error and empty states must come from real request status.
- The **Design notes** tab. It is documentation for the team, not a product screen.
- The fictional drivers, teams, lap times, metrics and the invented circuit outlines on the replay
  map. Use the project's real data. If there is no real circuit outline, keep the schematic and label it.
- The prototype's simulation formula, optimiser, safety-car numbers and "stand-in" model metrics.

Screens with no working feature behind them: if the project has no backend support for a prototype
screen (for example Race replay, Architecture health check, saved comparisons), **do not fake it**.
Leave it out of the navigation and list it in your final report under "Not implemented: needs backend".

---

## 10. Order of work

1. **Tokens and fonts**: add the token file, font loading, base element styles, focus ring.
2. **Shell**: top bar, navigation tabs, page container, landing-page variant of the top bar.
3. **Primitives**: Card, Button, Field, Table, StatStrip, Note, ErrorPanel, EmptyState, Skeleton, StatusPill.
4. **Racing components**: ProvenanceBadge, TyreChip, StintBar, LapAxis.
5. **Charts**: restyle the existing chart components to section 4; add provenance line styles.
6. **Screens**: one commit per screen, in the order of the table in section 5.
7. **Logo**: mark, wordmark, lockup in the top bar, favicon and app icons, loader, splash, Brand page.
8. **Animations**: section 6, including the reduced-motion guard and the "no replay on re-render" rule.
9. **Clean-up**: delete unused old styles and assets; confirm no hard-coded colours remain.

---

## 11. Acceptance checklist

- [ ] No file under the backend, API, database or ML directories changed.
- [ ] No change to API calls, request or response types, stores, hooks' logic, routes or validation.
- [ ] All existing tests, type-check and lint pass. Any snapshot updates are visual only and listed.
- [ ] Every colour comes from a token. Searching the UI code for `#` hex values finds only the token file and the logo gradient.
- [ ] Every data card has exactly one provenance badge, and it is the correct one.
- [ ] Predicted lines are dashed; actual lines are solid; simulated panels carry the hatched badge.
- [ ] Tyre compounds use the three compound colours everywhere, with the letter shown as well as the colour.
- [ ] Lap times render in mono with tabular numerals, formatted `m:ss.sss`.
- [ ] Each screen visually matches the prototype at 1280px and at 400px wide.
- [ ] No horizontal page scroll at any width from 360px up.
- [ ] Entrance animations play on screen, race and driver change, and do not replay on slider drags or unrelated re-renders.
- [ ] With "reduce motion" enabled in the OS, nothing animates and nothing is left invisible.
- [ ] Logo, loader and splash use the exact SVG path from section 7. Favicon and app icons are in place.
- [ ] Keyboard-only use works on every screen, with a visible focus ring.
- [ ] Final report lists: files changed, anything in this brief that could not be applied and why, and any prototype screen left out because it needs backend work.
