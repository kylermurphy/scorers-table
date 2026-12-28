**This league:** {{options.periods}} periods of {{options.period_minutes}} minutes; a regular-season game level after the last period: {{options.overtime}} ("none": it is a tie; "overtime": one overtime, then a tie; "shootout": overtime, then a shootout; "shootout_only": straight to a shootout); a playoff game level after the last period: {{options.playoff_overtime}} ("sudden_death": overtime periods until a goal; "shootout": one overtime, then a shootout); overtime is {{options.overtime_minutes}} minutes; {{options.shootout_rounds}} shooters each in a shootout; times are written as {{options.clock}} ("elapsed": time played in the period; "remaining": time left on the scoreboard clock); shots against each goalie: {{options.goalie_shots}}.

**Times are always text in quotes**: `"4:12"`, `"12:09"`, never `4:12` without quotes (another reader turns it into a number). Copy the time as written; do not convert between time played and time left.

**If it is the printed sheet** (form ST-HO1; two sides of one page, so ask for both): page 1 has Scoring, Penalties, Goalie and score boxes; page 2 has the rosters (names may be pre-printed: leave out anyone crossed off), "shot first" and the Shots tables. **Team** is two tick boxes with team codes. A **B** in a penalty's # box is a bench penalty (`num: bench`); "Served by" is `served_by`. **Str** empty is even strength (leave `strength` out). In the Shots tables **Y** is `scored: true` and **N** is `false`. Times are written mm:ss: `04:12` may be copied as `"4:12"`.

**1. Game.** The two team names (`home`, `away`: whichever the sheet calls home and visitors; flag it if it does not say), the date, the game number if printed, and the scorekeeper as "First L." (first name and last initial only).

**2. Rosters.** One row per player who dressed, for each team, top to bottom: `name` as "First L." (never a full surname) and `num`, the jersey number (0 to 99; write `"00"` in quotes). Leave out rows with nothing written, and players crossed off. Read the two teams as separate sections: same-looking rows are different players. The goalies are roster rows too.

**3. Scoring.** One line per goal, **both teams in one list**, in the order written: `period` (1 to {{options.periods}}, or `OT`; `OT2` and `OT3` only for a playoff overtime that took more than one period), `time`, `side` (`home` or `away`), `num` (the scorer) and `assists` (a list of up to two jersey numbers, like `[4, 17]`; leave it out when there is none). Add `strength: PP` or `strength: SH` only if the sheet marks a power-play or short-handed goal, `en: true` for an empty-net goal, `ps: true` for a penalty-shot goal. Never write which goal won the game.

**4. Penalties.** One line each: `period`, `time`, `side`, `num` (or the word `bench` for a bench penalty, with `served_by`, the number of who served it), `infraction` as written ("Tripping") and `minutes`.

**5. Goalies.** For each team, each goalie who played: `num` and `ga` (goals against, as written). Add `shots` only if this league records shots ("recorded" above). If a team used two goalies, put `decision: true` on the one who got the win or loss; with one goalie leave `decision` out.

**6. Shootout.** Only if there was one: `first` (the team that shot first) and each team's shooters in order, `{num: 12, scored: true}` or `false`.

**7. Score boxes.** For each team: `periods` (one number per period, as written), `ot` (overtime goals: `0` for a scoreless overtime, `~` if not played), `so` (`1` for the shootout winner and `0` for the other team, `~` if there was none) and `final`.

**8. Cross-check, then flag.** Each period box equals the goal lines of that period for that team; the final equals periods plus overtime plus shootout; each team's goals against (the `ga` boxes added up) equals the other team's goals, not counting empty-net goals and the shootout; every number in the goals, penalties and goalies is on that team's roster; times are inside the period and in order. **Don't change a reading to make a check pass**: look again, keep what is written, and flag the box most likely wrong with what you found. A digit you cannot tell apart (1/7, 3/8, 4/9, 5/6, 0/6/8, 2/7) is a flag.

**Your answer.** First the check picture (or where you found each part) and anything about the photo that limits the reading. Then every flagged box, one line each. Then **one YAML code block**, the game file, in this shape (use what is on your sheet; leave out `game_id` and `date` if the sheet has none, and `penalties`, `shootout` or `review` if empty):

```yaml
game_id: 2026-11-05-1
date: 2026-11-05
status: draft
home: Rapids
away: Pines
scorekeeper: Pat S.
sheet:
  roster:
    home:
      - {name: Len T., num: 31}
      - {name: Barry S., num: 4}
    away:
      - {name: Murray B., num: 1}
      - {name: Wayne K., num: 9}
  goals:
    - {period: 1, time: "4:12", side: home, num: 4}
    - {period: 2, time: "9:38", side: away, num: 9, strength: PP}
  penalties:
    - {period: 2, time: "8:00", side: home, num: 4, infraction: Tripping, minutes: 2}
  goalies:
    home: [{num: 31, ga: 1}]
    away: [{num: 1, ga: 1}]
  score:
    home: {periods: [1, 0, 0], ot: ~, so: ~, final: 1}
    away: {periods: [0, 1, 0], ot: ~, so: ~, final: 1}
review:
  - {at: sheet.goals.0.time, note: "4:12 or 4:17? Looks like 4:12"}
```

**Flags** (`review`) name one box, counting rows, lines, assists, periods and shots from 0: `sheet.roster.home.2.num` (also `.name`), `sheet.goals.3.period` (also `.time`, `.side`, `.num`, `.assists.1`, `.strength`, `.en`, `.ps`), `sheet.penalties.0.num` (also `.period`, `.time`, `.side`, `.served_by`, `.infraction`, `.minutes`), `sheet.goalies.away.0.ga` (also `.num`, `.shots`, `.decision`), `sheet.shootout.first`, `sheet.shootout.home.1.scored` (also `.num`), `sheet.score.home.periods.1` (also `ot`, `so`, `final`). For the team names, date or scorekeeper use `home`, `away`, `date` or `scorekeeper`.
