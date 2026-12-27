# YAML fixtures

What the site's strict YAML reader makes of each snippet, so the entry page's reader (`assets/js/entry/core.js`,
`readYaml`) can be held to it: `tests/test_yaml_fixtures.py` (Python, `scripts/core/problems.py` `read_yaml_text`)
writes and checks `<name>.expected.json`, and `tests/js/core.test.mjs` reads the same snippets in Node.

`<name>.expected.json` is `{"value": ...}` or `{"error": ...}`. A value is written with its type, so the two
languages cannot hide a difference (JSON alone cannot tell `1.0` from `1`, or the key `2` from `"2"`):
`{"str": "00"}`, `{"int": 7}`, `{"float": "9.0"}` (Python's repr), `{"bool": true}`, `{"null": true}`,
`{"seq": [...]}` and `{"map": [[key, value], ...]}` in the order written. An error is `"duplicate"` with the exact
problem (a key written twice: both readers word it the same) or `"invalid"` (the readers' own wording differs).

Rewrite them with `UPDATE_FIXTURES=1 python -m pytest tests/test_yaml_fixtures.py` and read the diff.

Known differences, kept out of these fixtures because no game file has them: a `<<` merge puts the merged keys where
the `<<` line is (Python puts them first); with two mistakes in one file the page names the first in the text (Python
may name a later one); an explicit tag other than `!!str`, `!!int`, `!!float`, `!!bool`, `!!null`, `!!seq` and `!!map`
is an error on the page (Python's reader knows a few more, such as `!!timestamp`); a whole number beyond
9,007,199,254,740,991 loses its last digits on the page (JavaScript numbers).
