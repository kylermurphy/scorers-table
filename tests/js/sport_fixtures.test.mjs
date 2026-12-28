// Every sport's rules.js against the sport's shared fixtures (docs/stage-7-spec.md 3.3): the same cases, problems
// (level, path, message, in order) and readings the Python tests check (tests/test_<sport>_fixtures.py). A sport is
// found by itself: any sports/<id>/ with a rules.js and fixtures/context.yml. Run: node --test tests/js/
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const core = require(path.join(ROOT, "assets/js/entry/core.js"));
const SPORTS = path.join(ROOT, "sports");

function yamlFile(file) {
  const { data, problems } = core.readYaml(readFileSync(file, "utf8"), file);
  assert.deepEqual(problems, [], `${file} does not read`);
  return data;
}

/** The reading as plain JSON (PyFloat as numbers), the way expected.json holds it. */
const plain = (value) => JSON.parse(JSON.stringify(value));

export function sportsWithRules() {
  return readdirSync(SPORTS).filter((id) => existsSync(path.join(SPORTS, id, "rules.js")) &&
    existsSync(path.join(SPORTS, id, "fixtures", "context.yml"))).sort();
}

for (const id of sportsWithRules()) {
  const folder = path.join(SPORTS, id, "fixtures");
  const rules = require(path.join(SPORTS, id, "rules.js"));
  const sport = core.toPlain(yamlFile(path.join(SPORTS, id, "sport.yml")));
  const context = core.toPlain(yamlFile(path.join(folder, "context.yml")));
  const cases = readdirSync(folder).filter((f) => f.endsWith(".yml") && f !== "context.yml").map((f) => f.slice(0, -4)).sort();
  const skipped = [];

  test(`${id}: rules.js has check, read and (optionally) readable`, () => {
    assert.equal(typeof rules.check, "function");
    assert.equal(typeof rules.read, "function");
    if ("readable" in rules) assert.equal(typeof rules.readable, "function");
    assert.ok(cases.length > 0, "no fixtures");
  });

  for (const name of cases) {
    const file = yamlFile(path.join(folder, `${name}.yml`));
    const fixture = core.toPlain(file.get("fixture"));
    if (fixture.python_only) {
      skipped.push(name);
      continue;
    }
    test(`${id}: ${name}`, () => {
      const expected = JSON.parse(readFileSync(path.join(folder, `${name}.expected.json`), "utf8"));
      const options = { ...core.optionDefaults(sport), ...context.options, ...fixture.options };
      const ctx = core.context({ sport, options, teams: context.teams, players: context.players, sides: context.sides,
        game_type: fixture.game_type, folder: fixture.folder });
      const sheet = file.get("sheet");
      const before = core.dump(sheet);
      const problems = rules.check(sheet, ctx);
      assert.deepEqual(problems.map(({ level, at, message }) => ({ level, at, message })), expected.problems);
      assert.equal(core.dump(sheet), before, "check() changed the sheet");
      let reading = null;
      if (core.readable(rules, sheet, ctx, problems)) {
        reading = plain(rules.read(sheet, ctx));
        if (expected.reading && !("team_lines" in expected.reading)) {
          assert.deepEqual(reading.team_lines, {});
          delete reading.team_lines;
        }
      }
      assert.deepEqual(reading, expected.reading);
    });
  }

  if (skipped.length) test(`${id}: python_only cases, not run in Node: ${skipped.join(", ")}`, () => {});
}
