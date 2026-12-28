# Score sheets spec: a printable sheet per sport, drawn from `sheet.yml`

Status: **approved, built and in review** (December 2026); the owner decided section 7. This is the short follow-up to
stage 7, before stage 8. Where the text below differs from what was built (page orientations, lines per sheet, new
`print:` keys), `docs/sports.md`, "The `print:` keys", and each sport's README, "The printed sheet", are right.

Read with `docs/stage-7-spec.md` (section 2, the sheet spec, and 2.6, what this stage needs from it),
`scripts/core/sheet_spec.py` (the format and the resolver), each `sports/<id>/sheet.yml` and README ("The boxes"),
and `docs/design.md`.

What Masters taught us (`tb-masters-basketball/website`, `scripts/scoresheet/`, read-only reference):

* **What went well.** One `SPEC` dict drives the drawing, so the rules and the entry page could follow it. reportlab
  draws a clean, fillable PDF in a few lines per part. The deploy makes a PDF per game day from today on plus blanks,
  and the Schedule page links only files that exist. Black corner squares let a photo be straightened later, and
  `--geometry` writes where every box is. Measured here: a whole 20-day season in five layouts (100 PDFs, about 400
  pages) takes 20 s and 36 MB, about 0.05 s a page.
* **What hurt.** Five layouts (Letter and Legal both ways, Tabloid) meant five times the files, the tests and the
  tuning, for a choice almost nobody made. The structural numbers lived in the generator, so the rules and the page
  had to be kept in step with it by a test. And the league kept score on its own paper, so a second form was needed.
  Here the order is turned round: `sheet.yml` already exists and drives the rules' tests and the entry page; the PDF
  simply follows it.

---

## 1. Scope

**In:**

* **One PDF form per sport**, drawn from that sport's `sheet.yml` resolved for the league's options (so a curling
  league with 10 ends gets 10 end boxes, a slo-pitch league without batting lines gets no AB to BB columns).
  Form codes as decided in stage 7: `ST-BB1`, `ST-CU1`, `ST-HO1`, `ST-SP1` (and `ST-ST1` for the stub, tests only).
* **Per game:** the header printed in (league name, date, time, venue, the sport's surface word with its value:
  Court, Sheet, Pad or Diamond, game id, regular or playoff round, the two teams in the league's order, "Mudcats at
  Sluggers" for slo-pitch) and, for sports whose sheet keeps a roster, each team's regular players pre-printed.
* **Blank:** the same sheet with the header and names left empty.
* **Made on every deploy**, nightly runs included (they keep "from today on" current), for the season the site shows.
* **Linked from the Schedule page:** each upcoming game day links its PDF; a blank sheet is linked once at the bottom.
  Only files that exist are linked.
* **A geometry file** (where every box is, by its `sheet.yml` path), written by the same run. The tests use it, and a
  later photo reader could.

**Out (not this stage):**

* Reading photos of the sheet, and recording games from photos (Masters' `/record-game`). The corner squares and the
  geometry keep that door open; nothing reads them.
* Handwriting examples (`--fill`, `--example`) and practice sheets.
* A second paper form for a league that keeps its own sheet (stage 7 spec, 2.7).
* Several layouts per sport (Masters' five). One page size per league, one orientation per sport.
* Officials, captains' signatures, timeouts, team fouls: boxes that are on many paper sheets but not in the game file.
  The rule of stage 7 holds: **every printed box is a box of `sheet.yml`, and every box of `sheet.yml` is printed**.
  A league that wants more lines can ask for them later as a sheet change, in every place at once.
* Changes to the entry page. `print:` keys are invisible to it (section 3).

---

## 2. The generator

### 2.1 Language, library, fonts

* **Python, with reportlab** (as Masters). reportlab is pip-installable everywhere, draws vector boxes and text, embeds
  TrueType fonts and has an `invariant` mode for byte-identical output. Pinned to one exact release more than two
  weeks old in `requirements.txt` (the deploy needs it; the template's other scripts never import it, so a league
  that only runs `build.py` loses nothing if it is missing: `make_sheets.py` then stops with one clear line).
  No other new runtime package: no SVG library, no image library, no PDF reader.
* **Fonts embedded from files in the repository.** The site's `assets/fonts/` are woff2 (and some are variable fonts),
  which reportlab cannot read. So the stage adds **static TrueType copies of Barlow (400, 600) and Barlow Condensed
  (600, 700)**, both OFL and already used by the site, in `scripts/sheets/fonts/` with their licence. The same two
  families for every sport and layout: a score sheet is a working form, read by hand at a table, not a brand piece.
  Only the characters used are embedded (reportlab subsets).
* **Black only.** Lines in black at two weights, labels in dark grey (`#333`, 80 % black), light grey fill for headings
  (10 %). It photocopies and faxes well, prints on any office printer, and gives a later photo reader clean contrast.
  These few print colours live in the generator's one style table, not in page CSS (the "no raw hex" rule is about
  the site's CSS; the PDF has no CSS).

### 2.2 Code layout

```
scripts/sheets/__init__.py
scripts/sheets/layout.py      the engine: resolved sheet + print block + one game -> a list of placed boxes (geometry)
scripts/sheets/draw.py        reportlab: draws a geometry (boxes, labels, header, footer, corner squares)
scripts/sheets/style.py       sizes in points, the grey levels, the fonts (one table, like Masters' SPEC)
scripts/sheets/fonts/         Barlow + Barlow Condensed TTF, OFL.txt
scripts/make_sheets.py        the command: reads _data/computed/print.json, writes score-sheets/ and the geometry
```

**Layout first, then drawing.** `layout.py` turns the sheet into a flat list of placed boxes, each with its path
pattern (`players.home.{row}.ft`), its concrete path (`players.home.3.ft`), its kind and input, its rectangle in points
from the top-left, its printed label and its text, and the width that text needs in the embedded font. `draw.py`
draws only that list. The tests check the list (section 5) without opening a PDF, and the same list is the geometry
file. **The engine never tests the sport id**: as with the includes, sports supply data (`print:` keys), not code.

### 2.3 How each kind becomes boxes

| Kind | On paper |
|---|---|
| `field` | One labelled box. `side`: two tick boxes, each with a team's name (blank: "Visitors" / "Home"); with `sides: true`, one box per team on the team's line. |
| `record` | A small labelled table, one line per team: Q1 Q2 Q3 Q4 OT Final; R H E; OT SO Final. |
| `boxes` | A numbered run on one line per team (ends 1-8, innings 1-7, P1-P3), with `labels` as headings if given. `more: true` prints `print.extra` more boxes (default 1), headed as the run continues (9, 10 ... or EE). |
| `rows` | A table per team, `print.rows` rows (default `count`), the columns of `columns`. Pre-filled names (section 2.6) take the top rows; the rest are blank for subs. |
| `log` | One table for both teams with a Team column, `print.rows` lines, in the order written (hockey's goals and penalties, basketball's Notes). |
| `running` | The grid of totals 1 to `to`, in columns down the page: each total in the middle, the home scorer's box on one side and the away scorer's on the other (as on MBL-SS6). `print.split` says where page 1 stops. The `markers` (end-of-quarter lines) are not boxes on paper: the how-to tells the scorekeeper to draw a line under the total; the grid covers their path. |

### 2.4 How each of the twelve inputs is drawn

| Input | On paper | Size from |
|---|---|---|
| `count`, `int` | an empty box | `size` characters of digit width |
| `jersey` | an empty box, 2 characters | `size` |
| `player` | a name line ("First L.", printed in on a pre-filled row); `write_in: name` shares the same line (a sub's name is written there) | `size` |
| `side` | two tick boxes with the team names | the names |
| `choice` | as a field: the values printed small, "circle one" (`labels` when given); in a table column: a write-in box, the values listed once in the column's how-to line | the longest value |
| `tick` | a square tick box | fixed |
| `tally` | `count` small squares to slash (fouls, T) | `count` |
| `marks` | `count` circles: fill for made, slash for missed (`symbols` say so in the how-to) | `count`; `print.per_page` may split them over two pages, as MBL-SS6 does |
| `time` | a box with a printed colon | `size` |
| `text` | a ruled line | `size` (not `max`) |
| `numbers` | `count` jersey boxes side by side (assists) | `count` × `size` |
| `words` on a number box | nothing extra: the word or its letter is written in the box (`B` for bench), said in the how-to | |

Widths come from `size` in characters × the digit (or average letter) width of the form's font at the box's font size,
plus padding, then rounded to whole points. **Minimums for handwriting** (style table, checked by a test): a row at
least 15 pt high (about 5 mm), a digit cell at least 11 pt wide, a tick box at least 9 pt.

### 2.5 Paper, pages and the frame

* **Letter by default; A4 by a setting** (decision 1). The layout is drawn once, inside the area common to both papers
  (210 mm × 279 mm) less a 12 mm margin, and centred on the paper chosen. So **both papers have the same layout and
  the same geometry**; A4 only has more white above and below. No Legal, no Tabloid.
* **One orientation per sport** (`print.orient`), set by the sport, not the league.
* **One or two pages per game** (`print.pages`). Two pages are meant for the two sides of one sheet of paper. The
  starting targets, each tuned by its sport package and confirmed on screenshots by Opus:

| Sport | Orientation | Pages | Page 1 | Page 2 |
|---|---|---|---|---|
| Basketball | portrait | 2 | header, both rosters (15 rows: #, Player, Here, FT circles 1-10, fouls, T), score boxes, Notes (6 lines), running score 1-100 | how-to, running score 101-250, FT circles 11-20 (the # and name repeated), as on MBL-SS6 |
| Curling | portrait | 1 | header, the card (hammer box per rink, ends, 2 extra ends, Total), shook hands, time called, lineups (4 rows a rink, when kept), how-to | |
| Hockey | landscape | 2 | header, goals (25 lines) and penalties (25 lines) side by side, score by period with OT, SO and Final, goalies | rosters (20 rows a team), shootout (5 shots a team), how-to |
| Slo-pitch | landscape | 1 | header, the line score (innings + 3 extra boxes, R H E), batted first, called game, both batting orders side by side (15 rows each), how-to | |

  The rule behind them: **what the scorekeeper touches during play goes on page 1**; rosters may go to the back only
  when page 1 is full.
* **The frame on every page:** a black square in each corner (12 pt, 16 pt in from the paper's edge, as MBL-SS6;
  decision 6), and a footer line: form code, a short fingerprint, "page 1 of 2", and the game id.
* **League name and look** (decision 3): the league name in the header in Barlow Condensed, the form title under it
  ("Basketball score sheet"), the league's `code` in a small black ring as a badge. No colour and no logo image.

### 2.6 What is printed in

* **The header boxes** take the game's values in a per-game sheet and stay empty on a blank: date, time, venue,
  surface (only when the sport has a surface word), game id, type (Regular, or the playoff round), the two teams in
  `sides_order` (slo-pitch: visitors first), and two lines for the envelope's `scorekeeper` and `checked_by`
  ("Scorekeeper", "Checked by").
* **Rosters** are pre-printed only where a section says `print: {prefill: players}`: basketball's players and hockey's
  roster. Each team's regular players (not `sub: true`), in jersey-number order (no number last, by name), with the
  number in the section's jersey column; the rows left over are blank. Slo-pitch's batting order and curling's
  lineups are never pre-filled: the row position *is* the batting or throwing order, which changes each game.
* **Teams not known yet** (a playoff slot, a bye) and cancelled games get no per-game sheet; their day's PDF holds the
  games that are known.

### 2.7 Form code, version and fingerprint

The footer prints `ST-BB1` (the code is the version: the last digit goes up when a sheet change moves a box or
changes what it means, and the entry page shows the same code) and a **6-character fingerprint**, a hash of the
resolved sheet plus its print block. Two leagues with different options (8 or 10 ends) have different fingerprints on
the same form; the geometry file is keyed by it, so a later photo reader knows which paper it is looking at. The
footer also says "scorers-table" once, small, so a sheet found in a drawer says where it came from.

---

## 3. What `sheet.yml` gains for print

`print:` is already reserved (stage 7: the schema checks it is a mapping and the page ignores it). This stage turns it
into a **closed list of keys**, checked by `sheet_spec.py` with a path for every problem, like the rest of the file.

**Top level** (`print:` beside `form`):

| Key | Values | Default |
|---|---|---|
| `orient` | `portrait`, `landscape` | `portrait` |
| `pages` | 1 or 2 | 1 |
| `how_to` | a list of short lines for the how-to box, in paper words; a line is text (last page) or `{text, page, when, unless}`: printed on that page, and only while (`when`) or unless (`unless`) the league's options match | built from the sections' `help` |

**On a section** (`print:` on a section):

| Key | For | Meaning | Default |
|---|---|---|---|
| `page` | any | the page it is on | 1 |
| `area` | any | `full`, `left` or `right` (a two-column grid; sections in one area stack in file order) | `full` |
| `width` | `left`, `right` | the area's share of the page's width, 0.2 to 0.8; the other area gets the rest (a page's left and right must agree) | 0.5 |
| `scale` | `record`, `boxes`, `rows`, `log`, `field` with sides | rows that much taller and number boxes that much wider, 1 to 2 (ticks and circles keep their size; a table that would be too wide gives the extra width back, never below the plain size); the fit test holds it to the paper | 1 |
| `join` | `boxes`, `record`, `field` with sides | the id of another such section: printed as more columns at the end of its table, on the same team lines, under its own title (curling's ends, extra ends and Total; slo-pitch's innings and R H E). Its page, area, width and scale are that table's | none |
| `numbered` | `rows`, `log` | each row's number printed before it (a batting order) | false |
| `rows` | `rows`, `log` | rows printed (1 to `count`); the entry page still allows `count` | `count` |
| `extra` | `boxes` with `more: true` | extra boxes printed after the run | 1 |
| `split` | `running` | the last total of each page, like `[100, 250]` (the last must equal `to`) | `[to]` |
| `prefill` | `rows` | `players`: pre-print each team's regulars | none |
| `label`, `help` | any | the words printed instead of `label` / `help` | `label` / `help` |

**On a box or column:** `print: {per_page: [10, 10]}` for `marks` and `tally` (circles split across pages; must add up
to the count; the column heading then says which, "FT 1-10" and "FT 11-20"), and `print: {label: ...}` (the printed
heading, instead of `short` and `label`).

**Options in printed words.** Every `label`, `help` and how-to line may name an option of `sport.yml` as `{name}`:
the league's value is printed there, or `[placeholder]` while the league has not decided it (slo-pitch's "A
half-inning stops at {run_limit} runs"). Lines that only hold for some options use `when` / `unless` on the how-to
line. Tables with no flexible column (no name or text) share the spare width among all their columns; tables with
one give it to that column. Every printed character must be in the embedded fonts (a test: Barlow has no ✓).

Why print-only words are needed: some `help` lines are written for a phone ("tap the home team if it batted first",
"press Bench beside the number"). Those sections get a `print.help` in paper words ("Tick the home team only if it
batted first after a coin toss"; "Bench penalty: write B in #, and who served it"). A test (5.1) refuses `tap`,
`press`, `button` and "Add a" in anything printed.

**The entry page does not change.** The resolver gains `resolve(spec, options, print=True)` for the PDF; the page's
copy (`enter/data/sheet.json`) is written without `print:` keys, so the stage-7 pages and their golden files stay byte
for byte the same (a test builds the entry data before and after and compares).

**The coverage test** (the stage-7 rule "every box the page draws is printed, and every printed box is on the page"):
for every sport, under the default options and every `when` variant, the geometry from `layout.py` and
`box_patterns(resolve(...))` must agree both ways:

1. every box pattern of the resolved sheet has at least one printed box (`write_in` names and running `markers` are
   covered by the player line and the running grid, by rule, not by exception lists);
2. every printed box's path is found by `find_box` (nothing extra);
3. counts match exactly where paper and file are the same size: every `boxes` run prints its full count (plus
   `extra`), every `running` total 1 to `to` is printed once per team, every `tally`/`marks` prints `count` small boxes
   (over its pages); for `rows` and `log`, exactly `print.rows` rows.

---

## 4. Build and CI

### 4.1 Who writes what

* **`build.py` plans; `make_sheets.py` draws.** `build.py` writes `_data/computed/print.json`: paper, form code,
  fingerprint, the resolved sheet with its print block, the blank sheet's header words, and one entry per game day
  from "today" on (the league's time zone, or the sample season's `as_of`) with each game's header values and
  pre-filled rosters. It is small, cheap (no reportlab), deterministic and covered by the per-sport golden files, so
  "which games, which players" is tested without a PDF.
* `scripts/make_sheets.py` reads only `print.json` and writes `score-sheets/` in the site's source folder (git-ignored,
  wiped each run, listed under `include:` in `_config.yml` like `calendar/`), plus `score-sheets/geometry.json`:

```
score-sheets/2026-12-03.pdf        one PDF per game day, the day's games in schedule order, each game's pages together
score-sheets/blank.pdf             the blank sheet (one game's pages)
score-sheets/geometry.json         every box of the sheet, keyed by the fingerprint
```

  No games left (after the last game day, or no schedule yet): only the blank, and no error.
* **The Schedule page** links each upcoming game day's PDF ("Score sheets (PDF)") in its day section, and the blank
  under a "Print a score sheet" line beside "Add to your calendar". An include checks `site.static_files` and draws a
  link only for a file that exists (as Masters does), so a local preview without reportlab simply shows no links. The
  links reuse the calendar links' markup and classes; if something new is needed it goes into the design system first.
* **Previews and demos:** `scripts/build_preview.sh` already runs `build.py` per copy; it runs `make_sheets.py` after
  each one too, and again in its restore step. Demos get the blank and their next game day only (decision 4).
* **The setting** (decision 7): `score_sheets:` in `league.yml`, `letter` (default, also what leaving it out means),
  `a4`, or `false` (no `print.json` entries, no PDFs, no links). Checked by `config.py` like the other keys, with its
  line and comment in the shipped `league.yml`.

### 4.2 The workflow

`.github/workflows/build.yml` gets one step, "Make the score sheets" (`python scripts/make_sheets.py`), right after
"Build the data" and before "Build the site", on every run including nightly ones. The link check then covers every
PDF link. The tests run in the existing pytest step.

### 4.3 Time and size

At Masters' measured 0.05 s a page: a real 6-team league with about 20 game days left, 3 games a day, 1 or 2 pages a
game, is roughly 100 pages, **about 5 s**; the four demos (blank + one day each) about 2 s. Budget: **under 15 s
added to a deploy**, measured by a new `--time` option of `make_sheets.py` and noted in the PR. Size: one subset of two
font families per file, so roughly 50-150 KB a PDF, a few MB a season, far under GitHub Pages' 1 GB.

---

## 5. Tests

### 5.1 pytest (every run but nightly, `tests/test_sheets_*.py`)

* **Schema:** every `print:` key in the closed list, with problems naming their path (`sections.3.print.rows: more
  than count (25)`); `split` ends at `to`; `per_page` adds up; `page` within `pages`.
* **Coverage both ways** (section 3), every sport, default options and every `when` variant.
* **Fit**, on the geometry: every box inside the printable area and clear of the corner squares; no two boxes overlap;
  the handwriting minimums (2.4); every printed text fits its box at the longest team name (30 characters), league
  name (40, shrunk to no less than 9 pt) and venue the checks allow. Run at the **ends of every option's range**
  (curling 4 and 10 ends, slo-pitch's most innings, hockey 2 to 4 periods, basketball's largest foul limit): a
  league's legal setting must never overflow the paper.
* **Paper words:** nothing printed contains `tap`, `press`, `button` or "Add a".
* **The plan** (`print.json`): regulars in number order and subs left off, number 0 and `"00"` printed, cancelled and
  TBD games skipped, an empty roster still makes a sheet, "today" from the time zone and `as_of`, `score_sheets:
  false` writes nothing; golden per sport.
* **The PDFs** (needs reportlab; `skip_unless_ci` like Ruby and Playwright): page count = pages × games (blank: pages);
  page size Letter or A4; only the two embedded fonts (no Helvetica fallback); text found where expected (team names,
  date, form code, fingerprint), read with **pypdf**, a pure-Python reader added to `requirements-ci.txt` only;
  **deterministic**: two runs give identical bytes (reportlab's `invariant`, no dates or random ids in the file).
* **The entry page unchanged:** `enter/data/sheet.json` is the same with and without `print:` keys.
* **Jekyll:** the Schedule page links a PDF that exists and not one that does not; the "off means unchanged" hash is
  untouched (its test build makes no PDFs, so no links appear).

### 5.2 The visual check (a stage-end tool, not CI)

`scripts/render_sheets.py` builds the four demo sports' blank and one per-game sheet on Letter and A4, renders every
page to PNG at 150 dpi (`pdftoppm`, already on this container, or pypdfium2), and writes a contact sheet to `/tmp`.
Opus reads them at full size against each README's "The boxes" and the entry page; the owner sees the contact sheet
in the PR. Also printed once on a real office printer per sport and filled in by hand with a pen before the stage is
called done: what looks fine on screen can be too small to write in. No pixel-by-pixel golden images (a reportlab
upgrade would break them for nothing); the geometry tests hold the layout.

---

## 6. Work packages

| # | Package | Model | Owns | Needs |
|---|---|---|---|---|
| 1 | **The engine.** The `print:` schema in `sheet_spec.py` and the print resolver; `print.json` in `build.py`; `scripts/sheets/` (layout, draw, style, fonts); `make_sheets.py`; the frame (header, footer, corner squares, badge); all six kinds and twelve inputs; the coverage, fit, wording, plan and PDF tests. Built and tested on the stub first, then all four sports with no `print:` keys (ugly but complete) | **Opus** writes the contracts (the `print:` keys, the geometry format, `print.json`); Sonnet builds the bulk | `scripts/sheets/`, `scripts/make_sheets.py`, `scripts/core/sheet_spec.py`, `scripts/build.py` (print.json), `sports/stub/sheet.yml`, `tests/test_sheets_*.py`, `requirements*.txt` | this spec approved |
| 2a-2d | **Per-sport tuning**, one package per sport, in parallel: the sport's `print:` keys and paper words, page targets (2.5), screenshots by the render tool, the README's new "The printed sheet" section, and a short section on the printed form in `prompt.md` (`PLAN.md`: "the prompts gain a section on the printed form"; the paste fixtures must still pass). Basketball has the running score and split circles, the hardest layout, so it is reviewed first | Sonnet | `sports/<id>/{sheet.yml,README.md,prompt.md}` only | 1 |
| 3 | **Build, CI and links.** The `score_sheets` setting (`config.py`, `league.yml`), the workflow step, `build_preview.sh` (per copy and restore), `.gitignore` and `_config.yml` `include:`, the Schedule include and its Jekyll test, the timing check, the layout sweep including the Schedule's new links | Sonnet | those files | 1 (can start beside 2) |
| 4 | **Docs.** `docs/entry.md` (printing a sheet: from the Schedule page, double-sided, which paper), `docs/sports.md` (the `print:` keys), `docs/data.md`, `docs/open-questions.md` (what is left), `README.md`, `CLAUDE.md`, `PLAN.md` | Sonnet; Haiku for the link and sweep runs | the docs | 2, 3 |

* **A gap found by a sport** (a box the engine cannot draw well) goes back to package 1 as a core change, never a
  one-off in the sport; sport packages touch only their own folder, so they do not collide.
* **Opus reviews:** the contracts of 1 before 2 starts; each sport's printed pages at full size against its README and
  the entry page (does every box have room for a pen?); the whole stage at the end, with the contact sheet and the
  printed-and-filled test sheets.

---

## 7. Decisions for the owner

**All decided by the owner as recommended (December 2026).**

1. **Paper size.** Recommended: **Letter by default, A4 by one setting**, the layout drawn in the area both share so
   the two are identical apart from the margins. Not five layouts as on Masters.
2. **Per-game sheets or blanks only?** Recommended: **both**: one PDF per game day from today on, with teams, date,
   time, venue and surface printed in and rosters pre-printed where the sheet keeps one, plus a blank. Per-game sheets
   save the scorekeeper the writing and make the names match `players.yml`.
3. **League logo and colour on the sheet?** Recommended: **neither**. The league name in large type and the `code`
   badge in a black ring, black only. A logo would need an image library for SVG, prints badly in grey and on
   copiers, and gets in a photo reader's way.
4. **Do the demos get sheets?** Recommended: **yes, a blank and the next game day**, linked from each demo's Schedule
   page, so someone choosing the template can print one and try it. Not linked from the landing page for now.
5. **Copies per game.** Recommended: **one sheet per game** in the day's PDF; the printer's copies setting does the
   rest. No setting.
6. **Corner squares for later photo reading.** Recommended: **yes**, four small black squares and the geometry file,
   as on MBL-SS6. Cheap now, costly to add once leagues have paper in circulation; nothing reads them yet.
7. **A setting to turn sheets off.** Recommended: **`score_sheets: letter | a4 | false`** in `league.yml`, on (Letter)
   by default and when the line is left out, like `entry_page`.
8. **Fillable PDF fields** (Masters' sheets can be typed into before printing). Recommended: **no**. Per-game sheets
   already print the names; a last-minute change is written by hand. Fields add code, make files bigger and less
   deterministic, and print differently between PDF viewers.
9. **Two-page sheets.** Recommended: **yes for basketball and hockey**, printed on both sides of one sheet of paper,
   with what is used during play on the front. The rest fit one page.

Decided while building (December 2026):

10. **Hockey's 19 goal lines** on the front are enough.
11. **Curling's empty bottom third gets a Notes area:** `print.notes`, ruled lines for the game file's `notes`. It adds
    no box to `sheet.yml` and no data field.
12. **Printed how-to lines may state the sport's typical default** while a rule is unset. Only `{option}` values print
    `[placeholder]`.

---

## Risks

* **Too crowded to write on.** Hockey (25 roster rows a team, 40 goal and 40 penalty lines in the file) and
  basketball (20 circles, 250 running totals) fill pages fast. `print.rows` prints fewer rows than the file allows,
  the handwriting minimums are tested, and every sport is printed and filled in with a pen before the stage is done.
  A team that dresses more players than printed rows writes the rest on the back; the entry page still takes them.
* **The paper and the entry page drift apart.** Both read `sheet.yml`, the coverage test runs both ways, and the form
  code and fingerprint are on the paper and the page.
* **A league's legal option breaks the layout** (10 ends, 4 periods, a big foul limit). The fit test runs every
  option at both ends of its range.
* **reportlab changes its output between versions.** Exact pin, raised on purpose; the deterministic test catches a
  change, and the geometry tests, not pixel images, hold the layout.
* **Fonts.** The site's woff2 files cannot be used; the TTF copies add about 400 KB to the repository, with their
  licence. A missing glyph (an accented team name) would fall back silently: the PDF test checks that only the two
  embedded fonts are used, and Barlow covers Latin Extended.
* **"Today" is wrong by a day** near midnight or in the sample season. It comes from the same place as the Schedule
  page's "next game day" (the league's time zone, `as_of`), and the nightly run refreshes it.
* **Deploy time and site size.** About 5 s and a few MB for a season; measured in the PR, with a budget of 15 s.
* **Leagues keep their own paper.** This stage does not solve that (the stage 7 risk stands); it gives leagues a sheet
  that matches the page box for box, which is the best reason to switch.
* **Printed help reads like a phone.** The paper-words test and `print.help`.
