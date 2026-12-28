# Paste fixtures (docs/stage-7-spec.md, section 5.2)

Made-up chat answers and what the entry page's importer (`assets/js/entry/import.js`) should make of them.

* `context.yml`: the two teams, the players and the schedule rows the answers are matched against.
* `<name>.txt`: the whole answer as pasted: prose around one YAML code block, with team names and `{name, num}`
  roster rows instead of player ids, sometimes without `game_id`.
* `<name>.expected.yml`: `matches` (one per roster row: `at`, `player`, `status`), `flags` (the paths the opened draft
  has in `review`) and `file` (the draft without its `review` list).
