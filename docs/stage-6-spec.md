# Stage 6 spec: the six layouts as a setting

Status: **draft for the owner** (December 2026). Nothing here is built yet. Decisions marked
"recommended, awaiting owner confirmation" are in section 7; the rest is the plan Sonnet and Haiku follow once
they are confirmed. Read with `PLAN.md` (stage 6), `docs/design.md` (the six layouts, parts by layout) and
`docs/stage-4-spec.md` (the core).

Everything below was measured on this repository at commit `3758865` (main, all four sports and the landing page
merged), in a container with 4 CPUs, Ruby 3.3.6, Jekyll 4.4.1, Liquid 4.0.4 and Playwright 1.63 (Chromium).

---

## 1. Scope

**Stage 6 is:**

1. **The Jekyll build-time fix, first.** Large leagues build slowly today, and the deploy runs Jekyll five times
   (the site and four sport demos). Fix the cause, prove the pages are unchanged byte for byte, and take the
   cheap CI savings found on the way.
2. **`layout:` as a real setting.** `league.yml` already accepts `layout:` (one of `basketball`, `curling`,
   `hockey`, `slopitch`, `classic`, `scoreboard`; default: the sport's own). Stage 6 checks every sport in every
   layout, at 360 and 390 px, light and dark, with and without a league colour and logo, and fixes what breaks.
3. **A screenshot sweep tool** that builds the whole matrix, takes screenshots and checks each page by machine,
   so Haiku can run it and list problems (and so later stages can rerun it).
4. **The small CSS left from stage 4:** the empty-state message (`core/empty.html` has an inline style) and the
   archive's season card (it borrows the team card).
5. **Docs:** how to pick a layout, what each layout does with the league colour, the matrix result.

**Stage 6 is not:**

* Desktop layouts (1440 px): **stage 9**. Stage 6 takes no desktop screenshots except one sanity shot per
  layout, and fixes nothing desktop-only.
* The entry page and the JavaScript rules: **stage 7**.
* New layouts, new colours, or a redesign of any layout. The approved mockups and `docs/design.md` stay the
  reference; stage 6 makes them hold for every sport.
* A layout switcher on the site, or one demo per layout (see decision 7).

---

## 2. Build time

### 2.1 What was measured

**Today's deploy (GitHub Actions, the nightly run of 26 December, 9 min 24 s in all):**

| Step | Time |
|---|---|
| Set-up (checkout, Ruby, Python, packages, Chromium) | 33 s |
| **Run tests** (`pytest`: 3,515 tests) | **457 s** |
| Contrast and fallbacks checks | 2 s |
| Build the data (`build.py`) | 4 s |
| Build the site (landing page) | under 1 s |
| Build the preview copies (four sport demos) | 18 s |
| Link check | 4 s |
| Upload and deploy | 7 s |

So for the template as shipped, **the tests are 80 % of every deploy**, and the site itself takes about 25 s.
The same chain locally: `build.py` 2.6 s, landing Jekyll 0.7 s, four demos 16.1 s (Jekyll 1.3 + 1.4 + 2.7 + 2.9 s,
the rest is `build.py` once per copy), link check 3.5 s. The demos are 78 (basketball), 74 (curling), 122
(hockey) and 122 (slo-pitch) pages.

**A bigger league** (a temporary copy of the repository with the basketball sample generator given more teams;
the current season and one archived season, both finished single round robins with playoffs):

| League | Games (current + archived) | Pages | `build.py` | Jekyll today | Jekyll with fix A |
|---|---|---|---|---|---|
| Shipped sample (5 teams) | about 20 + 20 | 78 | 0.7 s | 1.3 s | 0.7 s |
| 10 teams | 48 + 48 | 196 | 1.0 s | **9.1 s** | **1.5 s** |
| 30 teams | 438 + 438 | 1,156 | 8.4 s | **252.5 s** (4 min 13 s) | **9.1 s** |

This matches the stage 4 review (10 teams / 130 games about 30 s, 30 teams / 450 games about 4 min 17 s). The
time grows with the **square** of the league: more pages, and each page does more work.

### 2.2 The cause

`jekyll build --profile` on the 30-team league:

| Template | Calls | Time |
|---|---|---|
| `_includes/core/context.html` | 2,312 | **239.5 s** of 252.5 s |
| `_layouts/default.html` | 1,156 | 120.8 s (includes its own `context.html`) |
| every part (`blocks`, `stat-table`, `final-panel`, ...) together | | under 15 s |

`context.html` runs twice per page (once for the page, once for its layout) and does
`{% assign stats = site.data.computed[season] %}`. **The cost is inside Liquid's `assign` tag itself**, not in
our templates: Liquid 4.0.4 (`lib/liquid/tags/assign.rb`) adds up an "assign score" for every value assigned, and
to do that it **walks the whole value**, every string, list and key. For `stats` that is the whole season
(15 MB of JSON for the 30-team league), twice per page. The score only matters when a site sets an assign limit,
and Jekyll never sets one, so the walk is pure waste. Smaller assigns of big lists (`_boards = stats.leaders.boards`,
`_sch = stats.schedule`, the landing card's `_sc_stats = stats`) pay the same tax on a smaller scale.

### 2.3 The options

All three were judged on the 30-team league; A and B were built and measured.

| | **A. A 10-line Ruby patch** (`_plugins/`) | **B. Wrap each page in a loop** | **C. Give each page only its data** |
|---|---|---|---|
| What | A file `_plugins/liquid_assign_score.rb` that makes `assign` count 1 for any value instead of walking it | Replace the `stats` assign with `{% for _cx_kv in site.data.computed %}{% if _cx_kv[0] == season %}{% for stats in _cx_kv offset: 1 %} ... {% endfor %}{% endif %}{% endfor %}` around the body of the 6 layouts and 6 pages (a loop variable is not scored) | `build.py` writes each game, player and team page's own slice into its stub, and the includes read that |
| Jekyll, 30 teams | 252.5 s → **9.1 s** (28×) | 252.5 s → **12.9 s** (19×) | not measured; similar to B at best |
| Pages | **byte-identical** (full `_site` diff, and all 3,515 tests pass with it) | identical apart from whitespace in the prototype; fixable | every stub and golden file changes |
| Size of change | 1 new file, 1 test, docs | 12 templates; every new page must copy the wrapper; a no-season fallback for the landing page and 404 | `build.py`, the stubs, the includes' contract, every golden file |
| Risk | It patches a private Liquid method. If a later Liquid renames it the patch does nothing and the build is slow again, never wrong; a guard and a test catch that. It is a Ruby plugin, which the house rules allowed only if Pages-safe (see below) | Easy to forget on a new page (a test can check); Liquid's `forloop` inside page bodies now means the wrapper; whitespace care | Large; a new contract between Python and Liquid in a stage about layouts |

**About the plugin rule.** CLAUDE.md says "no Ruby plugins beyond Pages-safe ones". That rule dates from when the
site might have been built by GitHub's own Pages builder, which ignores `_plugins/`. This template is always built
by its Actions workflow (the Python step must run first; the classic Pages builder could not build it at all),
and the stage 4 review already named "a small Liquid tag, allowed because Actions builds the site" as an option.
A plugin that only removes waste, and changes no output, is the smallest possible use of that freedom.

**Recommendation: A**, with a guard: the file checks `Liquid::VERSION` starts with `4.` and that
`Liquid::Assign` still has the private method `assign_score_of`, and stops the build with a clear message if not
(so a Gemfile update cannot silently undo it). B is the fallback if the owner prefers no Ruby at all.
(Decision 1.)

### 2.4 The speed-up to expect

* **Jekyll:** about 6× for a 10-team league (9.1 s → 1.5 s) and 28× for a 30-team league (4 min 13 s → 9 s);
  the shipped demos about 2× (8.3 s → 3.7 s for the four). The bigger the league, the bigger the gain, because
  the waste grew with the square of the league and the remaining work grows in a straight line.
* **The deploy as shipped:** the site steps go from about 25 s to about 18 s. That is not noticeable, because the
  tests take 7.6 minutes. So stage 6 also takes the two cheap test savings in 2.6, which bring a push's deploy
  from about 9.5 minutes to about 4, and a nightly one to about 1.

### 2.5 How we prove the pages are unchanged

The fix must not change one byte of output. Three checks, all in the pull request description with their output:

1. **The existing tests pass unchanged**: the golden files (`tests/golden/<sport>/`: every computed file and
   stub), the parity tests (every part against the design-system page) and `tests/golden/landing/off-site.sha256`
   (the hash of every page with the landing page off). Already true for A: 3,515 passed, 26 skipped, with the
   patch in place.
2. **A full `_site` diff of the CI chain**: build the landing page and the four demos exactly as the workflow does
   (`build.py`, `jekyll build --config _config.yml,_config.landing.yml`, `scripts/build_preview.sh`) before and
   after, then `diff -r` the two `_site` folders. Must print nothing. (Done for A: nothing.)
3. **The same diff on the 30-team league** (1,156 pages). Done for A: nothing. The generator for it becomes a
   small developer script (`scripts/bench_build.py --teams 30`, section 6, package 1) so the next person can
   repeat the measurement; it writes only into a temporary folder and is not run in CI.

### 2.6 Cheaper CI on the way (not Jekyll, but where the time actually is)

* **The nightly run skips the tests.** The nightly rebuild exists only so date-dependent pages ("next game day",
  calendars) stay current; the code it builds was tested when it was pushed. Skipping `pytest` (and the Chromium
  install) on `schedule` runs saves about 7.6 minutes every night. The data check, the link check and the build
  still run, so a broken site is still never published. (Decision 5.)
* **Run the tests in parallel** with `pytest-xdist` (`-n auto`; GitHub's runners have 4 CPUs). Pinned in
  `requirements-ci.txt` only. The package must first prove the suite is safe in parallel (no two tests write the
  same file in the repository; the Jekyll tests already build into temporary folders). **Tried once locally**
  (with fix A in place, `-n 4`): all 3,515 tests passed in **127 s**, against 417 s run one at a time on the same
  machine under load and 457 s in CI today. Expect the CI step to drop to about 2 to 3 minutes. If any test turns
  out flaky in parallel, it is marked to run alone rather than rewritten. (Decision 6.)
* With fix A the Jekyll-based tests (`tests/test_jekyll.py`: about 95 tests, the slowest set-ups 20 s each) also
  get faster by themselves.

### 2.7 Archived seasons: cache them, skip them, or build them separately?

The owner asked whether archived seasons could be skipped or built in a separate action. Measured after fix A,
an archived season costs about **4 s per 450 games** of Jekyll time (the 30-team league's archived half), and under
a second for a league of the template's usual size. `build.py` recomputes every season every run, about 1 s per
100 games.

| Option | Saves | Costs |
|---|---|---|
| **Do nothing more** | | |
| Cache each archived season's built pages, keyed on its data | a few seconds per archived season | The key must also include every template, CSS file, `league.yml`, the sport folder and the Gemfile (any of them changes the archive pages), so in practice the cache is thrown away on most pushes; a stale cache shows old pages, which is the worst kind of bug for a volunteer to spot |
| A separate, hand-started "archive" workflow | the same seconds | GitHub Pages publishes **one** artifact per deploy, replacing the whole site. So the archive's output would still have to be stored and merged into every main deploy: a cache with extra steps, plus a second workflow to explain |

**Recommendation: neither, now.** After fix A the archive is not where the time goes. Revisit only if a real league's
"Build the site" step passes about 3 minutes; the first thing to try then is skipping archived seasons' **game pages**
in `build.py` (the archive season page with its standings, leaders and results would stay), as a `league.yml`
setting, not caching. (Decision 2.)

---

## 3. Layouts as a setting

### 3.1 What already works

`layout:` is honoured end to end today: `scripts/core/config.py` checks it against the six names, `league.json`
carries it, `_includes/shell/head.html` loads `assets/css/layouts/<layout>.css`, `<html data-layout>` picks the
look, and `labels_by_layout` in each `sport.yml` swaps a few words (Scoreboard's "The race", "Buckets").
Every colour role the parts read is defined in all six layout files (checked: no role missing in any layout), and
`check_contrast.py` already measures every pair in all six layouts, both themes, and eight example league colours.

**The test run.** Each sport's demo league was built in each of the six layouts (24 sites, each with
`layout:` changed in the demo's `league.yml`), then 9 pages per site (home, schedule, stats, teams, archive, a game,
a player, a team, an archived season) were opened in Chromium at 360 and 390 px in light and dark: 864 page loads,
each checked for sideways scroll, console errors, failed requests, touch targets under 44 px and text contrast,
and the home, stats and game pages screenshotted at 390 px. Then curling was built in all six layouts again with a
league colour (`#9E1B32`).

**Results:**

* **All 24 build** with no error or warning, and every page renders: no console errors, no failed requests.
* **By eye** (contact sheets of all 24 game and home pages, both themes): every combination is coherent. The
  sport-specific marks (the curling hammer and stolen-end boxes, slo-pitch `X` innings and run-limit frames, the
  hockey scoring and penalty logs, basketball's top scorers) appear in every layout, in that layout's type and
  colours.
* **Contrast:** no failure in any of the 864 page loads once colours are read correctly (see the tooling note in
  4.3), and none in the curling × six layouts run with a league colour. This agrees with `check_contrast.py`.
* **Problems found** (the full list for the fix packages):

| # | Cell(s) | Problem | Cause | Fix |
|---|---|---|---|---|
| 1 | **Curling × Classic**, Schedule and team pages, 360 and 390, both themes, with or without a league colour | **Sideways page scroll** (page 445 px wide at 360) | Classic's result card foot is one line and its note has `flex: none` (`parts-scores.css`, the `[data-layout="classic"] .st-result-card__note` rule), so a long note ("Forfeit · Sheet A · Button Pushers forfeited · score [placeholder]") cannot wrap and pushes "Details" off the card. Any sport with a long note in Classic is exposed; curling's sample is the one that shows it | Let the note shrink and wrap (`flex: 0 1 auto; min-width: 0`); keep "Details" on the line |
| 2 | **Basketball, every layout**, game pages | The top scorer's name link is 25 px tall | `.st-top-scorer__name` is an inline-height link | 44 px tap area (padding or a stretched link on the card), no visual change |
| 3 | Every sport in Basketball, Classic and Curling layouts, player pages | The back link ("‹ Team") and the player page's section-aside link are 43 px wide | short text; height is fine | `min-width: 44px` on the back link and the aside link |
| 4 | Every sport in Basketball, Classic and Curling layouts, dark | The sample banner's sport links measure 42 to 43 px wide | short words ("Hockey") | the same `min-width`, or confirm they count as inline text links (they sit in a sentence; WCAG 2.5.8 exempts inline links) |
| 5 | All | `core/empty.html` styles itself inline; the archive's season rows use `.st-team-card` with no team colour | left from stage 4 | the two small parts in 3.4 |

Problems 2 to 4 are not caused by the layout setting (they show in the sports' own layouts too); they are listed
because the sweep found them and the quality bar asks for 44 px.

**Not tested yet, so the sweep must cover them:** a league **logo** (no made-up logo file exists in the repository;
the sweep adds one under `tests/fixtures/`), the **empty real season** (`sample_data: false` with no games: the
empty states in every layout), a **long league name** in each layout's header, and the **JavaScript-off** pages.

### 3.2 The matrix

4 sports × 6 layouts × light/dark × 360/390 px = **96 cells**, each 9 pages. Plus, per layout, three extra runs on
one sport: with a league colour (navy `#1D3A6E` in light, plus `colour_dark`), with a logo, and the empty real
season. A cell passes when every page has no sideways scroll, no console error or failed request, every tap
target is at least 44 × 44 px (inline text links in sentences excepted), every text passes AA, and the screenshot
looks right by eye against `docs/design.md` "Parts by layout".

Today (before fixes): 92 of 96 cells pass the machine checks except for the 44 px items (problems 2 to 4); the 4
Curling × Classic cells fail on sideways scroll.

### 3.3 League colour and logo on top

Nothing changes in how the colour works: `docs/design.md` "What the league colour drives, per layout" stays the
rule, and `check_contrast.py` keeps proving it for every layout and the eight example colours. Stage 6 only adds
the screenshots: each layout with a league colour and a logo, both themes, in the sweep, so a person can see that
the colour lands where the table says. (Decision 4 asks the owner to confirm the table as is.)

The logo: `head.html` uses it as the favicon and the header badge shows it in place of the monogram. The sweep
checks the logo fits the badge in all six headers (Scoreboard's header is the tightest) at 360 px.

### 3.4 The small CSS from stage 4

Both go through the design system first (specimen on the design-system page, CSS in the parts files reading
`--st-*` roles only, contrast pairs if any are new, a parity case), as CLAUDE.md requires:

* **`.st-empty`**: the one-sentence empty message. Replaces the inline `style="padding:..."` in
  `_includes/core/empty.html` with a class. Looks the same.
* **The season card**: `archive/index.html` uses a team card with no team, so its coloured top edge or side band
  falls back to a default. Add a `.st-team-card--season` modifier (no team edge, the layout's neutral rule
  instead) rather than a new part, since everything else about it is the team card.

These change HTML, so the off-site hash and the parity cases are rewritten on purpose
(`UPDATE_GOLDEN=1 python -m pytest tests/test_jekyll.py -k left_out_every_page`), and the pull request names the
pages the diff touches (the archive page and every page with an empty state).

### 3.5 The landing page's windows

Unaffected by `layout:`: each window is always its sport's own look (that is what the landing page shows), and a
league that sets `layout:` turns the landing page off anyway. `tests/test_nested_layout.py` already checks every
window inside all six page looks, both themes. Stage 6 fixes must keep to its rule: no
`[data-layout=x] .st-y` rule for a class a window uses unless it is the window's own look. The fix for problem 1
touches `.st-result-card` in Classic only, and no window uses the Classic look, but the test runs anyway.

---

## 4. The screenshot sweep tool

### 4.1 What it is

`scripts/sweep_layouts.py` (Python, Playwright; modelled on the Masters site's `screenshot_all.py` and the
prototype used for section 3):

```
python scripts/sweep_layouts.py                        # every sport x every layout, light+dark, 360+390
python scripts/sweep_layouts.py --sports curling --layouts classic,scoreboard
python scripts/sweep_layouts.py --extras               # also: league colour, logo, empty season, long name, JS off
python scripts/sweep_layouts.py --built _site          # no building: check the sites already in _site/ (CI mode)
```

For each cell it writes the demo root with `scripts/preview_root.py`, sets `layout:` (and the extras), runs
`build.py --root ... --sport-preview`, builds Jekyll into a temporary folder whose path matches its `baseurl`
(`/<sport>-<layout>/`), serves the folder on a free local port, and opens the pages. It never touches the
repository's own `_site/`, `_data/computed/` or stubs (it works in a temporary copy, as `build_preview.sh` does).

### 4.2 The checks, per page

| Check | How | Fails when |
|---|---|---|
| Sideways scroll | `documentElement.scrollWidth` vs the window width; names the widest elements that are not inside a scroll box | wider by more than 1 px |
| Console errors and failed requests | Playwright events, plus any response 400 or above | any |
| Touch targets | every visible `a`, `button`, `summary`: its box | under 44 × 44 px, except inline links inside running text |
| Text contrast | every element with its own text: its colour against the first opaque background up the tree, composited | under 4.5:1 (3:1 for large text); elements over a gradient or image are listed as "not measured" |
| Fonts loaded | `document.fonts` | a layout's heading or body font did not load |
| JS off (with `--extras`) | the same pages with JavaScript disabled | the theme button shows, or content is missing |

Screenshots: full page at 390 px for home, schedule, stats and a game page, both themes; one 360 px shot of any page
that fails sideways scroll; contact sheets (one image per page type, sports down, layouts across).

### 4.3 Lessons from the prototype (build them in)

* **Read colours through a canvas**, not by parsing `rgb()`. Chromium reports `color-mix()` results as `oklab(...)`;
  a parser that skips them falls back to white and reports false failures (the prototype listed 1.11:1 for Classic's
  rank chips in dark until this was fixed).
* **Serve each site at the path its `baseurl` names**, and treat any 404 as a failure first: a page with no CSS
  "overflows" and "fails contrast" everywhere.
* **Wait for `document.fonts.ready`** before measuring; widths change when the fonts arrive.
* Group the findings by check and CSS class, then list the cells, so one cause is one line, not 96.

### 4.4 Output, and how Haiku runs it

* `docs/qa/layouts.md` (**generated**, committed, never edited by hand): the date and commit, the 96-cell matrix
  (pass, or the problem numbers), then each problem: check, CSS class, the cells, a screenshot name, and the
  measured value. Screenshots and contact sheets go to `--out` (default a temporary folder), not into the repository.
* **Haiku's task**, word for word in the package: "Run `python scripts/sweep_layouts.py --extras --out
  /tmp/sweep`. Open each contact sheet in `/tmp/sweep/sheets/` and compare each column with the layout's section
  in docs/design.md 'Parts by layout'. Add to docs/qa/layouts.md, under 'Seen by eye', anything that looks broken
  or unlike the layout's description (cut off, overlapping, unstyled, wrong colour, missing), naming the sport,
  layout, theme, page and screenshot file. Do not fix anything. Do not judge taste." Haiku commits only
  `docs/qa/layouts.md`.
* Time: the full sweep took about 25 minutes for 864 page loads on 4 CPUs (the builds about 2 minutes). It is a
  tool for each stage's end, **not a CI step**.

---

## 5. Tests and CI

Keep CI at or below today's time; most of the changes make it faster.

| Change | Where | CI time |
|---|---|---|
| The build-time patch and a test that it is active (a Ruby one-liner assigns a 100,000-item list and checks the build profile shows no walk; and the guard message when the method is missing) | `_plugins/liquid_assign_score.rb`, `tests/test_liquid_patch.py` | + 2 s; the Jekyll tests get faster |
| Nightly runs skip the tests and the Chromium install | `.github/workflows/build.yml` | − 7.6 min per nightly run |
| `pytest -n auto` | `requirements-ci.txt` (`pytest-xdist`, pinned), the workflow | about − 4 to 5 min per push (127 s locally, all passing) |
| **Sideways-scroll check on the built demos**: `sweep_layouts.py --built _site --checks overflow,requests --widths 360` over the 4 demos already built by the deploy (their own layouts) | a new step after the link check | + about 20 s |
| Every sport builds in every layout (Python only: `build.py --check` on the 24 demo roots; no Jekyll) | `tests/test_layouts.py` | + about 10 s |
| A Jekyll test that each layout's CSS file is the one linked, for one sport in all six layouts (a single small build per layout) | `tests/test_layouts.py` | + about 10 s |
| Parity cases and specimens for `.st-empty` and the season card | `tests/parity/cases.py`, `scripts/design_system/` | small |

Not in CI: the full sweep (25 minutes) and screenshots.

---

## 6. Work packages

Order: **build time first** (it makes every later build faster), then the CI savings, then the sweep tool, then the
sweep run, then the fixes, then the sweep again and the docs. Each package is one commit series on the stage
branch; the stage ends in one pull request.

| # | Package | Model | Owns (only these files) | Done when | After |
|---|---|---|---|---|---|
| 1 | **Build-time fix** | Sonnet | `_plugins/liquid_assign_score.rb` (new), `tests/test_liquid_patch.py` (new), `scripts/bench_build.py` (new: a synthetic big league in a temp folder, prints `build.py` and Jekyll times), CLAUDE.md "Stack" line, `docs/design.md` conventions note | the three proofs in 2.5 pass and are pasted in the PR; times for 5, 10 and 30 teams recorded in this spec's 2.1 table | |
| 1R | **Review** | Opus | | patch, guard and proofs checked | 1 |
| 2 | **CI savings** | Sonnet | `.github/workflows/build.yml`, `requirements-ci.txt`, `pytest.ini`, `tests/conftest.py` (only to mark tests that must run alone) | a nightly run on a test branch skips the tests and still deploys; `pytest -n auto` passes three times in a row; before and after times recorded | 1R |
| 3 | **Sweep tool** | Sonnet | `scripts/sweep_layouts.py` (new), `tests/fixtures/logo/` (a made-up square SVG logo), `tests/test_layouts.py` (new), the workflow's new overflow step | runs the full matrix and `--extras`; writes `docs/qa/layouts.md`; the prototype's false positives (oklab colours, 404 CSS) cannot happen (a test page for each) | 1R |
| 4 | **Sweep run** | Haiku | `docs/qa/layouts.md` only | the report lists every machine finding and the "Seen by eye" notes | 3 |
| 5a | **Fixes: shared parts** (problems 2 to 4: touch targets) | Sonnet | `assets/css/parts-scores.css`, `parts-data.css`, `parts-shell.css` (the rules for those classes only) | sweep cells clean for these checks; `check_contrast.py`, `test_nested_layout.py`, parity pass | 4 |
| 5b | **Fixes: per layout**, one commit per layout, in the order the report's count says (Classic first: problem 1) | Sonnet | the `[data-layout="<id>"]` rules in `parts-*.css` and `assets/css/layouts/<id>.css` for that layout; `fallbacks.css` and `docs/contrast.md` regenerated, never edited | that layout's 16 cells pass; nested-layout test passes | 4 |
| 5c | **Empty state and season card** | Sonnet | `_includes/core/empty.html`, `archive/index.html`, `assets/css/parts-data.css` (the two new rules), `scripts/design_system/` (specimens), `tests/parity/cases.py`, `tests/golden/landing/off-site.sha256` (rewritten on purpose) | specimens and parity cases exist; the off-site diff names only the archive page and the empty-state pages | 4 |
| 6 | **Sweep again** | Haiku | `docs/qa/layouts.md` | 96 of 96 cells pass, or each remaining item is listed for Opus with a reason | 5a-5c |
| 7 | **Docs** | Sonnet | `docs/design.md` (a "Layouts as a setting" section: the matrix result, league colour per layout as confirmed, the sweep), `league.yml` (the `layout:` comment: "every sport works in every layout; the sport's own is the default"), `README.md`, `CLAUDE.md`, `PLAN.md`, `docs/open-questions.md` (anything the owner leaves open) | an Opus read | 6 |
| 7R | **Final review** | Opus | | screenshots of every layout with one sport each, at 390 px, both themes, in the PR; the proofs from 1; CI times before and after | 7 |

Packages 5a, 5b and 5c touch different rules and can run in parallel; 5b's layouts can be split between sessions
because each layout's rules are separate. No package edits a generated file by hand.

---

## 7. Decisions for the owner

**All decided by the owner as recommended (December 2026).**

1. **Which build-time fix?** Recommended: **A, the 10-line patch in `_plugins/`** (28× faster for a 30-team league,
   byte-identical, smallest change), with a guard so a Liquid update cannot undo it silently. This means relaxing
   the "Pages-safe plugins only" line in CLAUDE.md to "plugins only when the Actions build needs them". Alternative:
   B (no Ruby, 19× faster, a wrapper on every page).
2. **Archived seasons: cache, skip, or build separately?** Recommended: **none of them now**. After the fix an
   archived season costs seconds; a cache is almost always invalid (any template or CSS change) and a separate
   workflow still has to merge into every deploy, because Pages publishes one artifact. Revisit if a real league's
   site build passes about 3 minutes, starting with an optional "skip archived game pages" setting.
3. **Must every layout support every sport fully?** Recommended: **yes, all 24 combinations are supported**, with no
   "not recommended" list. The test run found one real breakage (Curling × Classic, a one-rule fix) and nothing that
   makes a combination unsuitable. A league then truly chooses its look freely; the template keeps the sport's own
   look as the default.
4. **League colour per layout:** recommended: **keep the table in `docs/design.md` exactly as it is** (what the colour
   drives in each layout, and the fixed layout accent). Stage 6 adds screenshots, no new behaviour.
5. **Nightly runs skip the tests:** recommended: **yes** (about 7.6 minutes saved every night; the code was tested
   when pushed; data, build and link checks still run).
6. **Tests in parallel (`pytest-xdist`, CI only):** recommended: **yes**, if the package proves the suite is safe in
   parallel; otherwise the unsafe tests run alone.
7. **Show the layouts on the template's own site?** (For example one demo per layout, or a layout switcher.)
   Recommended: **not in stage 6**: six more demo copies would add pages and deploy time for a showcase feature.
   Instead, stage 8's setup guide gets a picture of each layout from the sweep's contact sheets.
8. **Words per layout:** `labels_by_layout` gives Scoreboard and Classic a few different section names for some
   sports only (basketball: Scoreboard and Classic; curling: Classic and Scoreboard; hockey: Classic; slo-pitch:
   Scoreboard). Recommended: **leave as is**; adding words for every sport and layout is a writing task, not a layout
   fix, and every layout already reads well with the sport's usual words.

## Risks

* **The patch stops working after a gem update.** A Liquid other than 4.x, or a renamed method, would make the build
  slow again (never wrong). The guard stops the build with a message instead, and `tests/test_liquid_patch.py` fails.
  Jekyll 4.4 pins Liquid 4.0; a move to Jekyll 5 is a deliberate change that would re-run this spec's measurements.
* **A CSS fix for one layout reaches into another, or into the landing page's windows.** Layout rules are scoped to
  `[data-layout]`; `tests/test_nested_layout.py` and the parity tests guard the windows and the parts; the sweep
  is rerun after the fixes (package 6).
* **False alarms from the sweep** waste Haiku's and Sonnet's time. The lessons in 4.3 are built into the tool and
  tested; anything the tool cannot measure (text over a gradient) is listed as "not measured", not as a failure.
* **Parallel tests turn flaky.** Package 2 runs the suite three times in parallel before switching; any test that
  touches shared files is marked to run alone.
* **Skipping tests at night hides a problem that only appears with a new date** (for example a season rolling over).
  The nightly run still runs `build.py`'s data checks, the Jekyll build and the link check, which is where a date
  problem would show; the tests themselves pin their dates.
* **Scope creep into stage 9.** Desktop issues seen during the sweep are written down in `docs/qa/layouts.md` under
  "For stage 9", not fixed.
