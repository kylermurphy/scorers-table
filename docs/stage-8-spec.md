# Stage 8 spec: making it a template others can use

Status: **revised after the owner's answers** (December 2026). Nothing in it is built. Items marked **decided by the
owner (December 2026)** are settled. Section 8 lists the few decisions still open, each **recommended, awaiting owner
confirmation**.

Read with `PLAN.md` (stage 8), `README.md` ("Publish it", "The showcase front page"), `league.yml`, `docs/data.md`
and `docs/entry.md`.

The goal, from `PLAN.md` and the owner's answers: a league clicks **Use this template** on GitHub. Its first deploy is
an **instructions site**, the same for every sport, that says what to do next. The league picks **one** sport, and
from then on its copy holds and deploys only that sport, so the workspace stays small. The made-up sample season
shows until the league adds its own. Everything happens in a browser. No `/new-league` command.

### What the owner decided (December 2026)

* **One sport per copy.** "Can we make it so people can choose one and deploy it but not the others. This would make
  their work space smaller and more manageable." The template repository itself stays the showcase (landing page and
  four demos).
* **The first deploy is an instructions site** "which all sports use and explains how and what to do".
* **The guide is the instructions site.** One Markdown guide, no screenshots, browser-only, linked from the README and
  the landing page; "can this be on the instructions too? I'd like to get this right so deploying is easy." One
  source, two renderings (section 4).
* **The sample season is automatic and follows the sport:** `sample_data: auto`, the sample made for the chosen sport,
  shown until the league's current season lists a team.
* **No season helper script.**
* **Copies skip the template's own test suite.**
* **A simulated "Use this template" test**, then a walk-through by a fresh agent, then the owner does one real copy;
  the repository is marked as a template only after that.
* **Short licence notes** in the guide; the "Made with scorers-table" footer credit stays.

---

## 1. What a new league gets today (the findings)

I made a copy the way "Use this template" does: the committed files of `main`, a fresh git repository, no
history. Then I followed the README as a setup person would. I ran everything on a computer, because a copy's
first steps happen on GitHub, which I could not click through here. The GitHub-only steps are marked
**(not tried)**. They come from the workflow and GitHub's documented behaviour, and work package 7 checks them for
real.

### 1.1 Before the league changes anything

* **The copy deploys the scorers-table showcase, not a league.** `landing_page: true` is shipped. The league's
  address shows "A website for your league, from its score sheets", sport cards, links to
  `kylermurphy/scorers-table`, and four demo leagues at `/basketball/`, `/curling/`, `/hockey/` and `/slopitch/`
  (most of an 18 MB site). The league's own pages are not built at all.
* **The first run fails (not tried).** "Use this template" makes the first commit itself, and that push starts
  the workflow. Pages is not switched on yet, so "Set up Pages" fails with GitHub's own message ("Get Pages site
  failed"), and the owner gets a failure email before they have done anything. The README says to turn on Pages
  "before the first push to `main`", which a template copy cannot do.
* **The name is the demo's name.** `name: "Riverside Masters Basketball"` is also the `/basketball/` demo league.
  `timezone: UTC` is a stand-in. The build says nothing about either.
* **The hourly wake-up starts at once.** The `gate` job runs 24 times a day from the moment the copy exists. That
  costs nothing on a public repository.

### 1.2 Following the README's "Publish it", step 1

I set `name`, `sport`, `timezone` and `landing_page: false`, and nothing else.

* **Basketball works locally.** The site shows the sample season with its banner, `noindex`, score sheets for the
  sample game days, and no calendar files.
* **Any other sport breaks the build.** The committed sample seasons are basketball's. With `sport: hockey` the
  build stops with **156 lines of errors**, like `data/sample-2025-26/games/2025-10-16-1.yml: sheet.boxes: 'boxes'
  isn't part of a game sheet`, and publishes nothing. The fix is `python scripts/make_sample.py`, which needs a
  computer with Python. The README mentions it only under "Choosing a sport".
* **The tests fail in a copy, so CI never deploys.** The workflow runs the template's whole test suite on every
  push. Many tests read the repository's own `league.yml` and `data/` and expect what the template ships.
  * Basketball with only `landing_page: false`, `name` and `timezone` changed: **3 failed and 9 errors** in the
    eleven test files I ran.
  * Hockey, with the sample rewritten, a real season and the previews off: **116 failed and 9 errors** (of about
    4,000 tests).
  * Either way the "Run tests" step goes red and the site is never published. **This alone means no league can
    use the template today without a developer.**
* **The entry page saves by Copy and Download only.** `github:` is commented out in `league.yml`, so "Save to
  GitHub" is missing until someone adds `github: {repo: "owner/name", branch: main}`. The workflow already knows
  the repository but does not pass it on.

### 1.3 Adding the league's own season

* **The sample stays until someone flips `sample_data: false`.** Then the empty real season shows ("No games are
  scheduled yet"), and the footer says `[Gym name]` (the shipped venue of `2026-27`).
* **Two teams, two players and one schedule row** gave team pages, 3 calendar files, a score sheet PDF for the
  game day, and `/preview/` (the league's look with made-up games). The links and the 360 px checks passed. The
  entry pages checked clean.
* **A new season needs only `data/<id>/teams.yml` and a line in `seasons.yml`.** The missing `players.yml`,
  `schedule.csv`, `games/` and `drafts/` are fine. So a season can be started from github.com, where you cannot
  make an empty folder.
* **The shipped season id is `2026-27`.** A league starting in 2027 renames it, or adds a new one.

### 1.4 Other things a non-developer would need help with

* **Public or private.** GitHub Pages on a free account needs a **public** repository. Then everything in `data/`
  can be read by anyone, including score sheet photos in `data/<season>/sheets/`, whatever `photos:` says. The
  entry page's list of saved files also works only on a public repository. Nothing says this today.
* **Who can save games.** The volunteer needs a GitHub account with write access to the copy. Nothing says how to
  add them.
* **Custom domain.** With an Actions deploy the domain is set in **Settings > Pages**, and no `CNAME` file is
  needed. The workflow's base path handles both kinds of address (`/<repository>` or none). The README mentions
  it in half a line.
* **Nightly runs stop.** GitHub turns off scheduled runs after 60 days without a push, which is every off-season.
  The README says so, but a league will meet it in October, not when reading the README.
  (Review: GitHub switches off the whole workflow, so a push would not publish either. The schedule is now in
  `nightly.yml`, which calls `build.yml`: only the nightly update stops, and the guide says how to turn it back on.)
* **Secrets: none needed.** The workflow's permissions are declared in the file, so the default token setting does
  not matter. Nothing to fix here.
* **Developer files come along.** `CLAUDE.md`, `PLAN.md`, `BRIEF.md`, `docs/stage-*`, `landing.yml` and
  `landing/` are harmless but confusing. The README opens with the template's status, not "setting up a league?".

**In short:** the template works for a developer who changes `league.yml`, runs `make_sample.py` and turns off
the tests. A non-developer gets either the scorers-table showcase or a red build. Sections 2, 3 and 5 fix that in
code; section 4 is the guide and the instructions site.

### 1.5 GitHub limits that shape the design (documented, not tried)

* **The workflow's token cannot switch Pages on.** `actions/configure-pages` can enable Pages only with a personal
  token, not the job's own `GITHUB_TOKEN`. So one click in **Settings > Pages** stays a human step.
* **A push made by a workflow starts no other workflow.** A "set up" run that commits to `main` must build and deploy
  itself (it calls the build workflow), or the site would not change until the next push.
* **The workflow's token cannot change files in `.github/workflows/`.** Any pruning leaves the workflow files as they
  are, so they must work unchanged in all three states: the showcase, a copy before setup, a copy after setup.
* **A form on a "Run workflow" button** (`workflow_dispatch` inputs) can offer a fixed list (`choice`), free text and
  yes/no. The list is written in the workflow file, so it is the same in every copy.

---

## 2. The three states of the same files

The template's files build one of three sites. Nothing is copied by hand to move between them.

| State | Where | How the build knows | What `/` shows |
|---|---|---|---|
| **Showcase** | `kylermurphy/scorers-table` only | the workflow passes `--showcase` when `github.repository` is the template's name | the landing page, four demos, and the guide at `/setup/` |
| **Not set up** | a fresh copy | `league.yml` has no `sport:` line (as shipped) | the **instructions site** (section 4) |
| **League** | a copy after setup | `league.yml` names a sport | the league's own site; the sample season until its teams exist |

* The repository name in the workflow is the earlier draft's option B. A repository variable (option C) is invisible
  and easy to lose. GitHub's `is_template` flag is set only once the repository is marked as a template (after work
  package 7) and is missing from scheduled runs, so it cannot be used.
* `landing_page` is no longer shipped in `league.yml`. `--showcase` means `landing_page: true` and `sport_previews:
  true`. The key stays valid for a computer.
* The overlay `_config.landing.yml` becomes `_config.mode.yml`, written by every build, with one of the three states.
  Off-state pages stay byte-identical for a league build (the "off means unchanged" hash).
* **The showcase is unchanged** except for one thing: its "Setup guide" link now opens `/setup/`, the same pages a copy
  shows first. The demos, cards and words stay.

---

## 3. Choosing the sport: the "Set up my league" form

### 3.1 How it works

After Pages is on, the instructions site sends the setup person to **Actions > Set up my league > Run workflow**. The
form has six boxes:

| Box | Kind | Notes |
|---|---|---|
| Sport | list: Basketball, Curling, Hockey, Slo-pitch | required |
| League name | text | required; checked like `name` in `league.yml` |
| Time zone | text, like `America/Toronto` | required; an unknown name stops the run with "did you mean" |
| Season | text, like `2027` or `2026-27` | the folder name and label of the current season; default the shipped `2026-27` |
| Look | list: the sport's own, Classic, Scoreboard, and the other three sport looks | default "the sport's own" |
| Paper for score sheets | list: Letter, A4, none | default Letter |

The workflow (`.github/workflows/setup.yml`, `contents: write`) runs one script, **`scripts/setup/setup_league.py`**,
with the same options. The script, in order:

1. **Checks the answers** and stops with one plain sentence per problem, written to the run's summary page. Nothing is
   changed until every answer is good.
2. **Prunes** what the chosen sport does not use (3.2).
3. **Writes `league.yml`**: fills in `sport`, `name`, `timezone`, `layout`, `score_sheets` on their commented lines,
   keeping every comment. It writes no `landing_page` and no `sport_previews`.
4. **Renames the season** `data/2026-27/` to the chosen id and fixes its line in `data/seasons.yml` (first run only).
5. **Writes the sample seasons** for the chosen sport (`make_sample.py`, the fixed seed), so the files in `data/` are
   true for the sport.
6. **Commits** to `main` as `github-actions[bot]`: "Set up the league: hockey, Northside Old-Timers".
7. **Builds and deploys**: the job then calls `build.yml` (which gains `workflow_call` and a `ref` input, so it checks
   out the new commit, not the one the form ran on).

The run's summary page ends with what changed (files removed, kept, written), the site's address, and **"Step 3 of 5
done. Next: your teams"**, with a direct link that opens `data/<season>/teams.yml` in GitHub's editor.

### 3.2 What a copy keeps

The script reads one list, **`scripts/setup/manifest.yml`**: every tracked path is `keep`, `template` (removed in a
copy) or `sport: <id>` (kept only for that sport). A test fails when a new file is in none of them.

| Kept | Removed in a copy |
|---|---|
| `sports/<chosen>/` (rules, `rules.js`, `sheet.yml`, `prompt.md`, sample generator, README) | the other three sports and `sports/stub/` (the core's test sport) |
| the core: `scripts/core/`, `scripts/sheets/`, `build.py`, `make_sheets.py`, `make_sample.py`, `build_preview.sh`, `check_links.sh`, `nightly_gate.py`, `pages_check.py`, `scripts/setup/` | `tests/` (all of it: unit, golden, parity, JS, fixtures), `requirements-ci.txt`, `pytest.ini` |
| all six looks (`assets/css/layouts/`): every sport works in every look, and a league may change its look later | the landing page (`landing/`, `landing.yml`, `scripts/landing.py`; `build.py` imports it only with `--showcase`) |
| every include and part, `assets/`, fonts and their licences, `_plugins/` | the design-system page and its builder (`docs/design-system/`, `scripts/design_system/`, `build_design_system.py`) |
| `docs/setup.md`, `docs/data.md`, `docs/entry.md` (other sports' sections cut, 3.3) | template tools: `sweep_layouts.py`, `bench_build.py`, `render_sheets.py`, `check_entry.py`, `build_css_fallbacks.py`, `docs/contrast.md` (`check_contrast.py` stays: the build checks a league colour with it) |
| `data/` (the season, renamed; the sample, rewritten) | `BRIEF.md`, `PLAN.md`, `docs/stage-*`, `docs/landing-page-plan.md`, `docs/score-sheets-spec.md`, `docs/design.md`, `docs/dark-palettes.md`, `docs/qa/`, `docs/sports.md`, `docs/open-questions.md` |
| `LICENSE`, `.github/workflows/` (cannot be changed, 1.5) | `sports/basketball/convert_masters.py` (Masters leagues only; it stays in the template) |
| `README.md` and `CLAUDE.md`, **replaced** by short league versions from `scripts/setup/` (what this repository is, the three guides, "files you never touch") | |

A file the build imports is never removed: the prune test (section 6) builds every pruned copy.

Measured on today's tree, a copy drops from about 1,700 tracked files to about 400. The workflow files remain and
work in every state (2, 5).

### 3.3 Docs with sport sections

`docs/data.md` and `docs/entry.md` mix the sports (the hockey and slo-pitch how-tos, examples per sport). Their sport
sections get markers, `<!-- sport: hockey -->` ... `<!-- /sport -->`, and the prune cuts the other sports' sections. A
test checks every marker pair closes and that each sport's pruned file still has every link working. "Still to
decide" lines in the build output point at the sport's own README (its settings section), not at
`docs/open-questions.md`, which is the template owner's file.

### 3.4 Why a form and not "edit one line"

| | For | Against |
|---|---|---|
| **The form (recommended)** | One screen, six boxes, checked before anything changes. Name, time zone and season set in the same step, so the first league build is already right. No YAML in the first hour. The run summary says what to do next | A workflow that commits (it needs `contents: write`, and one more file in `.github/workflows/`) |
| Edit `sport:` in `league.yml`, then a push-run prunes | The person sees the file they will edit later | Three or four separate edits (name, time zone, season folder), each a deploy; a YAML typo is the first thing they meet; the push-run would need write access on every push |

**Editing by hand still works.** A person who writes `sport: curling` in `league.yml` without the form gets a working
curling site with every sport still in the repository. The build says once: "The other sports are still in this
repository. Actions > Set up my league removes them (docs/setup.md, step 3)." Pruning makes the workspace small; it is
never needed for the site to work.

### 3.5 Running the form again

* **Same sport:** rewrites name, time zone, look and paper. The season box is ignored once the season has a team (the
  summary says so; a new season is `docs/data.md`, "Start a new season").
* **Another sport, before the first game file:** allowed. The other sports come back from the copy's **own first
  commit** (the one "Use this template" made, which holds every sport at the same version as the core), then the
  prune runs again. The checkout uses `fetch-depth: 0` for this. No network fetch from the template.
* **Another sport after the first game file:** refused, with: "This season has 3 basketball game files. A league
  that changes sport starts a new copy from the template (docs/setup.md, 'Changing sport')." A game file of one sport
  means nothing to another, so this is not a loss.
* A copy never receives the template's later changes (GitHub templates do not sync). Updating a copy is not part of
  stage 8.

---

## 4. The instructions site and the guide: one source

### 4.1 One file, two renderings

**`docs/setup.md`** is the guide. It is rendered:

* by GitHub, in the repository (linked from the first line of `README.md` and from `league.yml`'s header);
* by the build, as the **instructions site**: at `/` of a copy that is not set up, at `/setup/` (unlisted, `noindex`)
  of a copy during setup, and at `/setup/` of the showcase, linked from the landing page's "Get started".

`build.py` copies the Markdown into a generated page (git-ignored, like the stub pages) and turns its relative links
into links to the file on GitHub (`https://github.com/<repo>/blob/main/docs/data.md`), since `docs/` is not part of
the site. The page uses the **Classic** look, the same for every sport, with the template's name and badge.

### 4.2 The progress box

At the top of the rendered page (not in the Markdown) the build adds a box with the five steps and a tick for each
that is done, worked out from the repository on every build:

| Step | Done when | The next-step link |
|---|---|---|
| 1. Make your copy | always, on the site | |
| 2. Turn on the site | always, on the site (you are reading it) | |
| 3. Set up my league | `league.yml` names a sport | the form: `https://github.com/<repo>/actions/workflows/setup.yml` |
| 4. Your season | the current season's `teams.yml` lists a team, `players.yml` a player, `schedule.csv` a row | the file in GitHub's editor |
| 5. Your first game | the season has a game file | the entry page `/enter/` |

It reads, for example: "**Your site is live. Step 2 of 5 done.** Next: choose your sport. [Open the Set up my league
form]". On the showcase the box is a plain list with no ticks and no repository links. The five step headings in
`docs/setup.md` are the single source of the step names (the build reads them; a test checks the count).

### 4.3 Where the setup person sees it, at each step

* **Step 1 done** (no Pages yet): the first run's summary page (4.4); the README's first line.
* **Step 2 done:** the instructions site at `/`.
* **Steps 3 to 5:** the league site shows the sample season. Its sample banner gains one link, "Setting up this site?
  See the next step", to `/setup/`. Every run's summary page shows the same five steps.
* **All five done** (the first game is saved): `/setup/` is left out of the league's site and the banner link goes
  with the sample. The guide stays in the repository (`docs/setup.md`) and on the showcase.

### 4.4 Every step's check, in plain words

| When | Where it shows | What it says |
|---|---|---|
| The automatic first run, Pages off | run summary and a notice; the run ends **green**, no failure email | "Step 1 of 5 done: your copy exists. Next: Settings > Pages > Source: GitHub Actions, then Actions > Build and deploy > Run workflow." |
| A nightly run, Pages off | a notice, green | the same, once |
| A run with Pages on, not set up | run summary, the site | "Step 2 of 5 done. Your instructions site is at <address>. Next: Actions > Set up my league." |
| The form, a bad answer | the form run's summary, red | one line per box: "Time zone 'America/Torono' is not a time zone name. Did you mean America/Toronto? Run the form again." |
| The form, done | its summary, then the deploy | "Step 3 of 5 done. Next: your teams [edit teams.yml]." |
| Any league run | run summary | the five steps, "Still to decide" (with the sport README's section), and on failure the problems as a table of file, place, message |

`scripts/pages_check.py` (from the earlier draft, with `pages: read`) asks GitHub whether Pages is on before "Set up
Pages". An API error lets the run go on, so "Set up Pages" reports it as today.

### 4.5 The guide's outline

About 6 to 8 printed pages; the first page is a checklist a returning reader can follow alone. Each step ends with
"You'll know it worked when...". No screenshots: every click is its exact button text in bold, with the path.

0. **Before you start.** A GitHub account, about an hour, your teams, players and schedule in a spreadsheet. It costs
   nothing. The repository will be public: anyone can read `data/`, including sheet photos. Players are "First L.",
   and why.
1. **Make your copy.** **Use this template > Create a new repository**, **Public**, "Include all branches" off. The
   name becomes the address.
2. **Turn on the site.** **Settings > Pages > Source: GitHub Actions**, then **Actions > Build and deploy > Run
   workflow**. Open the address: this page.
3. **Set up my league.** The form, box by box; which look suits; what gets removed and why; changing sport (3.5).
4. **Your season.** How to edit a file on github.com. `teams.yml` and `players.yml` by copying the example line;
   `schedule.csv` from a spreadsheet (**File > Download > CSV**, then **Add file > Upload files**). The sample gives
   way the moment `teams.yml` has a team.
5. **Your first game.** The entry page (unlisted: bookmark it); adding the volunteer (**Settings > Collaborators > Add
   people**, write access); then `docs/entry.md`.

Then, as reference sections: printing score sheets; rules the league decides (`[placeholder]`, "Still to decide");
the rest of `league.yml` (colour, logo, contact...), linking to `docs/data.md`; your own address (**Settings > Pages >
Custom domain**, no `CNAME` file); things you can turn off; every new season; nightly runs that stop after 60 quiet
days; **when something goes wrong** (the earlier draft's table, each message quoted exactly); changing sport; what
else is in the repository; licence notes (MIT, keep `LICENSE`; fonts under the OFL, licences in
`assets/fonts/licenses/`; the data is the league's own; the footer credit stays).

---

## 5. Code changes

1. **Three states** (section 2): `build.py --showcase`, the `sport:`-absent state, `_config.mode.yml`; the workflow
   passes `--showcase` and `SHOWCASE=1` (for `build_preview.sh`) by repository name. `league.yml` ships with
   `name`, `sport` and `timezone` commented ("filled in by Actions > Set up my league"), no `landing_page`, no
   `sport_previews`.
2. **The instructions site** (4.1, 4.2): the generated page from `docs/setup.md`, the link rewriting, the progress
   box, the `/setup/` page during setup, the sample banner's link, the showcase's `/setup/` and its `landing.yml` link
   (replacing "Setup guide (short version)" and the `copy_note`).
3. **`sample_data: auto`** as the default, and the build making the chosen sport's sample in `.build-tmp/sample/`
   when the committed one is another sport's (the hand-edit path, 3.4; `preview_root.py` already does this). The build
   says which season it shows and why.
4. **The setup form and script** (section 3): `setup.yml`, `scripts/setup/setup_league.py`, `manifest.yml`, the
   league `README.md` and `CLAUDE.md`, the doc markers; `build.yml` gains `workflow_call` with `ref`.
5. **The workflow in every state.** The template's own checks (JavaScript tests, pytest, contrast, CSS fallbacks,
   Chromium, sideways scroll, entry-page check) run only in the template repository or a fork
   (`github.event.repository.fork`). A copy installs `requirements.txt` only. Each step that needs a pruned file is
   skipped when the file is missing, so the same file works before and after setup. The Pages check (4.4).
6. **`github:` filled in by the workflow** from `GITHUB_REPOSITORY` and the default branch when `league.yml` has no
   `github:` line; `github: false` turns it off.
7. **The run summary** (`$GITHUB_STEP_SUMMARY`): the address, the state, the five steps, "Still to decide", problems
   as a table.
8. **The template's tests stop reading the root's `league.yml` and `data/`** (shipped-value tests get a `shipped`
   marker, the rest build from temporary roots), since the root is now in the "not set up" state.
9. **Docs:** `docs/setup.md`; the README's first line and a three-line "Publish it"; `docs/data.md` (`auto`, the
   generated sample, `github:` auto, the markers); `docs/entry.md`; `CLAUDE.md` and `PLAN.md`.

---

## 6. Tests

* **`tests/test_template_copy.py`: "Use this template", simulated.** `git archive HEAD` into a temporary folder, then
  `git init` and one commit (the copy's own first commit, which 3.5 restores from).
  * **No edits:** `build.py` exits 0 in the "not set up" state; Jekyll builds; `/` is the instructions site with
    "Step 2 of 5"; no league pages, no sheets, no `/preview/`; `check_links.sh` passes.
  * **The prune, for each of the four sports:** run `setup_league.py` with that sport, a name, a time zone, a season
    `2027`, paper `a4`. Then: only that sport's folder; no `tests/`, `landing/`, stub, design-system page or other
    sports' doc sections; `league.yml` has the answers and its comments; `data/2027/` exists; the sample is that
    sport's. **`build.py`, `make_sheets.py`, Jekyll, `build_preview.sh` and `check_links.sh` all pass**, the site
    shows the sample with "Step 3 of 5". (Four Jekyll builds: about 2 minutes, run in parallel under xdist.)
  * **Then one team:** the real season shows; step 4 is half done (no players yet).
  * **Then a game file:** step 5 done, `/setup/` gone.
  * **Again with another sport:** before a game file it switches and builds; after one it refuses with the quoted
    message.
  * **Bad answers:** a wrong time zone, an empty name and a season with a slash each stop the script before any file
    changes (the tree's hash is unchanged).
* **`manifest.yml` is complete:** every tracked file is classified; no `keep` file imports a removed one (an import
  scan of the kept Python).
* **The workflows:** `setup.yml`'s inputs match the script's options and the sport list matches the `demo` sports;
  `build.yml` has `workflow_call` with `ref`; every template-only step carries the template-or-fork condition; the
  Pages check comes before "Set up Pages"; no pruned path is used by an unconditional step.
* **`pages_check.py`:** on, off (push), off (nightly), API error.
* **`sample_data: auto`, `github:` auto and the progress box:** each state of each step.
* **The guide stays true:** every quoted message is in the code; every `league.yml` key it names is in `LEAGUE_KEYS`;
  every link resolves on GitHub (relative) and on the site (rewritten); the step headings are five.
* **The showcase is unchanged:** the landing tests run with `--showcase`; the off-site hash holds for a league build.

---

## 7. Work packages

| # | What | Model | Needs |
|---|---|---|---|
| 1 | Three states, `--showcase`, `_config.mode.yml`, the shipped `league.yml`; the tests off the root's data (5.1, 5.8) | Sonnet | decision 1 |
| 2 | `sample_data: auto` and the sample following the sport (5.3) | Sonnet | |
| 3 | The setup form and script, the manifest, the doc markers, the league README and CLAUDE.md (5.4) | Sonnet; Opus reviews the manifest | 1, decisions 1 to 3 |
| 4 | The workflow in every state, the Pages check, `github:` auto, the run summary (5.5 to 5.7) | Sonnet | 1, 3 |
| 5 | `docs/setup.md`, the instructions site and its progress box, `/setup/` on the showcase (5.2, 5.9) | Sonnet writes | 1 to 4, decision 4 |
| 6 | `test_template_copy.py` and the other tests of section 6 | Sonnet | 3 to 5 |
| 7 | Review of the guide against the code and for plain words | Opus | 5, 6 |
| 8 | **Walk-through by a fresh agent.** It gets only the instructions site (built from a simulated copy, served on a computer) and the copy's folder, plays a curling club's setup person, and follows the site alone: where the site says to click on GitHub, it runs what that click runs (the form's script with the answers it would type; a file edit) and lists the click as "to check by hand". It reports every place it had to guess | fresh agent | 7 |
| 9 | **The owner's real copy:** "Use this template" into a throwaway public repository, steps 1 to 5 on github.com, noting anything that differed. Confirms the 1.1 and 1.5 "not tried" items | the owner | 8 |
| 10 | Mark `kylermurphy/scorers-table` as a template (Settings > General) | the owner | 9 |

Packages 1 to 4 can be one branch in that order; 5 and 6 a second, once the first is merged, so the guide describes
what exists.

---

## 8. Open decisions

**All decided by the owner as recommended (December 2026).**

1. **How the sport is chosen.** Recommended: **the "Set up my league" form** (Actions > Run workflow, six boxes), which
   prunes, writes `league.yml`, commits and deploys in one run. Editing `sport:` by hand still works but keeps every
   sport. See 3.4.
2. **What a copy keeps.** Recommended: **the chosen sport, the core, all six looks, the league's three guides**
   (setup, data, entry, cut to its sport), `LICENSE`, and short league versions of `README.md` and `CLAUDE.md`. **Not:**
   the other sports, the stub, `tests/`, the landing page, the design-system page, the template's tools and specs, the
   Masters converter. See 3.2.
3. **Switching sport later.** Recommended: **re-run the form, allowed until the season's first game file** (restored
   from the copy's own first commit); after that, a new copy. Updating a copy from the template is not supported in
   stage 8. See 3.5.
4. **What the instructions site shows once setup is done.** Recommended: during steps 3 to 5 it moves to **`/setup/`
   (unlisted, `noindex`) with the progress box**, linked from the sample banner; once the first game is saved it is
   **left out of the league's site**. The guide stays in `docs/setup.md` and on the showcase at `/setup/`. See 4.3.
5. **Smaller ones, also recommended:**
   * the showcase is found by the repository's name in the workflow (2);
   * the instructions site uses the Classic look for every sport;
   * the first automatic run with Pages off ends green with a notice, not red;
   * the season name is a box on the form (renaming a folder on github.com means moving each file);
   * the template's checks run in the template and in forks, never in a copy.

---

## Risks

* **Untested GitHub steps.** The first-commit run, Pages switched off, the token's limits (1.5), `workflow_call` with
  a new commit, and the form itself come from GitHub's documentation. Work package 9 is the only proof; until then the
  guide may quote wrong words.
* **A pruned copy breaks in a way only a missing file shows.** The manifest test and the four-sport prune-and-build
  test cover it; any new file in the template must be classified before it merges.
* **No tests in a copy.** A league that edits code has nothing to catch a mistake beyond the data checks, the build and
  the link check. The league `README.md` says: change code in the template, not in a copy.
* **The workflow files are shared by all three states.** They cannot be pruned (1.5), so they carry template-only
  steps forever; each must be skipped cleanly when its files are gone. The workflow test checks every step's
  condition.
* **Switching sport depends on the copy's first commit.** A league that rewrites its history loses it; the form then
  says to start a new copy.
* **The repository name in the workflow.** Renaming or moving the template turns the showcase into the instructions
  site. A test pins the name to `landing.yml`'s "The code on GitHub" link so the two change together.
* **Public by necessity.** Free Pages needs a public repository; sheet photos committed to `data/` can be read by
  anyone, whatever `photos:` says. The guide says so at step 0 and step 5.
* **`auto` surprises.** The first team makes the empty real season replace the sample at once. The build line and the
  guide say so; `sample_data: true` holds the sample.
* **The guide goes stale.** GitHub renames buttons. With no screenshots a fix is a word change; the "guide stays true"
  tests cover our side only.
