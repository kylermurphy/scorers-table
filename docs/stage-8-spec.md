# Stage 8 spec: making it a template others can use

Status: **draft for the owner** (December 2026). Nothing in it is built. Section 7 lists the decisions, each with a
recommendation awaiting the owner's confirmation.

Read with `PLAN.md` (stage 8), `README.md` ("Publish it", "The showcase front page"), `league.yml`, `docs/data.md`
and `docs/entry.md`.

The goal, from `PLAN.md`: a league clicks **Use this template** on GitHub, and the copy works out of the box. It
shows the made-up sample season until the league adds its own. A written guide takes a non-developer from "Use this
template" to their first game on the site. No `/new-league` command.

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
* **Secrets: none needed.** The workflow's permissions are declared in the file, so the default token setting does
  not matter. Nothing to fix here.
* **Developer files come along.** `CLAUDE.md`, `PLAN.md`, `BRIEF.md`, `docs/stage-*`, `landing.yml` and
  `landing/` are harmless but confusing. The README opens with the template's status, not "setting up a league?".

**In short:** the template works for a developer who changes `league.yml`, runs `make_sample.py` and turns off
the tests. A non-developer gets either the scorers-table showcase or a red build. Sections 2 and 4 fix that in
code; section 3 is the guide.

---

## 2. The out-of-the-box behaviour

The target: **a copy with no edits at all publishes a working league site.** It shows the sample season with its
banner, and the header says the league has no name yet. Each later edit (name, sport, teams) moves it one step
toward the real league. No edit ever makes the build red unless the edit itself is wrong.

### 2.1 The landing page in a copy

There are three ways to keep the showcase on the template's own site and off in every copy:

| | How | For | Against |
|---|---|---|---|
| A | Keep `landing_page: true` shipped; the guide's step 1 turns it off (today) | No code | Every copy publishes the showcase until step 1, and the tests stay tied to the shipped value |
| B | Ship `landing_page: false` (left out). The template's own workflow turns the showcase on when `github.repository == 'kylermurphy/scorers-table'`, by passing `--showcase` to `build.py` and `SHOWCASE=1` to `build_preview.sh` | A copy is right with no step. No setting to forget. One line in the workflow shows how it works | The repository name is written in the workflow (renaming or moving the repository means editing one line). A contributor's fork builds as a league, which is fine for pull requests |
| C | Like B, but switched on by a repository variable (`vars.SHOWCASE`, set under Settings > Variables, which a copy does not inherit) | No name in the file | A setting the owner must remember, which is invisible in the files. Lose it and the showcase quietly becomes a league site |

**Recommended: B.** Details:

* `landing_page` stays a valid `league.yml` key, so `true` still works on a computer, but it is not shipped.
* `--showcase` means: `landing_page: true`, plus `sport_previews: true` unless `league.yml` lists sports.
* The README's "See it on your computer" commands gain `--showcase`.
* The landing page's `copy_note` and the build's note about it go away. A copy never sees the landing page, so
  they have nothing left to say.

### 2.2 The sample season gives way by itself

Today `sample_data` is a manual switch, shipped `true`. **Recommended:** a third value, **`auto`**, which becomes
the default. The template ships with the line left out.

* `auto` shows the sample season **while the current season's `teams.yml` lists no team**. It shows the real
  season from the first team on.
  * The first team is the earliest moment the league's own site has something true to say: standings with names,
    and team pages.
  * "Has games" would hide the schedule a league wants its players to see before the first game.
* The build says which it chose and why, for example: `Showing the made-up sample season until data/2026-27/teams.yml
  lists your teams (sample_data: auto).`
* `true` and `false` keep their meaning, for a league that wants to hold the sample up while it types in teams.

### 2.3 The sample season follows the sport

The committed `data/sample-*` are basketball's. **Recommended:** sample seasons record their sport. `make_sample.py`
writes `sport: basketball` on each sample season in `seasons.yml`. When the league's sport differs, `build.py`
writes that sport's sample into `.build-tmp/sample/`, from `sports/<id>/sample.py` with the fixed seed, and uses it
there.

* This is how `scripts/preview_root.py` already builds every `/<sport>/` demo, so it costs nothing new: about
  2 s a build.
* The build prints one note: `The sample season is made up for hockey on every build. data/sample-* is
  basketball's; delete those folders whenever you like.`
* So changing `sport:` on github.com just works, and no one needs `make_sample.py`.
* Rejected: removing the committed samples and always generating them. It churns the golden tests and the
  template's own `data/`, and gains a league nothing more.

### 2.4 What else a copy builds by default

| Setting | Template's own site | A copy, recommended |
|---|---|---|
| landing page | on (by B) | off |
| `sport_previews` | on (by B) | **off** (shipped `false`, so no 18 MB of other leagues). The guide says how to turn one on to look at another sport |
| `preview` (`/preview/`) | not built | on (the default, the league's own look with made-up games; built once the real season shows) |
| `sample_data` | n/a at the root | `auto` |
| `github:` (entry page saving) | n/a | **filled in by the workflow** from `GITHUB_REPOSITORY` and the default branch. `github: false` turns it off; writing it out still wins |
| `search_engines` | false | false |
| score sheets | letter | letter |
| nightly run | on | on |
| `name` | n/a | **`"[League name]"`** shipped: visible and honest, and listed by the build (2.5) |

### 2.5 First-run messages

The build gains a short **"Setting up"** list, printed before "Still to decide". It names only what still looks
like the template:

```
Setting up (docs/setup.md):
  - The league has no name yet (name in league.yml).
  - The time zone is UTC, the stand-in (timezone in league.yml).
  - The site shows the made-up sample season until data/2026-27/teams.yml lists your teams.
```

Under GitHub Actions the build also writes the run's **summary page** (`$GITHUB_STEP_SUMMARY`):

* the site's address;
* what it shows (sample or real, and which season);
* "Setting up" and "Still to decide", as lists;
* on failure, the problems as a table of file, place and message.

The summary page is the first thing a non-developer sees when they open a run, and it is far easier to read than
the log.

---

## 3. The setup guide

### 3.1 Audience and promise

The **setup person** from `BRIEF.md`: comfortable on GitHub's website, not a developer. The guide's promise:
**everything happens on github.com in a browser. Nothing to install, no command line.** A box at the end points
developers to the README's "Try it".

It is one file, **`docs/setup.md`**, rendered by GitHub. Links to it:

* the top of `README.md` (a first line: "Setting up your league? Start with the [setup guide](docs/setup.md).");
* the landing page (it replaces "Setup guide (short version)" in `landing.yml`; see 3.4);
* `league.yml`'s header comment;
* the build's "Setting up" list.

The README's "Publish it" shrinks to three lines pointing at the guide. `docs/data.md` and `docs/entry.md` stay
the references. The guide links into them and never repeats them.

Length: **about 10 to 12 printed pages.** It opens with a one-page checklist that a returning reader can follow
alone. Each step says what you will see when it worked.

### 3.2 Structure

0. **Before you start.** You need:
   * a GitHub account;
   * about an hour;
   * your teams, players and schedule in a spreadsheet.

   It costs nothing. The repository will be public, and what that means: anyone can read `data/`, including photos
   of sheets. Players are "First L." and why.
1. **Make your copy.** **Use this template > Create a new repository**: owner, name, **Public**, leave "Include
   all branches" off. The name becomes the address (`https://<owner>.github.io/<name>/`).
2. **Turn on the site.**
   * **Settings > Pages > Source: GitHub Actions.**
   * Then **Actions > Build and deploy > Run workflow**.
   * The first run, made by the copy itself, is red with the message from 4.1. That is expected; this step fixes it.
   * When it is green, open the address: the sample season with its banner.
3. **Your league's settings: `league.yml`, line by line.** First, how to edit a file on github.com: the pencil,
   then **Commit changes** on `main`, then wait for the green tick. Then each line:
   * `name`;
   * **`sport`**: pick once. Each sport's demo on the showcase site is linked here, and changing sport later means
     retyping game files;
   * `timezone`, with a short table of common names;
   * optional: `short_name`, `code`, `layout`, `colour` and `logo` (uploading a file), `tagline`, `contact`;
   * `time_format`, `search_engines`, `score_sheets` (letter or a4), `nightly_hour`.

   Every other key is "leave it" or a link to `docs/data.md`.
4. **Your season.**
   * `data/seasons.yml`: rename the shipped `2026-27`, or keep it, and set its label and venue.
   * `teams.yml` and `players.yml`: the shape, by copying the example line; "First L." only.
   * `schedule.csv` from a spreadsheet: which columns matter, which may stay empty, **File > Download > CSV**,
     then **Add file > Upload files**.
   * The moment `teams.yml` has a team, the site switches from the sample to your season.
5. **Rules the league decides.**
   * What "Still to decide" and `[placeholder]` mean, and where to read them (the run's summary page).
   * How to set one, with your sport's section of `docs/open-questions.md`.
   * You can open the season with all of them unset.
6. **Your first game.**
   * The entry page `/enter/`: unlisted, so bookmark it.
   * Adding the volunteer as a collaborator: **Settings > Collaborators > Add people**, with write access.
   * After that, `docs/entry.md` takes over.
7. **Printing score sheets.** Where they are (the Schedule page), when they appear (every deploy, game days from
   today on), and the paper setting.
8. **Your own address (optional).** **Settings > Pages > Custom domain**, the DNS records (a link to GitHub's
   page), **Enforce HTTPS**. No `CNAME` file and no edit to `_config.yml`.
9. **Things you can turn off:**
   * `preview`;
   * `sport_previews` (and how to turn one on to look at another sport);
   * `entry_page`;
   * `score_sheets`;
   * `photos` (stays off: why).
10. **Every new season.** The three steps from `docs/data.md`, done on github.com. When to delete the sample
    folders.
11. **When something goes wrong.** A table: the exact message you see, where you see it, what to do (3.3).
12. **What else is in the repository.** Files you never touch (`scripts/`, `sports/`, `tests/`, `CLAUDE.md`,
    `PLAN.md`, `landing/`...). `LICENSE` stays. The footer credit.

**Screenshots: none at first.** GitHub's screens change often, and an outdated screenshot misleads more than
words. Every click is written as the exact button text in bold, with the path (**Settings > Pages > Source**). Work
package 7 decides whether one or two places still need a picture.

### 3.3 Troubleshooting entries (the messages people will see)

Each entry quotes the message exactly. A test (section 5) checks the quote still appears in the code.

| Where | Message (start) | What to do |
|---|---|---|
| Actions, first run | the new check from 4.1: `GitHub Pages is not switched on for this repository` | Step 2 |
| Actions | `<file>: <path>: <message>` lines | How to read them: `docs/data.md`, "Reading an error message" |
| Actions | `league.yml: timezone: ...` / `... is not a known key here. Did you mean ...?` | The line in `league.yml` |
| Actions, deploy | `Branch "x" is not allowed to deploy to github-pages due to environment protection rules` | Pushed to a branch other than `main` |
| Site | Still the sample after adding teams | `sample_data: true` is written out; take the line out |
| Site | `[placeholder]` | Section 5 of the guide |
| Site | 404 at `/<name>/` | Pages source not set, or the run is still going |
| Entry page | No "Save to GitHub" | `github: false`, or a private repository |
| Actions | No nightly runs since spring | **Actions > Build and deploy > Enable workflow** |
| Site | Old "next game" after a quiet week | The same |

### 3.4 The landing page link

In `landing.yml`, "Setup guide (short version)" becomes **"Setup guide"**, pointing at
`https://github.com/kylermurphy/scorers-table/blob/main/docs/setup.md`, with the note "From 'Use this template'
to your first game, on github.com". The two `test_jekyll.py` assertions that name `#publish-it` follow.

---

## 4. Small code changes the guide needs

Each change is small and keeps the "off means unchanged" golden test true for the league's own pages, unless noted.

1. **Showcase by repository (2.1 B).**
   * `build.py --showcase`.
   * `SHOWCASE=1` read by `build_preview.sh`.
   * One `env:` line in the workflow: `SHOWCASE: ${{ github.repository == 'kylermurphy/scorers-table' }}`.
   * `league.yml` stops shipping `landing_page`, ships `sport_previews: false`, and gets a clearer header comment.
   * The template's own deploy must look exactly as it does today, which the landing tests check.
2. **`sample_data: auto`** as the default (2.2), with its line in the build output.
3. **Sample follows the sport** (2.3): `sport:` on sample seasons, and generated samples in `.build-tmp/sample/`.
4. **`github:` filled in by the workflow.** `build.py --github-repo owner/name@branch`, passed from
   `GITHUB_REPOSITORY` and `github.event.repository.default_branch`. Used only when `league.yml` has no `github:`
   line. `github: false` is new and means none.
5. **A Pages check before "Set up Pages".** A tiny script (`scripts/pages_check.py`, using the job's token with
   `pages: read`) asks GitHub whether Pages is on. If it is not, the run stops with one plain annotation: `GitHub
   Pages is not switched on for this repository. Settings > Pages > Source: GitHub Actions, then Actions > Build
   and deploy > Run workflow (docs/setup.md, step 2).` On a nightly run it stops quietly (green, with a notice), so
   a forgotten copy does not send an email every night.
6. **Copies skip the template's own checks.**
   * The steps "Run the JavaScript tests", "Run tests", "Check colour contrast", "Check the CSS fallbacks", the
     Chromium install, the sideways-scroll check and the entry-page check run only when
     `SHOWCASE == 'true' || vars.FULL_CHECKS == 'true'` (a league that changes code sets the variable).
   * A copy still checks its data, builds, makes the sheets, builds `/preview/`, checks links and deploys.
   * A deploy then takes a few minutes instead of about ten. The code did not change, so a test in a copy can only
     fail for the wrong reason (1.2).
7. **The test suite stops reading the root's `league.yml` and `data/`** (for the template itself and for
   `FULL_CHECKS`).
   * Tests that check *what the template ships* get a `@pytest.mark.shipped` marker and run only when the root's
     `league.yml` is the template's (compared by hash).
   * Every other test builds from a temporary root, as most already do.
   * This is the largest package: about 125 tests across 14 files.
8. **The "Setting up" list and the run's summary page** (2.5).
9. **README and docs.**
   * The README gets a first line pointing at the guide, a three-line "Publish it", and "The showcase front page"
     says how B works.
   * `docs/data.md` covers `auto`, the generated sample and `github:` auto.
   * `docs/entry.md` drops "needs `github:`".
   * `CLAUDE.md` and `PLAN.md` get their stage notes.

**Not recommended: a `new_season.py` helper or a "set up my league" workflow.** A season needs one folder with
one file, which the guide shows on github.com (1.3). A script helps only people with a computer and Python, and
they have `docs/data.md`. A workflow that commits files needs write permission and gives a new way to fail. Revisit
if work package 7 shows people stuck there.

---

## 5. Tests

* **`tests/test_template_copy.py` ("Use this template", simulated).**
  * Copy the tracked files (`git ls-files`, or `git archive HEAD`) to a temporary folder with no git history.
  * With no edits: `build.py` exits 0, the site shows the sample season, there is no landing page, the "Setting up"
    list has its three lines, and `make_sheets.py` makes the sheets.
  * Then make only the guide's step 3 edits (`name`, `sport`, `timezone`) for **each of the four sports**: exit 0,
    and the sample is that sport's.
  * Then add one team: the real season shows.
  * Jekyll with base path `/league` plus `check_links.sh` for basketball only, to keep the time to about 30 s.
* **Workflow.** Parse `build.yml`:
  * the showcase expression names the template repository;
  * every template-only step carries the `SHOWCASE || FULL_CHECKS` condition;
  * the Pages check comes before "Set up Pages".
* **`pages_check.py`.** Its decisions for "on", "off", "off at night" and "API error". An API error lets the run
  continue, so "Set up Pages" reports it as today.
* **`github:` auto.** From the flag, overridden by the line, off with `false`, and absent in demos (they stay Copy
  and Download).
* **`sample_data: auto`.** No teams: sample. One team: real. `true` and `false` unchanged. The message text.
* **The guide stays true.**
  * Every message quoted in its troubleshooting table appears in the code.
  * Every `league.yml` key it names exists in `LEAGUE_KEYS`.
  * Every relative link resolves.
* **The showcase is unchanged.** The existing landing tests run with `--showcase`. The "off means unchanged" hash
  test still passes for a league build.
* **The template repository runs the copy test on every pull request** (it is in pytest, so this is automatic).
  The owner's one real "Use this template" in work package 7 covers what a test cannot click.

---

## 6. Work packages

| # | What | Model | Needs |
|---|---|---|---|
| 1 | Showcase by repository (4.1) and copies' defaults (2.4) | Sonnet | Decision 1 |
| 2 | `sample_data: auto` and the sample following the sport (4.2, 4.3) | Sonnet | Decisions 2, 3 |
| 3 | Copies' workflow: the Pages check, gated template checks, `github:` auto, "Setting up" and the summary page (4.4 to 4.6, 4.8) | Sonnet | 1 |
| 4 | The test suite off the root's data (4.7), and `test_template_copy.py` | Sonnet | 1, 2 |
| 5 | `docs/setup.md`, the README, `landing.yml`, `docs/data.md`, `docs/entry.md` (4.9) | Sonnet writes | 1 to 3 |
| 6 | Review of the guide against the code and for plain words | Opus | 5 |
| 7 | **Walk-through.** A fresh agent gets only `docs/setup.md` and a template copy in a scratch folder, plays the setup person (a curling club), and reports every place it had to guess. The GitHub-only steps it cannot click it lists as "to check by hand". Then **the owner** does one real "Use this template" into a throwaway public repository, follows the guide's steps 1 to 4 and 6, and notes anything that differed. The 1.1 "not tried" items are confirmed there | fresh agent, then the owner | 5, 6 |
| 8 | Mark `kylermurphy/scorers-table` as a template (Settings > General), once 7 passes | the owner | 7 |

Packages 1 to 4 can be one branch in that order. Package 5 starts once 1 to 3 are merged, so the guide describes
what exists.

---

## 7. Open decisions for the owner

Each is **recommended, awaiting owner confirmation**.

1. **How the landing page stays off in copies.** Recommended: **B**, the template's workflow turns the showcase on
   by the repository's name; copies ship without `landing_page`. (A: keep the manual step 1. C: a repository
   variable.) See 2.1.
2. **Sample season behaviour.** Recommended:
   * **`sample_data: auto` as the default:** the sample until the current season lists a team;
   * the sample made up for the league's sport on every build when the committed one is another sport's.

   See 2.2 and 2.3.
3. **A season helper script.** Recommended: **none**. The guide does it on github.com; revisit after the
   walk-through.
4. **Guide format and screenshots.** Recommended: **one Markdown file, `docs/setup.md`, about 10 to 12 pages, no
   screenshots at first**, every click written as its exact button text. A page on the showcase site is not needed.
5. **When to mark the repository as a template.** Recommended: **after work package 7 passes**, not now. Today a
   copy cannot deploy (1.2), and the button would invite leagues into that.
6. **Licence notes for leagues.** Recommended: the guide says, in three sentences:
   * the code is MIT, so keep `LICENSE`;
   * the fonts are under the OFL, with their licences in `assets/fonts/licenses/`;
   * the league's data is the league's own.

   The "Made with scorers-table" footer credit stays, with no setting to remove it. MIT does not require it, and a
   league that wants it gone can edit one line, which the guide does not mention. No change to the licence itself.
7. **Demo previews in a copy.** Recommended: **off** (`sport_previews: false` shipped). The template's own site
   still has them through decision 1. `/preview/` stays on.
8. **Smaller ones, also recommended:**
   * ship `name: "[League name]"`;
   * fill in `github:` from the workflow;
   * copies skip the template's own tests unless the `FULL_CHECKS` variable is set;
   * a nightly run with Pages off stops green with a notice, not red.

---

## Risks

* **Untested GitHub steps.** The first-commit run, the Pages error text, and the environment rule on a template
  copy come from documentation, not a real copy. Work package 7's real copy is the only proof. Until then the
  guide's step 2 and its troubleshooting table may quote the wrong words.
* **Skipping tests in copies hides a real bug.** A league that edits code without `FULL_CHECKS` could break its
  site with no test failing. The build, the data checks and the link check still run, and the guide says to set
  the variable before changing anything outside `league.yml` and `data/`.
* **The repository name in the workflow.** If the template is renamed or moved to an organisation, the showcase
  turns into a league site. A test pins the expression to the name in `landing.yml`'s "The code on GitHub" link,
  so the two change together.
* **Public by necessity.** Free Pages needs a public repository. A league that commits sheet photos publishes
  them, whatever `photos:` says. The guide says it at step 0 and step 6. Turning that into a build warning is
  worth considering ("photos in `data/` of a public repository can be read by anyone").
* **`auto` surprises.** A league adding teams one evening sees its empty real season replace the sample at once.
  The build line and the guide say so, and `sample_data: true` holds the sample.
* **The guide goes stale.** GitHub renames buttons. With no screenshots, a fix is a word change. The "guide stays
  true" tests cover our side, not GitHub's.
* **Test refactor size (package 4).** About 125 tests change. Keep the golden outputs byte-identical, and review
  that the marker did not quietly turn tests off on the template itself.
