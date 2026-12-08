# Manual screen-reader check — NVDA / VoiceOver (owner-filled)

This is a **manual checklist for a human tester**, not an automated test and not a record of a
completed screen-reader run. Automated axe checks (see [games-qa.md](games-qa.md)) verify names,
roles and states; they do not verify speech output. **No result has been filled in by an agent.**
Every result cell below starts as `not yet run`. Ian or his assigned tester fills the rows with the
date, tester name, exact letters/spoken text heard, and any discrepancy. The epic does not close
until the rows are filled and reviewed by the owner.

## How to run

1. Build and serve the committed site locally, then open each listed page:

   ```sh
   python scripts/build.py
   python -m http.server 8765 --bind 127.0.0.1 --directory site
   ```

   Use `http://127.0.0.1:8765/` as the base URL for the paths below. Record the exact `main` SHA
   checked out (`git rev-parse HEAD`) in the Notes column once per session.

2. Record the environment in the Notes column on the first row of each platform:
   OS build, browser version, screen-reader version, speechsynth/voice, verbosity settings, and
   whether browse mode or forms mode was active when the issue occurred.

3. For each numbered step, navigate with the keyboard only (Tab, Shift+Tab, arrow keys, Space,
   Enter). Write down **what was actually announced**, not what the markup intends. Check that a
   live region is spoken without requiring an explicit re-read, that the control's name and state
   are announced, and that no meaning is conveyed by colour/border alone. Mark a row pass only
   when the announcement conveys the expected information; otherwise put the verbatim speech and
   step number in Notes.

4. Disable storage for a separate pass through each surface and verify the notice:
   - **Firefox:** `about:config` → set `dom.storage.enabled` to `false` (restore to `true` afterwards), or use a new private window with site data blocked for `127.0.0.1`.
   - **Safari:** Settings → Privacy → "Block all cookies" (blocks `localStorage`), or Settings → Advanced → "Disable JavaScript" is **not** equivalent — use the cookie block and restore it after the run.
   - Confirm in the browser console that `localStorage` access throws if you need to prove the fallback path. Do not change site code.

5. Two Dials is derived from the shipped UI code (`site/games/two-dials/TwoDialsRunner.js` and
   `site/games/ui/GameShell.js`); it has no checked-in keyboard walkthrough doc or keyboard
   script. Flag any step where the derived announcement is not spoken exactly as written.

## Expected announcements (shared shell)

All six games use `site/games/ui/GameShell.js`: a `role="group"` named "Choose a tier. You can change
it any time." with Curious / College / Mechanism buttons whose `aria-pressed` state must be spoken;
a `role="status"` progress line ("Question N of M" / "done" / "revealed" / tier names); a
`role="status" aria-live="polite" aria-atomic="true"` feedback panel that takes focus on reveal and
announces `Correct.` / `Not quite.` / `Answer shown (counted as a miss, no problem).`, the item
explanation and any worked example; Show source with `aria-expanded`; and Next question / Finish
after reveal. When storage is unavailable the shell announces "Progress can't be saved in this
browser, so it will reset when you leave the page." Daily Review uses the same pattern with its own
wording (below).

## A. Bead Chain Builder — `lessons/foundations.html#game-bead-chain-builder`

Reference: [bead-chain-builder-keyboard-walkthrough.md](bead-chain-builder-keyboard-walkthrough.md).

1. Tab into the mount; confirm the game title/summary and progress status are announced, then Tab to
   Curious / College / Mechanism in the tier group, press Enter, and confirm the new tier and
   `aria-pressed` state are announced (the live note comes from `tierNote`).
2. On a Tier 1 build item, Tab to Cartoon view / Chemistry view and toggle; confirm the view change
   is spoken. Tab into the Bead pool, use arrow keys, press Space to pick up a bead: expect "picked
   up" in the label and focus to jump to the first empty slot. Place it with Space/Enter and expect
   a text announcement such as "Placed bead H in slot 1 of 7" plus the slot's "correct place" /
   "not this bead" text after checking.
3. Choose Sure or Unsure, Tab to Check answer, press Enter: expect focus to move to the live feedback
   panel and the verdict + explanation to be spoken. Then Tab to Show source and Next question and
   confirm their names/states. Repeat the entry and reveal checks with storage disabled and confirm
   the "Progress can't be saved…" notice is spoken.

## B. Three-Axis Sorter — `lessons/hormone-and-medicine.html#game-three-axis-sorter`

Reference: [tests/keyboard-walkthrough.cjs](../tests/keyboard-walkthrough.cjs) (one item per tier;
the script drives Tab/ArrowDown/Space/Enter and reads the shelf radio value).

4. Tab to the tier group, activate Curious with Enter; confirm the tier change is spoken and the
   card text is readable in browse mode.
5. Tab into the shelf radio group (one tab stop); use ArrowDown to a shelf and Space to select.
   Confirm the shelf's accessible name is announced with its selected state, not just its border
   style. Tab to Sure, press Space, then Tab to Check answer and press Enter: expect the verdict
   and explanation in the live panel.
6. Repeat steps 4–5 for College and Mechanism (the script covers all three tiers). With storage
   disabled, confirm the shell's "Progress can't be saved…" notice is spoken on entry.

## C. Two Dials — `lessons/endogenous-glp1.html#game-two-dials`

Derived from `site/games/two-dials/TwoDialsRunner.js` (no walkthrough doc or keyboard script on
main; see "How to run" step 5).

7. Tab to the tier group and activate Curious; confirm the tier is spoken, then Tab to the "Lab
   bench · Tier 1" prompt (`blockquote` named "Question") and confirm the question text is read.
8. Tab to each dial's `fieldset` legend and its `role="radiogroup"` named "<dial> setting"; use
   arrow keys to change Clearance and Glucose-dependence. Confirm the radio labels are spoken with
   their checked state. Tab to Reset dials and confirm its name and enabled/disabled state.
9. Tab to the prediction radio group ("Predict which readout the reveal will show changing.") and
   choose an option with Space/arrow keys; confirm "Option A/B/…" and the choice text are spoken.
   Choose Sure/Unsure, activate Check answer, and confirm the live verdict plus the reveal gauges'
   text ("Changed" / "Held steady" and the per-dial note, with the arrows `aria-hidden`). With
   storage disabled, confirm the shell's "Progress can't be saved…" notice is spoken.

## D. Islet Dispatch — `lessons/signal-cast.html#game-islet-dispatch`

Reference: [islet-dispatch-keyboard-walkthrough.md](islet-dispatch-keyboard-walkthrough.md) and
[relay-race-keyboard-walkthrough.md](relay-race-keyboard-walkthrough.md) (combined run instructions;
script [tests/keyboard-walkthrough-games-4-5.cjs](../tests/keyboard-walkthrough-games-4-5.cjs)).

10. Tab to the tier group, activate a tier with Enter; confirm the `aria-live` progress line
    announces the new tier.
11. Tab to a dispatch plan radio; use arrows to move and Space to choose. Expect the plan's
    "Plan A/B/…" label to be spoken (not colour/border alone). Tab to Sure or Unsure, press Space,
    then Enter on Check answer; expect a text verdict in the `role="status"` live panel.
12. Tab to Hint / Show answer / Show source and confirm names and `aria-expanded` state; confirm source
    links open in a new tab and the new tab is announced. With storage disabled, confirm the
    "Progress can't be saved…" notice is spoken.

## E. Relay Race — `lessons/endogenous-glp1.html#game-relay-race`

Reference: [relay-race-keyboard-walkthrough.md](relay-race-keyboard-walkthrough.md) and
[tests/keyboard-walkthrough-games-4-5.cjs](../tests/keyboard-walkthrough-games-4-5.cjs).

13. Tab to the tier group and activate a tier; confirm the tier is spoken.
14. Tab to a card's ↑ Earlier / ↓ Later / To branch / To tray button and press Space; expect the
    accessible name to begin with the visible text (e.g. "To branch"), and the lane/position text
    ("1", "2", "B") plus each list's accessible name to be spoken. Confirm disabled buttons are
    skipped by Tab.
15. Choose Sure/Unsure and Enter on Check answer; expect a specific text verdict (wrong order,
    branch in main, main in branch, unsupported card, or `Correct.`). On a Tier 3 critique item,
    confirm the choices and their names are readable. With storage disabled, confirm the
    "Progress can't be saved…" notice is spoken.

## F. Claim Detective — `lessons/hormone-and-medicine.html#game-claim-detective`

Reference: [claim-detective-keyboard-walkthrough.md](claim-detective-keyboard-walkthrough.md) and
[tests/keyboard-walkthrough-claim-detective.cjs](../tests/keyboard-walkthrough-claim-detective.cjs).

16. Tab into the mount and confirm the `role="note"` "Pending clinical review" preview banner is
    announced. Activate Curious with Enter; confirm the tier is spoken.
17. Tab into the fictional post; confirm each word is a focusable button named "Word N of M: …".
    Set the anchor with Space, extend the span with Shift+ArrowRight and Space; confirm the highlight
    is announced politely and the `[claim]` suffix is read, not just the background colour.
18. Tab to the status and persuasion-technique button groups (`role="group"`, `aria-pressed`) and
    activate a choice; confirm name and pressed state. Tab to Unsure, Space, then Enter on Check
    answer: expect `Correct.` in the live region. Enter on Next question and Show answer: expect
    the highlighted claim named in text. With storage disabled, confirm the "Progress can't be
    saved…" notice is spoken.

## G. Games hub — `games/index.html`

Reference: [site/games/index.html](../site/games/index.html) and
[site/games/ui/progress.js](../site/games/ui/progress.js) (rendered per-row mastery labels).

19. Tab from the skip link ("Skip to content") through Main navigation; confirm each link's name,
    the current page indication, and that the games list is read as an ordered list with six items.
20. Confirm the "Start Daily Review →" link and each "Play in lesson →" link are announced with
    their game names; confirm the mastery line for a played game reads "Suggested: Curious /
    College / Mechanism · review due" where applicable, or "Not started yet".
21. With storage disabled, reload the hub and confirm all rows read "Not started yet" (no stale
    saved state is announced) and that no error is spoken.

## H. Daily Review — `games/review.html`

Reference: [site/games/ui/review-ui.js](../site/games/ui/review-ui.js) and
[site/games/review.html](../site/games/review.html).

22. Tab from the skip link into the review mount; confirm the page heading, the "Question N of M ·
    no timer" `role="status"` counter and the lesson/tier/level text are spoken. If nothing is due,
    confirm the "Nothing due right now." message and "Browse the games →" link.
23. On a card, Tab to Sure / Unsure and press Space, then Enter on Show answer. Confirm the
    `role="status" aria-live="polite"` feedback panel takes focus and reads "Answer", the answer
    text, and the note ("Sure · Marked correct. Scheduled for a later review." or "Unsure ·
    Marked as a miss. This one will come back soon.") after I was right / I missed it. Confirm the
    Sources `<details>` summary is spoken and Next question / Finish session advances.
24. With storage disabled, reload and confirm "This browser is not saving progress. Today's answers
    last only until you leave the page." is spoken; use Export progress / Import progress / Reset
    progress and confirm the `role="status"` tool status line is announced for each action.

## Result table — fill one row per step, per platform

Each cell must contain what was **heard** plus pass/hold, or `not yet run`. Do not replace
`not yet run` with a guessed result.

| Step | NVDA + Firefox (Windows) | VoiceOver + Safari (macOS) | Date | Tester | Notes |
|---|---|---|---|---|---|
| 1 | not yet run | not yet run | | | |
| 2 | not yet run | not yet run | | | |
| 3 | not yet run | not yet run | | | |
| 4 | not yet run | not yet run | | | |
| 5 | not yet run | not yet run | | | |
| 6 | not yet run | not yet run | | | |
| 7 | not yet run | not yet run | | | |
| 8 | not yet run | not yet run | | | |
| 9 | not yet run | not yet run | | | |
| 10 | not yet run | not yet run | | | |
| 11 | not yet run | not yet run | | | |
| 12 | not yet run | not yet run | | | |
| 13 | not yet run | not yet run | | | |
| 14 | not yet run | not yet run | | | |
| 15 | not yet run | not yet run | | | |
| 16 | not yet run | not yet run | | | |
| 17 | not yet run | not yet run | | | |
| 18 | not yet run | not yet run | | | |
| 19 | not yet run | not yet run | | | |
| 20 | not yet run | not yet run | | | |
| 21 | not yet run | not yet run | | | |
| 22 | not yet run | not yet run | | | |
| 23 | not yet run | not yet run | | | |
| 24 | not yet run | not yet run | | | |
