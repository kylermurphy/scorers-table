/* The rules of the stub sport in JavaScript: check, read and readable, ported line for line from rules.py (same
   order of checks, same messages, same paths). tests/js/sport_fixtures.test.mjs runs both on sports/stub/fixtures/.
   Change rules.py first, rewrite the fixtures (UPDATE_FIXTURES=1 python -m pytest tests/test_stub_fixtures.py), then
   this file. present and derive are not ported: only the site's pages use them.

   The sheet arrives as the core's YAML reader gives it: blocks are Maps (keys keep their type and order), whole
   numbers are numbers, decimals PyFloat. In a browser this is window.ST.sports.stub (after core.js); in Node,
   require() it. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../../assets/js/entry/core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sports = root.ST.sports || {};
    root.ST.sports.stub = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isInt, isMap, isList, pyRepr, pyStr, pyBool, problem } = core;

  const SIDE_KEYS = ["home", "away"];
  const SHEET_KEYS = ["periods", "overtime", "final", "players"];
  const ROW_KEYS = ["player", "pts"];
  const MAX_PERIOD = 99;
  const MAX_PTS = 999;

  // ------------------------------------------------------------------ small helpers

  const whole = (v, lo, hi) => isInt(v) && lo <= v && v <= hi;
  const path = (...parts) => parts.map(pyStr).join(".");
  const has = (m, k) => isMap(m) && m.has(k);
  const get = (m, k) => (isMap(m) && m.has(k) ? m.get(k) : null);
  const sum = (list) => list.reduce((a, b) => a + b, 0);

  function words(ctx) {
    const period = ctx.sport.words.period;
    return [period.one.toLowerCase(), period.many.toLowerCase()];
  }
  const count = (ctx) => ("periods" in ctx.options ? ctx.options.periods : 2);
  const overtimeAllowed = (ctx) => ("overtime" in ctx.options ? ctx.options.overtime : "none") === "overtime";

  class Out {
    constructor(ctx) {
      this.problems = [];
      this.gap = ctx.folder === "drafts" ? "warning" : "error";
    }
    error(at, message) { this.problems.push(problem("error", at, message)); }
    warning(at, message) { this.problems.push(problem("warning", at, message)); }
    missing(at, what) { this.problems.push(problem(this.gap, at, `is empty. Fill in ${what}.`)); }
  }

  function sidesBlock(out, raw, at, what) {
    if (!isMap(raw)) {
      out.error(at, `must list ${what} for home and away, like 'home: ...' and 'away: ...'.`);
      return null;
    }
    for (const key of raw.keys()) {
      if (!SIDE_KEYS.includes(key)) out.error(path(at, key), `${pyRepr(pyStr(key))} is not a side. Use 'home' or 'away'.`);
    }
    return raw;
  }

  // ------------------------------------------------------------------ check

  function check(sheet, ctx) {
    if (!isMap(sheet)) {
      return [problem("error", "", "The sheet must be a block with these lines: " + SHEET_KEYS.join(", ") + ".")];
    }
    const out = new Out(ctx);
    for (const key of sheet.keys()) {
      if (!SHEET_KEYS.includes(key)) {
        out.error(pyStr(key), `${pyRepr(pyStr(key))} is not a box on the stub sheet. Use one of: ${SHEET_KEYS.join(", ")}.`);
      }
    }
    const regulation = checkPeriods(out, sheet, ctx);
    const overtime = checkOvertime(out, sheet, ctx, regulation);
    const final = checkFinal(out, sheet, ctx, regulation, overtime);
    checkPlayers(out, sheet, ctx, final);
    return out.problems;
  }

  function checkPeriods(out, sheet, ctx) {
    const [one] = words(ctx);
    const n = count(ctx);
    const raw = get(sheet, "periods");
    const good = {};
    if (raw === null) {
      out.missing("periods", `the points for each ${one}, for home and away`);
      return good;
    }
    if (sidesBlock(out, raw, "periods", `the points for each ${one}`) === null) return good;
    for (const side of SIDE_KEYS) {
      const at = path("periods", side);
      const value = get(raw, side);
      if (value === null) out.missing(at, `the points for each ${one}`);
      else if (!isList(value)) out.error(at, `must be a list of ${n} whole numbers, one per ${one}, like [12, 9].`);
      else if (value.length !== n) out.error(at, `must have exactly ${n} numbers (one per ${one}), but has ${value.length}.`);
      else {
        let ok = true;
        value.forEach((points, i) => {
          if (points === null) {
            out.missing(path(at, i), `the points for ${one} ${i + 1}`);
            ok = false;
          } else if (!whole(points, 0, MAX_PERIOD)) {
            out.error(path(at, i), `must be a whole number from 0 to ${MAX_PERIOD}, not ${pyRepr(points)}.`);
            ok = false;
          }
        });
        if (ok) good[side] = [...value];
      }
    }
    return good;
  }

  function checkOvertime(out, sheet, ctx, regulation) {
    if (!has(sheet, "overtime")) return {};
    const [, many] = words(ctx);
    if (!overtimeAllowed(ctx)) {
      out.error("overtime", "is not allowed: the league's rules have no overtime. Delete the overtime lines, " +
        "or set the overtime rule in league.yml.");
      const raw = sheet.get("overtime");       // its numbers still count in the Final box check, so there is one clear error
      const kept = {};
      for (const side of SIDE_KEYS) if (isMap(raw) && whole(get(raw, side), 0, MAX_PERIOD)) kept[side] = raw.get(side);
      return kept;
    }
    if (Object.keys(regulation).length === 2) {
      const home = sum(regulation.home);
      const away = sum(regulation.away);
      if (home !== away) {
        out.error("overtime", `is only played when the ${many} end level, but they add up to ${home}-${away}. ` +
          "Delete the overtime lines.");
      }
    }
    const raw = sheet.get("overtime");
    const good = {};
    if (raw === null) {
      out.missing("overtime", "the overtime points, for home and away");
      return good;
    }
    if (sidesBlock(out, raw, "overtime", "the overtime points") === null) return good;
    for (const side of SIDE_KEYS) {
      const at = path("overtime", side);
      const value = get(raw, side);
      if (value === null) out.missing(at, "the overtime points");
      else if (!whole(value, 0, MAX_PERIOD)) out.error(at, `must be a whole number from 0 to ${MAX_PERIOD}, not ${pyRepr(value)}.`);
      else good[side] = value;
    }
    if ("home" in good && "away" in good && good.home === good.away) {
      out.error("overtime.home", `is still tied ${good.home}-${good.away}: one side must score more in overtime.`);
    }
    return good;
  }

  function checkFinal(out, sheet, ctx, regulation, overtime) {
    const [, many] = words(ctx);
    const raw = get(sheet, "final");
    const good = {};
    if (raw === null) {
      out.missing("final", "the Final box, for home and away");
      return good;
    }
    if (sidesBlock(out, raw, "final", "the Final box") === null) return good;
    for (const side of SIDE_KEYS) {
      const at = path("final", side);
      const value = get(raw, side);
      if (value === null) {
        out.missing(at, "the Final box");
        continue;
      }
      if (!whole(value, 0, MAX_PTS)) {
        out.error(at, `must be a whole number from 0 to ${MAX_PTS}, not ${pyRepr(value)}.`);
        continue;
      }
      good[side] = value;
      const withOvertime = has(sheet, "overtime");
      if (side in regulation && (!withOvertime || side in overtime)) {
        const total = sum(regulation[side]) + (withOvertime ? overtime[side] : 0);
        if (value !== total) {
          out.error(at, `the Final box says ${value}, but the ${many}${withOvertime ? " and overtime" : ""} add up to ${total}`);
        }
      }
    }
    return good;
  }

  function checkPlayers(out, sheet, ctx, final) {
    const raw = get(sheet, "players");
    if (raw === null) return;
    if (sidesBlock(out, raw, "players", "who played") === null) return;
    const seen = new Map();
    for (const side of SIDE_KEYS) {
      const rows = get(raw, side);
      const at = path("players", side);
      if (rows === null) continue;
      if (!isList(rows)) {
        out.error(at, "must be a list, one '- player: ann-b, pts: 9' line per player.");
        continue;
      }
      let sums = 0;
      let allHavePts = rows.length > 0;
      rows.forEach((row, i) => {
        const rowAt = path(at, i);
        if (!isMap(row)) {
          out.error(rowAt, "must be a block like {player: ann-b, pts: 9}.");
          allHavePts = false;
          return;
        }
        for (const key of row.keys()) {
          if (!ROW_KEYS.includes(key)) {
            out.error(path(rowAt, key), `${pyRepr(pyStr(key))} is not a box in a player row. Use 'player' or 'pts'.`);
          }
        }
        checkPlayerId(out, row, rowAt, side, ctx, seen);
        const pts = get(row, "pts");
        if (pts === null) allHavePts = false;
        else if (!whole(pts, 0, MAX_PTS)) {
          out.error(path(rowAt, "pts"), `must be a whole number from 0 to ${MAX_PTS}, not ${pyRepr(pts)}.`);
          allHavePts = false;
        } else sums += pts;
      });
      if (allHavePts && side in final && sums !== final[side]) {
        out.warning(at, `the players' points add up to ${sums}, but the Final box says ${final[side]}`);
      }
    }
  }

  function checkPlayerId(out, row, rowAt, side, ctx, seen) {
    const at = path(rowAt, "player");
    const pid = get(row, "player");
    if (pid === null) {
      out.missing(at, "the player's id from players.yml");
      return;
    }
    if (typeof pid !== "string" || !ctx.players.has(pid)) {
      out.error(at, `${pyRepr(pid)} is not a player id in players.yml.`);
      return;
    }
    if (seen.has(pid)) out.error(at, `${pyRepr(pid)} is listed twice in this game (also at ${seen.get(pid)}).`);
    else seen.set(pid, at);
    const player = ctx.players.get(pid);
    const sideTeam = side in ctx.sides ? ctx.sides[side] : null;
    if (!player.sub && player.team !== sideTeam) {
      out.warning(at, `${player.label} is not on this side's team (${pyStr(sideTeam)}). ` +
        "If a spare filled in, mark them sub: true in players.yml.");
    }
  }

  // ------------------------------------------------------------------ readable

  function readable(sheet, ctx, problems) {
    if (problems.some((p) => p.level === "error")) return false;
    if (ctx.folder === "games") return true;
    return !check(sheet, core.replace(ctx, { folder: "games" })).some((p) => p.level === "error");
  }

  // ------------------------------------------------------------------ read

  function read(sheet, ctx) {
    const overtime = get(sheet, "overtime");
    const final = {};
    const periods = {};
    const extra = {};
    const finalAt = {};
    for (const side of SIDE_KEYS) {
      final[side] = sheet.get("final").get(side);
      periods[side] = [...sheet.get("periods").get(side)];
      if (pyBool(overtime)) extra[side] = [overtime.get(side)];
      finalAt[side] = `sheet.final.${side}`;
    }
    const lines = [];
    const players = pyBool(get(sheet, "players")) ? sheet.get("players") : new Map();
    for (const side of SIDE_KEYS) {
      const rows = get(players, side);
      for (const row of pyBool(rows) ? rows : []) {
        lines.push(core.line({ side, player: row.get("player"), group: "player",
          counts: { pts: pyBool(get(row, "pts")) ? row.get("pts") : 0 } }));
      }
    }
    return core.reading({
      score: core.score({ final, periods, extra, decided_in: pyBool(overtime) ? "overtime" : "regulation", final_at: finalAt }),
      lines, team_lines: {}, facts: {},
    });
  }

  return { check, read, readable };
});
