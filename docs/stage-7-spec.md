# Stage 7 spec: the entry page for each sport

Status: **approved by the owner** (December 2026): every decision in section 10 as recommended. Package 1 (the shared
core) is built; the rest is not yet. Read with `PLAN.md` (stage 7), `BRIEF.md` ("Who it's for", "What carries
over"), `docs/stage-4-spec.md` (the sport interface), `docs/data.md` (game files, `drafts/`, `sheets/`) and each
`sports/<id>/README.md` (the boxes).

Already decided by the owner: **stage 7 defines a sheet spec per sport** (which boxes exist, in what order and
grouping, with their labels and sizes, as data), and the entry page draws its sheet from that spec. **Printable PDF
score sheets are a separate small stage right after this one**, reading the same spec, so the paper and the screen
match box for box. This stage designs the spec so the PDF stage can use it, but builds no PDF.

What the Masters site taught us (`tb-masters-basketball/website`, read-only reference):

* **What went well.** One spec drives the paper, the rules and the page (`scoresheet.py --spec`). The page's model is
  the game file itself, exactly as it will be saved, so there is no second format to drift. Checks run on every key
  press through a JavaScript copy of the rules, tested in Node against the Python fixtures. Unsaved work survives a
  reload (`localStorage`). Saving is a prefilled "new file" link on github.com, with Copy and Download beside it, and
  no token anywhere. A free prompt, copied from the page, lets any chat assistant turn a photo into a game file that
  the page then matches to `players.yml`. A photo opened beside the boxes stays in the browser.
* **What hurt.** The league kept score on its *own* paper sheet, not the template's, so a second page and a
  translation layer were needed (`/enter/paper/`). Long files do not fit in a link, so Copy and paste into GitHub's
  editor is the everyday path for big games. One hand-written page script grew to 1,900 lines for one sport; four
  sports need a shared engine instead.

---

## 1. Scope

**Stage 7 is:**

1. **A sheet spec per sport**, `sports/<id>/sheet.yml`: the boxes of that sport's score sheet as data, mapped one to
   one onto the game file's paths (section 2).
2. **The JavaScript copy of the rules**: one shared core (YAML reading, problems, the checks the core makes on every
   game file) plus `sports/<id>/rules.js` per sport, each tested in Node against the sport's existing shared fixtures
   (section 3).
3. **The entry page** at `/enter/`: unlisted and noindex, drawn from the spec, checking as you type, every problem
   shown on its box, drafts with review flags, opening an existing draft or game file to edit (section 4).
4. **Paste from a chat**: a free prompt per sport and an importer that matches names to `players.yml` (section 5).
5. **Save to GitHub** from the browser without sending the data anywhere but github.com (section 6).
6. The new design-system parts the page needs, tests and CI, docs for the volunteer.

**Stage 7 is not:**

* **Printable PDF sheets**: the next stage, reading `sheet.yml` (section 2.6 says what it needs).
* **Reading photos by machine** (Masters' `/record-game` helper). The page shows a photo beside the boxes for the
  volunteer's own eyes; the chat prompt is the only "photo reading".
* **Desktop layouts** (stage 9). The page must work on a desktop browser, but it is designed and checked at 360 and
  390 px only.
* **A second paper form per sport** (Masters' `/enter/paper/`, for a league that keeps a different paper sheet). The
  design leaves room for it (section 2.7); it is not built.
* **Editing anything but game files**: teams, players and the schedule are still edited by hand on GitHub.

---

## 2. The sheet spec

### 2.1 What it is and where it lives

`sports/<id>/sheet.yml`, beside `sport.yml` and `rules.py`. A sixth file in the sport folder, required for every
sport, including the `stub` (the core's test sport gets a tiny one, so the page shell can be built and tested before
any real sport is ported).

The spec describes **the paper**: what is printed is the same for every game of a season, so the spec has no
conditions on the game (regular or playoff, overtime or not). It may depend on the **league's options**, because
those decide what is printed: curling's number of end boxes (`rules.ends`), slo-pitch's batting columns
(`rules.batting`), hockey's shots column (`rules.goalie_shots`), basketball's foul boxes (`rules.foul_limit`).

The spec says nothing about whether a value is right. That stays in `rules.py` (Python first) and `rules.js`. The
spec only says which boxes exist, how they are grouped, what they are called, what kind of value each holds and how
big it is.

### 2.2 The format

A spec is a list of **sections** in reading order (the order on paper, which is also the order of the keys in a saved
game file). Each section is one of six **kinds**, and each box has one of twelve **inputs**. Both lists are closed,
like `present`'s blocks: a sport that needs something new adds it to the core (schema, page code, PDF later), not a
one-off.

| Kind | What it is | Path it writes | Example |
|---|---|---|---|
| `field` | one box | `<path>` | curling's hammer (`hammer`) |
| `record` | named boxes, once per side | `<path>.{side}.<key>` | basketball's score boxes (`boxes.home.q1`), slo-pitch R H E (`totals.away.h`) |
| `boxes` | a numbered run of boxes, once per side | `<path>.{side}.{n}` | curling ends (`ends.home.3`), slo-pitch innings, hockey periods |
| `rows` | a table, once per side: one row per player | `<path>.{side}.{row}.<key>` | basketball players, hockey roster, curling lineups, slo-pitch batting |
| `log` | a table of entries for both teams, in the order written | `<path>.{n}.<key>` | hockey goals and penalties, basketball Notes |
| `running` | a grid of numbered boxes (1 to N), each holding a value | `<path>.{side}.<number>` | basketball's running score (`running.away.27: 7`) |

| Input | Holds | On a phone |
|---|---|---|
| `count` | a whole number from 0 (`allow: [X]` adds "not played") | number keyboard |
| `int` | a whole number in a range (`min`, `max`) | number keyboard |
| `jersey` | 0 to 99, or `"00"` (written in quotes) | number keyboard |
| (any of the three above) | `words: {bench: Bench}` adds words the box also holds | a button per word beside the box (a number keyboard cannot type them) |
| `player` | a `players.yml` id, chosen from the side's players ("#7 Ann B."); `write_in: name` allows a name not yet in `players.yml` (drafts only, as today) | a list, then a text box for "Someone else" |
| `side` | `home` or `away`, shown as the two team names | two buttons |
| `choice` | one of `values` (`labels:`, one per value, names them: `[true, false]` as Scored and Missed) | buttons (up to 4) or a list |
| `tick` | `true` / `false` | a 44 px check box |
| `tally` | a count shown as N boxes to slash (fouls, T) | N buttons; the count is how many are slashed |
| `marks` | a string of symbols, one per circle (`MXM`) | N circle buttons; each tap cycles empty, made, missed |
| `time` | `m:ss`, always written in quotes | number keyboard, the colon added by the page |
| `text` | free text, up to `max` characters | text keyboard |
| `numbers` | a short list of jerseys (hockey's assists) | up to `count` jersey boxes |

Every section and box may also carry:

* `label` (shown on the box and read out by screen readers), `short` (a column heading), `help` (one line under the
  section, the same words as the README's "What goes in it");
* `size`: how many characters the box holds (`2` for a jersey, `3` for a total, `14` for a name), used by the page for
  widths and by the PDF for box sizes;
* a **count** for `boxes`, `rows`, `log`, `tally`, `marks`, `numbers`: a number, or `{option: <name>}` to take it from
  the league's options (`count: {option: ends}`);
* `when: {<option>: [values]}`: the box or section exists only while the league's option is one of those values
  (the same syntax `sport.yml` already uses for stats and boards);
* `omit: <value>`: leave the key out of the saved file when it holds this value (basketball's README says "leave it
  out for 0" for fouls and T, "leave it out for none" for free throws);
* `print: {...}`: reserved for the PDF stage (section 2.6). The page ignores it; the schema only checks it is a
  mapping.

Top-level keys: `form` (`{code, title}`: the form's name, printed later and shown on the page), `blocks` (the
top-level keys of `sheet:`, in order: the schema checks that the sections cover exactly these), `sections`.

### 2.3 An example: basketball

```yaml
# sports/basketball/sheet.yml: the basketball score sheet, box by box (the README's "The boxes", as data)
form: {code: ST-BB1, title: Basketball score sheet}
blocks: [players, running, lines, boxes, notes]
sections:
  - {id: players, kind: rows, path: players, label: Players, count: 15, style: flow,
     help: "Every player on the sheet, top to bottom. Tick Here for those who played.",
     columns:
       - {key: num, input: jersey, label: "#", size: 2}
       - {key: player, input: player, write_in: name, label: Player, size: 14}
       - {key: here, input: tick, label: Here}
       - {key: ft, input: marks, label: Free throws, count: 20, symbols: {M: made, X: missed}, omit: ""}
       - {key: fouls, input: tally, label: Fouls, count: {option: foul_limit}, omit: 0}
       - {key: tech, input: tally, label: T, count: 2, omit: 0}]}
  - {id: running, kind: running, path: running, label: Running score, to: 250, value: {input: jersey},
     help: "Each box is the team's new total; write the scorer's jersey number in it.",
     markers: {path: lines, label: End of quarter, count: 4, labels: [Q1, Q2, Q3, Q4]}}
  - {id: boxes, kind: record, path: boxes, label: Score boxes,
     fields:
       - {key: q1, input: count, label: Q1, size: 3}
       - {key: q2, input: count, label: Q2, size: 3}
       - {key: q3, input: count, label: Q3, size: 3}
       - {key: q4, input: count, label: Q4, size: 3}
       - {key: ot, input: count, label: OT, size: 3, when: {overtime: [overtime]}}
       - {key: final, input: count, label: Final, size: 3}]}
  - {id: notes, kind: log, path: notes, label: Notes, count: 20,
     columns:
       - {key: side, input: side, label: Team}
       - {key: num, input: jersey, label: "#", size: 2}
       - {key: q, input: choice, values: [1, 2, 3, 4, OT], label: Q}
       - {key: kind, input: choice, values: [flagrant, note], label: Kind}
       - {key: text, input: text, label: Note, max: 80}]}
```

The `markers` on the running score are the end-of-quarter lines drawn under a total on paper: on the page you tap
"End of Q1" under a box, and it writes `lines.home.0`. One section may write two paths when the paper does.

The other three sports fit the same kinds without new ones: curling is `field` (hammer) + `boxes` (ends, `count:
{option: ends}`, `allow: [X]`) + `boxes` (extra ends) + `record` (final, concession, time called) + `rows` (lineups,
`when: {lineups: [recorded]}`); hockey is `rows` (roster) + `log` (goals, with `numbers` for assists) + `log`
(penalties) + `rows` (goalies, shots `when: {goalie_shots: [recorded]}`) + `log` (shootout) + `record` (score);
slo-pitch is `boxes` (runs per inning, `allow: [X]`) + `record` (R H E, with `when` on H and E) + `rows` (batting,
columns `when: {batting: [...]}`) + `field` (`bats_first`). Each sport package confirms this against its README; a
genuine gap goes to Opus as a core change.

### 2.4 How it maps onto the game file

* **A box's path is exactly the path the rules use in problems**, relative to `sheet` (the core adds `sheet.`): sides
  are `home` and `away`, rows and entries count from 0, a `running` box is its total (`running.away.27`). So a problem
  from `rules.js` names a box the page has drawn.
* **The page's model is the game file.** Typing in a box writes that path in the file being edited; loading a file
  fills the boxes from its paths. There is no second format.
* **Saving writes keys in spec order** with the style the README examples use (one flow line per row, `style: flow`),
  times and `"00"` in quotes, and `omit` values left out. A file saved by the page reads like the README's example,
  and saving an unchanged file changes nothing.
* **Locating a problem.** The page finds the most specific thing a path names: the box (`players.home.3.ft`), else a
  circle inside it (`players.home.3.ft.20` marks the box), else the row (`players.home.3`), else the side of a section
  (`players.home`), else the section (`players`), else the sheet (`""`, shown at the top). Paths into the envelope
  (`checked_by`, `review.0.at`) go to the save panel; a path that names no box at all (an unknown key such as
  `players.zzz`, possible only in a pasted or hand-made file) goes to an "Other problems" list at the top, with the
  path shown.
* **Sides on screen follow `league.json` `sides_order`**, so slo-pitch shows the visitors first; the file keeps
  `home` and `away`.

### 2.5 How the spec is kept true to the rules (tests)

Four tests, all from data already in the repository, so no sport can have a box the rules ignore or a box the rules
read that the page cannot draw:

1. **Schema** (pytest, the contract test): `scripts/core/sheet_spec.py` checks every `sports/*/sheet.yml` the way
   `sports.py` checks `sport.yml`, each problem naming its path in `sheet.yml` (an unknown kind or input, a `{option:
   x}` or `when` naming an option `sport.yml` does not have, `blocks` not covered exactly by the sections, two boxes
   with the same path).
2. **Every box the rules accept is drawn** (pytest): for every fixture of the sport, every leaf path in its `sheet:`
   that the expected problems do not mark with an error (an "accepted" box) must match a box of the spec resolved for
   that fixture's options. A box the rules read but the spec forgot fails here.
3. **Every box the page draws is accepted somewhere** (pytest): every box of the resolved spec (under the default
   options and every `when` variant) must be an accepted box in at least one fixture. A box the page draws but the
   rules would reject as unknown, or that no fixture fills, fails here; the fix is a fixture case or a spec change.
   (Unknown keys always come with an error at their own path, so they never count as accepted. This works across the
   four sports' different wordings, so no message text is matched.)
4. **Every problem lands on the page** (Node): every `at` in every `expected.json` must locate (2.4) to a box, row,
   side or section, never to "Other problems", except the cases written to test an unknown key or side (listed in the
   test, one line each).

Plus a **round trip** (Node): for every fixture without errors, loading its sheet into the page model and saving it
gives back the same data.

### 2.6 What the PDF stage will need from it

The PDF stage reads the same `sheet.yml` through the same Python resolver (`resolve(spec, options) -> concrete
sheet`, written in this stage for the page). What it needs, and where it comes from:

| Needs | From |
|---|---|
| Every box, its label, its order and its group | the sections (already there) |
| How many rows, circles, foul boxes, end and inning boxes to print for this league | counts resolved from the league's options (already there) |
| Box widths | `size` in characters (already there); the PDF turns them into millimetres with the form's font |
| How many rows to *print* when the file allows more (15 roster rows on paper, a running score of 1-100 on page 1 and the rest on page 2, 4 lines of Notes) | `print: {rows: 15}`, `print: {pages: [100, 150]}`: reserved now, defined by the PDF stage |
| Where a section sits on the page (left or right column, full width, page 2) and paper sizes | `print: {area: left}` and a top-level `print:` block: defined by the PDF stage |
| The how-to text on the sheet | `help` (already there) |
| A form code and version, so a game file or photo can say which paper it came from | `form.code` (already there) |
| Box positions for any later photo reading (Masters' `--geometry`) | written by the PDF generator, not the spec |

Rule for the PDF stage: **every box the page draws is printed, and every printed box is on the page**; page-only
helpers (the side switch, "Someone else") are not boxes.

### 2.7 Room for a second form, later

Masters' league keeps a different paper sheet (points per period per player, no running score). If a template league
does too, a later stage can add `sports/<id>/forms/<code>.yml` (another spec) with a small translator to the game
file, as Masters' `paper-entry.js` does. Nothing in this stage stops that; nothing builds it.

---

## 3. The JavaScript rules

### 3.1 Architecture

```
assets/js/entry/core.js        the shared core (window.ST.core; also module.exports for Node)
assets/js/entry/page.js        the page: draws the spec, edits the file, problems, save, paste, photo
assets/js/entry/import.js      the paste importer: pulls YAML out of a chat answer, matches names
assets/js/lib/js-yaml.min.js   vendored, with its licence (MIT), pinned version
sports/<id>/rules.js           one sport's check, read and readable (window.ST.sports[id]; module.exports)
```

* **No framework, no build step, no bundler.** Plain scripts with a small wrapper that works both in a browser
  (`<script>`) and in Node (`require`), as Masters does. Written in plain modern JavaScript that every current phone
  browser runs.
* **`core.js`** holds what every sport needs and no sport may change:
  * **The site's YAML reader in JavaScript.** Python reads every data file with `StrictLoader`: only `true`/`false`
    are booleans, `007` and `00` stay text, `12:34` stays text, dates stay text, a key written twice is an error.
    js-yaml's default schema differs on several (it reads `00` as 0 and `2026-11-05` as a date), so the core builds a
    strict schema that matches `StrictLoader`. **Key order:** Python keeps a mapping's keys in the order written; a
    JavaScript object puts number-like keys (`27`) first in numeric order. Where a rule's problem order depends on
    the written order, `rules.js` must see it, so the core reader also keeps each mapping's written key order.
    Shared YAML fixtures (`tests/fixtures/yaml/`, a snippet and what Python reads, rewritten with
    `UPDATE_FIXTURES=1`) prove both readers agree on every trap.
  * **Problems**: `join_path`, the problem shape `{level, at, message}`, `sort_problems` and a `py_repr` that prints
    values exactly as Python's `repr` does in a message (`'abc'`, `None`, `True`, `[1, 2]`).
  * **The core's own checks on a game file**: the envelope (`game_id` against the file name and the schedule,
    `status` against the folder, `home` and `away` against the schedule, `checked_by` in a final file, `review` left
    in a final file, `forfeit` with or without a `sheet`) and the standings check on a finished score (a tied playoff
    game; a tie where `standings.ties` is false), which today live in `scripts/core/loader.py` and
    `scripts/core/standings.py`.
  * **The context** a sport's rules receive, the same shape as Python's `SportContext` (sport, options, teams,
    players, sides, game_type, folder), and `dump` (the file writer of 2.4).
* **`rules.js` per sport** ports `check`, `read` and `readable` line for line from `rules.py`: same order of checks,
  same messages, same paths, same numbers. `present` and `derive` are not ported (only the site's pages use them).
  `read` is ported so the page can show "what the site will show" (section 4.4) from the same arithmetic.
* **`readable` moves into the sport interface** (a small Python change first). Today each fixture test has its own
  `readable` ("may `read` be called on this draft?"), and they differ by sport (basketball: no block left out; the
  other three: only player ids missing). It becomes an optional fifth function in `rules.py` (core default: no
  errors), so the Python tests, the JavaScript tests and the page share one answer.

### 3.2 Python first, always

The rules stay in one place: `rules.py`. The port follows it and never leads:

* A difference found while porting is settled by the Python and its fixtures. If the Python is wrong, it is fixed
  first, in its own commit, with its fixtures rewritten (`UPDATE_FIXTURES=1 ...`) and the diff read; then the port
  follows. Opus reviews every such Python change.
* After this stage, **changing a rule means changing `rules.py`, rewriting the fixtures, then changing `rules.js`**
  until the Node tests pass. CLAUDE.md and `docs/sports.md` say so.
* A fixture may carry `python_only: true` in its `fixture:` block for a case only Python can meet (none today: the
  strict reader keeps unquoted times as text in both). The Node runner skips those and lists them.

### 3.3 How the shared fixtures run in Node

* **One generic runner**, `tests/js/sport_fixtures.test.mjs`: for every `sports/<id>/` that has a `rules.js` and
  `fixtures/`, it reads `context.yml` and builds the context exactly as the Python runner does (option defaults from
  `sport.yml`, then `context.yml`, then the case's own `options`), runs `check` on each case and compares the
  problems (level, path, message, in order) with `expected.json`; then, when `readable` says so, compares `read` with
  `reading`. 480 cases today (basketball 89, curling 97, hockey 183, slo-pitch 111). No per-sport test file is
  needed; a new sport is found by itself.
* `tests/js/core.test.mjs`: the YAML fixtures, the envelope and standings fixtures (new: `tests/fixtures/envelope/`,
  run by a Python test against the loader too, so the core's checks have shared fixtures like the sports'), `dump`
  round trips, `py_repr`.
* `tests/js/sheet.test.mjs`: tests 4 and the round trip of 2.5, and the importer's paste fixtures (section 5).
* Run with `node --test "tests/js/*.test.mjs"` (Node's own test runner, no packages to install).

---

## 4. The entry page

### 4.1 Address and who sees it

* **`/enter/`**, at the league's root. Unlisted: no link in the navigation or footer, the volunteer bookmarks it.
  **Always `noindex`**, whatever `search_engines` says. Built for every league by default; `entry_page: false` in
  `league.yml` leaves it out (decision 3).
* The one page that needs JavaScript. With it off, the page says so and links the sport's README and `docs/data.md`
  on GitHub for typing a file by hand.
* It loads only its own scripts and data from the site itself: no fonts, scripts or styles from anywhere else, no
  analytics. A Content-Security-Policy tag on this page allows connections only to the site, `api.github.com` and
  `raw.githubusercontent.com` (section 4.3), so a pasted file can never make the page load anything.
* In **landing-page mode** (the template's own showcase) `/enter/` is a league page: added to `LEAGUE_PAGES`, left out
  of the root like the others. In each **sport demo** it is built at `/<sport>/enter/` as a "try it" page with the
  demo's made-up season, saving by Copy and Download only (decision 4).

### 4.2 What the build writes for it

`scripts/build.py` writes `enter/data/` (generated, git-ignored, never edited) for the **active season** (the sample
season while `sample_data: true`, so a new league can try the page at once; the page says which season and that a
sample season's files go in its own folder):

| File | What |
|---|---|
| `season.json` | season id and whether it is the sample; the sport's words; the league's resolved options and `standings.ties`; `sides_order`; teams (id, name, code); players (id, "First L." name, team, number, sub, position); the schedule rows (game id, date, time, surface, home, away, game type, status); which game ids have a file in `games/` and in `drafts/` (with each draft's flag count); `github` (`repo`, `branch`) from `league.yml`, if set |
| `sheet.json` | the sport's `sheet.yml` resolved for this season's options (counts filled in, `when` applied) |
| `sport.json` | the parts of `sport.yml` the rules read |
| `rules.js` | a copy of `sports/<id>/rules.js` |
| `prompt.txt` | the sport's chat prompt (section 5) |
| `files/games/<game_id>.yml` | (added in the final review) a public copy of every finished game file (without `scorekeeper` and `checked_by`; `season.json` `stripped` says which were left out, and the page asks for them again), so `?game=` opens one without GitHub; in a sport demo also `files/drafts/`, so its drafts open from the list. A real league's drafts are not copied: the page reads them from GitHub or says to download one |

Nothing in it is new to the public: the same names and numbers are on the site's pages already.

### 4.3 Opening a game

The start screen offers, top to bottom:

1. **Unsaved work on this device** (if any), with when it was last edited, Open and Discard.
2. **Drafts to finish**, with each draft's number of flags.
3. **A game from the schedule**: played games with no file yet, newest first; opens an empty sheet with the envelope
   (`game_id`, `home`, `away`) filled from the schedule. A game not on the schedule cannot be entered: the page says
   to add it to `schedule.csv` first.
4. **Open a file**: choose or drop a `.yml`, or **paste** a game file or a whole chat answer (section 5).
5. **Copy the chat prompt** (section 5).

`/enter/?game=<game_id>` opens a game directly (a link in a draft's commit message or the docs can use it).

The list of games and drafts comes from `season.json` (as of the last build). If the repository is public and
`github` is set, the page also asks GitHub's API for the current list of files and reads a draft from
`raw.githubusercontent.com`, so a draft saved a minute ago is there; if GitHub does not answer (private repository,
offline, rate limit), it says "as of the last build" and carries on.

### 4.4 The sheet on a phone (360 px)

* **One section per card**, in the spec's order, each with its `label` and `help`. A section drawn once per side
  shows **one side at a time** with a two-button switch at its top (the team names, in `sides_order`, each with its
  number of problems), so nothing is squeezed to half of 360 px.
* **`rows` and `log` tables** scroll sideways inside their own box with the first column (the jersey and player)
  fixed, as every wide table on the site does; the page itself never scrolls sideways. A `log` adds rows with an
  "Add a goal" button (the label from the spec) and removes one with a button on the row.
* **The running score** (basketball) is a grid of numbered boxes that wraps at the screen's width (five across at
  360 px), shown in blocks of 50 with "Show 51-100"; the quarter markers sit under a box.
* **Boxes are big**: at least 44 px tall and wide, 16 px text or larger (so phones do not zoom in), number keyboards
  (`inputmode="numeric"`) for counts, jerseys and times, "Next" on the keyboard moves to the next box in paper order.
  Circles and tally boxes are buttons that toggle on a tap. A time box adds the colon (`412` becomes `4:12`).
* **A bar fixed at the bottom** shows the box in focus ("Bravo · row 3 · Free throws"), its problems, a **Flag**
  button, the number of errors and warnings in the whole file (a button that jumps to the next one) and **Save**.
* **What the site will show**: once the file reads (`readable`), a panel under the sheet shows the final score, the
  line score and each player's numbers worked out by `read` (points per player for basketball, goals and assists
  for hockey), so the volunteer can check them against the paper. It reuses the site's line score and stat table
  styles.
* **The photo beside the boxes**: "Open the photo" shows a photo of the sheet from the phone in a panel that can be
  zoomed, moved and turned, and stays open while typing. It stays in the browser: never uploaded, never stored.
* **Forfeit**: one button that writes `forfeit: <team>` and no sheet, after asking which team.

### 4.5 Checking as you type

* Every change re-runs the whole check (the core's envelope checks, the sport's `check`, then the standings check on
  the score when `read` can run), a moment after the last key press. A full check of the biggest fixture must take
  under 50 ms on a mid-range phone (measured in the browser tests with the CPU slowed four times).
* **Each problem is shown on its box** (2.4): the box gets an error or warning outline and an icon (never colour
  alone), and the message appears under it, tied to the box for screen readers. The section card and the side switch
  show counts. A list at the top of the sheet has every problem as a link that scrolls to its box and focuses it.
* **The folder decides the strictness, as in the build**: the page checks the file as a draft (an empty box is a
  warning) and, separately, as a final file (an empty box is an error). What stops a final save is listed by the Save
  button ("To save as final: fill in Bravo's Final box, …").

### 4.6 Drafts and flags

* **A draft can be saved any time**, whatever its problems (the build never reads `drafts/`). It is saved with
  `status: draft`.
* **Flags** are the game file's `review:` list (`{at, note}`, already in `docs/data.md`). The Flag button adds one on
  the box in focus with a short note ("check against the photo"); a flagged box shows a flag mark; a pasted chat
  answer arrives with its own flags (section 5). Each flag has **Clear**.
* **Final** needs: no error when checked as a final file, `checked_by` filled in ("First L."), and no flags left.
  It is saved with `status: final` and no `review` list. When a draft becomes final, the page explains the two steps
  on GitHub: create the file in `games/`, then delete the draft (section 6).
* **Unsaved work** is kept on this device as you type (`localStorage`, key `st-entry:<season>:<game_id>`), so a
  reload, a dead battery or lost signal loses nothing. It holds only the game file. "Discard" removes it, and the
  page offers to remove it once the game's file appears in the build's list.

---

## 5. Paste from a chat

### 5.1 The prompt

* One prompt per sport, `sports/<id>/prompt.md`, written by hand, with a shared beginning and end from
  `docs/entry-prompt.md` (how to work, the rules about flags, the answer's format). The build puts them together,
  fills in this league's resolved options (number of periods, ends or innings, whether batting lines are kept) and
  writes `enter/data/prompt.txt`. The page's **Copy the prompt** button copies it; a link shows it as text.
* It carries Masters' lessons: work one section at a time; if the assistant can run code, enlarge each section and
  draw a check picture with a coloured box round each part it read; flag every box it is not sure of, because **a
  wrong number is worse than a flag**; never invent a box it cannot see; answer with one YAML code block in the game
  file format.
* **No league data goes into the prompt**: no roster, no team list, no ids. The names come off the photo; the page
  does the matching. The prompt is the same for every game of the season.
* Until the PDF stage, a league's paper is not the template's form, so the prompt reads **any usual score sheet of
  the sport by meaning** ("the running score", "the scoring summary") and leaves out (and flags) what it cannot find.
  The PDF stage then adds a section on the printed form's own layout.
* The answer's format is the game file with three allowances, so a chat assistant can write it without the site's
  ids: `home` and `away` may be team names; a player may be `{name: "Mike R.", num: 7}` instead of `{player: id}`;
  `game_id` may be left out. Flags go in `review:` with box paths, which the prompt lists by section.
* Which assistants it is tried with (ChatGPT and Claude, as in Masters) goes in the docs, with the advice to use
  close-up photos of each section.

### 5.2 What the page does with the answer

1. **Finds the YAML**: the code block in a pasted answer (or the whole text if there is none); reads it with the
   strict reader only. A paste is untrusted text: it is never run, never put into the page as HTML, and loads
   nothing.
2. **Finds the game**: matches the two team names (name, short name or code, ignoring case and spacing) to a
   schedule game, using the date when the answer has one; if two games fit, it asks.
3. **Matches every player** within that side's team, plus the season's spares: number and name together → matched;
   number alone or name alone, when only one player fits → matched, with a note to check; anything else → left as a
   written-in name (`name:`), which the rules already accept in a draft, plus a flag. **It never picks between two
   possible players.** A list shows every match for the volunteer to confirm or change. Only a row's own player
   column (the one with `write_in`, else its first) reads `name:` and `num:`; another player column of the row
   (curling's `spare_for`) is matched on its own value and keeps what was written when nothing fits.
4. **Opens it as a draft**, always, with the chat's flags and the page's own match flags. It cannot be saved as final
   until the flags are cleared.

The importer is tested in Node with **paste fixtures** per sport (`sports/<id>/fixtures/paste/`: a made-up chat
answer with prose around the code block, a misspelt name, a missing number, an ambiguous match; and the expected game
file and match list).

---

## 6. Save to GitHub

### 6.1 The options

| | How | For the volunteer | Safety |
|---|---|---|---|
| **(a) Copy / Download** | The page copies the file or downloads `<game_id>.yml`; the volunteer adds it on github.com ("Add file" › "Upload files", or paste into a new file) | Always works, any file size; more steps | Nothing leaves the browser except by the volunteer's own hand |
| **(b) A token in the browser** | The volunteer makes a fine-grained GitHub token (contents: write, this one repository, an expiry date) and pastes it into the page once; the page commits through GitHub's API in one tap | One tap per save once set up; making and renewing a token is hard for a non-developer | The token must be stored in the browser (`localStorage`: it stays until removed; `sessionStorage`: pasted again each visit). On `<user>.github.io` every project site of the same account shares that storage. Anyone who gets the token can rewrite the repository until it expires. A pasted file or a future bug that runs script on the page could read it |
| **(c) A prefilled github.com link** | The page opens `github.com/<repo>/new/<branch>?filename=…&value=…`: GitHub's own "new file" page with the path and contents filled in; the volunteer presses **Commit changes**. For an existing file (finishing a draft, fixing a game): Copy, then the page opens GitHub's editor for that file to paste over it | Two taps for a new file; uses the GitHub sign-in the volunteer already has (with two-factor) | No token exists. The file goes only to github.com, in the volunteer's own browser |
| (d) "Sign in with GitHub" | needs a small server to finish the sign-in | | Rejected: a server is a third party and a running cost |

### 6.2 Recommended: (c), with (a) always beside it

The safest simple path, and the one Masters' volunteer has used since October 2026:

* **Save as draft** or **Save as final** opens a panel with the file's path (`data/<season>/drafts/<game_id>.yml`),
  the file itself (shown on request), and the buttons **Save to GitHub**, **Copy** and **Download**, with numbered
  steps for this case.
* **A new file**: Save to GitHub opens the prefilled new-file page. A link has a length limit (8,000 characters, as
  Masters); a long game (a basketball running score, a full hockey sheet) often passes it, so the button becomes
  **Copy and open GitHub**: the file is copied and an empty new-file page opens with the name filled in, to paste.
* **An existing file**: GitHub cannot prefill an edit from a link, so: Copy, open the file in GitHub's editor, select
  all, paste, Commit.
* **Draft to final**: first the new file in `games/`, then a link to the draft's delete page on GitHub.
* **The photo**: a link to GitHub's upload page for `data/<season>/sheets/`, with the name to give it
  (`<game_id>.jpg`).
* **Commit straight to the main branch** (decision 2): a draft cannot affect the site, and a final file has passed
  the same checks the build runs; if it somehow fails there, the build stops and the site stays as it was, with the
  problem named. A league that protects its main branch chooses "Create a new branch and start a pull request" in the
  same GitHub dialog; the steps say so in one line.
* **Without `github:` in `league.yml`** (and in the sport demos), the panel offers Copy and Download and says where the
  file goes.
* **The page never sends the game file anywhere itself.** The only outside addresses it talks to are GitHub's, to
  read the list of files of a public repository (4.3); saving happens in the volunteer's own browser tab on
  github.com.

Option (b) stays possible later as an opt-in for leagues that ask for one-tap saving; it is not built now.

---

## 7. Accessibility, phones and the design system

* **Phones first**, as every page: 360 px with no sideways page scroll; tables scroll in their own box with the first
  column fixed; 44 px touch targets; 16 px or larger text in boxes; number keyboards; WCAG AA contrast in light and
  dark, in every layout and with every example league colour.
* **Real elements**: `<input>`, `<select>`, `<button>`, `<table>`, `<dialog>`. Every box has an accessible name made
  from the spec ("Bravo, row 3, free throws, circle 4"); `aria-invalid` and the message tied to the box; circles and
  tally boxes are buttons that say their state ("made", "missed", "empty"); the side switch uses `aria-pressed`; the
  problem count is announced politely, not on every key press. Never colour alone: errors, warnings and flags each
  have an icon and words.
* **Offline**: once the page is open it needs no network to type, check or keep unsaved work; only opening GitHub
  needs it. No service worker (decision 5): it would add a cache that can serve an old page after the rules change.
* **The look**: the page uses the league's own layout and colours, like every other page (decision 9), and the
  shared parts and classes (page title, section heading, card, button, chip, note, table, line score, stat table).
* **New parts** (none exist for input today), added to the design system **first**, each with a specimen on the
  design-system page, CSS in a new `assets/css/parts-entry.css` that reads only `--st-*` roles, contrast pairs in
  `check_contrast.py`, and a parity case: the entry box (normal, focused, error, warning, flagged, disabled), circle
  and tally buttons, the side switch with counts, the problem message and problem list, the fixed bottom bar, the
  save panel, the match list. New roles only if an existing one cannot serve (for example a flag colour), defined in
  every `layouts/<id>.css` in light and dark.

---

## 8. Tests and CI

| Test | Where | Runs in CI |
|---|---|---|
| Sheet spec schema, box coverage both ways (2.5 tests 1-3), `readable` in the interface, the envelope fixtures, the resolver | pytest | yes (with the other tests) |
| Every sport's fixtures against `rules.js`; YAML, envelope and standings fixtures against `core.js`; problems land on the page and the round trip (2.5 test 4); paste fixtures | `node --test "tests/js/*.test.mjs"` | yes: a new step before pytest, Node set up with `actions/setup-node` (decision 7). Expected under 15 s |
| The page in a browser, per sport demo: open an empty game, type into boxes, see a problem on its box, paste a clean fixture and see no problems, the save panel's link and file, 360 px with no sideways scroll, JavaScript off, light and dark | `scripts/check_entry.py` (Playwright), on the built demos | yes, after the preview build, beside the sideways-scroll check. Budget: under 60 s for the four sports |
| `/enter/` in all six layouts, light and dark | `scripts/sweep_layouts.py` (a stage-end tool) | no, at the stage's end |

* **Keeping CI time down**: the Node tests need no packages and finish in seconds; the browser check runs once per
  sport demo on the already-built site, not per fixture (the fixtures run in Node); nightly runs skip both, as they
  skip the tests today.
* The golden files and the "off means unchanged" hash change only by the new page and the `enter/data/` files; the
  site's other pages stay byte-identical (checked the same way as in stages 5 and 6).

---

## 9. Work packages

| # | Package | Model | Owns (files) | Needs |
|---|---|---|---|---|
| 1 | **The shared core.** `sheet.yml` schema and resolver (`scripts/core/sheet_spec.py`); `readable` in the interface (Python first, fixture runners updated); the loader's envelope check as one pure function and its shared fixtures; `core.js` (strict YAML, problems, envelope and standings checks, context, `dump`); the YAML fixtures; the generic Node runner; the box-coverage tests; the stub's `sheet.yml`, `rules.js` and a few fixtures; `build.py` writing `enter/data/`; the CI Node step | **Opus** designs and writes the contracts; Sonnet may build the bulk | `scripts/core/sheet_spec.py`, `assets/js/entry/core.js`, `assets/js/lib/`, `tests/js/core.test.mjs`, `tests/js/sport_fixtures.test.mjs`, `tests/fixtures/{yaml,envelope}/`, `sports/stub/{sheet.yml,rules.js}`, the workflow | this spec approved |
| 2 | **The page shell.** `/enter/` (page, `page.js`, `import.js`), drawing all six kinds and twelve inputs from a spec, the start screen, checks on boxes, flags, unsaved work, the save panel, the photo panel, forfeit; the new design-system parts (specimens, CSS, contrast, parity) first; `scripts/check_entry.py`; `LEAGUE_PAGES` and the demo "try it" mode. Built and tested on the stub | **Opus** designs the drawing engine and the page model; Sonnet builds | `enter/`, `assets/js/entry/{page,import}.js`, `assets/css/parts-entry.css`, `scripts/design_system/` entry specimens, `scripts/check_entry.py`, `tests/js/sheet.test.mjs` | 1 |
| 3 | **Basketball** (the pilot: the running score and circles are the hardest kinds). `sheet.yml`, `rules.js` (Masters' `sheet-rules.js` is a reference, not a copy: the format differs), `prompt.md`, paste fixtures, README "Entering a game" section | Sonnet | `sports/basketball/{sheet.yml,rules.js,prompt.md,fixtures/paste/}`, its README | 1; the page part needs 2 |
| 4 | **Curling** | Sonnet | the same files in `sports/curling/` | 1, 2; after 3 is reviewed |
| 5 | **Hockey** (the largest: 1,500 lines of rules, 183 cases) | Sonnet | `sports/hockey/` | 1, 2; after 3 |
| 6 | **Slo-pitch** | Sonnet | `sports/slopitch/` | 1, 2; after 3 |
| 7 | **Docs and the sweep.** `docs/entry.md` (the volunteer's guide: open, type, flags, paste from a chat, save on GitHub, from a phone), `docs/data.md`, `docs/sports.md` (`sheet.yml`, `rules.js`, `readable`, "Python first"), `docs/design.md`, `docs/open-questions.md`, `README.md`, `CLAUDE.md`, `PLAN.md`; the layouts sweep with `/enter/` | Sonnet; Haiku runs the sweep | the docs | 3-6 |

* **Order**: 1, then 2; the rules ports of 3 to 6 can start as soon as 1 is merged (they need only `core.js` and the
  runner). Basketball's whole package goes first as the pilot; once Opus has reviewed it, curling, hockey and
  slo-pitch run in parallel. Each sport package touches only its own folder, so they do not collide; the generic
  runner and the page find a sport by itself.
* **A core gap found by a sport** (a kind or input the spec lacks, a core check that differs) goes back to the owner of
  package 1 or 2 as a small core change, never patched inside the sport.
* **Opus reviews**: the contracts of 1 before 2 and the ports start; the page model of 2; every Python change a port
  asks for (3.2); each sport's `sheet.yml` against its README and paper; the whole stage at the end, with screenshots
  at 390 px in both themes.

---

## 10. Decisions for the owner

**All decided by the owner as recommended (December 2026).**

1. **How to save to GitHub.** Recommended: **(c) the prefilled github.com link, with Copy and Download always
   beside it** (section 6.2). No token anywhere. Not now: (b) a token in the browser (hard for a volunteer to make and
   renew, and a stolen token can rewrite the repository). Rejected: (d), it needs a server.
2. **Commit straight to main, or through a pull request?** Recommended: **straight to main** for drafts and finals,
   with one line telling a league that protects main to choose the pull request in the same GitHub dialog.
3. **Is the page in every league's site?** Recommended: **yes, built by default** (unlisted, always noindex, showing
   nothing that is not already on the site), with `entry_page: false` in `league.yml` to leave it out.
4. **In the sport demos?** Recommended: **yes, a "try it" page at `/<sport>/enter/`** with the demo's made-up season,
   saving by Copy and Download only, so someone choosing the template can try typing a game. Not linked from the
   landing page in this stage (it can be later).
5. **Offline.** Recommended: **unsaved work kept on the device as you type, no service worker**: once open, the page
   works without signal; opening it needs the network.
6. **The chat prompt.** Recommended: **one per sport, copied from the page, with no league data in it**; the page
   matches names, never guesses between two players, and a pasted answer always opens as a draft with flags.
7. **Node version.** Recommended: **Node 24 in CI** (the long-term-support line until April 2028); the code and tests
   also run on Node 22 (what this container and Masters use), and use nothing either lacks.
8. **Vendor js-yaml.** Recommended: **yes**, one pinned file with its MIT licence in `assets/js/lib/`, as Masters
   does: no CDN (a third party) and no build step. The core wraps it in a strict schema that matches the site's
   Python reader.
9. **The page's look.** Recommended: **the league's own layout and colours**, like every page, checked in all six
   layouts.
10. **`readable` becomes part of the sport interface** (a small Python change before the ports). Recommended: **yes**,
    so the Python tests, the JavaScript tests and the page agree on when a draft's numbers can be shown.
11. **Flags block a final save until cleared.** Recommended: **yes**; each flag has Clear.
12. **Basketball first as the pilot**, then the other three in parallel. Recommended: **yes**.
13. **The photo beside the boxes** (local only, never uploaded). Recommended: **include it**: it is how the Masters
    volunteer checks a sheet, and it is small.
14. **Form codes** for the four sheets (`ST-BB1`, `ST-CU1`, `ST-HO1`, `ST-SP1`). Recommended: **these**, shown on the
    page now and printed by the PDF stage.

---

## Risks

* **The JavaScript drifts from the Python.** The 480 shared fixture cases catch it, and the rule "Python first,
  rewrite the fixtures, then the port" is written into CLAUDE.md. Hockey is the biggest port; it gets the most review.
* **YAML differences.** `00`, `007`, dates and duplicate keys read differently in js-yaml's default schema, and
  JavaScript objects reorder number-like keys. The strict schema, the kept key order and the shared YAML fixtures are
  in package 1, before any port.
* **A league's real paper does not match the spec.** Until the PDF stage gives leagues a matching sheet (and for
  leagues that keep their own), the volunteer types from a different paper. The page follows the game file's order
  and names boxes by meaning, and the prompt reads by meaning. The hard case is basketball's running score: a paper
  that keeps only points per player per quarter cannot fill it (Masters needed `/enter/paper/` for exactly this).
  Recorded as a later "second form" (2.7), not solved here.
* **GitHub on a phone is fiddly.** Long files do not fit in a link, so Copy and paste into GitHub's editor is common;
  the steps are short and numbered, and Download is always there. The volunteer needs a GitHub account with write
  access to the repository: stage 8's setup guide must cover inviting them.
* **Chat assistants misread sheets.** A pasted answer is only ever a draft with flags, the checks catch most mistakes
  and the volunteer checks the rest against the photo; the docs say which assistants were tried and how to photograph.
* **Speed on an old phone.** The whole file is checked on every change; the browser test measures it with the CPU
  slowed and fails over 50 ms for the biggest fixture.
* **Shared browser storage on `github.io`.** Unsaved work in `localStorage` is visible to other project sites of the
  same GitHub account. It holds only a game file that will be public anyway, and no token is ever stored (one more
  reason for decision 1).
* **Size of the stage.** Four ports of about 3,900 lines of Python, a drawing engine and a new set of parts. The pilot
  sport proves the engine before three ports run in parallel; a sport whose port lags does not hold back the others,
  since each package owns only its folder.
