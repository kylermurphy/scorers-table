# Paste fixtures (docs/stage-7-spec.md, section 5.2)

Made-up chat answers and what the entry page's importer (`assets/js/entry/import.js`) should make of them.

* `context.yml`: the two teams, the players and the schedule rows the answers are matched against.
* `<name>.txt`: the whole answer as pasted: prose around one YAML code block, with team names, `{name, num}`
  rows instead of player ids, and sometimes no `game_id`.
* `<name>.expected.yml`:
  * `matches`: one entry per roster row, in order: `at` (the row's player box, from the top of the file), `player`
    (the id picked, or `null` when none or more than one fits) and `status` (`matched`: number and name agree;
    `check`: only one player fits the number or the name; `unmatched`);
  * `flags`: the paths the opened draft has in `review` (the chat's own, and the importer's on every row that is not
    `matched`), in any order; their notes are the page's own words and are not compared;
  * `file`: the draft the page opens, without its `review` list. Team names become ids, a matched row gets
    `player:` instead of `name:`, an unmatched one keeps its `name:`, `date` is dropped, `status` is `draft`. A number
    that was not written is not filled in.

`tests/test_basketball_paste.py` checks that each expected draft is one the rules accept (errors only where a flag
already points, or at a jersey number that was not written).
