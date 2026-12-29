# scorers-table

A public template for a small recreational league's website (standings,
schedule, results, player stats, past seasons), built from the league's paper
score sheets. Four sports, all built (stage 5): basketball (part 1, merged), curling (part 2, merged),
hockey (part 3, merged) and slo-pitch (part 4, merged). The repository's own site is a **showcase** (a landing page at `/` with a card and live
mini-preview per sport; merged). **Stage 6** (every sport in every layout, a faster build) is built; **stage 7** (the entry page) is built and in review, as are the printable score sheets. Read
`BRIEF.md` (what it is and why), `PLAN.md` (the stages) and `docs/design.md` (the designs) before starting
work. Grew out of `tb-masters-basketball/website`; that repo is a reference,
not a dependency.

## Rules that hold everywhere
- **Data files are the source of truth.** Never hand-edit generated files.
- **The sport rules live in one place** (Python), with a JavaScript copy for the
  entry page; shared test files keep the two in step. Change the Python first.
- **Every problem names its box** (a path like `running.home.14`), so the entry
  page can point at it.
- **Never invent league facts.** Sport defaults are "typical club rules" from
  `BRIEF.md`; anything a league must decide shows as a visible `[placeholder]`
  and is listed for the league.
- **Sample data uses made-up leagues and names**, nothing that looks real.
- **Players are "First L."**, with an optional number. Never full names,
  contact details or photos.
- **No analytics, ads, trackers or cookie banners.**
- **Phones first:** every page works at 360 px with no sideways page scroll;
  wide tables scroll in their own box with the first column fixed. WCAG AA
  contrast in light and dark, 44 px touch targets, real `<button>`, `<a>` and
  `<table>` elements. Every page works with JavaScript off, except the entry
  page.
- **Colours only through CSS variables** from the layout's tokens; no raw hex in
  page CSS. **Paths through `relative_url`**, so a league can host it anywhere.
- **Reuse the shared parts** (result card, line score, standings table...);
  something new becomes a reusable part, not a one-off.
- Before calling a page done, screenshot it at 390 px in both themes (desktop
  at 1440 px once stage 9 starts).

## Design system (stage 3, merged)
CSS lives in `assets/css/` (`tokens.css`, `layouts/<id>.css`, `base.css`, `parts-*.css`, `fonts.css`,
`fallbacks.css`); read `docs/design.md` before touching it. Load order: `fonts, tokens, layouts/<layout>,
base, parts-shell, parts-scores, parts-data, fallbacks`. A page picks its look with
`<html data-layout="<id>" data-theme="light|dark">`; a league that sets its own colour also puts an inline
`--st-league-color` (and `--st-league-color-dark`) and the attribute `data-league-colour` on `<html>`, which
makes each layout re-derive its accents. **Parts CSS (`base.css`, `parts-*.css`) may only read `--st-*`
roles**, never raw colours or a layout's literals; colours are defined only in `layouts/<id>.css`.
`python scripts/build_design_system.py` rebuilds `docs/design-system/index.html` (generated, never
hand-edit; `--inline --out <file>` writes a single self-contained copy). `fallbacks.css` and
`docs/contrast.md` are generated too: never edit them by hand.
Checks to run after any CSS change: `python scripts/check_contrast.py` (WCAG AA for every pair in both
themes and every example league colour; rewrites `docs/contrast.md`; must pass) and `python -m pytest`
(`pip install pytest`). `python scripts/build_css_fallbacks.py` regenerates `fallbacks.css`.
The Chromium tests (`tests/test_nested_layout.py`, the old-browser test in `tests/test_css_fallbacks.py`) skip without
Playwright on a computer but FAIL when `CI` is set (`skip_unless_ci`, as for Ruby): CI installs `requirements-ci.txt`
(`requirements.txt` + pinned Playwright and pytest-xdist) and `playwright install --with-deps chromium`, and runs `pytest -n auto` (nightly runs skip the tests); keep `requirements.txt` light.

## Layouts (stage 6)
Every sport works in every layout (`layout:` in `league.yml`; the sport's own is the default): keep it so.
`python scripts/sweep_layouts.py --extras` builds the whole matrix and checks every page by machine (a tool for a
stage's end, not CI; a full run rewrites `docs/qa/layouts.md`, including the hand notes). See `docs/design.md`,
"Layouts as a setting", and `docs/stage-6-spec.md`.

## The entry page (stage 7, in review)
`/enter/` types a score sheet on a phone (the one page that needs JavaScript; `entry_page: false` leaves it out). Read
`docs/stage-7-spec.md`; the volunteer's guide is `docs/entry.md` (keep it true). `_layouts/entry.html`,
`assets/js/entry/{core,sheet,page,import}.js`, `assets/css/parts-entry.css`, each sport's `sheet.yml` (the boxes),
`rules.js`, `prompt.md` and `fixtures/paste/`; `build.py` writes `enter/` (generated). **Python first:** change
`rules.py`, rewrite the fixtures, then `rules.js` until `node --test "tests/js/*.test.mjs"` passes;
`MUTATIONS=all python -m pytest -n auto tests/test_rules_js_mutations.py` before review. `python scripts/check_entry.py`
checks the built pages; the layout sweep covers them.

## The printed sheets (built, in review)
A PDF per sport from the same `sheet.yml` as the entry page (black only; Letter, or A4; `score_sheets: letter | a4 |
false` in `league.yml`). Read `docs/score-sheets-spec.md` and `docs/sports.md`, "The `print:` keys".
`build.py` plans (`_data/computed/print.json`, `scripts/sheets/plan.py`, no reportlab); `scripts/make_sheets.py` draws
`score-sheets/` (generated, git-ignored) with `scripts/sheets/{layout,draw,style}.py`; the workflow and
`build_preview.sh` run it, and the Schedule links only files that exist. reportlab is pinned exactly in
`requirements.txt` (output must be byte-identical; raise it on purpose). The engine never tests the sport: a gap is a
new `print:` key in the engine. `print:` never changes `/enter/`. Raise `ENGINE` in `plan.py` when the engine moves a
box. After a change: `python scripts/render_sheets.py [sport] --out <folder>` and read every page, rewrite the golden
`print.json` (`UPDATE_GOLDEN=1 pytest tests/test_golden.py`), `python -m pytest tests/test_sheets_*.py`. How-to lines
may state the sport's typical default; only `{option}` values print `[placeholder]`.

## The three states and "Set up my league" (stage 8, packages 1 to 6 built)
Read `docs/stage-8-spec.md`. One code base, three states (`scripts/core/mode.py`): the **showcase** (`build.py
--showcase` / `SHOWCASE=1`, only this repository, by name), a copy **not set up** (`league.yml` names no sport, as
shipped: the root is the setup guide), and a **league**. So the root's `league.yml` and `data/` are not a league:
tests build from temporary roots (`tests/template_root.py`; a test of the shipped files is marked `shipped`).
"Set up my league" is `.github/workflows/setup.yml` + `scripts/setup/setup_league.py`; it prunes a copy to one sport
by `scripts/setup/manifest.yml`. **A new file must be classified there** (a test fails otherwise), and a kept file
must not need a removed one. In `docs/data.md` and `docs/entry.md`, wrap anything about one sport in
`<!-- sport: a, b -->` ... `<!-- /sport -->` (or end the line with `<!-- only: a -->`; `template` for the
template's own). `build.yml` runs the template's checks only in this repository and its forks, so a new check step
needs `env.TEMPLATE == 'true'`. `tests/test_template_copy.py` builds simulated copies from `git archive HEAD`:
commit before running it.
**The guide** `docs/setup.md` is also a page (`scripts/core/guide.py` writes `setup/index.md`, generated): `/` of a copy
not set up, `/setup/` on the showcase and in a league until its first game file, with a progress box
(`progress.box`; step names are the guide's `## Step N.` headings) and a link in the sample banner. Every ```text
block in the guide is a message our code prints, word for word (`…` for the variable parts): change the message and
the guide together (`tests/test_guide.py`).

## The core (stage 4, merged), basketball (stage 5 part 1, merged), curling (part 2, merged), hockey (part 3, merged), slo-pitch (part 4, merged) and the landing page
Read `docs/stage-4-spec.md` (the design, with the decisions the owner approved), `docs/data.md` (the data files)
and `docs/sports.md` (the sport folder) before touching it; for basketball also `docs/stage-5-basketball-spec.md`,
`sports/basketball/README.md`, for curling `docs/stage-5-curling-spec.md` and `sports/curling/README.md`, for hockey
`docs/stage-5-hockey-spec.md` and `sports/hockey/README.md`, for slo-pitch `docs/stage-5-slopitch-spec.md` and
`sports/slopitch/README.md`, and `docs/open-questions.md` (the settings a league still has to decide); for the landing page
`docs/landing-page-plan.md` (the approved plan) and `docs/data.md`, "The front page".
```
league.yml                  the league's settings (the one file a setup person edits); ships naming no sport
landing.yml                 the words of the landing page (title, intro, links, `coming_soon`); read only while
                            `landing_page: true`, excluded from the site
landing/index.html          the landing page's source (permalink `/`; excluded from every other build)
data/                       seasons.yml and one folder per season: teams.yml, players.yml, schedule.csv,
                            games/ (finished sheets), drafts/ (never built), sheets/ (photos)
sports/<id>/                a sport: sport.yml, rules.py (check, read, present, derive), sample.py, README.md, fixtures/
                            (shared test cases for the later JS port). `basketball` is the committed sample's sport;
                            `convert_masters.py` there turns a Masters data folder into this layout); `curling`, `hockey` and `slopitch` are built too
                            (a league switches with `sport: curling`, `sport: hockey` or `sport: slopitch`); `stub` is the core's test sport (`demo: false`)
scripts/landing.py          the landing page's data (landing.json: each demo sport's top-3 standings and latest result, built
                            like `/<sport>/`), the `landing.yml`/`blurb` checks and the Jekyll overlay `_config.mode.yml`
scripts/core/               the Python package: model (types), problems, config, sports, loader, standings,
                            compute*, calendars, writer
scripts/build.py            load -> check -> compute -> write _data/computed/, stub pages, calendars
scripts/preview_root.py     the temporary root a sport preview is built from; scripts/build_preview.sh builds /preview/ (not while the landing page is on), /basketball/, /curling/, /hockey/ and /slopitch/
_layouts/ _includes/        Jekyll: one include per design-system part (_includes/parts, _includes/shell; parts/sport-card.html
                            is the landing page's card, a window in the sport's own look)
index.html schedule/ ...    the pages; assets/css (stage 3), assets/js/site.js (the theme toggle, and its copy onto the landing page's windows)
tests/                      pytest: unit, golden (tests/golden), Jekyll smoke, parity with the design-system page, Chromium (CI only fails without it)
.github/workflows/build.yml tests -> contrast -> build -> Jekyll -> preview -> link check -> sideways-scroll check -> entry page check -> deploy (nightly: no tests or browser checks)
.github/workflows/nightly.yml the hourly schedule (build.yml's gate keeps one a night); it calls build.yml, so GitHub's 60-day
                            switch-off of a quiet repository's scheduled workflow never stops a push from publishing
```
Commands: `python scripts/build.py [--sample] [--check]` (always run it before previewing data changes: it also
writes the stub pages and the active season), `python scripts/make_sheets.py [--time]` (the score sheet PDFs),
`bundle exec jekyll serve`, `python -m pytest`,
`python scripts/make_sample.py` (rewrites `data/sample-*/` for the sport in `league.yml`: made-up, deterministic,
committed), `bundle exec jekyll build && scripts/build_preview.sh` (the preview copies into `_site/`); with `landing_page: true`
the first build is `bundle exec jekyll build --config _config.yml,_config.mode.yml`.
Rules that came with the core:
- **`_data/computed/`, `_games/`, `_players/`, `_teams/`, `_archive/`, `calendar/` and `_config.mode.yml` are generated** (git-ignored):
  never edit them. The golden files in `tests/golden/` are regenerated with `UPDATE_GOLDEN=1 pytest tests/test_golden.py`
  and reviewed by eye.
- **Every problem names its box** (`file: path: message`); the build stops with all of them and writes nothing.
- **Includes never test the sport** and read only the computed JSON; sports supply data (words, flags, blocks),
  not templates. A new part is added to the design system first (specimen, CSS, contrast pairs) and then to
  `_includes/parts/` with a parity case.
- **Sport rules live in `sports/<id>/rules.py`** (Python first; the JavaScript copy for the entry page
  is `rules.js`, tested against the shared `sports/<id>/fixtures/`, so change a rule and rewrite the
  fixtures: `UPDATE_FIXTURES=1 python -m pytest tests/test_basketball_fixtures.py`, then read the diff, then port it).
- **Sport previews.** `league.yml` `sport_previews` (on in the showcase) builds a made-up demo league for every sport
  with a `sample.py` at `/<sport>/` (not the stub: `demo: false`), beside `preview` (`/preview/`, the league's own
  look with made-up games). Neither is linked from the league's own pages; sport previews are always `noindex`
  and have no calendar files. A new sport appears there by itself. Golden files are per sport
  (`tests/golden/<sport>/`, `test_golden.py`).
- **The landing page** (`landing_page`; absent means `false`). `true`: the root `/`
  is the scorers-table landing page (Basketball look) with one card per sport in `sport_previews` (four live today) and a "Coming soon"
  card per `landing.yml` `coming_soon` entry (none today: `coming_soon: []`); the league's own pages are left out of the root build by the overlay
  `_config.mode.yml` (written by every plain `build.py`; `landing_page: false` alone while off), so `/schedule/`
  and the other old root addresses do not exist, the sample league is at `/basketball/` only, `/preview/` is not
  built, and a demo's banner says "All sports". `true` with `sport_previews` off is an error. The showcase turns it on
  itself (`--showcase`); a league never has it. The card numbers come from the same computation as each
  demo (`scripts/landing.py`); nothing is typed in. A sport gets a card by itself once it has a `sample.py` and a
  `blurb:` in `sport.yml` (one line, at most 100 characters; the contract test requires it); take it off
  `landing.yml` `coming_soon` then (the build warns). The window in a card is a nested layout: never write a
  `[data-layout=x] .st-y` rule for a class a window uses (`tests/test_nested_layout.py`). A page added to the root
  later must be added to `LEAGUE_PAGES` in `scripts/core/mode.py`. Don't link the design-system page from it.
  "Off means unchanged" is held by `tests/golden/landing/off-site.sha256` (the hash of every page built with the
  line left out, checked against the pre-landing commit a9c507f): a page change made on purpose rewrites it with
  `UPDATE_GOLDEN=1 python -m pytest tests/test_jekyll.py -k left_out_every_page` (read which pages its diff names).
- **Core parts stay sport-neutral**: `top_performer`, `stats.columns`, the leaderboard keys `zero`, `playoffs`,
  `home`, `player_rank` and rate ranking before rounding are core features that basketball needed; curling added
  the `numbers` and `roster` blocks, `words.extra` ("EE" for "OT"), `display.results_legend`, `display.team_sub`
  (the skip line on a team card), the card's own `line_score` and `meta_extra`, an empty player group
  (`stats.player: []`: games played only), the sample generator's `TIMES`, `SURFACES`, `NUMBERS`, `POSITIONS`
  and `NOTES`, and team boards that count only games with a score sheet (a forfeit is not a game there); hockey added
  leaderboard `order: asc` (lowest is best: GAA) and `columns:`, a derived stat's `format: dot` (".912") and `group:`,
  `stats.labels` and more than one stat group on every page (`leaders.tables`), the `events`, `penalties` and `group`
  blocks, `stat_table` `team_col`, `player_label`, column `style` and `heading: small`, and "won the shootout" in the
  final panel; slo-pitch added `line_score.extras` (R/H/E columns) and `line_score.first`, the `facts` block and
  `stat_table` `heading: plain`, `when: {<option>: [values]}` on stats and boards (shown only while the season's option
  matches), a board `min` with `per_team_game: true`, `display.card_head: status_surface`, `display.matchup: at` (visitors
  first, "at"; `league.json` `sides_order`) and a `results_legend` item's `mark` / `mark_option`. Nothing tests a sport
  id. `docs/sports.md` lists every key.
- **Curling** (`sports/curling/`): the game file is a box-for-box copy of the score card (an end box per rink, the
  first-end hammer, optional extra ends, a concession or `time_called`, lineups with a spare's `spare_for`); the
  hammer of every later end, steals, blanks and big ends are worked out by `read`. `rules.ends` (4 to 10, default 8),
  `rules.extra_end` and the standings ties, forfeit and tiebreakers are `[placeholder]` until a league sets them.
  Never name a rink after the skip's surname. The committed `data/sample-*` stay
  basketball (the curling sample is written by `make_sample.py` for the golden files and
  `/curling/`). Rewrite its fixtures after a rule change with
  `UPDATE_FIXTURES=1 python -m pytest tests/test_curling_fixtures.py`.
- **Hockey** (`sports/hockey/`): the game file copies the game sheet (roster, goals with up to two assists, penalties,
  goalies with goals against, score by period, optional shootout); `read` works out the score by period, the
  game-winning goal, shutouts, PIM and each goalie's record. **Times in a game file are quoted** (`"4:12"`: unquoted
  YAML reads 252). A shootout winner gets one goal in the final score (counts in GF/GA, nobody's goal); a backup goalie
  who dressed but did not play gets no game played. Twelve settings are `[placeholder]` until a league sets them
  (periods, overtime, the clock, the goal cap, ties, forfeit, tiebreakers, goalie minimum...; `docs/open-questions.md`
  section 8). Rewrite its fixtures after a rule change with
  `UPDATE_FIXTURES=1 python -m pytest tests/test_hockey_fixtures.py`.
- **Slo-pitch** (`sports/slopitch/`): the game file copies the scorebook page (runs per inning with `X` for a bottom half not
  played, the R / H / E boxes, an optional batting line per batter); the home team in the file bats last and the site
  lists the visitors first ("Mudcats at Sluggers"); `bats_first: home` flips one game's rows after a coin toss. `read` works
  out limit innings, walk-offs, called games, PA, AVG and OBP. `rules.batting` (`none`, `order`, `optional`,
  `every_game`) decides which batting stats exist (`when`); `team_hits` and `team_errors` decide the H and E boxes.
  Fourteen settings are `[placeholder]` until a league sets them (innings, run limit, mercy rule, ties, forfeit,
  tiebreakers, AVG minimum...; `docs/open-questions.md` section 9). Rewrite its fixtures after a rule change with
  `UPDATE_FIXTURES=1 python -m pytest tests/test_slopitch_fixtures.py`. The committed
  `data/sample-*` stay basketball (the slo-pitch sample is written by `make_sample.py` for the golden files and `/slopitch/`).
- **Converted Masters data is never committed** (it names real players). Tests convert into a temporary folder;
  `tests/test_masters_parity.py` runs only with `MASTERS_SITE` set to a Masters checkout.
- Unset "league decides" settings build with the sport's typical default, show a visible `[placeholder]` and
  appear in the build's "Still to decide" list: never invent a league fact.

## Stack
Jekyll 4.4 on GitHub Pages, deployed by GitHub Actions after a Python step (PyYAML + standard library) that
checks the data and works out the numbers. One local Jekyll plugin,
`_plugins/liquid_assign_score.rb`: it stops Liquid 4's `assign` from walking the whole season on every page (the build
time grew with the square of the league; no output changes). Allowed because Actions builds the site; add no other
Ruby plugin beyond Pages-safe ones. `python scripts/bench_build.py --teams 30` times a big league. No JavaScript framework:
`assets/js/site.js` is the theme toggle (and copies the theme onto the landing page's windows); the pages work with JavaScript off,
except the entry page.
