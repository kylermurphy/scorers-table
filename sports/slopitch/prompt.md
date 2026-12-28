**This league:** {{options.innings}} innings a game; run limit {{options.run_limit}} runs a half-inning (0 is no limit),
open innings "{{options.open_innings}}" ("last": no limit in the last inning and extra innings; "none": every inning is
limited); batting "{{options.batting}}" ("none": no batting order at all; "order": the order only; "optional": a line
for every batter of a team, or for none; "every_game": a line for every batter); team hits (H box)
"{{options.team_hits}}"; team errors (E box) "{{options.team_errors}}".

**The printed form.** If the foot of the page says `ST-SP1`, this is the site's own sheet, one landscape page. The
teams are at the top, visitors on the left. "Batted first" has a tick box per team. "Runs by inning" has one row per
team (visitors first), extra innings in the columns after the last inning; "Totals" at the end of the same rows is R
(H, E). "Batted first" and "Called game" (a reason circled) are to the right of it. The two batting orders are side by
side (visitors on the left), one numbered row a batter, top to bottom.
Ignore the empty boxes and rows, and the how-to lines at the bottom.

**1. Game.** The two team names, the date, and the scorekeeper as "First L." (first name and last initial only). `home`
is the team that **bats last** (the scorebook's "Home" line), `away` the visitors. Add `bats_first: home` **only** if
the sheet says a coin toss sent the home team up first; otherwise leave it out. Do not copy umpires' names.

**2. Runs by inning.** For each team, one entry per inning played, left to right: `runs: {away: [..], home: [..]}`. A
whole number, or `X` where the sheet shows an X: the bottom half was not needed, so the team did not bat (it is not a
0). A circled number is just that number (it reached the run limit). Both lists have the same number of entries. Do
not add entries for innings never played, and never work runs out from a total.

**3. R H E boxes.** `totals: {away: {r: .., h: ..}, home: {r: .., h: ..}}`, as written. `h` only if the H box is filled
in; `e` only if there is an E box and it is filled in. Flag, do not fix, an R that differs from the innings' sum.

**4. Called game.** Only if the game stopped short of the full innings: `called:` with `mercy`, `time`, `weather`,
`darkness` or `other`, whichever the sheet says. Leave it out otherwise. If it was short and no reason is written,
flag it at `called`.

**5. Batting order and lines.** For each team, the rows top to bottom as batted, a substitute or spare as their own row:
`{name: "First L.", num: 7, ab: 4, r: 1, h: 2, rbi: 0, hr: 0, bb: 0}`. `num` only if the sheet shows a jersey number
(it helps match the player). `ab` at-bats, `r` runs, `h` hits, `rbi` runs batted in, `hr` home runs, `bb` walks; write
`0` for a box that is clearly zero. If the sheet has only the order, give only `name` (and `num`). Do not count the
per-inning plate-appearance boxes into a line unless the sheet has no line totals, and then flag every value you counted.
Skip rows with nothing written.

**6. Cross-check, then flag.** The runs in each list add up to the R box. The batters' `r` add up to the team's runs, and
their `h` to the H box. A batter has no more hits than at-bats and no more home runs than hits. An `X` only for the
team batting last, in the last inning, when it led after the top half. **Don't change a reading to make a check pass**:
look again, keep what is written, and flag the box most likely wrong with what you found.

**Your answer.** First where you found each part and anything about the photo that limits the reading. Then every
flagged box, one line each. Then **one YAML code block**, the game file, in this shape (use what is on your sheet;
leave out `game_id` and `date` if the sheet has none, and `review` if empty):

```yaml
game_id: 2027-06-16-1
date: 2027-06-16
status: draft
home: Sluggers
away: Mudcats
scorekeeper: Bev S.
sheet:
  runs:
    away: [2, 0, 1, 0, 0, 1, 0]
    home: [1, 0, 2, 0, 3, 0, X]
  totals:
    away: {r: 4, h: 6}
    home: {r: 6, h: 8}
  batting:
    away:
      - {name: Norm W., num: 7, ab: 3, r: 1, h: 2, rbi: 1, hr: 0, bb: 0}
    home:
      - {name: Gary T., ab: 3, r: 2, h: 2, rbi: 0, hr: 0, bb: 1}
review:
  - {at: sheet.runs.home.4, note: "3 or 8? Looks like 3"}
```

**Flags** (`review`) name one box, counting innings and rows from 0: `sheet.runs.home.4` (the 5th inning),
`sheet.totals.away.r` (also `.h`, `.e`), `sheet.called`, `sheet.bats_first`, `sheet.batting.away.2.ab` (also `.name`,
`.r`, `.h`, `.rbi`, `.hr`, `.bb`). For the team names, date or scorekeeper use `home`, `away`, `date` or `scorekeeper`.
