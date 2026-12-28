# Paste fixtures (docs/stage-7-spec.md, section 5.2)

Made-up chat answers and what the entry page's importer (`assets/js/entry/import.js`) should make of them.

* `context.yml`: the rinks, the players and the schedule rows the answers are matched against.
* `<name>.txt`: the whole answer as pasted: prose around one YAML code block, with rink names, `name:` rows instead of
  player ids, and sometimes no `game_id`.
* `<name>.expected.yml`: `matches` (one entry per player box filled, in order: `at`, `player`, `status`), `flags` (the
  draft's `review` paths, in any order) and `file` (the draft the page opens, without `review`), or `candidates` when
  two games fit.

Curlers wear no numbers, so a name alone picks a player only when one fits, and is always marked `check`. An answer
with no date for two rinks that play twice asks which game (`candidates`).
