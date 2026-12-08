# Games QA record

Real-browser QA of every published game, the games hub and Daily Review, re-run 2026-12-08 against
main SHA `61f85b3fca35cf59b329fda1221548d2d450b397` — the exact head of the
[green `Course check` run](https://github.com/ianlintner/peppy-the-peptide/actions/runs/47983705254),
where `check`, `browser-qa (chromium)` and `browser-qa (firefox)` all succeeded. The site was built
from that checkout's committed `site/`, served on `127.0.0.1:8765`, and exercised in headless
Chrome for Testing 159.0.8154.6 and Firefox 159.0 via Playwright 1.65.1 with axe-core 4.14.1 (tags
`wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`). Raw results:
[qa/qa-results-chromium.json](qa/qa-results-chromium.json),
[qa/qa-results-firefox.json](qa/qa-results-firefox.json); screenshots of each game mount:
[qa/chromium/screenshots/](qa/chromium/screenshots/) and [qa/firefox/screenshots/](qa/firefox/screenshots/).

## Result

**PASS** on all 7 pages × 2 viewports (390 px, 1280 px) — 14 page-views per browser — in both
Chromium and Firefox: course map, the four lessons (six games), games hub, Daily Review. All
three keyboard-walkthrough scripts also exited 0 against this same build. Firefox produced no
additional axe violations, focus-ring differences, reduced-motion findings or storage errors; the
Chromium assertions are unchanged.

| Check | Method | Result |
|---|---|---|
| Screen-reader labels / WCAG A–AA | axe-core on the full page after games mount | 0 violations, all 14 page-views |
| Keyboard-only | Tab into each mount; every enabled control reachable by Tab with a visible focus ring; Show answer → `aria-live` feedback → Next question, Enter only | 6/6 games pass at both widths |
| Keyboard walkthroughs | `tests/keyboard-walkthrough.cjs` (Three-Axis Sorter, one item per tier), `-claim-detective.cjs`, `-games-4-5.cjs` (Islet Dispatch, Relay Race) — full solve with keys only | all exit 0 |
| Reduced motion | `prefers-reduced-motion: reduce`; no running animation/transition inside any game | 0 moving elements |
| Storage disabled | `localStorage` getter throws | every game mounts and shows the "not saving progress" notice; Daily Review still runs |
| Console | console errors + uncaught page errors | 0 |
| Network | any request whose origin is not the local server | 0 (fonts are self-hosted; `check.py` also rejects network URLs in shipped CSS/JS) |
| Asset budget | game-folder JS + CSS, excluding vendor | 13.6–27.1 KB per game (< 40 KB). Shared `ui/` + `engine/` add 71 KB, loaded once and shared by all games |

## Defects found and fixed in this pass

- Daily Review and every game left the static "Loading…"/noscript fallback in the DOM after
  Preact rendered (Preact does not clear pre-existing children). Mounts are now cleared first
  (`site/games/review.js`, `site/games/ui/mount.js`).
- axe `color-contrast` (serious): white text on the `.button` red `#db4631` was 4.26:1 (< 4.5); darkened to `#b5321f` (6.1:1).
- axe `label-content-name-mismatch` (serious): Relay Race move buttons' accessible names did not
  contain their visible text ("To tray", "To branch", "To main"); names now start with it.
- Google Fonts `@import` was a third-party runtime request; fonts are now self-hosted with OFL texts.

## Items left in preview

39 items ship as flagged preview behind a "Pending clinical review" notice, awaiting a qualified
clinical reviewer: all 15 Claim Detective posts (preview-only by rule: fictional social posts), and
the six Tier-3 critique/evidence-gap items in each of Islet Dispatch, Relay Race, Two Dials and
Three-Axis Sorter. Bead Chain Builder has none. Reason and sources per item:
[game-content-review.md](game-content-review.md).

## Screen readers (owner-filled)

Automated axe checks do not cover speech output. The manual
[screen-reader checklist (NVDA + Firefox, VoiceOver + Safari)](screen-reader-check.md) lists the
steps for all six games, the hub and Daily Review; its result rows are owner-filled with dated
evidence by Ian or his assigned tester. No agent has run NVDA or VoiceOver or invented results
there.

## Not covered

- Real screen readers (NVDA/VoiceOver) were not run in this automated pass; see the linked manual
  checklist above. axe checks names/roles/states, not speech output.
- WebKit/Safari automation is not covered. Firefox and Chromium are the two engines exercised;
  screenshots may differ in font rasterisation and focus-ring rendering, but all programmatic
  checks (axe, focus-ring presence, reduced motion, keyboard reachability) pass identically.

## In CI

The `browser-qa` job in `.github/workflows/site.yml` runs this QA pass on every PR to `main` and on
pushes to `main`, as a two-leg matrix (`chromium`, `firefox`). Each leg installs only its own pinned
Playwright browser (1.65.1) and axe-core 4.14.1 into `$RUNNER_TEMP` (no `package.json` or lockfile is
added to the repo), caches that browser download under a version+browser key, serves `site/` on
`127.0.0.1:8765` and uploads its labelled `qa-out` JSON + screenshots as a 7-day artifact
(`browser-qa-chromium`, `browser-qa-firefox`). The standalone keyboard walkthroughs run in the
Chromium leg only; the per-game keyboard pass inside `qa-browser.cjs` runs in both legs. The job does
not write to `docs/qa` in the checkout and runs separately from the fast `check` job, so a browser
outage does not block docs-only PRs. The run linked at the top is the exact-head CI evidence for the
SHA recorded above.

## Rerun locally (same env vars the CI job supplies)

```sh
QA=$(mktemp -d "$TMPDIR/qa-XXXX")
npm install --prefix "$QA" playwright@1.65.1 axe-core@4.14.1 --no-save
npx --prefix "$QA" playwright install chromium
npx --prefix "$QA" playwright install firefox
python scripts/build.py
python -m http.server 8765 --bind 127.0.0.1 --directory site &
export PLAYWRIGHT_MODULE="$QA/node_modules/playwright"
export AXE_PATH="$QA/node_modules/axe-core/axe.min.js"
node tests/qa-browser.cjs http://127.0.0.1:8765 docs/qa --browser=chromium
node tests/qa-browser.cjs http://127.0.0.1:8765 docs/qa --browser=firefox
node tests/keyboard-walkthrough.cjs http://127.0.0.1:8765
node tests/keyboard-walkthrough-claim-detective.cjs http://127.0.0.1:8765
node tests/keyboard-walkthrough-games-4-5.cjs http://127.0.0.1:8765
```
