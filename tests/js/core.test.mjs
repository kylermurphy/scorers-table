// The entry page's shared core (assets/js/entry/core.js) against the shared fixtures, so it says exactly what the
// Python build says: the YAML reader (tests/fixtures/yaml/), the envelope and the standings' check
// (tests/fixtures/envelope/), dump round trips over every fixture file, and Python's repr, "Did you mean" and problem
// order. Run: node --test "tests/js/*.test.mjs"
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const core = require(path.join(ROOT, "assets/js/entry/core.js"));
const read = (...parts) => readFileSync(path.join(ROOT, ...parts), "utf8");
const yaml = (...parts) => {
  const { data, problems } = core.readYaml(read(...parts));
  assert.deepEqual(problems, [], parts.join("/"));
  return data;
};

/** The value with its type spelled out, as tests/test_yaml_fixtures.py writes it. */
function typed(v) {
  if (v === null) return { null: true };
  if (typeof v === "boolean") return { bool: v };
  if (v instanceof core.PyFloat) return { float: core.floatRepr(v.valueOf()) };
  if (typeof v === "number") return { int: v };
  if (typeof v === "string") return { str: v };
  if (Array.isArray(v)) return { seq: v.map(typed) };
  if (v instanceof Map) return { map: [...v].map(([k, x]) => [typed(k), typed(x)]) };
  throw new Error(`not a YAML value: ${v}`);
}

/** typed(), with each block's keys sorted: Python's == on dicts, which ignores the order of keys. */
function unordered(v) {
  const t = typed(v);
  const sort = (x) => {
    if (x.seq) return { seq: x.seq.map(sort) };
    if (x.map) return { map: x.map.map(([k, y]) => [k, sort(y)]).sort((a, b) => (JSON.stringify(a[0]) < JSON.stringify(b[0]) ? -1 : 1)) };
    return x;
  };
  return sort(t);
}

// ------------------------------------------------------------------ the YAML reader

test("js-yaml is the pinned release (4.3.3), byte for byte, with its licence", () => {
  const sha = createHash("sha256").update(readFileSync(path.join(ROOT, "assets/js/lib/js-yaml.min.js"))).digest("hex");
  assert.equal(sha, "51ab4b7f187cc9b410a061a2e28d5800cac6b43a69d4a5fa8f6ce6f02b2f83a1");
  assert.match(read("assets/js/lib/js-yaml.LICENSE.txt"), /MIT License/);
});

const YAML_DIR = path.join(ROOT, "tests/fixtures/yaml");
const YAML_CASES = readdirSync(YAML_DIR).filter((f) => f.endsWith(".yml")).map((f) => f.slice(0, -4)).sort();

test("there are YAML cases", () => assert.ok(YAML_CASES.length >= 20));

for (const name of YAML_CASES) {
  test(`yaml: ${name}`, () => {
    const expected = JSON.parse(read("tests/fixtures/yaml", `${name}.expected.json`));
    const { data, problems } = core.readYaml(readFileSync(path.join(YAML_DIR, `${name}.yml`), "utf8"));
    if ("value" in expected) {
      assert.deepEqual(problems, []);
      assert.deepEqual(typed(data), expected.value);
    } else if (expected.error === "duplicate") {
      assert.deepEqual(problems.map(({ level, at, message }) => ({ level, at, message })), expected.problems);
    } else {
      assert.equal(problems.length, 1);
      assert.match(problems[0].message, /^This file is not valid YAML/);
    }
  });
}

test("number-like keys keep their order and type; Map lookups follow Python", () => {
  const data = core.parseYaml("running: {10: 4, 2: 23, '3': x, 4: y}\n");
  const running = data.get("running");
  assert.deepEqual([...running.keys()], [10, 2, "3", 4]);
  assert.equal(running.get(2), 23);
  assert.equal(running.get("3"), "x");
  assert.equal(running.get(3), undefined);
  assert.equal(core.mapGet(core.parseYaml("{1: a}"), true), "a");      // True == 1 in Python
  assert.ok(!core.mapHas(core.parseYaml("{1: a}"), "1"));
});

test("a decimal is never a whole number", () => {
  const v = core.parseYaml("9.0");
  assert.ok(v instanceof core.PyFloat && !core.isInt(v) && core.isNumber(v));
  assert.equal(v + 1, 10);
  assert.equal(core.pyRepr(v), "9.0");
  assert.ok(core.isInt(core.parseYaml("-0")) && Object.is(core.parseYaml("-0"), 0));
});

// ------------------------------------------------------------------ Python's repr, suggest and problem order

test("pyRepr writes text and numbers exactly as Python's repr does", () => {
  const texts = [["abc", "'abc'"], ["it's", "\"it's\""], ["say \"hi\"", "'say \"hi\"'"], ["both ' and \"", "'both \\' and \"'"],
    ["tab\tnl\n", "'tab\\tnl\\n'"], ["\u0007bell", "'\\x07bell'"], ["nb\u00a0sp", "'nb\\xa0sp'"], ["zw\u200b", "'zw\\u200b'"],
    ["é", "'é'"], ["🏒", "'🏒'"], ["back\\slash", "'back\\\\slash'"], ["\ud7ff", "'\\ud7ff'"], ["😀", "'😀'"]];
  for (const [value, repr] of texts) assert.equal(core.pyRepr(value), repr, value);
  const floats = [[9, "9.0"], [1.5, "1.5"], [-0, "-0.0"], [0.1, "0.1"], [1e16, "1e+16"], [1e-5, "1e-05"], [0.0001, "0.0001"],
    [123456789.125, "123456789.125"], [12345678901234567, "1.2345678901234568e+16"], [2.5e-7, "2.5e-07"], [100, "100.0"],
    [1e22, "1e+22"], [-3.25, "-3.25"]];
  for (const [value, repr] of floats) assert.equal(core.pyRepr(new core.PyFloat(value)), repr, repr);
  assert.equal(core.pyRepr(null), "None");
  assert.equal(core.pyRepr([1, true, null, "a", new core.PyFloat(2)]), "[1, True, None, 'a', 2.0]");
  assert.equal(core.pyRepr(new Map([["a", 1], [2, [3]]])), "{'a': 1, 2: [3]}");
  assert.equal(core.pyStr(2), "2");
  assert.equal(core.pyStr("x"), "x");
  assert.equal(core.joinPath("sheet", "", 3, null, "pts"), "sheet.3.pts");
});

test("suggest picks what Python's difflib picks", () => {
  const cases = [["chekced_by", ["game_id", "status", "home", "away", "checked_by", "scorekeeper"], "checked_by"],
    ["2026-11-05-3", ["2026-11-05-1", "2026-11-05-2", "2026-11-12-1"], "2026-11-05-2"], ["stauts", ["game_id", "status"], "status"],
    ["drft", ["draft"], "draft"], ["abc", ["xyz"], null], ["ab", ["ba", "ab "], "ab "], ["team", ["tame", "meat", "teams"], "teams"],
    ["q5", ["q1", "q2", "q3", "q4", "ot", "final"], null]];
  for (const [word, options, want] of cases) assert.equal(core.suggest(word, options), want, word);
});

test("sortProblems orders as sort_problems does", () => {
  const p = (level, at, message, file = "") => core.problem(level, at, message, file);
  const sorted = core.sortProblems([p("warning", "a.2", "m"), p("error", "b.10", "m"), p("error", "b.2", "z"), p("error", "b.2", "a"),
    p("error", "", "x", "data/x/games/a.yml"), p("error", "3", "x", "data/x/teams.yml"), p("error", "1.name", "x", "data/x/schedule.csv"),
    p("warning", "", "x", "league.yml")]);
  assert.deepEqual(sorted.map((x) => [x.level, x.at, x.message, x.file]), [["error", "b.2", "a", ""], ["error", "b.2", "z", ""],
    ["error", "b.10", "m", ""], ["error", "3", "x", "data/x/teams.yml"], ["error", "1.name", "x", "data/x/schedule.csv"],
    ["error", "", "x", "data/x/games/a.yml"], ["warning", "", "x", "league.yml"], ["warning", "a.2", "m", ""]]);
  assert.throws(() => core.problem("info", "", "x"));
});

// ------------------------------------------------------------------ the envelope and the standings' check

const ENV_DIR = path.join(ROOT, "tests/fixtures/envelope");
const ENV_CASES = readdirSync(ENV_DIR).filter((f) => f.endsWith(".yml") && !["context.yml", "standings.yml"].includes(f))
  .map((f) => f.slice(0, -4)).sort();
const envContext = core.toPlain(yaml("tests/fixtures/envelope/context.yml"));
const rows = new Map(envContext.rows.map((r) => [r.game_id, { type: "regular", status: "", teams_known: true, ...r }]));

test("there are envelope cases", () => assert.ok(ENV_CASES.length >= 40));

for (const name of ENV_CASES) {
  test(`envelope: ${name}`, () => {
    const expected = JSON.parse(read("tests/fixtures/envelope", `${name}.expected.json`));
    const file = yaml("tests/fixtures/envelope", `${name}.yml`);
    const fixture = core.toPlain(file.get("fixture"));
    const photos = new Set(envContext.photos);
    const { envelope, problems } = core.checkEnvelope(file.get("file"), { stem: fixture.stem, folder: fixture.folder, rows,
      rejected: envContext.rejected, photoExists: fixture.photos === false ? null : (p) => photos.has(p) });
    assert.deepEqual(problems.map(({ level, at, message }) => ({ level, at, message })), expected.problems);
    assert.deepEqual({ ...envelope, row: envelope.row ? envelope.row.game_id : null, sheet: core.toPlain(envelope.sheet) },
      expected.envelope);
  });
}

test("standings: the check of a finished score", () => {
  const cases = core.toPlain(yaml("tests/fixtures/envelope/standings.yml"));
  const got = cases.map((c) => ({ name: c.name, problems: core.scoreProblems({ final: c.final, final_at: c.final_at },
    c.game_type, c.ties).map(({ level, at, message }) => ({ level, at, message })) }));
  assert.deepEqual(got, JSON.parse(read("tests/fixtures/envelope/standings.expected.json")));
});

// ------------------------------------------------------------------ the whole file, as the build checks it

test("checkFile runs the envelope, the sport, readable, read and the standings' check like the build", () => {
  const stub = require(path.join(ROOT, "sports/stub/rules.js"));
  const sport = core.toPlain(yaml("sports/stub/sport.yml"));
  const fixtures = core.toPlain(yaml("sports/stub/fixtures/context.yml"));
  const season = { rows: new Map([["2026-11-05-1", { game_id: "2026-11-05-1", home: "otters", away: "ravens", type: "playoff" }]]),
    sport, options: core.optionDefaults(sport), teams: fixtures.teams, players: fixtures.players, ties: true };
  const text = "game_id: 2026-11-05-1\nstatus: final\nhome: otters\naway: ravens\nchecked_by: Lee M.\n" +
    "sheet:\n  periods: {home: [10, 10], away: [10, 10]}\n  final: {home: 20, away: 20}\n";
  const result = core.checkFile(core.parseYaml(text), { stem: "2026-11-05-1", season, rules: stub, file: "data/x/games/2026-11-05-1.yml" });
  assert.deepEqual(result.problems, [core.problem("error", "sheet.final.home", "A playoff game cannot end tied (20-20); " +
    "check the Final boxes and the overtime boxes.", "data/x/games/2026-11-05-1.yml")]);
  assert.equal(result.context.game_type, "playoff");
  assert.deepEqual(result.reading.score.final, { home: 20, away: 20 });
  const draft = core.checkFile(core.parseYaml(text.replace("final\n", "draft\n").replace("  final: {home: 20, away: 20}\n", "")),
    { stem: "2026-11-05-1", folder: "drafts", season, rules: stub });
  assert.deepEqual(draft.problems.map((p) => [p.level, p.at]), [["warning", "sheet.final"]]);
  assert.equal(draft.reading, null);
  const bad = core.checkFile(core.parseYaml(text.replace("[10, 10]}", "[10, 'x']}")), { stem: "2026-11-05-1", season, rules: stub });
  assert.deepEqual(bad.problems.map((p) => p.at), ["sheet.periods.away.1"]);
});

test("context builds Python's SportContext", () => {
  const ctx = core.context({ sport: { words: {} }, options: { periods: 2 }, teams: [{ id: "otters", name: "Otters", code: "OTT" }],
    players: [{ id: "ann-b", name: "Ann B.", team: "otters", number: "7" }, { id: "sam-p", name: "Sam P.", team: null, sub: true }],
    sides: { home: "otters", away: "ravens" }, game_type: "regular", folder: "drafts" });
  assert.equal(ctx.players.get("ann-b").label, "#7 Ann B.");
  assert.equal(ctx.players.get("sam-p").label, "Sam P.");
  assert.equal(ctx.players.get("sam-p").sub, true);
  assert.ok(!ctx.players.has(7));
  assert.equal(ctx.teams.get("otters").slot, 1);
  assert.equal(core.replace(ctx, { folder: "games" }).folder, "games");
  assert.equal(ctx.folder, "drafts");
  assert.ok(Object.isFrozen(ctx));
});

// ------------------------------------------------------------------ dump

function fixtureFiles() {
  const out = [];
  for (const id of readdirSync(path.join(ROOT, "sports"))) {
    const dir = path.join(ROOT, "sports", id, "fixtures");
    if (!existsSync(dir)) continue;
    for (const f of readdirSync(dir)) if (f.endsWith(".yml")) out.push([id, path.join(dir, f)]);
  }
  for (const f of readdirSync(ENV_DIR)) if (f.endsWith(".yml")) out.push([null, path.join(ENV_DIR, f)]);
  return out.sort();
}

test("dump gives back what it was given, for every fixture file of every sport", () => {
  const specs = {};
  for (const [id, file] of fixtureFiles()) {
    if (id && !(id in specs)) {
      const sheet = path.join(ROOT, "sports", id, "sheet.yml");
      specs[id] = existsSync(sheet) ? core.toPlain(core.parseYaml(readFileSync(sheet, "utf8"))) : null;
    }
    const data = core.parseYaml(readFileSync(file, "utf8"));
    for (const sides of [["home", "away"], ["away", "home"]]) {
      const text = core.dump(data, { sheet: id ? specs[id] : null, sides });
      const again = core.parseYaml(text);
      assert.deepEqual(unordered(again), unordered(data), file);
      assert.equal(core.dump(again, { sheet: id ? specs[id] : null, sides }), text, `${file}: a second dump changes it`);
    }
  }
});

test("dump writes a game file the way the README does, in sheet order", () => {
  const spec = core.toPlain(yaml("sports/stub/sheet.yml"));
  const file = core.parseYaml(
    "sheet:\n  players:\n    away: [{pts: 4, player: tom-w}]\n    home: [{player: ann-b, pts: 9}, {player: joe-k}]\n" +
    "  final: {away: 20, home: 21}\n  periods: {away: [11, 9], home: [12, 9]}\n  zzz: 1\n" +
    "checked_by: Lee M.\naway: ravens\nhome: otters\nstatus: final\ngame_id: 2026-11-05-1\n" +
    "notes: [{text: 'Late start: 10 minutes.'}]\nscorekeeper: '00'\n");
  assert.equal(core.dump(file, { sheet: spec }), [
    "game_id: 2026-11-05-1",
    "status: final",
    "home: otters",
    "away: ravens",
    'scorekeeper: "00"',
    "checked_by: Lee M.",
    "notes:",
    '  - {text: "Late start: 10 minutes."}',
    "sheet:",
    "  periods:",
    "    home: [12, 9]",
    "    away: [11, 9]",
    "  final: {home: 21, away: 20}",
    "  players:",
    "    home:",
    "      - {player: ann-b, pts: 9}",
    "      - {player: joe-k}",
    "    away:",
    "      - {player: tom-w, pts: 4}",
    "  zzz: 1",
    ""].join("\n"));
  assert.match(core.dump(file, { sheet: spec, sides: ["away", "home"] }), /periods:\n {4}away: \[11, 9\]\n {4}home/);
});

test("dump quotes what another reader could take for a number, a date or true/false, and leaves omit values out", () => {
  const file = new Map([["sheet", new Map([["t", new Map([["a", "4:12"], ["b", "00"], ["c", "007"], ["d", "yes"], ["e", "2026-11-05"],
    ["f", "1e5"], ["g", "Ann B."], ["h", ""], ["i", "a # b"], ["j", "- x"], ["k", new core.PyFloat(1e-5)], ["l", "O’Neil"],
    ["m", "line\nbreak"], [7, "seven"], ["8", "text eight"]])]])]]);
  const text = core.dump(file);
  assert.equal(text, 'sheet:\n  t: {a: "4:12", b: "00", c: "007", d: "yes", e: "2026-11-05", f: "1e5", g: Ann B., h: "", ' +
    'i: "a # b", j: "- x", k: 1.0e-05, l: O’Neil, m: "line\\nbreak", 7: seven, "8": text eight}\n');
  assert.deepEqual(typed(core.parseYaml(text)), typed(file));
  const spec = { blocks: ["players"], sections: [{ id: "players", kind: "rows", path: "players", count: 2, columns: [
    { key: "num", input: "jersey" }, { key: "fouls", input: "tally", omit: 0 }, { key: "ft", input: "marks", omit: "" }] }] };
  const rowsFile = core.parseYaml("sheet: {players: {home: [{ft: '', num: 4, fouls: 0}, {fouls: 2, ft: MX, num: 00}]}}");
  assert.equal(core.dump(rowsFile, { sheet: spec }),
    'sheet:\n  players:\n    home:\n      - {num: 4}\n      - {num: "00", fouls: 2, ft: MX}\n');
});
