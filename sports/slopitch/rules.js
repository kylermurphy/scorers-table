/* The rules of slo-pitch in JavaScript: check, read and readable, ported line for line from rules.py (same order of
   checks, same messages, same paths, same numbers). tests/js/sport_fixtures.test.mjs runs both on
   sports/slopitch/fixtures/. Change rules.py first, rewrite the fixtures
   (UPDATE_FIXTURES=1 python -m pytest tests/test_slopitch_fixtures.py), then this file. present and derive are not
   ported: only the site's pages use them.

   The sheet arrives as the core's YAML reader gives it: blocks are Maps, whole numbers are numbers, decimals PyFloat.
   In a browser this is window.ST.sports.slopitch (after core.js); in Node, require() it. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../../assets/js/entry/core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sports = root.ST.sports || {};
    root.ST.sports.slopitch = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isInt, isMap, isList, isText, pyRepr, pyStr, pyBool, problem } = core;

  const SIDES = ["home", "away"];
  const SHEET_KEYS = ["runs", "totals", "called", "bats_first", "batting"];
  const TOTALS_KEYS = ["r", "h", "e"];
  const ROW_KEYS = ["player", "name", "ab", "r", "h", "rbi", "hr", "bb"];
  const LINE_KEYS = ["ab", "r", "h", "rbi", "hr", "bb"];
  const CALLED_WORDS = ["mercy", "time", "weather", "darkness", "other"];
  const X = "X";
  const MAX_EXTRA_BOXES = 10;     // a list may be `innings` + 10 boxes long
  const MAX_RUNS = 99;
  const MAX_LINE = 20;
  const MAX_BATTERS = 30;
  const MAX_BOX = 99;
  const EXTRA_PLAY = 3;           // runs beyond the winning run that one play can bring in (a grand slam)

  // The option defaults (sport.yml is the source; these keep a context with no options usable).
  const DEFAULTS = { innings: 7, run_limit: 5, open_innings: "last", limit_play: "stop", mercy_runs: 15,
    mercy_after: 5, official_innings: 4, time_limit: 60, extra_innings: 0, hr_limit: 0, batting: "optional",
    team_hits: "kept", team_errors: "none" };

  // ------------------------------------------------------------------ small helpers

  const has = (m, k) => isMap(m) && m.has(k);
  const get = (m, k) => (has(m, k) ? m.get(k) : null);
  const sum = (list) => list.reduce((a, b) => a + b, 0);
  const path = (...parts) => parts.map(pyStr).join(".");
  const other = (side) => (side === "home" ? "away" : "home");
  const boxOk = (v, top) => isInt(v) && v >= 0 && v <= top;
  const num = (v) => (isInt(v) ? v : 0);

  function opt(ctx, key) {
    const value = Object.prototype.hasOwnProperty.call(ctx.options, key) ? ctx.options[key] : DEFAULTS[key];
    return value === null || value === undefined ? DEFAULTS[key] : value;
  }

  function intOpt(ctx, key) {
    const value = opt(ctx, key);
    return isInt(value) && value >= 0 ? value : DEFAULTS[key];
  }

  function inningsOf(ctx) {
    const value = opt(ctx, "innings");
    return isInt(value) && value > 0 ? value : DEFAULTS.innings;
  }

  function teamName(ctx, side) {
    const id = Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null;
    const team = ctx.teams.get(id);
    return team ? team.name : side.charAt(0).toUpperCase() + side.slice(1).toLowerCase();
  }

  function ordinal(n) {
    if (n % 100 >= 10 && n % 100 <= 20) return `${n}th`;
    return `${n}` + ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
  }

  const plural = (n, word) => `${n} ${word}` + (n === 1 ? "" : "s");

  /** [side that bats first, side that bats last]. The visitors bat first unless `bats_first: home`. */
  function sidesOrder(sheet) {
    const first = get(sheet, "bats_first") === "home" ? "home" : "away";
    return [first, other(first)];
  }

  /** Is the inning with 0-based index i limited by the run limit? */
  function limitedInning(i, ctx) {
    if (intOpt(ctx, "run_limit") === 0) return false;
    if (opt(ctx, "open_innings") === "last" && i >= inningsOf(ctx) - 1) return false;
    return true;
  }

  function limitCap(ctx) {
    const limit = intOpt(ctx, "run_limit");
    return opt(ctx, "limit_play") === "finish" ? limit + EXTRA_PLAY : limit;
  }

  const hasLine = (row) => isMap(row) && LINE_KEYS.some((k) => row.has(k));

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

  // ------------------------------------------------------------------ the game as a whole (shared by check and read)

  /** The facts of a usable `runs` (both lists whole numbers or X, equal length): who bats when, the scores. */
  function gameOf(lists, sheet) {
    const [first, last] = sidesOrder(sheet);
    const n = lists[first].length;
    const nums = {};
    const total = {};
    for (const s of SIDES) {
      nums[s] = lists[s].map((v) => (v === X ? 0 : v));
      total[s] = sum(nums[s]);
    }
    return { first, last, n, nums, total, lists };
  }

  /** [runs of the team batting last before inning k, runs of the team batting first through inning k], k from 0. */
  const afterTop = (game, k) => [sum(game.nums[game.last].slice(0, k)), sum(game.nums[game.first].slice(0, k + 1))];

  /** Level after k whole innings. */
  const levelAfter = (game, k) => sum(game.nums.home.slice(0, k)) === sum(game.nums.away.slice(0, k));

  /** The team batting last took the lead in its final half-inning of a game that reached the last regulation
      inning: the game ended there. */
  function walkedOff(game, ctx) {
    const { n, last } = game;
    if (n < inningsOf(ctx) || game.lists[last][n - 1] === X) return false;
    const [behind, ahead] = afterTop(game, n - 1);
    return behind <= ahead && game.total[last] > game.total[game.first];
  }

  // ------------------------------------------------------------------ check

  function check(sheet, ctx) {
    if (!isMap(sheet)) {
      return [problem("error", "", "the sheet should be a block with these lines: " + SHEET_KEYS.join(", ") + ".")];
    }
    const out = new Out(ctx);
    for (const key of sheet.keys()) {
      if (!SHEET_KEYS.includes(key)) {
        out.error(pyStr(key), `'${pyStr(key)}' isn't part of a game sheet. Use one of: ${SHEET_KEYS.join(", ")}.`);
      }
    }
    checkBatsFirst(out, sheet);
    const runs = checkRuns(out, sheet);
    const game = runs ? gameOf(runs, sheet) : null;
    if (game) checkInnings(out, game);
    checkCalled(out, sheet, game);
    const info = checkBatting(out, sheet, game);
    checkTotals(out, sheet, game, info);
    return out.problems;
  }

  // ---- bats_first

  function checkBatsFirst(out, sheet) {
    const value = get(sheet, "bats_first");
    if (value !== null && !SIDES.includes(value)) {
      out.error("bats_first", `${pyRepr(value)} isn't a side. Write 'home' when the home team batted first after a coin ` +
        "toss, and leave the line out when the visitors batted first.");
    }
  }

  // ---- runs

  /** The runs by inning. Reports each box; returns {side: list} when both lists can be used for the checks that
      follow (whole numbers or X, the same length, X only where it can be), else null. */
  function checkRuns(out, sheet) {
    const ctx = out.ctx;
    const value = get(sheet, "runs");
    if (value === null) {
      out.empty("runs", "is empty. Write the runs each team scored in each inning, visitors and home.");
      return null;
    }
    if (!isMap(value)) {
      out.error("runs", "should list the runs for home and away, like 'away: [2, 0, 1]' and 'home: [1, 0, X]'");
      return null;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("runs", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const [first] = sidesOrder(sheet);
    const top = inningsOf(ctx) + MAX_EXTRA_BOXES;
    const lists = {};
    let usable = true;
    for (const side of SIDES) {
      const base = path("runs", side);
      const rows = get(value, side);
      const team = out.team(side);
      if (rows === null) {
        out.empty(base, `is empty. Write the runs ${team} scored in each inning, one box each.`);
        usable = false;
        continue;
      }
      if (!isList(rows) || !(rows.length >= 1 && rows.length <= top)) {
        const count = isList(rows) ? `${rows.length} boxes` : "no list of boxes";
        out.error(base, `${team} has ${count}. Runs are a list of 1 to ${top} boxes, one for each inning played ` +
          "(write X for a bottom half that was not needed).");
        usable = false;
        continue;
      }
      lists[side] = rows;
      rows.forEach((v, i) => {
        const at = path(base, i);
        if (v === null) {
          out.empty(at, `is empty. Write ${team}'s runs in inning ${i + 1}, or X if they did not bat.`);
          usable = false;
        } else if (v === X) {
          if (side === first) {
            out.error(at, `X is for the team batting last. ${team} batted first, so write their runs.`);
            usable = false;
          } else if (i !== rows.length - 1) {
            out.error(at, `X can only be in the last inning played: ${team} batted in the rest. ` +
              "Write their runs.");
            usable = false;
          }
        } else if (!boxOk(v, MAX_RUNS)) {
          out.error(at, `${pyRepr(v)} isn't a number of runs: write a whole number from 0 to ${MAX_RUNS}, or X.`);
          usable = false;
        } else checkLimit(out, v, i, at);
      });
    }
    const both = Object.keys(lists).length === 2;
    if (both && lists.home.length !== lists.away.length) {
      const short = lists.away.length < lists.home.length ? "away" : "home";
      out.error(path("runs", short), "both teams have a box for every inning played: write X for a bottom half " +
        "that was not needed.");
      usable = false;
    }
    return usable && both ? lists : null;
  }

  function checkLimit(out, v, i, at) {
    const ctx = out.ctx;
    if (!limitedInning(i, ctx) || v <= limitCap(ctx)) return;
    const limit = intOpt(ctx, "run_limit");
    if (opt(ctx, "limit_play") === "finish") {
      out.error(at, `${v} runs is more than the limit of ${limit} a half-inning plus the play that reached it ` +
        `(${limit + EXTRA_PLAY}): check the box.`);
    } else {
      out.error(at, `${v} runs is more than the limit of ${limit} a half-inning: check the box.`);
    }
  }

  /** The rules that need both lists: X, the walk-off, how many innings. */
  function checkInnings(out, game) {
    const ctx = out.ctx;
    const { last, n, nums } = game;
    const innings = inningsOf(ctx);
    const lists = game.lists;
    const [behind, ahead] = afterTop(game, n - 1);   // the team batting last, and the team batting first
    const lastTeam = out.team(last);
    if (lists[last][n - 1] === X) {
      if (behind <= ahead) {
        const word = behind < ahead ? "trailed" : "was level at";
        const stopped = n < innings ? (` If the game was called before they finished the ${ordinal(n)}, leave that ` +
          "inning out for both teams.") : "";
        out.error(path("runs", last, n - 1),
          `${lastTeam} ${word} ${behind}-${ahead} after the top of the ${ordinal(n)}, so they batted: ` +
          `write their runs.${stopped}`);
      }
    } else if (n >= innings && behind > ahead) {
      out.warning(path("runs", last, n - 1),
        `${lastTeam} led ${behind}-${ahead} after the top of the ${ordinal(n)}, so the game was over: ` +
        "not needed, write X.");
    } else if (walkedOff(game, ctx)) {
      const needed = ahead - behind + 1;
      const scored = nums[last][n - 1];
      if (scored > needed + EXTRA_PLAY) {
        out.warning(path("runs", last, n - 1),
          `${lastTeam} needed ${plural(needed, "run")} to win and the game ends when the winning run ` +
          `scores (only a home run brings in more): ${scored} runs is a lot, check the box.`);
      }
    }
    if (n > innings) checkExtraInnings(out, game);
  }

  function checkExtraInnings(out, game) {
    const ctx = out.ctx;
    const innings = inningsOf(ctx);
    const n = game.n;
    let over = null;
    for (let k = innings; k < n; k++) {
      if (!levelAfter(game, k)) { over = k; break; }
    }
    const first = game.first;                        // the top half of the first inning that should not exist
    if (over !== null) {
      const at = path("runs", first, over);
      if (over === innings) {
        out.error(at, `the score was not level after ${innings} innings, so there is no inning ${innings + 1}. ` +
          "Take the extra innings out.");
      } else {
        out.error(at, `the game was over after inning ${over}: a team led at the end of a complete extra ` +
          "inning. Take the later innings out.");
      }
      return;
    }
    const allowed = intOpt(ctx, "extra_innings");
    if (ctx.game_type !== "playoff" && n - innings > allowed) {
      const what = allowed === 0 ? "no extra innings" : `at most ${plural(allowed, "extra inning")}`;
      out.error(path("runs", first, innings + allowed),
        `this league plays ${what} in the regular season: a game level after ` +
        `${innings + allowed} innings is a tie. Take the extra innings out.`);
    }
  }

  // ---- called

  function checkCalled(out, sheet, game) {
    const ctx = out.ctx;
    const value = get(sheet, "called");
    const innings = inningsOf(ctx);
    const n = game ? game.n : null;
    if (value === null) {
      if (n !== null && n < innings) {
        out.error("called", `a ${n}-inning game is shorter than ${innings}: if it was called, add 'called: mercy', ` +
          "'time', 'weather', 'darkness' or 'other' (a game that is replayed stays out of the games folder).");
      }
      return;
    }
    if (!isText(value) || !CALLED_WORDS.includes(value)) {
      out.error("called", `${pyRepr(value)} isn't a reason. Use one of: ${CALLED_WORDS.join(", ")}.`);
      return;
    }
    if (n === null) return;
    if (n >= innings) {
      out.error("called", `the game lasted ${plural(n, "inning")}, so it was not called. Take 'called' out.`);
      return;
    }
    if (value === "mercy") checkMercy(out, game);
    const official = intOpt(ctx, "official_innings");
    if (n < official) {
      out.warning("called", `fewer than ${plural(official, "inning")} ${official === 1 ? "was" : "were"} played: does the game count? A game that is ` +
        "replayed stays out of the games folder.");
    }
  }

  function checkMercy(out, game) {
    const ctx = out.ctx;
    const runs = intOpt(ctx, "mercy_runs");
    const after = intOpt(ctx, "mercy_after");
    if (runs === 0) {
      out.error("called", "this league has no mercy rule (rules.mercy_runs is 0). Use another reason, or set " +
        "the rule.");
      return;
    }
    const lead = Math.abs(game.total.home - game.total.away);
    if (lead < runs) out.warning("called", `the mercy rule is a lead of ${plural(runs, "run")} and the lead was ${lead}: check the reason.`);
    if (game.n < after) {
      out.warning("called", `the mercy rule applies after ${plural(after, "inning")} (${after - 1}½ when the team batting last ` +
        `leads) and ${game.n} were played: check the reason.`);
    }
  }

  // ---- batting

  /** The batting order and lines. Returns {side: {lines: bool, h: sum of H or null}} for the totals check. */
  function checkBatting(out, sheet, game) {
    const mode = opt(out.ctx, "batting");
    const info = { home: { lines: false, h: null }, away: { lines: false, h: null } };
    const value = get(sheet, "batting");
    if (mode === "none") {
      if (value !== null) {
        out.error("batting", "this league keeps team results only (rules.batting is none), so there is no " +
          "batting order. Take it out.");
      }
      return info;
    }
    if (value === null) {
      out.empty("batting", "is empty. List each team's batters in batting order (and their lines when the league " +
        "keeps them).");
      return info;
    }
    if (!isMap(value)) {
      out.error("batting", "should list the batters for home and away, like 'home: [...]' and 'away: [...]'");
      return info;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("batting", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const seen = new Map();
    const shown = {};
    for (const side of SIDES) {
      const rows = get(value, side);
      const base = path("batting", side);
      if (rows === null) {
        out.empty(base, `is empty. List ${out.team(side)}'s batters in batting order.`);
        continue;
      }
      if (!isList(rows) || !(rows.length >= 1 && rows.length <= MAX_BATTERS)) {
        const count = isList(rows) ? `${rows.length} rows` : "no list of rows";
        out.error(base, `${out.team(side)} has ${count}. A batting order is a list of 1 to ${MAX_BATTERS} batters, ` +
          "one row each: {player: norm-w, ab: 4, r: 1, h: 2, rbi: 0, hr: 0, bb: 0}");
        continue;
      }
      shown[side] = checkSideRows(out, rows, base, side, seen, mode, game);
      info[side] = shown[side];
    }
    checkSidesAgree(out, mode, shown);
    return info;
  }

  function checkSideRows(out, rows, base, side, seen, mode, game) {
    const ctx = out.ctx;
    const team = out.team(side);
    const withLine = [];
    const withoutLine = [];
    const sums = Object.fromEntries(LINE_KEYS.map((k) => [k, 0]));
    let complete = true;
    rows.forEach((row, i) => {
      const at = path(base, i);
      if (!isMap(row)) {
        out.error(at, "a row looks like {player: norm-w, ab: 4, r: 1, h: 2, rbi: 0, hr: 0, bb: 0}");
        complete = false;
        return;
      }
      for (const key of row.keys()) {
        if (!ROW_KEYS.includes(key)) {
          out.error(path(at, key), `'${pyStr(key)}' isn't part of a batting row. Use one of: ${ROW_KEYS.join(", ")}.`);
        }
      }
      checkPlayer(out, row, at, side, seen);
      if (!hasLine(row)) {
        withoutLine.push(i);
        if (mode === "every_game") {
          out.empty(at, "has no batting line. This league keeps a line for every batter in every game: " +
            `write ab, r, h, rbi, hr and bb for ${playerName(ctx, row)}.`);
        }
        complete = false;
        return;
      }
      withLine.push(i);
      if (mode === "order") {
        const key = LINE_KEYS.find((k) => row.has(k));
        out.error(path(at, key), "this league keeps the batting order only (rules.batting is order), so there " +
          "are no batting lines. Take it out.");
        complete = false;
        return;
      }
      const values = checkLine(out, row, at);
      if (values === null) complete = false;
      else for (const k of LINE_KEYS) sums[k] += values[k];
    });
    if (mode === "optional" && withLine.length && withoutLine.length) {
      out.error(path(base, withoutLine[0]), `${team}: some batters have a line and some do not. All of a team's ` +
        "batters have a line, or none.");
    }
    const lines = withLine.length > 0 && mode !== "order";
    complete = complete && lines;
    checkSideTotals(out, rows, base, side, sums, complete, game);
    return { lines, h: complete ? sums.h : null, any: lines };
  }

  function playerName(ctx, row) {
    const pid = get(row, "player");
    if (isText(pid) && ctx.players.has(pid)) return ctx.players.get(pid).label;
    const name = get(row, "name");
    return pyBool(name) ? pyStr(name) : "this batter";
  }

  function checkPlayer(out, row, at, side, seen) {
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
    const teamId = Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null;
    if (!player.sub && player.team !== teamId) {
      out.warning(pat, `${player.label} is not on ${out.team(side)}. If a spare filled in, mark them sub: true in ` +
        "players.yml.");
    }
  }

  /** One batter's line. Returns {key: value} when all six are usable, else null. */
  function checkLine(out, row, at) {
    const values = {};
    let ok = true;
    const who = playerName(out.ctx, row);
    for (const key of LINE_KEYS) {
      const kat = path(at, key);
      const v = get(row, key);
      if (v === null) {
        out.empty(kat, `is empty. Write ${who}'s ${key.toUpperCase()} (0 if none).`);
        ok = false;
      } else if (!boxOk(v, MAX_LINE)) {
        out.error(kat, `${pyRepr(v)} isn't a count: write a whole number from 0 to ${MAX_LINE}.`);
        ok = false;
      } else values[key] = v;
    }
    if (!ok) return null;
    if (values.h > values.ab) {
      out.error(path(at, "h"), `${who} has ${plural(values.h, "hit")} in ${plural(values.ab, "at-bat")}. Hits can't be more than ` +
        "at-bats: check the line.");
      ok = false;
    }
    if (values.hr > values.h) {
      out.error(path(at, "hr"), `${who} has ${plural(values.hr, "home run")} in ${plural(values.h, "hit")}. Home runs are hits: ` +
        "check the line.");
      ok = false;
    }
    return values;
  }

  /** The checks over one side's whole column of lines: runs, RBI and home runs. */
  function checkSideTotals(out, rows, base, side, sums, complete, game) {
    const ctx = out.ctx;
    const team = out.team(side);
    if (game && complete) {
      const scored = game.total[side];
      if (sums.r !== scored) {
        out.error(base, `the batters' R add up to ${sums.r} but ${team} scored ${scored}: check the R column.`);
      }
      if (sums.rbi > scored) {
        out.warning(base, `the batters' RBI add up to ${sums.rbi} but ${team} scored ${scored}: ` +
          "a run can only be batted in once, check the RBI column.");
      }
    }
    const limit = intOpt(ctx, "hr_limit");
    if (complete && limit && sums.hr > limit) {
      out.warning(base, `${team} hit ${sums.hr} home runs and the league's limit is ${limit} a game: check the ` +
        "HR column.");
    }
    if (game && complete) {
      const batted = game.lists[side].filter((v) => v !== X).length;
      rows.forEach((row, i) => {
        const pa = row.get("ab") + row.get("bb");
        if (pa > batted + 2) {
          out.warning(path(base, i, "ab"), `${playerName(ctx, row)} has ${pa} plate appearances and ${team} batted ` +
            `${plural(batted, "inning")}: check the line.`);
        }
      });
    }
  }

  function checkSidesAgree(out, mode, shown) {
    if (mode !== "optional") return;
    const withLines = SIDES.filter((s) => shown[s] && shown[s].lines);
    const without = SIDES.filter((s) => shown[s] && !shown[s].lines);
    if (withLines.length && without.length) {
      out.warning(path("batting", without[0]), `only ${out.team(withLines[0])} has batting lines: is a page missing? ` +
        "A game has lines for both teams, or for neither.");
    }
  }

  // ---- totals

  function checkTotals(out, sheet, game, info) {
    const value = get(sheet, "totals");
    if (value === null) {
      out.empty("totals", "is empty. Write each team's R (runs), and H (hits) and E (errors) when the league keeps " +
        "them.");
      return;
    }
    if (!isMap(value)) {
      out.error("totals", "should list the R H E boxes for home and away, like 'home: {r: 14, h: 18}'");
      return;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("totals", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    for (const side of SIDES) {
      const base = path("totals", side);
      const row = get(value, side);
      const team = out.team(side);
      if (row === null) {
        out.empty(base, `is empty. Write ${team}'s R box, and H and E when the league keeps them.`);
        continue;
      }
      if (!isMap(row)) {
        out.error(base, `should be a row like {r: 14, h: 18}, with ${team}'s boxes`);
        continue;
      }
      for (const key of row.keys()) {
        if (!TOTALS_KEYS.includes(key)) {
          out.error(path(base, key), `'${pyStr(key)}' isn't a box. Use one of: ${TOTALS_KEYS.join(", ")}.`);
        }
      }
      checkR(out, row, base, side, game);
      checkH(out, row, base, side, info[side]);
      checkE(out, row, base, side);
    }
  }

  function checkR(out, row, base, side, game) {
    const at = path(base, "r");
    const v = get(row, "r");
    const team = out.team(side);
    if (v === null) out.empty(at, `is empty. Write ${team}'s R box (the runs they scored).`);
    else if (!isInt(v) || v < 0) out.error(at, `${pyRepr(v)} isn't a number of runs: write a whole number.`);
    else if (game && v !== game.total[side]) {
      out.error(at, `R says ${v}, the innings add up to ${game.total[side]}: check the R box and the innings.`);
    }
  }

  function checkH(out, row, base, side, info) {
    const at = path(base, "h");
    const v = get(row, "h");
    const kept = opt(out.ctx, "team_hits") === "kept";
    const team = out.team(side);
    if (v === null) {
      if (kept && !info.lines) out.empty(at, `is empty. Write ${team}'s H box (hits).`);
      return;
    }
    if (!boxOk(v, MAX_BOX)) {
      out.error(at, `${pyRepr(v)} isn't a number of hits: write a whole number from 0 to ${MAX_BOX}.`);
    } else if (!kept && !info.lines) {
      out.error(at, "this league does not keep team hits (rules.team_hits is none). Take the H box out.");
    } else if (info.h !== null && v !== info.h) {
      out.error(at, `H says ${v}, the batters' hits add up to ${info.h}: check the H box and the H column.`);
    }
  }

  function checkE(out, row, base, side) {
    const at = path(base, "e");
    const v = get(row, "e");
    const kept = opt(out.ctx, "team_errors") === "kept";
    if (v === null) {
      if (kept) out.empty(at, `is empty. Write ${out.team(side)}'s E box (errors).`);
      return;
    }
    if (!kept) out.error(at, "this league does not keep errors (rules.team_errors is none). Take the E box out.");
    else if (!boxOk(v, MAX_BOX)) {
      out.error(at, `${pyRepr(v)} isn't a number of errors: write a whole number from 0 to ${MAX_BOX}.`);
    }
  }

  // ------------------------------------------------------------------ readable

  /** May `read` be called on a sheet `check` gave these problems? No error and, written as a finished file, its
      only errors are batting rows with no player id yet (a spare written in by name). */
  function readable(sheet, ctx, problems) {
    if (problems.some((p) => p.level === "error")) return false;
    if (ctx.folder === "games") return true;
    const final = check(sheet, core.replace(ctx, { folder: "games" })).filter((p) => p.level === "error");
    return final.every((p) => p.at.startsWith("batting.") && p.at.endsWith(".player"));
  }

  // ------------------------------------------------------------------ read

  /** The numbers of a sheet `check` accepted (warnings allowed). Arithmetic only. */
  function read(sheet, ctx) {
    const innings = inningsOf(ctx);
    const [first, last] = sidesOrder(sheet);
    const runs = get(sheet, "runs");
    const boxes = {};
    for (const s of SIDES) boxes[s] = [...(get(runs, s) || [])];
    const n = Math.max(boxes.home.length, boxes.away.length);
    const nums = {};
    const regulation = {};
    const final = {};
    for (const s of SIDES) {
      nums[s] = boxes[s].map(num);
      regulation[s] = Array.from({ length: innings },
        (_, i) => (i >= boxes[s].length || boxes[s][i] === X ? null : nums[s][i]));
      final[s] = sum(nums[s]);
    }
    const extra = {};
    if (n > innings) for (const s of SIDES) extra[s] = nums[s].slice(innings);
    const score = core.score({ final, periods: regulation, extra, decided_in: n > innings ? "overtime" : "regulation",
      final_at: { home: "sheet.totals.home.r", away: "sheet.totals.away.r" } });
    const batting = readBatting(sheet, ctx);
    const lines = [];
    for (const side of SIDES) {
      for (const row of batting[side]) {
        if (!pyBool(row.player)) continue;
        lines.push(core.line({ side, player: row.player, group: "player",
          counts: row.line !== null ? { ...row.line } : {} }));
      }
    }
    const limit = intOpt(ctx, "run_limit");
    const limited = Array.from({ length: n }, (_, i) => limitedInning(i, ctx));
    const xInnings = {};
    const runsBy = {};
    const limitInnings = {};
    for (const s of SIDES) {
      xInnings[s] = [];
      limitInnings[s] = [];
      boxes[s].forEach((v, i) => {
        if (v === X) xInnings[s].push(i + 1);
        if (limit && limited[i] && isInt(v) && v >= limit) limitInnings[s].push(i + 1);
      });
      runsBy[s] = boxes[s].map((v) => (v === X ? null : num(v)));
    }
    const game = { first, last, n, nums, total: final, lists: boxes };
    const walkOff = n > 0 && boxes[first].length === n && boxes[last].length === n && walkedOff(game, ctx);
    const totals = {};
    const hasLines = {};
    const hrPlayers = {};
    const h3Players = {};
    for (const s of SIDES) {
      totals[s] = readTotals(sheet, s, batting[s]);
      hasLines[s] = batting[s].some((row) => row.line !== null);
      const named = batting[s].filter((r) => pyBool(r.player) && r.line !== null);
      hrPlayers[s] = named.filter((r) => r.line.hr > 0).map((r) => ({ player: r.player, hr: r.line.hr }));
      h3Players[s] = named.filter((r) => r.line.h >= 3).map((r) => ({ player: r.player, h: r.line.h }));
    }
    const called = get(sheet, "called");
    const facts = {
      innings, played: n, bats_first: first, bats_last: last, run_limit: limit, limited, runs: runsBy,
      x_innings: xInnings, limit_innings: limitInnings,
      called: CALLED_WORDS.includes(called) ? called : null,
      walk_off: walkOff, totals, has_lines: hasLines, batting, hr_players: hrPlayers, h3_players: h3Players,
    };
    return core.reading({ score, lines, team_lines: {}, facts });
  }

  function readBatting(sheet, ctx) {
    const out = { home: [], away: [] };
    const value = get(sheet, "batting");
    if (opt(ctx, "batting") === "none" || !isMap(value)) return out;
    for (const side of SIDES) {
      for (const row of get(value, side) || []) {
        if (!isMap(row)) continue;
        let line = null;
        if (hasLine(row) && opt(ctx, "batting") !== "order") {
          line = Object.fromEntries(LINE_KEYS.map((k) => [k, num(get(row, k))]));
        }
        const pid = get(row, "player");
        const name = get(row, "name");
        out[side].push({ player: isText(pid) ? pid : null, name: isText(name) ? name : null, line });
      }
    }
    return out;
  }

  /** R, H, E for one side: the boxes, with H the sum of the batting lines when the box is empty. */
  function readTotals(sheet, side, rows) {
    let box = get(get(sheet, "totals"), side);
    if (!isMap(box)) box = new Map();
    const lined = rows.filter((r) => r.line !== null).map((r) => r.line);
    const whole = (k) => (isInt(get(box, k)) ? get(box, k) : null);
    const h = whole("h") !== null ? whole("h") : (lined.length ? sum(lined.map((ln) => ln.h)) : null);
    return { r: whole("r"), h, e: whole("e") };
  }

  return { check, read, readable };
});
