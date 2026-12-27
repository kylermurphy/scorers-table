// The entry page's model of a sheet (assets/js/entry/sheet.js) and the paste importer (import.js), on every sport
// that has a sheet.yml (docs/stage-7-spec.md 2.5 test 4, the round trip, 5.2's paste fixtures):
//   * every problem in every expected.json lands on the page (a box, a row, a side or a section), never in
//     "Other problems", except the cases in OTHER that test an unknown key or side;
//   * every fixture without errors, written again box by box through the page's model, gives the same sheet, and
//     the saved file reads back to the same file;
//   * every sports/<id>/fixtures/paste/ case: the match list, the flags and the draft the page opens.
// Run: node --test tests/js/
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const core = require(path.join(ROOT, "assets/js/entry/core.js"));
const sheetLib = require(path.join(ROOT, "assets/js/entry/sheet.js"));
const importer = require(path.join(ROOT, "assets/js/entry/import.js"));
const SPORTS = path.join(ROOT, "sports");

// Problems that name no box of the sheet on purpose (an unknown key or side): "<sport>/<case>: <at>".
const OTHER = new Set([
  "stub/overtime-not-allowed: sheet.overtime", // a block this league's options leave off the sheet
  "stub/players-wrong: sheet.players.home.7.num",  // an unknown key in a row
  "stub/unknown-keys: sheet.fouls",            // an unknown block
  "stub/unknown-keys: sheet.2",                // a key that is a number
  "stub/unknown-keys: sheet.periods.neutral",  // an unknown side
  "basketball/total-off-the-sheet: sheet.running.home.251",   // a running-score box past the last one
  "basketball/total-off-the-sheet: sheet.running.home.x",     // a running-score box that is not a number
  "basketball/unknown-box-key: sheet.boxes.home.q5",
  "basketball/unknown-note-key: sheet.notes.0.when",
  "basketball/unknown-row-key: sheet.players.home.0.pts",
  "basketball/unknown-sheet-key: sheet.form",
  "basketball/unknown-side: sheet.boxes.zzz",
  "basketball/unknown-side: sheet.lines.zzz",
  "basketball/unknown-side: sheet.players.zzz",
  "basketball/unknown-side: sheet.running.zzz",
  "curling/ends-unknown-side: sheet.ends.zzz",
  "curling/extra-unknown-side: sheet.extra.zzz",
  "curling/final-unknown-key: sheet.final.third",
  "curling/lineup-five: sheet.lineups.home.4.position",   // a row past the fourth
  "curling/lineup-unknown-key: sheet.lineups.home.0.num",
  "curling/lineups-unknown-side: sheet.lineups.zzz",
  "curling/lineups-when-none: sheet.lineups", // a block this league leaves off the sheet
  "curling/unknown-keys: sheet.draw",
  "curling/unknown-keys: sheet.notes",
  "slopitch/batting-none-but-rows: sheet.batting",     // a block this league's options leave off the sheet
  "slopitch/batting-unknown-key: sheet.batting.home.2.sac",
  "slopitch/batting-unknown-side: sheet.batting.zzz",
  "slopitch/e-when-none: sheet.totals.away.e",         // a box this league's options leave off the sheet
  "slopitch/h-when-none: sheet.totals.home.h",         // the same
  "slopitch/h-when-none: sheet.totals.away.h",         // the same
  "slopitch/order-with-line: sheet.batting.home.0.ab", // a column this league's options leave off the sheet
  "slopitch/runs-unknown-side: sheet.runs.zzz",
  "slopitch/totals-unknown-key: sheet.totals.away.hr",
  "slopitch/totals-unknown-side: sheet.totals.zzz",
  "slopitch/unknown-keys: sheet.umpire",
  "hockey/goal-unknown-key: sheet.goals.7.ref",
  "hockey/goalie-unknown-key: sheet.goalies.home.0.saves",
  "hockey/goalies-unknown-side: sheet.goalies.zzz",
  "hockey/penalty-unknown-key: sheet.penalties.3.ref",
  "hockey/roster-unknown-key: sheet.roster.home.2.pos",
  "hockey/roster-unknown-side: sheet.roster.zzz",
  "hockey/score-unknown-key: sheet.score.home.shots",
  "hockey/score-unknown-side: sheet.score.zzz",
  "hockey/shootout-attempt-unknown-key: sheet.shootout.home.0.move",
  "hockey/shootout-unknown-key: sheet.shootout.judge",
  "hockey/shots-when-none: sheet.goalies.home.0.shots",
  "hockey/unknown-keys: sheet.referee",
]);

function yamlFile(file) {
  const { data, problems } = core.readYaml(readFileSync(file, "utf8"), file);
  assert.deepEqual(problems, [], `${file} does not read`);
  return data;
}

const sports = readdirSync(SPORTS).filter((id) => existsSync(path.join(SPORTS, id, "sheet.yml"))).sort();

test("there is at least one sport with a sheet.yml (the stub)", () => assert.ok(sports.includes("stub")));

for (const id of sports) {
  const sport = core.toPlain(yamlFile(path.join(SPORTS, id, "sport.yml")));
  const spec = core.toPlain(yamlFile(path.join(SPORTS, id, "sheet.yml")));
  const folder = path.join(SPORTS, id, "fixtures");
  const contextFile = path.join(folder, "context.yml");
  const context = existsSync(contextFile) ? core.toPlain(yamlFile(contextFile)) : { options: {} };
  const cases = existsSync(folder) ? readdirSync(folder).filter((f) => f.endsWith(".yml") && f !== "context.yml")
    .map((f) => f.slice(0, -4)).sort() : [];
  const used = new Set();

  for (const name of cases) {
    const file = yamlFile(path.join(folder, `${name}.yml`));
    const fixture = core.toPlain(file.get("fixture"));
    const expectedFile = path.join(folder, `${name}.expected.json`);
    if (!existsSync(expectedFile)) continue;
    const expected = JSON.parse(readFileSync(expectedFile, "utf8"));
    const options = { ...core.optionDefaults(sport), ...context.options, ...fixture.options };
    const resolved = sheetLib.resolve(spec, options);
    const pats = sheetLib.patterns(resolved);

    test(`${id}/${name}: every problem lands on the page`, () => {
      const lost = [];
      for (const p of expected.problems) {
        const at = core.joinPath("sheet", p.at);
        const where = sheetLib.locate(pats, at).where;
        const key = `${id}/${name}: ${at}`;
        if (where === "other") {
          if (OTHER.has(key)) used.add(key); else lost.push(`${at} (${p.message})`);
        } else {
          assert.ok(!OTHER.has(key), `${key} is listed in OTHER but lands on the page (${where})`);
        }
      }
      assert.deepEqual(lost, [], "these problems name no box, row, side or section of the sheet");
    });

    if (!expected.problems.some((p) => p.level === "error")) {
      test(`${id}/${name}: the round trip through the page's model gives the same sheet`, () => {
        const sheet = file.get("sheet");
        const again = sheetLib.rebuild(sheet, pats);
        assert.ok(core.pyEq(again, sheet), `rebuilt:\n${core.dump(again)}\noriginal:\n${core.dump(sheet)}`);
        const whole = new Map([["game_id", "g"], ["status", "draft"], ["home", "h"], ["away", "a"], ["sheet", again]]);
        const text = core.dump(whole, { sheet: resolved });
        const back = core.readYaml(text).data;
        assert.ok(core.pyEq(back, whole), text);
        assert.equal(core.dump(back, { sheet: resolved }), text, "saving an unchanged file changes it");
      });
    }
  }

  test(`${id}: every OTHER case is still used`, () => {
    const mine = [...OTHER].filter((k) => k.startsWith(id + "/"));
    for (const k of mine) assert.ok(used.has(k), `${k} no longer lands in Other problems: take it out of OTHER`);
  });

  // ---------------------------------------------------------------- paste fixtures
  const pasteDir = path.join(folder, "paste");
  if (!existsSync(path.join(pasteDir, "context.yml"))) continue;
  const pctx = core.toPlain(yamlFile(path.join(pasteDir, "context.yml")));
  const season = {
    teams: pctx.teams,
    players: pctx.players.map((p) => ({ team: null, number: null, sub: false, position: null, ...p })),
    schedule: pctx.schedule.map((r) => ({ status: "", teams_known: true, ...r, date: String(r.date) })),
  };
  const resolved = sheetLib.resolve(spec, { ...core.optionDefaults(sport), ...(pctx.options || {}) });
  const answers = readdirSync(pasteDir).filter((f) => f.endsWith(".txt")).map((f) => f.slice(0, -4)).sort();
  test(`${id}: has paste fixtures`, () => assert.ok(answers.length > 0));
  for (const name of answers) {
    test(`${id}/paste/${name}`, () => {
      const text = readFileSync(path.join(pasteDir, `${name}.txt`), "utf8");
      const expectedMap = yamlFile(path.join(pasteDir, `${name}.expected.yml`));
      const expected = core.toPlain(expectedMap);
      const got = importer.readAnswer(text, season, resolved);
      if ("error" in expected) {
        assert.ok(got.error && got.error.includes(expected.error), `error: ${got.error}`);
        return;
      }
      assert.ok(!got.error, got.error);
      if ("candidates" in expected) {
        assert.equal(got.game, null);
        assert.deepEqual(got.candidates.map((r) => r.game_id), expected.candidates.map(String));
        return;
      }
      assert.deepEqual(got.matches.map(({ at, player, status }) => ({ at, player, status })), expected.matches);
      const review = got.file.get("review") || [];
      assert.deepEqual(review.map((r) => r.get("at")).sort(), [...expected.flags].sort());
      const file = new Map(got.file);
      file.delete("review");
      const want = expectedMap.get("file");
      assert.ok(core.pyEq(file, want),
        `the draft:\n${core.dump(file, { sheet: resolved })}\nexpected:\n${core.dump(want, { sheet: resolved })}`);
      assert.equal(file.get("status"), "draft");
    });
  }
}

test("the JS resolver matches what a league's options do to the stub's sheet", () => {
  const spec = core.toPlain(yamlFile(path.join(SPORTS, "stub", "sheet.yml")));
  const plain = sheetLib.resolve(spec, { periods: 2, overtime: "none" });
  assert.deepEqual(plain.sections.map((s) => s.id), ["periods", "final", "players"]);
  assert.equal(plain.sections[0].count, 2);
  assert.equal(plain.sections[0].path, "periods.{side}");
  const ot = sheetLib.resolve(spec, { periods: 3, overtime: "overtime" });
  assert.deepEqual(ot.sections.map((s) => s.id), ["periods", "overtime", "final", "players"]);
  assert.equal(ot.sections[0].count, 3);
});

test("setAt and removeAt make and tidy the blocks, rows and lists a box needs", () => {
  const spec = core.toPlain(yamlFile(path.join(SPORTS, "stub", "sheet.yml")));
  const resolved = sheetLib.resolve(spec, { periods: 2, overtime: "none" });
  const pats = sheetLib.patterns(resolved);
  const file = new Map([["sheet", new Map()]]);
  const dump = (f) => core.dump(f, { sheet: resolved });
  sheetLib.setAt(file, pats, "sheet.periods.home.1", 9);
  sheetLib.setAt(file, pats, "sheet.players.away.0.pts", 4);
  assert.equal(dump(file), "sheet:\n  periods:\n    home: [null, 9]\n  players:\n    away:\n      - {pts: 4}\n");
  sheetLib.removeAt(file, "sheet.periods.home.1");
  sheetLib.removeAt(file, "sheet.players.away.0.pts");
  assert.equal(dump(file), "sheet: {}\n");
  sheetLib.setAt(file, pats, "sheet.players.home.0.player", "ann-b");
  sheetLib.setAt(file, pats, "sheet.players.home.1.player", "joe-k");
  sheetLib.removeAt(file, "sheet.players.home.0.player");
  assert.equal(dump(file), "sheet:\n  players:\n    home:\n      - {}\n      - {player: joe-k}\n", "a row in the middle stays");
});

test("what typed text means for each input", () => {
  const p = sheetLib.parseValue;
  assert.equal(p({ input: "count" }, "12"), 12);
  assert.equal(p({ input: "count" }, " "), undefined);
  assert.equal(p({ input: "count", allow: ["X"] }, "X"), "X");
  assert.equal(p({ input: "count" }, "1o"), "1o");
  assert.equal(p({ input: "jersey" }, "00"), "00");
  assert.equal(p({ input: "jersey" }, "07"), "07");
  assert.equal(p({ input: "jersey" }, "7"), 7);
  assert.equal(p({ input: "time" }, "412"), "4:12");
  assert.equal(p({ input: "time" }, "1205"), "12:05");
  assert.equal(p({ input: "time" }, "4.12"), "4:12");
  assert.equal(p({ input: "choice", values: [1, 2, "OT"] }, "2"), 2);
  assert.equal(p({ input: "choice", values: [1, 2, "OT"] }, "OT"), "OT");
  assert.equal(p({ input: "int", min: -5, max: 5 }, "-3"), -3);
});

test("the github.com new-file link", () => {
  const url = sheetLib.githubNewFileUrl("acme/site", "main", "data/2026-27/drafts/g 1.yml", "a: 1\n");
  assert.equal(url, "https://github.com/acme/site/new/main/data/2026-27/drafts?filename=g%201.yml&value=a%3A%201%0A");
  assert.ok(!sheetLib.githubNewFileUrl("acme/site", "main", "data/x.yml", "").includes("value="));
});

test("choosing a player for a spare, or for whom they spare, changes only that box (curling)", () => {
  const dir = path.join(SPORTS, "curling");
  const spec = core.toPlain(yamlFile(path.join(dir, "sheet.yml")));
  const sport = core.toPlain(yamlFile(path.join(dir, "sport.yml")));
  const pctx = core.toPlain(yamlFile(path.join(dir, "fixtures", "paste", "context.yml")));
  const season = { teams: pctx.teams, players: pctx.players.map((p) => ({ team: null, number: null, sub: false, ...p })),
    schedule: pctx.schedule.map((r) => ({ status: "", teams_known: true, ...r, date: String(r.date) })) };
  const resolved = sheetLib.resolve(spec, { ...core.optionDefaults(sport), ...pctx.options });
  const got = importer.readAnswer(readFileSync(path.join(dir, "fixtures", "paste", "misspelt.txt"), "utf8"), season, resolved);
  const at = (p) => got.matches.find((m) => m.at === p);
  const row = (i) => core.toPlain(got.file.get("sheet").get("lineups").get("away")[i]);
  assert.equal(got.matches.filter((m) => m.at.startsWith("sheet.lineups.away.1.")).length, 2, "each box listed once");
  importer.setMatch(got.file, at("sheet.lineups.away.1.player"), "ron-m");
  assert.deepEqual(row(1), { player: "ron-m", position: "second", spare_for: "brian-s" });
  importer.setMatch(got.file, at("sheet.lineups.away.1.spare_for"), "ken-w");
  assert.deepEqual(row(1), { player: "ron-m", position: "second", spare_for: "ken-w" });
  importer.setMatch(got.file, at("sheet.lineups.away.3.spare_for"), "brian-s");
  importer.setMatch(got.file, at("sheet.lineups.away.3.spare_for"), null);
  assert.deepEqual(row(3), { player: "wayne-b", position: "skip", spare_for: "Brain S." }, "none puts back what was written");
  importer.setMatch(got.file, at("sheet.lineups.away.1.player"), null);
  assert.deepEqual(row(1), { name: "Rom M.", position: "second", spare_for: "ken-w" });
});
