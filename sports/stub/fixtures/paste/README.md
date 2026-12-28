# Paste fixtures (docs/stage-7-spec.md, section 5.2)

Made-up chat answers and what the entry page's importer (`assets/js/entry/import.js`) makes of them;
`tests/js/sheet.test.mjs` runs every sport's `fixtures/paste/` the same way.

* `context.yml`: the league options, the teams, the players and the schedule rows the answers are matched against.
* `<name>.txt`: the whole answer as pasted (prose around a YAML code block, or the YAML alone).
* `<name>.expected.yml`, one of:
  * `error`: a part of the message the page shows when the answer cannot be opened;
  * `candidates`: the game ids that fit when more than one does (the page asks which one);
  * `matches` (`at`, `player`, `status`: `matched`, `check` or `unmatched`, in order), `flags` (the paths of the
    draft's `review` list, in any order) and `file` (the draft without its `review` list).
