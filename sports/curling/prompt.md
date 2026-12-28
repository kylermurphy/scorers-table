**This league:** {{options.ends}} ends; extra ends: {{options.extra_end}} ("playoffs": only a playoff game that is level
after the last end goes on to an extra end, a regular-season game is a tie; "always": every level game does); lineups:
{{options.lineups}} ("recorded": copy each rink's players; "none": leave `lineups` out).

A **curling score card** has a box per end for each rink. A rink is a team of four (lead, second, vice, skip). Only one
rink scores in an end, or nobody does (a blank end). The **hammer** is the last stone of an end.

**The league's printed card (form ST-CU1).** If the card says "Curling score card" with that code at the foot, it has,
from the top: the rinks (**Home** is `home`, **Visitors** is `away`); **Hammer in end 1** with a tick box beside each
rink; the card, one row per rink: the **Ends** boxes, then the **Extra ends** boxes and the **Total** on the same row;
**Shook hands** (the ticked rink is the one that conceded) and **Time called** tick boxes; and a lineup table for each
rink (rows numbered 1 to 4: Player, Position, Spare for), lead first. An empty tick box or extra-end box means nothing happened: leave it out.

**1. Game.** The two rink names as written (`home` is the rink listed first on the card, `away` the second; flag it if
you cannot tell), the date, the game number if printed, and the scorekeeper as "First L.".

**2. Hammer.** Which rink had the hammer (last stone) in end 1: the LSFE ("last stone first end") or hammer box, or a
mark beside one rink's name. `hammer: home` or `away`. A card that marks the hammer in every end is copied by its first
mark only. If nothing says, leave it out and flag `hammer`: never work it out from the scores.

**3. End boxes.** For each rink, exactly {{options.ends}} entries, end 1 first: the points scored in that end (0 for the
rink that did not score, 0 to 8), and `X` (capital) for an end not played. Some cards are a numbered "curling
scoreboard", where the end number is written under the rink's running total instead of the points in an end box. If so,
turn each entry into points per end (the difference from the rink's previous total; an end in neither row is blank), say
so, and flag every box you worked out. Read one rink's row left to right, then the other. A box you cannot read (1/7,
3/8, 4/9, 5/6, 0/6) is a flag.

**4. Extra ends.** Only if the card has boxes filled beyond the last scheduled end (often labelled EE): one box per rink
for each extra end, `extra: {home: [..], away: [..]}`. Leave `extra` out when there are none.

**5. How it stopped.** If the card says the rinks shook hands (a concession), give `conceded: home` or `away` (the rink
that conceded, only if the card says which). If it says ice time ran out, give `time_called: true`. Otherwise leave
both out. Never guess one from the scores: flag `conceded` if ends are unplayed and nothing says why.

**6. Totals.** Each rink's Total box, as written: `final: {home: 7, away: 5}`.

**7. Lineups.** Only when this league records them. For each rink, one row per player in throwing order (lead first):
`{name: "First L.", position: lead}`, with `position` one of `lead`, `second`, `vice` (or third) or `skip`. A spare is a
row, not an extra one: add `spare_for: "First L."` with the regular player they replaced when the card says so.

**8. Cross-check, then flag.** Each rink's Total should equal its ends plus its extra ends; no end has points for both
rinks; an `X` is in both rows and nothing follows it. **Don't change a reading to make a check pass**: look again, keep
what is written, and flag the box most likely wrong with what you found.

**Your answer.** First the check picture (or where you found each part) and anything about the photo that limits the
reading. Then every flagged box, one line each. Then **one YAML code block**, the game file, in this shape (use what is
on your card; leave out `game_id` and `date` if the card has none, and `extra`, `conceded`, `time_called` or `review`
if empty; an example with 8 ends and 4-player rinks):

```yaml
game_id: 2026-12-01-1
date: 2026-12-01
status: draft
home: Button Pushers
away: Hurry Hard
scorekeeper: Pat S.
sheet:
  hammer: away
  ends:
    home: [0, 0, 1, 1, 0, 3, X, X]
    away: [0, 2, 0, 0, 1, 0, X, X]
  conceded: away
  final: {home: 5, away: 3}
  lineups:
    home:
      - {name: Carol D., position: lead}
      - {name: Ken W., position: second}
      - {name: Linda F., position: vice}
      - {name: Doug H., position: skip}
    away:
      - {name: Pat O., position: lead}
      - {name: Ron M., position: second, spare_for: Brian S.}
      - {name: Joanne T., position: vice}
      - {name: Wayne B., position: skip}
review:
  - {at: sheet.ends.home.5, note: "3 or 8? Looks like 3"}
```

**Flags** (`review`) name one box, counting ends and rows from 0: `sheet.hammer`, `sheet.ends.home.2` (end 3; also
`away`), `sheet.extra.away.0`, `sheet.conceded`, `sheet.time_called`, `sheet.final.home`,
`sheet.lineups.home.1.player` (the name; also `.position` and `.spare_for`). For the rink names, date or scorekeeper use
`home`, `away`, `date` or `scorekeeper`.
