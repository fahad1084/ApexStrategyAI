# UI migration report: Podium theme

Branch `ui-migration`, following [UI_MIGRATION.md](UI_MIGRATION.md). The change is presentation-only: there are
no edits under `backend/`, `ml/` or `data/`, and none to `frontend/src/api`, `frontend/src/types`, `useApi`,
`useRaceSelection`, `driverSelection`, routes or validation rules.

## Commits (order of section 10)

| Step | Commit |
|---|---|
| 1. Tokens and fonts | `style(ui): Podium design tokens, fonts and base styles` |
| 2. Shell | `style(ui): app shell with logo lockup, context selectors in top bar and tab navigation` |
| 3–4. Primitives and racing components | `style(ui): primitives and racing components (...)` |
| 5. Charts | `style(ui): restyle charts to the Podium spec` |
| 6. Screens | Landing, Overview, Race explorer, Lap-time prediction, Strategy simulator, Driver comparison, Model evaluation, About (one commit each) |
| 7. Logo | `feat(ui): favicons, first-load splash and Brand page` |
| 8. Animations | `feat(ui): replay screen entrance on race and driver change` (CSS motion was added with steps 1–6) |
| 9. Clean-up | `chore(ui): remove legacy styles and helpers` |

## Acceptance checklist

| Item | Status |
|---|---|
| No backend, API, database or ML file changed | Done (`git diff main -- backend ml data` is empty) |
| No change to API calls, types, hooks' logic, routes or validation | Done. One route was added: `/brand` (Brand page, section 5) |
| Tests, type-check, build pass | Done: Vitest 21/21, `tsc -b` clean, `npm run build` succeeds. No snapshot tests exist, so none were updated |
| Colours only from tokens | Done. Hex values appear only in `src/styles/tokens.css`, plus `<meta name="theme-color">` in `index.html`, where a CSS variable cannot be used |
| One provenance badge per data card | Done, with one deliberate exception: the strategy timeline shows two badges because it mixes sources (simulated plans plus the actual stints). Cards with no data, such as forms and notes, carry no badge |
| Predicted dashed, actual solid, simulated hatched | Done in the charts and badges |
| Tyre chips show colour and letter | Done (`TyreChip`, `CompoundBadge`, `StintBar`) |
| Lap times in mono, `m:ss.sss` | Done (`formatLapTime`, `.n` columns) |
| No horizontal page scroll from 360px | Checked at 375px on every route |
| Entrance animations play on screen, race and driver change only | Screens animate on mount through CSS. A race or driver change replays the animation through `useEntrance` without remounting the page, so page state survives |
| Reduced motion | Every animation sits inside `prefers-reduced-motion: no-preference`. The splash and lapping car are skipped, and the loader dot is static |
| Exact logo path, favicons and icons | Done. Assets are in `frontend/public/` and linked from `index.html`. No web manifest exists, so the 192 and 512 icons are only copied |
| Keyboard use and focus ring | `:focus-visible` ring on all controls. Only real buttons, links and labels are used |

## Not applied from the brief, and why

- **Overview "Race pace" chart and "Saved comparisons" table.** Both would need new API requests on the
  Overview screen (laps and saved runs). The brief forbids changing data fetching, so the screen keeps its
  existing data. It shows race facts, system status, model metrics and links instead. Saved runs remain on the
  Strategy screen.
- **Prediction "typical error" and tyre-age curve.** The prediction response has no tyre-age sweep. Showing the
  test MAE would mean fetching metrics on this screen. The result card shows the GRU prediction, its error
  against the actual lap, the context reference and the baselines instead.
- **Strategy assumption sliders for wear rate and fuel effect, and the gap chart.** ("Find fastest plan" was
  added later, with its own `POST /strategies/optimise` endpoint.) The API
  has no such inputs, no optimiser endpoint and no cumulative-gap output. The real controls (pit loss, minimum
  stint, candidate step and estimator) are kept.
- **Model evaluation "error by lap" and the actual-vs-predicted line chart.** There is no per-lap endpoint for the
  selected driver. The existing scatter, loss curves, per-model and per-race error charts, and the per-compound
  table from `metrics.json` are shown instead.
- **Race explorer multi-driver toggles.** The explorer is single-driver by design. Multi-driver views live on the
  Driver comparison screen.

## Prototype screens left out (need backend work)

- **Race replay:** added later (`GET /replay`, Race replay tab). The running order is rebuilt from cumulative lap
  times and the track is a labelled schematic, since the dataset has no position or circuit data. The prototype's
  safety-car scenario was added to the Strategy screen at the same time.
- **Architecture** (health card, endpoint contract, diagrams): the health status is already shown as the top-bar
  pill and on Overview. The diagrams live in `docs/uml/` and the ADRs.
- **Design notes:** developer documentation, not a product screen (section 9).

## Browser verification (2026-10-19, live API, full dataset, 2026 Australian GP)

- All nine routes load real data with no error panels and no console errors.
- Prediction (ALB, lap 33) and strategy comparison (one-stop vs two-stop) ran end to end through the API.
- Changing the driver on the Strategy screen replays the entrance animation and keeps the edited plans.
  Dragging the pit-loss slider starts no animation.
- No horizontal page scroll at 375px on any screen with real tables and charts.
- Not covered: OS-level "reduce motion" was not toggled during the check (the CSS and JS guards are in place),
  and the keyboard-only pass was not repeated screen by screen.
