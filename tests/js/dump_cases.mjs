// A helper for tests/test_entry_saves_unchanged.py (not a test itself): reads a JSON-lines file of game files
// ({sport, options, sides, text}), reads each with the core's strict reader and writes it again as the entry page saves it
// (core.dump with the sport's sheet.yml resolved for those options). Prints one JSON line per file: {text} or {crash}.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const core = require(path.join(ROOT, "assets/js/entry/core.js"));
const sheetLib = require(path.join(ROOT, "assets/js/entry/sheet.js"));

const specs = {};
const out = [];
for (const line of readFileSync(process.argv[2], "utf8").split("\n")) {
  if (!line) continue;
  const c = JSON.parse(line);
  try {
    specs[c.sport] ||= core.toPlain(core.readYaml(readFileSync(path.join(ROOT, "sports", c.sport, "sheet.yml"), "utf8")).data);
    const { data, problems } = core.readYaml(c.text, "game.yml");
    if (problems.length) throw new Error(problems[0].message);
    out.push(JSON.stringify({ text: core.dump(data, { sheet: sheetLib.resolve(specs[c.sport], c.options), sides: c.sides }) }));
  } catch (e) {
    out.push(JSON.stringify({ crash: String(e) }));
  }
}
process.stdout.write(out.join("\n") + "\n");
