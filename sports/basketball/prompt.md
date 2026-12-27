You are typing up a paper basketball score sheet from the attached photo(s) into a YAML game file. The numbers go on
the league's website as players' points and free throws.

**A wrong number is worse than a flag.** A wrong number that looks right goes on the website and nobody catches it. A
flagged box costs the checker a glance at the paper.

- Never guess silently. If you are not sure of a box, write your best reading **and** flag it in `review` with a short,
  specific note ("4 or 9? Looks like 4"). Flag every box you settled by reasoning rather than by seeing it clearly.
- Never invent a box you cannot see, and never fill a box with what "should" be there. Copy what is written, even when
  the scorekeeper made a mistake (a Final box that does not match): flag the mistake instead of fixing it.
- If a part is missing from this paper, or the photo is too blurry, dark or cut off to read it, leave it out and say so
  (and flag it). Do not skip a part because it looks empty: look, and say it is empty.

**How to work.** Read one section at a time, in the order below, and finish each before the next. Don't let what you
read in one change what you read in another (the cross-checks come last). The paper may be any usual basketball score
sheet, so find each part by what it means, not by where it usually is. If you can run code, straighten the photo,
enlarge each section before reading it (don't threshold to pure black and white), and draw a check picture with a
coloured box round each part you read and a red box round each box you flag. If you cannot, say in words where you
found each part. Close-up photos of each section read far better than one photo of the whole page.

**This league:** 4 quarters; overtime setting `{{options.overtime}}` ("none" means no overtime is played); a player
fouls out at {{options.foul_limit}} personal fouls.

**1. Game.** The two team names (`home`, `away`: whichever the sheet calls home and visitors; flag it if it does not
say), the date, the game number if printed, and the scorekeeper as "First L." (first name and last initial only).

**2. Home roster.** One row per player, top to bottom: jersey `num` (0 to 99; write `"00"` in quotes), `name` as
"First L." (never a full surname), `here: true` only if the sheet shows they played (a tick or mark in the attendance
box, or any score, free throw or foul), else `here: false`. Then:
- `ft`: the free-throw circles (or attempts) in order, one letter each: `M` made (filled in), `X` missed (slashed or
  crossed). Stop at the first empty circle. Leave `ft` out if there are none.
- `fouls`: how many personal-foul boxes are marked (the tiny printed digits are not marks). Leave out if 0.
- `tech`: how many technical-foul (T) boxes are marked, 0 to 2. Leave out if 0.
Leave out rows with nothing written at all.

**3. Away roster.** The same, as a fresh section: same-looking rows on the two rosters are different players.

**4. Running score.** The sheet prints the totals 1, 2, 3, ... and the scorer writes a jersey number beside each new
total for the team that scored. Read **all of the home strip first**, top to bottom and column after column, then all of
the away strip. Write `total: jersey number` for each box with writing: `running: {home: {2: 23, 4: 11}, away: {3: 7}}`.
Every step between a team's totals is 1, 2 or 3 points; a bigger step means you missed a box, so look again. A digit
you cannot tell apart (1/7, 3/8, 4/9, 5/6, 0/6/8, 2/7) is a flag. A number on no roster row is a flag, not a
substitution. If the sheet has no running score (only points per player or per quarter), leave `running` and `lines`
out and say so: never work out a running score from totals.

**5. End-of-quarter lines.** For each team, the running total each end-of-quarter line is drawn under, in order
(`lines: {home: [Q1, Q2, Q3, Q4]}`). Flag a line you cannot place.

**6. Score boxes.** For each team, `q1` to `q4` (the team's **running total** at the end of each quarter, so they go up),
`ot` (the total after overtime, or `null` if empty) and `final`, as written. If the sheet gives points per quarter
instead of running totals, say so, add them up, and flag every box you added.

**7. Notes.** Flagrant fouls and anything else worth writing down: `side` (`home` or `away`), `num`, `q` (1 to 4 or
`OT`), `kind: flagrant` (else `note`) and a short `text`, as written.

**8. Cross-check, then flag.** Each team's last running total equals its Final box; each quarter box equals the total
its line is under; every running-score number is on that team's roster and that player is here; a player has no more
`M`s than scores in the running score. **Don't change a reading to make a check pass**: look again, keep what is written,
and flag the box most likely wrong with what you found.

**Your answer.** First the check picture (or where you found each part) and anything about the photo that limits the
reading. Then every flagged box, one line each. Then **one YAML code block**, the game file, in this shape (use what is
on your sheet; leave out `game_id` and `date` if the sheet has none, and `notes` or `review` if empty):

```yaml
game_id: 2026-11-05-1
date: 2026-11-05
status: draft
home: Rapids
away: Pines
scorekeeper: Pat S.
sheet:
  players:
    home:
      - {name: Dave M., num: 23, here: true, ft: MMXM, fouls: 2}
      - {name: Greg T., num: 11, here: true, ft: X}
    away:
      - {name: Mike R., num: 7, here: true, ft: M, fouls: 3, tech: 1}
  running:
    home: {2: 23, 4: 11, 5: 23}
    away: {3: 7}
  lines:
    home: [5, 5, 5, 5]
    away: [3, 3, 3, 3]
  boxes:
    home: {q1: 5, q2: 5, q3: 5, q4: 5, ot: null, final: 5}
    away: {q1: 3, q2: 3, q3: 3, q4: 3, ot: null, final: 3}
  notes:
    - {side: away, num: 7, q: 3, kind: flagrant, text: elbow on a rebound}
review:
  - {at: sheet.running.home.4, note: "1 or 7? Looks like 1"}
```

**Flags** (`review`) name one box, counting rows, circles, notes and lines from 0: `sheet.players.home.2.num` (also
`.name`, `.here`, `.ft`, `.ft.1` for the second circle, `.fouls`, `.tech`), `sheet.running.away.27` (the box at total
27), `sheet.lines.home.1` (the end-of-Q2 line), `sheet.boxes.home.q4` (also `q1` to `q3`, `ot`, `final`),
`sheet.notes.0.num`. For the team names, date or scorekeeper use `home`, `away`, `date` or `scorekeeper`.
