/* The rules of curling in JavaScript: check, read and readable, ported line for line from rules.py (same order of
   checks, same messages, same paths, same numbers). tests/js/sport_fixtures.test.mjs runs both on
   sports/curling/fixtures/. Change rules.py first, rewrite the fixtures
   (UPDATE_FIXTURES=1 python -m pytest tests/test_curling_fixtures.py), then this file. present and derive are not
   ported: only the site's pages use them.

   The sheet arrives as the core's YAML reader gives it: blocks are Maps (keys keep their type and order), whole
   numbers are numbers, decimals PyFloat. In a browser this is window.ST.sports.curling (after core.js); in Node,
   require() it. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../../assets/js/entry/core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sports = root.ST.sports || {};
    root.ST.sports.curling = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isInt, isMap, isList, isText, pyRepr, pyStr, pyBool, pyEq, problem } = core;

  const SIDES = ["home", "away"];
  const SHEET_KEYS = ["hammer", "ends", "extra", "conceded", "time_called", "final", "lineups"];
  const ROW_KEYS = ["player", "name", "position", "spare_for"];
  const POSITIONS = ["lead", "second", "vice", "skip"];
  const DEFAULT_ENDS = 8;
  const MAX_POINTS = 8;        // the most one rink can score in an end (all eight stones counting)
  const RARE_POINTS = 7;       // 7 and 8 are legal but very rare: a warning
  const BIG_END = 3;           // an end of 3 or more is a "big end"
  const MIN_RINK = 3;          // a rink may play three; more than four never throw
  const MAX_RINK = 4;

  // ------------------------------------------------------------------ small helpers

  const get = (m, k) => (isMap(m) && m.has(k) ? m.get(k) : null);
  const path = (...parts) => parts.map(pyStr).join(".");
  const isSide = (v) => isText(v) && SIDES.includes(v);
  const sum = (list) => list.reduce((a, b) => a + b, 0);

  /** How many ends a game has (the `ends` option). */
  function endCount(ctx) {
    const value = "ends" in ctx.options ? ctx.options.ends : DEFAULT_ENDS;
    return isInt(value) && value > 0 ? value : DEFAULT_ENDS;
  }

  const extraRule = (ctx) => ("extra_end" in ctx.options ? ctx.options.extra_end : "playoffs");
  const lineupsRecorded = (ctx) => pyEq("lineups" in ctx.options ? ctx.options.lineups : "recorded", "recorded");

  function positionsOf(ctx) {
    const listed = ctx.sport.positions;
    return isList(listed) && listed.length ? listed : POSITIONS;
  }

  const sideTeam = (ctx, side) => (Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null);

  function teamName(ctx, side) {
    const team = ctx.teams.get(sideTeam(ctx, side));
    return team ? team.name : side.charAt(0).toUpperCase() + side.slice(1).toLowerCase();
  }

  const playerOf = (ctx, pid) => (isText(pid) && ctx.players.has(pid) ? ctx.players.get(pid) : null);
  const other = (side) => (side === "home" ? "away" : "home");

  /** What a score box holds: ["empty"], ["x"], ["n", the number] or ["bad", the value]. */
  function kindOf(v) {
    if (v === null) return ["empty", null];
    if (v === "X") return ["x", null];
    if (isInt(v) && v >= 0 && v <= MAX_POINTS) return ["n", v];
    return ["bad", v];
  }

  const plural = (n, word) => `${n} ${word}` + (n === 1 ? "" : "s");

  /** Collects the problems of one check() call. `gap` is the level of a box left empty: a draft may do it,
      a finished file may not. */
  class Out {
    constructor(ctx) {
      this.ctx = ctx;
      this.problems = [];
      this.gap = ctx.folder === "drafts" ? "warning" : "error";
    }
    error(at, message) { this.problems.push(problem("error", at, message)); }
    warning(at, message) { this.problems.push(problem("warning", at, message)); }
    empty(at, message) { this.problems.push(problem(this.gap, at, message)); }
    team(side) { return teamName(this.ctx, side); }
  }

  // ------------------------------------------------------------------ check

  function check(sheet, ctx) {
    if (!isMap(sheet)) {
      return [problem("error", "", "the sheet should be a block with these lines: " + SHEET_KEYS.join(", ") + ".")];
    }
    const out = new Out(ctx);
    for (const key of sheet.keys()) {
      if (!SHEET_KEYS.includes(key)) {
        out.error(pyStr(key), `'${pyStr(key)}' isn't part of a score card. Use one of: ${SHEET_KEYS.join(", ")}.`);
      }
    }
    checkHammer(out, sheet);
    const info = checkEnds(out, sheet);
    checkStop(out, sheet, info);
    if (info !== null) {
      const totals = checkExtra(out, sheet, info);
      checkFinal(out, sheet, info, totals);
    }
    checkLineups(out, sheet);
    return out.problems;
  }

  function checkHammer(out, sheet) {
    const value = get(sheet, "hammer");
    if (value === null) {
      out.empty("hammer", "is empty. Which rink had the hammer (the last stone) in the first end? Choose " +
        `${out.team("home")} or ${out.team("away")}.`);
    } else if (!isSide(value)) {
      out.error("hammer", `hammer ${pyRepr(value)} should be home or away: the rink that threw the last stone of the ` +
        "first end");
    }
  }

  /** The end boxes. Returns {vals: {side: [[kind, value]]}, ...} with the facts the later checks need, or null when the
      boxes are missing or the wrong length (the later checks would mean nothing). */
  function checkEnds(out, sheet) {
    const n = endCount(out.ctx);
    const block = get(sheet, "ends");
    if (block === null) {
      out.empty("ends", `is empty. Fill in the ${n} end boxes for ${out.team("home")} and ${out.team("away")}.`);
      return null;
    }
    if (!isMap(block)) {
      out.empty("ends", "should list the end boxes for home and away, like 'home: [0, 2, ...]' and 'away: [1, 0, ...]'.");
      return null;
    }
    for (const key of block.keys()) {
      if (!SIDES.includes(key)) out.error(path("ends", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const vals = {};
    let usable = true;
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("ends", side);
      const listed = get(block, side);
      if (listed === null) {
        out.empty(base, `is empty. Fill in ${team}'s ${n} end boxes (0 if nobody scored, X for an end not played).`);
        usable = false;
        continue;
      }
      if (!isList(listed) || listed.length !== n) {
        out.error(base, `this league plays ${n} ends: write ${n} boxes for ${team}, X for an end not played`);
        usable = false;
        continue;
      }
      vals[side] = [];
      listed.forEach((v, i) => {
        const at = path(base, i);
        const [kind, value] = kindOf(v);
        vals[side].push([kind, value]);
        if (kind === "empty") {
          out.empty(at, `is empty. Write ${team}'s score in end ${i + 1} (0 if nobody scored, X if the end wasn't played).`);
        } else if (kind === "bad") {
          out.error(at, `${pyRepr(v)} isn't a score for end ${i + 1}: write a whole number from 0 to ${MAX_POINTS}, ` +
            "or X for an end not played");
        } else if (kind === "n" && value >= RARE_POINTS) {
          out.warning(at, `${team} scored ${value} in end ${i + 1}. That is very rare: check the card.`);
        }
      });
    }
    if (!usable) return null;
    const stoppedBy = get(sheet, "conceded") !== null || get(sheet, "time_called") !== null;
    const firstX = {};
    for (const side of SIDES) {
      const i = vals[side].findIndex(([k]) => k === "x");
      firstX[side] = i < 0 ? null : i;
    }
    for (let i = 0; i < n; i++) {
      const [hk, hv] = vals.home[i];
      const [ak, av] = vals.away[i];
      if (hk === "n" && ak === "n" && hv > 0 && av > 0) {
        out.error(path("ends", "home", i), `both rinks scored in end ${i + 1}. Only one rink scores in an end: ` +
          "check the card.");
      }
      for (const side of SIDES) {
        const mine = vals[side][i][0];
        const theirs = vals[other(side)][i][0];
        if (mine === "x" && theirs === "n") {
          out.error(path("ends", side, i), `end ${i + 1} is X for ${out.team(side)} but ${out.team(other(side))} has ` +
            "a number. An end not played is X for both rinks.");
        }
      }
    }
    for (const side of SIDES) {
      if (firstX[side] === null) continue;
      for (let i = firstX[side] + 1; i < n; i++) {
        if (vals[side][i][0] === "n") {
          out.error(path("ends", side, i), `end ${i + 1} has a number after an X. X marks only the ends left when a ` +
            "game stopped early.");
        }
      }
    }
    if (vals.home[0][0] === "x") {
      out.error(path("ends", "home", 0), "end 1 is X, so no end was played. A game that was not played is a forfeit " +
        "(forfeit: <team id>), not a score.");
    }
    const where = SIDES.find((s) => firstX[s] !== null);
    if (where !== undefined && !stoppedBy) {
      out.error(path("ends", where, firstX[where]),
        `end ${firstX[where] + 1} is X, but nobody conceded and time wasn't called. Add 'conceded: home' ` +
        "or 'conceded: away' (the rink that shook hands), or 'time_called: true'.");
    }
    const complete = SIDES.every((side) => vals[side].every(([k]) => k === "n" || k === "x"));
    let played = null;
    let sums = null;
    if (complete) {
      const xs = SIDES.filter((s) => firstX[s] !== null).map((s) => firstX[s]);
      played = xs.length ? Math.min(...xs) : n;
      sums = {};
      for (const side of SIDES) sums[side] = sum(vals[side].filter(([k]) => k === "n").map(([, v]) => v));
    }
    return { vals, n, complete, played, sums, hasX: complete && played < n };
  }

  /** `conceded` and `time_called`. */
  function checkStop(out, sheet, info) {
    const conceded = get(sheet, "conceded");
    const timeCalled = get(sheet, "time_called");
    if (conceded !== null) {
      if (!isSide(conceded)) {
        out.error("conceded", `conceded ${pyRepr(conceded)} should be home or away: the rink that shook hands`);
      } else if (info !== null && info.complete) {
        if (!info.hasX) {
          out.error("conceded", `${out.team(conceded)} is marked as conceding, but every end was played. Take ` +
            "'conceded' out, or write X for the ends that were not played.");
        } else if (info.sums[conceded] >= info.sums[other(conceded)]) {
          out.error("conceded", `${out.team(conceded)} shook hands but was not behind ` +
            `(${info.sums[conceded]}-${info.sums[other(conceded)]} after ${info.played} ` +
            "ends). The score stands as it is, so the rink that concedes is the one behind: " +
            "check which rink conceded.");
        }
      }
      if (timeCalled !== null) {
        out.error("conceded", "'conceded' and 'time_called' are both set. A game stops one way: use only one.");
      }
    }
    if (timeCalled !== null && timeCalled !== true) {
      out.error("time_called", "time_called should be true (ice time ran out), or leave the line out");
    }
  }

  /** The extra ends. Returns {side: the extra-end points} when every extra box is a number (0 and 0 when there are
      none), else null. */
  function checkExtra(out, sheet, info) {
    const value = get(sheet, "extra");
    if (value === null) {
      checkExtraMissing(out, sheet, info);
      return { home: 0, away: 0 };
    }
    if (!isMap(value)) {
      out.error("extra", "should list the extra-end boxes for home and away, like 'home: [0, 1]' and 'away: [0, 0]'");
      return null;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("extra", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const boxes = {};
    let listedOk = true;
    for (const side of SIDES) {
      let listed = get(value, side);
      if (listed === null) listed = [];
      if (!isList(listed)) {
        out.error(path("extra", side), `${out.team(side)}'s extra ends should be a list of boxes, like [0, 1]`);
        listedOk = false;
        continue;
      }
      boxes[side] = listed;
    }
    if (!listedOk) return null;
    if (!boxes.home.length && !boxes.away.length) {      // `extra: {home: [], away: []}` is no extra end
      checkExtraMissing(out, sheet, info);
      return { home: 0, away: 0 };
    }
    const sameLength = boxes.home.length === boxes.away.length;
    if (!sameLength) {
      out.error(path("extra", "away"), `${out.team("home")} has ${boxes.home.length} extra-end box` +
        `${boxes.home.length === 1 ? "" : "es"} but ${out.team("away")} has ${boxes.away.length}. Both rinks have a ` +
        "box in every extra end.");
    }
    const parsed = { home: [], away: [] };
    for (const side of SIDES) {
      boxes[side].forEach((v, i) => {
        const at = path("extra", side, i);
        if (v === null) {
          out.empty(at, `is empty. Write ${out.team(side)}'s score in extra end ${i + 1} (0 if nobody scored).`);
          parsed[side].push(null);
        } else if (isInt(v) && v >= 0 && v <= MAX_POINTS) {
          parsed[side].push(v);
        } else {
          const what = v === "X" ? "X is only for ends not played, and an extra end is always played"
            : `${pyRepr(v)} isn't a score`;
          out.error(at, `${what}: write a whole number from 0 to ${MAX_POINTS} for extra end ${i + 1}`);
          parsed[side].push(null);
        }
      });
    }
    // An extra end is only played by a league that plays one, after a game that was level after the last end.
    if (out.ctx.game_type !== "playoff" && pyEq(extraRule(out.ctx), "playoffs")) {
      out.error("extra", "extra ends are filled in, but this league plays an extra end only in the playoffs: a " +
        "regular-season game that is level after the last end is a tie. Take 'extra' out.");
    } else if (info.complete) {
      if (info.hasX || get(sheet, "conceded") !== null) {
        out.error("extra", "extra ends are filled in, but the game stopped early. Extra ends follow only a game " +
          "that was played to the last end.");
      } else if (info.sums.home !== info.sums.away) {
        out.error("extra", "extra ends are filled in, but the game was not level after the last end " +
          `(${info.sums.home}-${info.sums.away}). Take 'extra' out.`);
      }
    }
    if (!sameLength || SIDES.some((side) => parsed[side].includes(null))) return null;
    let broke = null;                                    // the extra end that broke the tie
    for (let i = 0; i < parsed.home.length; i++) {
      const h = parsed.home[i];
      const a = parsed.away[i];
      if (broke !== null) {
        out.error(path("extra", "home", i), `extra end ${broke + 1} already broke the tie. Take out extra end ` +
          `${i + 1} and any after it: a game ends on a score.`);
        break;
      }
      if (h > 0 && a > 0) {
        out.error(path("extra", "home", i), `both rinks scored in extra end ${i + 1}. Only one rink scores in an ` +
          "end: check the card.");
      }
      if (h > 0 || a > 0) broke = i;
    }
    if (broke === null && get(sheet, "time_called") === null) {
      out.error(path("extra", "home", parsed.home.length - 1),
        "the last extra end is blank, but a game ends on a score. Add the next extra end, or write " +
        "'time_called: true' if time ran out.");
    }
    return { home: sum(parsed.home), away: sum(parsed.away) };
  }

  function checkExtraMissing(out, sheet, info) {
    const ctx = out.ctx;
    const needs = ctx.game_type === "playoff" || pyEq(extraRule(ctx), "always");
    if (!needs || !info.complete || info.hasX) return;
    if (get(sheet, "conceded") !== null || get(sheet, "time_called") !== null) return;
    if (info.sums.home === info.sums.away) {
      const why = ctx.game_type === "playoff" ? "a playoff game" : "a game in a league that always plays an extra end";
      out.error("extra", `the game was level ${info.sums.home}-${info.sums.away} after the last end, and ` +
        `${why} goes on to an extra end. Fill in 'extra' (one box per rink for each extra end played), ` +
        "or write 'time_called: true' if time ran out.");
    }
  }

  /** The Total boxes. */
  function checkFinal(out, sheet, info, extraTotals) {
    const final = get(sheet, "final");
    if (final === null) {
      out.empty("final", `is empty. Fill in the Total box for ${out.team("home")} and ${out.team("away")}.`);
      return;
    }
    if (!isMap(final)) {
      out.error("final", "should list the Total boxes for home and away, like {home: 7, away: 5}");
      return;
    }
    for (const key of final.keys()) {
      if (!SIDES.includes(key)) out.error(path("final", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const known = info.complete && extraTotals !== null;
    for (const side of SIDES) {
      const box = get(final, side);
      const team = out.team(side);
      const at = path("final", side);
      if (box === null) {
        out.empty(at, `is empty. Fill in ${team}'s Total box.`);
      } else if (!isInt(box) || box < 0) {
        out.error(at, `the Total box for ${team} should be a whole number, not ${pyRepr(box)}`);
      } else if (known) {
        const total = info.sums[side] + extraTotals[side];
        if (box !== total) out.error(at, `the Total box says ${box}, but the ends add up to ${total}`);
      }
    }
  }

  function checkLineups(out, sheet) {
    const ctx = out.ctx;
    const value = get(sheet, "lineups");
    if (!lineupsRecorded(ctx)) {
      if (value !== null) {
        out.error("lineups", "this league doesn't record lineups (rules.lineups is none): take 'lineups' out, or set " +
          "rules.lineups to recorded");
      }
      return;
    }
    if (value === null) {
      out.empty("lineups", "is empty. List each rink's players in throwing order, with their positions.");
      return;
    }
    if (!isMap(value)) {
      out.error("lineups", "should list each rink's players for home and away, like 'home: [...]' and 'away: [...]'");
      return;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("lineups", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const seen = new Map();
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("lineups", side);
      const rows = get(value, side);
      if (rows === null) {
        out.empty(base, `is empty. List ${team}'s players in throwing order, with their positions.`);
        continue;
      }
      if (!isList(rows)) {
        out.error(base, `list ${team}'s players, one row each: {player: carol-d, position: lead}`);
        continue;
      }
      if (rows.length < MIN_RINK || rows.length > MAX_RINK) {
        out.error(base, `${team} has ${plural(rows.length, "player")} in its lineup. A rink plays three or four (a spare ` +
          "takes a regular player's place, and is not an extra one).");
      }
      const inLineup = new Set(rows.filter((row) => isText(get(row, "player"))).map((row) => row.get("player")));
      const used = new Map();
      let badPosition = false;
      rows.forEach((row, i) => {
        const at = path(base, i);
        if (!isMap(row)) {
          out.error(at, "a row looks like {player: carol-d, position: lead}");
          badPosition = true;
          return;
        }
        for (const key of row.keys()) {
          if (!ROW_KEYS.includes(key)) {
            out.error(path(at, pyStr(key)), `'${pyStr(key)}' isn't part of a lineup row. Use one of: ${ROW_KEYS.join(", ")}.`);
          }
        }
        if (!checkPosition(out, row, at, i, used)) badPosition = true;
        checkLineupPlayer(out, row, at, side, seen);
        checkSpareFor(out, row, at, side, inLineup);
      });
      if (!badPosition && !used.has("skip") && positionsOf(ctx).includes("skip")) {
        out.error(base, `${team} has no skip. Every rink has one: write 'position: skip' on the skip's row.`);
      }
    }
  }

  /** Returns whether the row has a usable position (so a missing skip can be reported). */
  function checkPosition(out, row, at, i, used) {
    const positions = positionsOf(out.ctx);
    const pat = path(at, "position");
    const position = get(row, "position");
    if (position === null) {
      out.error(pat, `is missing. Give the position: ${positions.map(pyStr).join(", ")}.`);
      return false;
    }
    if (!isText(position) || !positions.includes(position)) {
      out.error(pat, `position ${pyRepr(position)} should be one of: ${positions.map(pyStr).join(", ")}`);
      return false;
    }
    if (used.has(position)) {
      out.error(pat, `${position} is on two rows of this rink (rows ${used.get(position) + 1} and ${i + 1}). ` +
        "Each position is played once.");
      return false;
    }
    used.set(position, i);
    return true;
  }

  function checkLineupPlayer(out, row, at, side, seen) {
    const ctx = out.ctx;
    const pid = get(row, "player");
    const pat = path(at, "player");
    if (pid === null) {
      const name = get(row, "name");
      const who = pyBool(name) ? pyStr(name) : "this row";
      out.empty(pat, `${who} isn't matched to a player yet. Choose them from the list. Someone new has to be added to ` +
        "players.yml first (a spare too); until then, save a draft.");
      return;
    }
    if (!isText(pid) || !ctx.players.has(pid)) {
      out.error(pat, `player ${pyRepr(pid)} is not in players.yml`);
      return;
    }
    if (seen.has(pid)) {
      out.error(pat, `${pid} is listed twice in this game (also at sheet.${seen.get(pid)})`);
      return;
    }
    seen.set(pid, pat);
    const player = ctx.players.get(pid);
    if (!player.sub && player.team !== sideTeam(ctx, side) && get(row, "spare_for") === null) {
      out.warning(pat, `${player.label} is not on ${out.team(side)}. If a spare filled in, mark them sub: true in ` +
        "players.yml, or add spare_for with the regular they replaced");
    }
  }

  function checkSpareFor(out, row, at, side, inLineup) {
    const ctx = out.ctx;
    const target = get(row, "spare_for");
    if (target === null) return;
    const sat = path(at, "spare_for");
    const mine = sideTeam(ctx, side);
    const regular = playerOf(ctx, target);
    if (regular === null) {
      out.error(sat, `spare_for ${pyRepr(target)} is not in players.yml. Name the regular player the spare replaced.`);
    } else if (regular.team !== mine || regular.sub) {
      out.error(sat, `${regular.label} is not a regular player of ${out.team(side)}. spare_for names the player of this ` +
        "rink the spare replaced.");
    } else if (inLineup.has(target)) {
      out.error(sat, `${regular.label} is in this lineup too, so nobody was replaced. Take out spare_for, or take ` +
        `${regular.label} out of the lineup.`);
    }
    const player = playerOf(ctx, get(row, "player"));
    if (player !== null && !player.sub && player.team === mine) {
      out.warning(sat, `${player.label} is a regular player of ${out.team(side)}, not a spare. Take out spare_for, or mark ` +
        "them sub: true in players.yml.");
    }
  }

  // ------------------------------------------------------------------ readable

  /** May `read` be called on a sheet `check` gave these problems? No error and, written as a finished file, its only
      errors are lineup rows with no player id yet (a spare written in by name). */
  function readable(sheet, ctx, problems) {
    if (problems.some((p) => p.level === "error")) return false;
    if (ctx.folder === "games") return true;
    const final = check(sheet, core.replace(ctx, { folder: "games" })).filter((p) => p.level === "error");
    return final.every((p) => p.at.startsWith("lineups.") && p.at.endsWith(".player"));
  }

  // ------------------------------------------------------------------ read

  /** The numbers of a sheet `check` accepted (warnings allowed). Arithmetic only. */
  function read(sheet, ctx) {
    const n = endCount(ctx);
    const ends = {};
    const extra = {};
    for (const side of SIDES) {
      ends[side] = [...sheet.get("ends").get(side)];
      const block = get(sheet, "extra");
      const listed = pyBool(block) ? get(block, side) : null;
      extra[side] = pyBool(listed) ? [...listed] : [];
    }
    let played = 0;
    while (played < n && ends.home[played] !== "X" && ends.away[played] !== "X") played += 1;
    const sequence = [];
    for (let i = 0; i < played; i++) sequence.push({ home: ends.home[i], away: ends.away[i] });
    for (let i = 0; i < extra.home.length; i++) sequence.push({ home: extra.home[i], away: extra.away[i] });
    const walk = walkHammer(sheet.get("hammer"), sequence);
    const final = {};
    const periods = {};
    const finalAt = {};
    for (const side of SIDES) {
      final[side] = sum(sequence.map((end) => end[side]));
      periods[side] = ends[side].map((v) => (v === "X" ? null : v));
      finalAt[side] = `sheet.final.${side}`;
    }
    const score = core.score({ final, periods,
      extra: extra.home.length ? { home: extra.home, away: extra.away } : {},
      decided_in: extra.home.length ? "overtime" : "regulation", final_at: finalAt });
    const lineups = { home: [], away: [] };
    const lines = [];
    if (lineupsRecorded(ctx)) {
      for (const side of SIDES) {
        const block = get(sheet, "lineups");
        const rows = pyBool(block) ? get(block, side) : null;
        for (const row of pyBool(rows) ? rows : []) {
          if (!pyBool(get(row, "player"))) continue;
          lines.push(core.line({ side, player: row.get("player"), group: "player", counts: {} }));
          lineups[side].push({ player: row.get("player"), position: row.get("position"), spare_for: get(row, "spare_for") });
        }
      }
    }
    let stopped = null;
    if (get(sheet, "conceded") !== null) stopped = { by: "conceded", side: sheet.get("conceded"), after: played };
    else if (get(sheet, "time_called") !== null) stopped = { by: "time", side: null, after: played };
    return core.reading({ score, lines, team_lines: walk.team_lines,
      facts: { hammer_by_end: walk.hammer_by_end, stopped, ends: n, lineups } });
  }

  /** The hammer walk over the played ends, regulation then extra: the hammer holder of each end and each rink's team
      counts. A rink with the hammer that scores gives it up; a blank end keeps it where it was; a rink that scores
      without the hammer has stolen the end (and the other rink keeps the hammer). */
  function walkHammer(firstHammer, sequence) {
    const zero = () => ({ ends_won: 0, stolen: 0, blanks: 0, big_ends: 0, hammer_ends: 0, hammer_scored: 0, ends: 0 });
    const counts = { home: zero(), away: zero() };
    let holder = firstHammer;
    const byEnd = [];
    for (const end of sequence) {
      byEnd.push(holder);
      for (const side of SIDES) counts[side].ends += 1;
      counts[holder].hammer_ends += 1;
      const scorer = SIDES.find((side) => end[side] > 0);
      if (scorer === undefined) {
        counts[holder].blanks += 1;
        continue;
      }
      counts[scorer].ends_won += 1;
      if (end[scorer] >= BIG_END) counts[scorer].big_ends += 1;
      if (scorer === holder) {
        counts[holder].hammer_scored += 1;
        holder = other(holder);
      } else counts[scorer].stolen += 1;
    }
    return { hammer_by_end: byEnd, team_lines: counts };
  }

  return { check, read, readable };
});
