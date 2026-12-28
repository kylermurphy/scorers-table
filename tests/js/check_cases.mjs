// A helper for tests/test_rules_js_mutations.py (not a test itself): reads a JSON-lines file of cases
// ({sport, options, game_type, folder, yaml}; teams and players from the sport's fixtures/context.yml), runs the
// sport's rules.js check (and read, when readable) on each, and prints one JSON line per case: {problems, score}
// or {crash}. The Python test compares them with rules.py's answers on the same YAML text.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const core = require(path.join(ROOT, "assets/js/entry/core.js"));

function yamlFile(file) {
  const { data, problems } = core.readYaml(readFileSync(file, "utf8"), file);
  if (problems.length) throw new Error(`${file} does not read`);
  return core.toPlain(data);
}
const sports = {};
function sportOf(id) {
  if (!sports[id]) {
    const dir = path.join(ROOT, "sports", id);
    sports[id] = { rules: require(path.join(dir, "rules.js")), spec: yamlFile(path.join(dir, "sport.yml")),
      context: yamlFile(path.join(dir, "fixtures", "context.yml")) };
  }
  return sports[id];
}
const out = [];
for (const line of readFileSync(process.argv[2], "utf8").split("\n")) {
  if (!line) continue;
  const c = JSON.parse(line);
  try {
    const { rules: r, spec, context } = sportOf(c.sport);
    const { data, problems: yamlProblems } = core.readYaml(c.yaml, "case.yml");
    if (yamlProblems.length) { out.push(JSON.stringify({ crash: "yaml: " + yamlProblems[0].message })); continue; }
    const ctx = core.context({ sport: spec, options: c.options, teams: context.teams, players: context.players,
      sides: context.sides, game_type: c.game_type, folder: c.folder });
    const problems = r.check(data, ctx);
    let score = null;
    if (core.readable(r, data, ctx, problems)) score = JSON.parse(JSON.stringify(r.read(data, ctx).score));
    out.push(JSON.stringify({ problems: problems.map(({ level, at, message }) => ({ level, at, message })), score }));
  } catch (e) {
    out.push(JSON.stringify({ crash: String(e && e.stack ? e.stack.split("\n").slice(0, 3).join(" | ") : e) }));
  }
}
process.stdout.write(out.join("\n") + "\n");
