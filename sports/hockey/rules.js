/* The rules of hockey in JavaScript: check, read and readable, ported line for line from rules.py (same order of
   checks, same messages, same paths, same numbers). tests/js/sport_fixtures.test.mjs runs both on
   sports/hockey/fixtures/. Change rules.py first, rewrite the fixtures
   (UPDATE_FIXTURES=1 python -m pytest tests/test_hockey_fixtures.py), then this file. present and derive are not
   ported: only the site's pages use them.

   The sheet arrives as the core's YAML reader gives it: blocks are Maps, whole numbers are numbers, decimals PyFloat.
   In a browser this is window.ST.sports.hockey (after core.js); in Node, require() it. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../../assets/js/entry/core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sports = root.ST.sports || {};
    root.ST.sports.hockey = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isInt, isMap, isList, isText, pyRepr, pyStr, pyBool, pyEq, problem } = core;

  const SIDES = ["home", "away"];
  const SHEET_KEYS = ["roster", "goals", "penalties", "goalies", "shootout", "score"];
  const ROSTER_KEYS = ["player", "name", "num"];
  const GOAL_KEYS = ["period", "time", "side", "num", "assists", "strength", "en", "ps"];
  const PENALTY_KEYS = ["period", "time", "side", "num", "served_by", "infraction", "minutes"];
  const GOALIE_KEYS = ["num", "ga", "shots", "decision"];
  const SCORE_SIDE_KEYS = ["periods", "ot", "so", "final"];
  const SHOOTOUT_KEYS = ["first", "home", "away"];
  const ATTEMPT_KEYS = ["num", "scored"];
  const STRENGTHS = ["EV", "PP", "SH"];
  const USUAL_MINUTES = [2, 4, 5, 10];
  const MAX_ROSTER = 25;
  const MAX_ASSISTS = 2;
  const MAX_MINUTES = 20;
  const BENCH = "bench";

  // The option defaults (sport.yml is the source; these keep a context with no options usable).
  const DEFAULT_PERIODS = 3;
  const DEFAULT_PERIOD_MINUTES = 15;
  const DEFAULT_OT_MINUTES = 5;
  const DEFAULT_SHOOTOUT_ROUNDS = 3;

  // Python's str.strip() whitespace.
  const STRIP_RE = /^[\t-\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\t-\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g;
  const OT_RE = /^OT([2-9]|[1-9][0-9])$/;
  const TIME_RE = /^([0-9]{1,2}):([0-5][0-9])$/;

  // ------------------------------------------------------------------ small helpers

  const has = (m, k) => isMap(m) && m.has(k);
  const get = (m, k) => (has(m, k) ? m.get(k) : null);
  const sum = (list) => list.reduce((a, b) => a + b, 0);
  const path = (...parts) => parts.map(pyStr).join(".");
  const other = (side) => (side === "home" ? "away" : "home");
  const isIntList = (v) => isInt(v) && v >= 0;

  function option(ctx, key, def) {
    const value = Object.prototype.hasOwnProperty.call(ctx.options, key) ? ctx.options[key] : def;
    return value === null || value === undefined ? def : value;
  }

  function positive(ctx, key, def) {
    const value = option(ctx, key, def);
    return isInt(value) && value > 0 ? value : def;
  }

  const periodsOf = (ctx) => positive(ctx, "periods", DEFAULT_PERIODS);
  const periodMinutes = (ctx) => positive(ctx, "period_minutes", DEFAULT_PERIOD_MINUTES);
  const otMinutes = (ctx) => positive(ctx, "overtime_minutes", DEFAULT_OT_MINUTES);
  const roundsOf = (ctx) => positive(ctx, "shootout_rounds", DEFAULT_SHOOTOUT_ROUNDS);
  const remainingClock = (ctx) => option(ctx, "clock", "elapsed") === "remaining";
  const shotsRecorded = (ctx) => option(ctx, "goalie_shots", "none") === "recorded";

  function goalCap(ctx) {
    const value = option(ctx, "goal_cap", 0);
    return isInt(value) && value > 0 ? value : 0;
  }

  function teamName(ctx, side) {
    const team = ctx.teams.get(Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null);
    return team ? team.name : side.charAt(0).toUpperCase() + side.slice(1).toLowerCase();
  }

  /** The lookup key of a jersey number: 0 to 99 as a number, or "00" as text. null for anything else. */
  function numKey(v) {
    if (isInt(v) && v >= 0 && v <= 99) return String(v);
    if (isText(v) && v === "00") return "00";
    return null;
  }

  const sideOk = (v) => isText(v) && SIDES.includes(v);

  /** 1 to periods for a regulation period, periods + 1 for OT, periods + n for OTn (n from 2); else null. */
  function periodIndex(v, ctx) {
    const count = periodsOf(ctx);
    if (isInt(v) && v >= 1 && v <= count) return v;
    if (isText(v)) {
      if (v === "OT") return count + 1;
      const match = OT_RE.exec(v);
      if (match) return count + Number(match[1]);
    }
    return null;
  }

  /** Seconds from a time written like "4:12" (minutes, then two digits of seconds), else null. */
  function seconds(v) {
    if (!isText(v)) return null;
    const match = TIME_RE.exec(v);
    return match ? Number(match[1]) * 60 + Number(match[2]) : null;
  }

  /** "period 2", "overtime", "overtime 2" (for messages). */
  function periodWord(index, ctx) {
    const count = periodsOf(ctx);
    if (index <= count) return `period ${index}`;
    const n = index - count;
    return n === 1 ? "overtime" : `overtime ${n}`;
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

  // ------------------------------------------------------------------ parsing one row (shared by check and read)

  /** A goal line as plain facts, with null for any box that is empty or not usable. null for a non-row. */
  function goalRow(row, ctx) {
    if (!isMap(row)) return null;
    const assists = get(row, "assists");
    return {
      period: periodIndex(get(row, "period"), ctx),
      secs: seconds(get(row, "time")),
      side: sideOk(get(row, "side")) ? row.get("side") : null,
      num: numKey(get(row, "num")),
      assists: isList(assists) ? assists.map(numKey) : [],
      strength: STRENGTHS.includes(get(row, "strength")) ? row.get("strength") : "EV",
      en: get(row, "en") === true,
      ps: get(row, "ps") === true,
    };
  }

  function penaltyRow(row, ctx) {
    if (!isMap(row)) return null;
    const minutes = get(row, "minutes");
    const bench = get(row, "num") === BENCH;
    return {
      period: periodIndex(get(row, "period"), ctx),
      secs: seconds(get(row, "time")),
      side: sideOk(get(row, "side")) ? row.get("side") : null,
      num: bench ? null : numKey(get(row, "num")),
      bench,
      served_by: numKey(get(row, "served_by")),
      minutes: isIntList(minutes) ? minutes : 0,
    };
  }

  /** Sorts a time within a period in the order the game was played. */
  function timeKey(secs, ctx) {
    const value = secs || 0;
    return remainingClock(ctx) ? -value : value;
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
    const rosters = checkRoster(out, sheet);
    const [goals, goalsOk] = checkGoals(out, sheet, rosters);
    const penalties = checkPenalties(out, sheet, rosters);
    checkStrengthMarks(out, sheet, goals, penalties);
    checkGoalies(out, sheet, rosters, goals, goalsOk);
    checkScore(out, sheet, rosters, goals, goalsOk);
    return out.problems;
  }

  // ---- roster

  /** The roster. Returns {side: Map(number key -> row) or null}: null when that side's roster can't be used, so a
      number is not looked up on it. */
  function checkRoster(out, sheet) {
    const rosters = { home: null, away: null };
    const value = get(sheet, "roster");
    if (value === null) {
      out.empty("roster", "is empty. List the players who dressed for each team, with their jersey numbers.");
      return rosters;
    }
    if (!isMap(value)) {
      out.error("roster", "should list the players for home and away, like 'home: [...]' and 'away: [...]'");
      return rosters;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("roster", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    const seen = new Map();
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("roster", side);
      const rows = get(value, side);
      if (rows === null) {
        out.empty(base, `is empty. List the players who dressed for ${team}, with their jersey numbers.`);
        continue;
      }
      if (!isList(rows) || !(rows.length >= 1 && rows.length <= MAX_ROSTER)) {
        const count = isList(rows) ? `${rows.length} rows` : "no list of rows";
        out.error(base, `${team} has ${count}. A roster is a list of 1 to ${MAX_ROSTER} players, one row each: ` +
          "{player: len-t, num: 31}");
        continue;
      }
      const numbers = new Map();
      rows.forEach((row, i) => {
        const at = path(base, i);
        if (!isMap(row)) {
          out.error(at, "a row looks like {player: len-t, num: 31}");
          return;
        }
        for (const key of row.keys()) {
          if (!ROSTER_KEYS.includes(key)) {
            out.error(path(at, key), `'${pyStr(key)}' isn't part of a roster row. Use one of: ${ROSTER_KEYS.join(", ")}.`);
          }
        }
        checkRosterNumber(out, row, at, numbers, team);
        checkRosterPlayer(out, row, at, side, seen);
      });
      rosters[side] = numbers;
    }
    return rosters;
  }

  function checkRosterNumber(out, row, at, numbers, team) {
    const nat = path(at, "num");
    const value = get(row, "num");
    if (value === null) {
      out.error(nat, `is missing. Write ${team}'s jersey number for this player (0 to 99, or "00" in quotes).`);
      return;
    }
    const key = numKey(value);
    if (key === null) {
      out.error(nat, `${pyRepr(value)} isn't a jersey number: write a whole number from 0 to 99, or "00" in quotes`);
    } else if (numbers.has(key)) {
      out.error(nat, `number ${pyStr(value)} is on two rows of ${team}. Each jersey number is on one row.`);
    } else {
      numbers.set(key, row);
    }
  }

  function checkRosterPlayer(out, row, at, side, seen) {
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
    const sideTeam = Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null;
    if (!player.sub && player.team !== sideTeam) {
      out.warning(pat, `${player.label} is not on ${out.team(side)}. If a spare filled in, mark them sub: true in ` +
        "players.yml");
    }
  }

  /** Looks a jersey number up on a side's roster; the problem names the box. Returns the key or null. */
  function rosterNumber(out, rosters, side, value, at, what) {
    const key = numKey(value);
    if (key === null) {
      out.error(at, `${pyRepr(value)} isn't a jersey number: write a whole number from 0 to 99, or "00" in quotes`);
      return null;
    }
    const roster = sideOk(side) ? rosters[side] : null;
    if (roster !== null && !roster.has(key)) {
      out.error(at, `#${pyStr(value)} (${what}) isn't on ${out.team(side)}'s roster. Check the number, or add the player to the roster.`);
    }
    return key;
  }

  // ---- when and who (shared by goals and penalties)

  /** period, time and side of a goal or penalty line. Returns [period index, seconds, side] with null for a box
      that is empty or wrong. */
  function checkWhen(out, row, at, word) {
    const ctx = out.ctx;
    const count = periodsOf(ctx);
    let pidx = null;
    const period = get(row, "period");
    if (period === null) {
      out.empty(path(at, "period"), `is empty. Write the period of the ${word}: 1 to ${count}, or OT.`);
    } else {
      pidx = periodIndex(period, ctx);
      if (pidx === null) {
        out.error(path(at, "period"), `period ${pyRepr(period)} should be 1 to ${count}, OT, or OT2, OT3... ` +
          "(playoff sudden death)");
      } else if (pidx > count + 1 && !suddenDeathPlayoff(ctx)) {
        out.error(path(at, "period"), `${pyStr(period)} isn't possible here: only a playoff game played to a first goal ` +
          "(sudden death) has OT2, OT3...; write OT");
      }
    }
    let secs = null;
    const time = get(row, "time");
    const tat = path(at, "time");
    if (time === null) {
      out.empty(tat, `is empty. Write the time of the ${word}, like "4:12" (in quotes).`);
    } else if (isInt(time) && time >= 60) {
      const clock = `${Math.floor(time / 60)}:${String(time % 60).padStart(2, "0")}`;
      out.error(tat, `the time ${time} looks like ${clock} written without quotes (some YAML readers turn an unquoted ` +
        `${clock} into ${time}): write it in quotes, like "${clock}"`);
    } else if (!isText(time)) {
      out.error(tat, `the time ${pyRepr(time)} should be text in quotes, like "4:12"`);
    } else {
      secs = seconds(time);
      if (secs === null) {
        out.error(tat, `${pyRepr(time)} isn't a time: write minutes and seconds in quotes, like "4:12"`);
      } else if (pidx !== null) {
        const limit = pidx <= count ? periodMinutes(ctx) : otMinutes(ctx);
        if (secs > limit * 60) {
          out.error(tat, `${time} is past the end of ${periodWord(pidx, ctx)}, which is ${limit} minutes long`);
          secs = null;
        }
      }
    }
    let side = null;
    const value = get(row, "side");
    if (value === null) {
      out.empty(path(at, "side"), `is empty. Which team had the ${word}: ${out.team("home")} or ${out.team("away")}?`);
    } else if (!sideOk(value)) {
      out.error(path(at, "side"), `side ${pyRepr(value)} should be home or away`);
    } else {
      side = value;
    }
    return [pidx, secs, side];
  }

  /** Warn when a line's time is out of order with the line before it in the same period. */
  function checkOrder(out, rows, base, ctx, word) {
    let previous = null;
    rows.forEach((row, i) => {
      const current = row && [row.period, row.secs];
      if (previous && current && current[0] !== null && previous[0] === current[0] &&
          current[1] !== null && previous[1] !== null) {
        const late = remainingClock(ctx) ? current[1] > previous[1] : current[1] < previous[1];
        if (late) {
          const direction = remainingClock(ctx) ? "later" : "earlier";
          out.warning(path(base, i, "time"), `this ${word} is ${direction} on the clock than the line before it in the ` +
            "same period: check the order, or the time");
        }
      }
      previous = current;
    });
  }

  // ---- goals

  /** Returns [goal rows as goalRow facts or null for a bad row, whether every goal has a period and a side]. */
  function checkGoals(out, sheet, rosters) {
    const ctx = out.ctx;
    const value = get(sheet, "goals");
    if (value === null) return [[], true];
    if (!isList(value)) {
      out.error("goals", "should be a list of goal lines, one for each goal, like [{period: 1, time: \"4:12\", side: home, num: 12}]");
      return [[], false];
    }
    const rows = [];
    let ok = true;
    const cap = goalCap(ctx);
    const counts = new Map();
    value.forEach((row, i) => {
      const at = path("goals", i);
      if (!isMap(row)) {
        out.error(at, "a goal line looks like {period: 1, time: \"4:12\", side: home, num: 12, assists: [4, 17]}");
        rows.push(null);
        ok = false;
        return;
      }
      for (const key of row.keys()) {
        if (!GOAL_KEYS.includes(key)) {
          out.error(path(at, key), `'${pyStr(key)}' isn't part of a goal line. Use one of: ${GOAL_KEYS.join(", ")}.`);
        }
      }
      const [pidx, , side] = checkWhen(out, row, at, "goal");
      const num = checkScorer(out, row, at, side, rosters);
      checkAssists(out, row, at, side, num, rosters);
      checkMarks(out, row, at);
      if (pidx === null || side === null) ok = false;
      if (cap && side !== null && num !== null) {
        const key = side + " " + num;
        counts.set(key, (counts.get(key) || 0) + 1);
        if (counts.get(key) === cap + 1) {
          out.warning(path(at, "num"), `#${pyStr(row.get("num"))} of ${out.team(side)} has more than ${plural(cap, "goal")} ` +
            "in this game, the most this league allows. Check the sheet.");
        }
      }
      rows.push(goalRow(row, ctx));
    });
    checkOrder(out, rows, "goals", ctx, "goal");
    return [rows, ok];
  }

  const suddenDeathPlayoff = (ctx) =>
    ctx.game_type === "playoff" && option(ctx, "playoff_overtime", "sudden_death") === "sudden_death";

  function checkScorer(out, row, at, side, rosters) {
    const nat = path(at, "num");
    const value = get(row, "num");
    if (value === null) {
      out.empty(nat, "is empty. Write the scorer's jersey number.");
      return null;
    }
    return rosterNumber(out, rosters, side, value, nat, "the scorer");
  }

  function checkAssists(out, row, at, side, scorer, rosters) {
    const aat = path(at, "assists");
    const value = get(row, "assists");
    if (value === null) return;
    if (!isList(value)) {
      out.error(aat, "should be a list of jersey numbers, like [4, 17], or left out for an unassisted goal");
      return;
    }
    if (value.length > MAX_ASSISTS) out.error(aat, `has ${value.length} assists. A goal has at most ${MAX_ASSISTS}.`);
    const seen = [];
    value.forEach((a, j) => {
      const jat = path(aat, j);
      const key = rosterNumber(out, rosters, side, a, jat, "an assist");
      if (key === null) return;
      if (scorer !== null && key === scorer) out.error(jat, `#${pyStr(a)} scored the goal and can't assist it too`);
      else if (seen.includes(key)) out.error(jat, `#${pyStr(a)} is listed twice on this goal`);
      seen.push(key);
    });
    if (get(row, "ps") === true && value.length) {
      out.error(aat, "a penalty shot is never assisted: take the assists out, or the ps mark");
    }
  }

  function checkMarks(out, row, at) {
    const strength = get(row, "strength");
    if (strength !== null && !STRENGTHS.includes(strength)) {
      out.error(path(at, "strength"), `strength ${pyRepr(strength)} should be EV, PP or SH (or left out for even strength)`);
    }
    for (const key of ["en", "ps"]) {
      if (get(row, key) !== null && get(row, key) !== true) {
        out.error(path(at, key), `${key} should be true (an empty-net goal / a penalty-shot goal), or left out`);
      }
    }
  }

  // ---- penalties

  /** Returns the penalty rows as penaltyRow facts (null for a bad row). */
  function checkPenalties(out, sheet, rosters) {
    const ctx = out.ctx;
    const value = get(sheet, "penalties");
    if (value === null) return [];
    if (!isList(value)) {
      out.error("penalties", "should be a list of penalty lines, like [{period: 1, time: \"12:15\", side: away, num: 21, " +
        "infraction: Tripping, minutes: 2}]");
      return [];
    }
    const rows = [];
    value.forEach((row, i) => {
      const at = path("penalties", i);
      if (!isMap(row)) {
        out.error(at, "a penalty line looks like {period: 1, time: \"12:15\", side: away, num: 21, infraction: Tripping, minutes: 2}");
        rows.push(null);
        return;
      }
      for (const key of row.keys()) {
        if (!PENALTY_KEYS.includes(key)) {
          out.error(path(at, key), `'${pyStr(key)}' isn't part of a penalty line. Use one of: ${PENALTY_KEYS.join(", ")}.`);
        }
      }
      const [, , side] = checkWhen(out, row, at, "penalty");
      checkPenaltyWho(out, row, at, side, rosters);
      checkInfraction(out, row, at);
      checkMinutes(out, row, at);
      rows.push(penaltyRow(row, ctx));
    });
    checkOrder(out, rows, "penalties", ctx, "penalty");
    return rows;
  }

  function checkPenaltyWho(out, row, at, side, rosters) {
    const nat = path(at, "num");
    const value = get(row, "num");
    if (value === null) {
      out.empty(nat, `is empty. Write the jersey number of the player who took the penalty, or ${BENCH} for a bench penalty.`);
    } else if (value !== BENCH) {
      rosterNumber(out, rosters, side, value, nat, "the penalty");
    }
    const served = get(row, "served_by");
    if (served !== null) {
      const sat = path(at, "served_by");
      if (value !== BENCH) {
        out.error(sat, `served_by is only for a bench penalty (num: ${BENCH}). Take it out, or write num: ${BENCH}.`);
      } else {
        rosterNumber(out, rosters, side, served, sat, "who served it");
      }
    }
  }

  function checkInfraction(out, row, at) {
    const value = get(row, "infraction");
    const iat = path(at, "infraction");
    if (value === null) out.empty(iat, "is empty. Write the infraction, like Tripping.");
    else if (!isText(value) || !value.replace(STRIP_RE, "")) out.error(iat, `${pyRepr(value)} should be text, like Tripping`);
  }

  function checkMinutes(out, row, at) {
    const value = get(row, "minutes");
    const mat = path(at, "minutes");
    if (value === null) {
      out.empty(mat, "is empty. Write the penalty minutes (2 for a minor).");
    } else if (!isInt(value) || !(value >= 1 && value <= MAX_MINUTES)) {
      out.error(mat, `${pyRepr(value)} should be a whole number of minutes from 1 to ${MAX_MINUTES}`);
    } else if (!USUAL_MINUTES.includes(value)) {
      out.warning(mat, `${value} minutes is unusual (2, 4, 5 and 10 are the usual penalties): check the sheet`);
    }
  }

  /** PP needs an opposing penalty in this period or the one before; SH needs one against the scorer's own team. */
  function checkStrengthMarks(out, sheet, goals, penalties) {
    const raw = get(sheet, "goals");
    if (!isList(raw)) return;
    const taken = new Set(penalties.filter((p) => p && p.side && p.period).map((p) => p.side + " " + p.period));
    goals.forEach((g, i) => {
      const row = raw[i];
      if (!g || !isMap(row) || !g.side || !g.period) return;
      for (const [mark, side] of [["PP", other(g.side)], ["SH", g.side]]) {
        if (get(row, "strength") === mark && !taken.has(side + " " + g.period) && !taken.has(side + " " + (g.period - 1))) {
          const who = out.team(side);
          out.warning(path("goals", i, "strength"),
            `${mark} goal, but ${who} has no penalty in this period or the one before: check the strength mark ` +
            "and the penalty list");
        }
      }
    });
  }

  // ---- goalies

  function checkGoalies(out, sheet, rosters, goals, goalsOk) {
    const value = get(sheet, "goalies");
    if (value === null) {
      out.empty("goalies", "is empty. List the goalies who played, with their goals against.");
      return;
    }
    if (!isMap(value)) {
      out.error("goalies", "should list the goalies for home and away, like 'home: [{num: 31, ga: 3}]'");
      return;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path("goalies", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("goalies", side);
      const rows = get(value, side);
      if (rows === null) {
        out.empty(base, `is empty. List ${team}'s goalies with their goals against.`);
        continue;
      }
      if (!isList(rows) || !(rows.length >= 1 && rows.length <= 2)) {
        out.error(base, `list ${team}'s goalie, or two when both played: [{num: 31, ga: 3}]`);
        continue;
      }
      const seen = [];
      const gas = [];
      let decisions = 0;
      rows.forEach((row, i) => {
        const at = path(base, i);
        if (!isMap(row)) {
          out.error(at, "a goalie row looks like {num: 31, ga: 3}");
          gas.push(null);
          return;
        }
        for (const key of row.keys()) {
          if (!GOALIE_KEYS.includes(key)) {
            out.error(path(at, key), `'${pyStr(key)}' isn't part of a goalie row. Use one of: ${GOALIE_KEYS.join(", ")}.`);
          }
        }
        checkGoalieNumber(out, row, at, side, rosters, seen);
        gas.push(checkGoalieNumbers(out, row, at));
        const decision = get(row, "decision");
        if (decision === true) {
          decisions += 1;
        } else if (decision !== null && !pyEq(decision, false)) {
          out.error(path(at, "decision"), `decision ${pyRepr(decision)} should be true on the goalie who gets the win or loss, ` +
            "or left out");
        }
      });
      if (rows.length === 2) {
        if (decisions === 0) out.empty(base, `${team} used two goalies: mark the one who gets the win or loss with decision: true`);
        else if (decisions > 1) out.error(base, `${team} has two goalies marked with the decision. Only one gets the win or loss.`);
      } else if (decisions && isMap(rows[0])) {
        out.warning(path(base, 0, "decision"), `decision isn't needed when ${team} used one goalie: that goalie gets it. Take it out.`);
      }
      checkGaTotal(out, side, base, gas, goals, goalsOk);
    }
  }

  function checkGoalieNumber(out, row, at, side, rosters, seen) {
    const nat = path(at, "num");
    const value = get(row, "num");
    if (value === null) {
      out.empty(nat, "is empty. Write the goalie's jersey number.");
      return;
    }
    const key = rosterNumber(out, rosters, side, value, nat, "the goalie");
    if (key !== null) {
      if (seen.includes(key)) out.error(nat, `goalie #${pyStr(value)} is listed twice for ${out.team(side)}`);
      seen.push(key);
    }
  }

  /** `ga` and `shots` of one goalie row. Returns the goals against when it is a usable number, else null. */
  function checkGoalieNumbers(out, row, at) {
    const ga = get(row, "ga");
    const gat = path(at, "ga");
    let usable = null;
    if (ga === null) out.empty(gat, "is empty. Write the goals against (0 for a shutout).");
    else if (!isInt(ga) || ga < 0) out.error(gat, `${pyRepr(ga)} should be a whole number of goals against, 0 or more`);
    else usable = ga;
    const shots = get(row, "shots");
    const sat = path(at, "shots");
    if (!shotsRecorded(out.ctx)) {
      if (shots !== null) {
        out.error(sat, "this league doesn't record shots against (rules.goalie_shots is none): take 'shots' out, or set " +
          "rules.goalie_shots to recorded");
      }
    } else if (shots === null) {
      out.empty(sat, "is empty. Write the shots against this goalie (this league records them).");
    } else if (!isInt(shots) || shots < 0) {
      out.error(sat, `${pyRepr(shots)} should be a whole number of shots, 0 or more`);
    } else if (usable !== null && shots < usable) {
      out.error(sat, `${plural(shots, "shot")} against but ${plural(usable, "goal")} against: a goalie faces at least as many shots as goals`);
    }
    return usable;
  }

  /** The goalies' GA add up to the other team's goals in the periods and OT, empty-net goals left out. */
  function checkGaTotal(out, side, base, gas, goals, goalsOk) {
    if (!goalsOk || !gas.length || gas.includes(null)) return;
    const against = goals.filter((g) => g && g.side === other(side));
    const emptyNet = against.filter((g) => g.en).length;
    const expected = against.length - emptyNet;
    if (sum(gas) !== expected) {
      const scorer = out.team(other(side));
      const tail = !emptyNet ? ", none into an empty net" :
        `, ${emptyNet} of them into an empty net (those aren't charged to a goalie)`;
      out.error(base, `the GA boxes add up to ${sum(gas)}, but ${scorer} scored ${against.length}${tail}: check the GA ` +
        "boxes and the goal lines");
    }
  }

  // ---- the score boxes, overtime and the shootout

  function checkScore(out, sheet, rosters, goals, goalsOk) {
    const ctx = out.ctx;
    const count = periodsOf(ctx);
    const score = get(sheet, "score");
    const boxes = { home: null, away: null };
    if (score === null) {
      out.empty("score", "is empty. Copy the score by periods boxes for both teams.");
    } else if (!isMap(score)) {
      out.error("score", "should have the boxes for home and away, like 'home: {periods: [2, 1, 2], final: 5}'");
    } else {
      for (const key of score.keys()) {
        if (!SIDES.includes(key)) out.error(path("score", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
      }
      for (const side of SIDES) boxes[side] = checkScoreSide(out, get(score, side), side, count);
    }
    const facts = gameShape(ctx, goals, goalsOk, boxes);
    if (facts.reg !== null && goalsOk) checkBoxesAgainstGoals(out, boxes, goals, facts, count);
    checkOvertime(out, sheet, boxes, goals, goalsOk, facts);
    const winner = checkShootoutBlock(out, sheet, rosters, facts);
    checkShootoutBoxes(out, boxes, facts, winner);
    checkFinalBoxes(out, boxes);
  }

  /** The syntax of one side's boxes. Returns {periods, ot, so, final} as written (null where not usable), or null
      when the side has no boxes. */
  function checkScoreSide(out, block, side, count) {
    const team = out.team(side);
    const base = path("score", side);
    if (block === null) {
      out.empty(base, `is empty. Copy ${team}'s score by periods boxes.`);
      return null;
    }
    if (!isMap(block)) {
      out.error(base, `should be like {periods: [2, 1, 2], final: 5} for ${team}`);
      return null;
    }
    for (const key of block.keys()) {
      if (!SCORE_SIDE_KEYS.includes(key)) {
        out.error(path(base, key), `'${pyStr(key)}' isn't a score box. Use one of: ${SCORE_SIDE_KEYS.join(", ")}.`);
      }
    }
    const result = { periods: null, ot: get(block, "ot"), so: get(block, "so"), final: null };
    const periods = get(block, "periods");
    const pat = path(base, "periods");
    if (periods === null) {
      out.empty(pat, `is empty. Write ${team}'s goals in each of the ${count} periods.`);
    } else if (!isList(periods) || periods.length !== count) {
      out.error(pat, `this league plays ${count} periods: write ${count} boxes for ${team}`);
    } else {
      result.periods = periods.map((v, i) => {
        const at = path(pat, i);
        if (v === null) {
          out.empty(at, `is empty. Write ${team}'s goals in period ${i + 1} (0 if none).`);
          return null;
        }
        if (!isInt(v) || v < 0) {
          out.error(at, `${pyRepr(v)} isn't a score for period ${i + 1}: write a whole number, 0 or more`);
          return null;
        }
        return v;
      });
    }
    for (const key of ["ot", "so"]) {
      const v = get(block, key);
      if (v !== null && (!isInt(v) || v < 0)) {
        out.error(path(base, key), `${pyRepr(v)} should be a whole number, 0 or more, or empty when not played`);
        result[key] = null;
      }
    }
    const final = get(block, "final");
    const fat = path(base, "final");
    if (final === null) out.empty(fat, `is empty. Copy ${team}'s Final box.`);
    else if (!isInt(final) || final < 0) out.error(fat, `the Final box for ${team} should be a whole number, not ${pyRepr(final)}`);
    else result.final = final;
    return result;
  }

  /** What kind of game this is, from the goal lines (or the period boxes when the goals can't be used). */
  function gameShape(ctx, goals, goalsOk, boxes) {
    const count = periodsOf(ctx);
    let reg = null;
    let ot = null;
    if (goalsOk) {
      reg = {};
      ot = {};
      for (const s of SIDES) {
        reg[s] = goals.filter((g) => g && g.side === s && g.period <= count).length;
        ot[s] = goals.filter((g) => g && g.side === s && g.period > count).length;
      }
    } else if (SIDES.every((s) => boxes[s] && boxes[s].periods && boxes[s].periods.length && !boxes[s].periods.includes(null))) {
      reg = {};
      for (const s of SIDES) reg[s] = sum(boxes[s].periods);
    }
    const level = reg === null ? null : reg.home === reg.away;
    let otRule;
    let soRule;
    if (ctx.game_type === "playoff") {
      otRule = true;
      soRule = option(ctx, "playoff_overtime", "sudden_death") === "shootout";
    } else {
      const mode = option(ctx, "overtime", "none");
      otRule = mode === "overtime" || mode === "shootout";
      soRule = mode === "shootout" || mode === "shootout_only";
    }
    const otTotal = ot === null ? null : ot.home + ot.away;
    let soAllowed = null;
    if (level !== null) {
      soAllowed = level && soRule;
      if (soAllowed && otRule) soAllowed = otTotal === null ? null : otTotal === 0;
    }
    return { reg, ot, level, ot_rule: otRule, so_rule: soRule,
      ot_allowed: level === null ? null : level && otRule, so_allowed: soAllowed, ot_total: otTotal };
  }

  function checkBoxesAgainstGoals(out, boxes, goals, facts, count) {
    for (const side of SIDES) {
      const box = boxes[side];
      if (!box || !box.periods) continue;
      box.periods.forEach((v, i) => {
        if (v === null) return;
        const have = goals.filter((g) => g && g.side === side && g.period === i + 1).length;
        if (v !== have) {
          out.error(path("score", side, "periods", i), `the box says ${v}, but the goal lines have ${have} for ` +
            `${out.team(side)} in period ${i + 1}`);
        }
      });
    }
  }

  function checkOvertime(out, sheet, boxes, goals, goalsOk, facts) {
    const ctx = out.ctx;
    const count = periodsOf(ctx);
    const allowed = facts.ot_allowed;
    const kind = ctx.game_type === "playoff" ? "playoff" : "regular-season";
    // overtime goal lines in a game that has no overtime, and a second goal in a sudden-death overtime
    if (goalsOk && allowed !== null) {
      let first = true;
      goals.forEach((g, i) => {
        if (!g || g.period <= count) return;
        if (!allowed) {
          out.error(path("goals", i, "period"), noOvertimeReason(out, facts, kind) + " Take this goal out, or fix the period.");
        } else if (!first) {
          out.error(path("goals", i, "period"), "overtime ends on the first goal, so there is only one overtime goal in a game. " +
            "Check the period of this goal.");
        }
        first = false;
      });
    }
    for (const side of SIDES) {
      const box = boxes[side];
      if (!box) continue;
      const at = path("score", side, "ot");
      const value = box.ot;
      if (allowed === false && value !== null) {
        out.error(at, noOvertimeReason(out, facts, kind) + " Leave the OT box empty.");
      } else if (allowed === true) {
        if (value === null) {
          out.empty(at, `is empty. The game was level after ${count} periods, so overtime was played: write ` +
            `${out.team(side)}'s overtime goals (0 for a scoreless overtime).`);
        } else if (facts.ot !== null && value !== facts.ot[side]) {
          out.error(at, `the OT box says ${value}, but the goal lines have ${facts.ot[side]} for ${out.team(side)} in overtime`);
        }
      }
    }
  }

  function noOvertimeReason(out, facts, kind) {
    const reg = facts.reg;
    if (!facts.level) return `The game wasn't level after the periods (${reg.home}-${reg.away}), so there was no overtime.`;
    return `A ${kind} game that is level after the periods doesn't go to overtime in this league ` +
      `(rules.${kind === "playoff" ? "playoff_overtime" : "overtime"}).`;
  }

  /** Why this game has no shootout, for the shootout block and the SO boxes (only when so_allowed is false). */
  function noShootoutReason(out, facts) {
    const reg = facts.reg;
    if (!facts.level) return `The game wasn't level after the periods (${reg.home}-${reg.away}), so there was no shootout.`;
    if (facts.so_rule) return "The game was decided in overtime, so there was no shootout.";
    if (out.ctx.game_type === "playoff") {
      return "A level playoff game in this league plays overtime periods until a goal, with no shootout " +
        "(rules.playoff_overtime).";
    }
    if (facts.ot_rule) {
      return "A regular-season game still level after overtime is a tie in this league, with no shootout (rules.overtime).";
    }
    return "A regular-season game level after the periods is a tie in this league, with no shootout (rules.overtime).";
  }

  /** The `shootout` block. Returns the winning side when it can be told. */
  function checkShootoutBlock(out, sheet, rosters, facts) {
    const value = get(sheet, "shootout");
    const allowed = facts.so_allowed;
    if (value === null) {
      if (allowed) {
        out.empty("shootout", "is empty. The game was still level after overtime, so a shootout was played: fill in who shot " +
          "and who scored.");
      }
      return null;
    }
    if (allowed === false) {
      out.error("shootout", noShootoutReason(out, facts) + " Take 'shootout' out.");
      return null;
    }
    return checkShootout(out, value, rosters);
  }

  function checkShootout(out, value, rosters) {
    const ctx = out.ctx;
    if (!isMap(value)) {
      out.error("shootout", "should be like {first: home, home: [{num: 12, scored: true}], away: [...]}");
      return null;
    }
    for (const key of value.keys()) {
      if (!SHOOTOUT_KEYS.includes(key)) {
        out.error(path("shootout", key), `'${pyStr(key)}' isn't part of a shootout. Use one of: ${SHOOTOUT_KEYS.join(", ")}.`);
      }
    }
    let first = get(value, "first");
    if (first === null) {
      out.empty("shootout.first", `is empty. Which team shot first, ${out.team("home")} or ${out.team("away")}? (It decides when a shootout can stop early.)`);
    } else if (!sideOk(first)) {
      out.error("shootout.first", `first ${pyRepr(first)} should be home or away`);
      first = null;
    }
    const results = {};
    let usable = true;
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("shootout", side);
      const rows = get(value, side);
      if (rows === null) {
        out.empty(base, `is empty. List ${team}'s shooters in order, like [{num: 12, scored: true}].`);
        usable = false;
        continue;
      }
      if (!isList(rows)) {
        out.error(base, `should be a list of ${team}'s shooters, like [{num: 12, scored: true}]`);
        usable = false;
        continue;
      }
      results[side] = [];
      rows.forEach((row, i) => {
        const at = path(base, i);
        if (!isMap(row)) {
          out.error(at, "an attempt looks like {num: 12, scored: true}");
          usable = false;
          return;
        }
        for (const key of row.keys()) {
          if (!ATTEMPT_KEYS.includes(key)) {
            out.error(path(at, key), `'${pyStr(key)}' isn't part of an attempt. Use one of: ${ATTEMPT_KEYS.join(", ")}.`);
          }
        }
        if (get(row, "num") === null) out.empty(path(at, "num"), "is empty. Write the shooter's jersey number.");
        else rosterNumber(out, rosters, side, row.get("num"), path(at, "num"), "the shooter");
        const scored = get(row, "scored");
        if (scored === null) {
          out.empty(path(at, "scored"), "is empty. Write true if the shot scored, false if it didn't.");
          usable = false;
        } else if (typeof scored !== "boolean") {
          out.error(path(at, "scored"), `${pyRepr(scored)} should be true or false`);
          usable = false;
        } else {
          results[side].push(scored);
        }
      });
    }
    if (!usable || Object.keys(results).length !== 2) return null;
    const tally = {};
    for (const s of SIDES) tally[s] = results[s].filter(Boolean).length;
    if (tally.home === tally.away) {
      out.error("shootout", `the shootout is level ${tally.home}-${tally.away}, but a shootout ends with a winner: check the ` +
        "shots, or add the shots that decided it");
      return null;
    }
    const winner = tally.home > tally.away ? "home" : "away";
    if (first !== null) {
      const fit = shootoutFit(first, results, roundsOf(ctx));
      if (fit === "after") {
        out.warning("shootout", "there are shots after the shootout was already decided: check the list");
      } else if (fit === "missing") {
        out.warning("shootout", `the shootout isn't complete: a round is missing (each team shoots ${plural(roundsOf(ctx), "time")}, then ` +
          "one each until someone leads after a round, unless one team can no longer catch up)");
      }
    }
    return winner;
  }

  /** Whether the shootout is over after n shots each so far, with g goals. */
  function shootoutDecided(n, g, rounds) {
    const left = (side, opp) => (n[side] < rounds ? Math.max(rounds - n[side], 0) : Math.max(n[opp] - n[side], 0));
    return g.home > g.away + left("away", "home") || g.away > g.home + left("home", "away");
  }

  /** null when the shots fit the rounds, "after" when shots follow the one that decided it, "missing" when it stops
      before it was decided. */
  function shootoutFit(first, results, rounds) {
    const second = other(first);
    const n = { home: 0, away: 0 };
    const g = { home: 0, away: 0 };
    for (;;) {
      if (shootoutDecided(n, g, rounds)) return SIDES.some((s) => n[s] < results[s].length) ? "after" : null;
      const shooter = n[first] === n[second] ? first : second;
      if (n[shooter] >= results[shooter].length) return "missing";
      g[shooter] += results[shooter][n[shooter]] ? 1 : 0;
      n[shooter] += 1;
    }
  }

  function checkShootoutBoxes(out, boxes, facts, winner) {
    const allowed = facts.so_allowed;
    if (allowed === null) return;
    const filled = {};
    for (const side of SIDES) {
      const box = boxes[side];
      if (!box) continue;
      const at = path("score", side, "so");
      const value = box.so;
      if (!allowed) {
        if (value !== null) out.error(at, noShootoutReason(out, facts) + " Leave the SO box empty.");
      } else if (value === null) {
        out.empty(at, "is empty. The game went to a shootout: write 1 for the winning team and 0 for the other.");
      } else if (value !== 0 && value !== 1) {
        out.error(at, `${pyRepr(value)} should be 1 for the shootout winner and 0 for the other team`);
      } else {
        filled[side] = value;
      }
    }
    if (allowed && Object.keys(filled).length === 2) {
      if (winner !== null) {
        for (const side of SIDES) {
          const want = side === winner ? 1 : 0;
          if (filled[side] !== want) {
            out.error(path("score", side, "so"), `the SO box says ${filled[side]}, but ${out.team(winner)} won the shootout: ` +
              "write 1 for the winner and 0 for the other team");
          }
        }
      } else if (filled.home + filled.away !== 1) {
        out.error(path("score", "home", "so"), "write 1 in the SO box of the shootout winner and 0 in the other's");
      }
    }
  }

  function checkFinalBoxes(out, boxes) {
    for (const side of SIDES) {
      const box = boxes[side];
      if (!box || box.final === null || box.periods === null || box.periods.includes(null)) continue;
      const total = sum(box.periods) + (box.ot || 0) + (box.so || 0);
      if (box.final !== total) {
        out.error(path("score", side, "final"), `the Final box says ${box.final}, but the periods, overtime and shootout ` +
          `add up to ${total}`);
      }
    }
  }

  // ------------------------------------------------------------------ readable

  /** May `read` be called on a sheet `check` gave these problems? No error and, written as a finished file, its
      only errors are roster rows with no player id yet (a spare written in by name). */
  function readable(sheet, ctx, problems) {
    if (problems.some((p) => p.level === "error")) return false;
    if (ctx.folder === "games") return true;
    const final = check(sheet, core.replace(ctx, { folder: "games" })).filter((p) => p.level === "error");
    return final.every((p) => p.at.startsWith("roster.") && p.at.endsWith(".player"));
  }

  // ------------------------------------------------------------------ read

  /** The numbers of a sheet `check` accepted (warnings allowed). Arithmetic only. */
  function read(sheet, ctx) {
    const count = periodsOf(ctx);
    const rosters = readRosters(sheet);
    const goals = readGoals(sheet, ctx, rosters);
    const penalties = readPenalties(sheet, ctx, rosters);
    const goalies = readGoalies(sheet, rosters);
    const shootout = readShootout(sheet, rosters);
    const regulation = {};
    const otGoals = {};
    for (const s of SIDES) {
      regulation[s] = Array.from({ length: count }, (_, i) =>
        goals.filter((g) => g.side === s && g.raw_period === i + 1).length);
      otGoals[s] = goals.filter((g) => g.side === s && g.period_index > count).length;
    }
    const otPlayed = goals.some((g) => g.period_index > count) || SIDES.some((s) => {
      const value = get(get(get(sheet, "score"), s), "ot");
      return isInt(value) || typeof value === "boolean";
    });
    const soPlayed = shootout !== null;
    const soGoal = {};
    for (const s of SIDES) soGoal[s] = soPlayed && shootout.winner === s ? 1 : 0;
    const extra = {};
    if (otPlayed || soPlayed) {
      for (const s of SIDES) extra[s] = [...(otPlayed ? [otGoals[s]] : []), ...(soPlayed ? [soGoal[s]] : [])];
    }
    const final = {};
    for (const s of SIDES) final[s] = sum(regulation[s]) + otGoals[s] + soGoal[s];
    const decidedIn = soPlayed ? "shootout" : SIDES.some((s) => otGoals[s]) ? "overtime" : "regulation";
    const score = core.score({ final, periods: regulation, extra, decided_in: decidedIn,
      final_at: { home: "sheet.score.home.final", away: "sheet.score.away.final" } });
    markGwg(goals, soPlayed);
    const lines = readLines(goals, penalties, goalies, rosters, score, ctx, shootout);
    const pim = {};
    for (const s of SIDES) pim[s] = sum(penalties.filter((p) => p.side === s).map((p) => p.minutes));
    const facts = {
      periods: count,
      clock: option(ctx, "clock", "elapsed"),
      ot_played: otPlayed,
      so_played: soPlayed,
      goals: goals.map(goalFact),
      penalties: penalties.map(penaltyFact),
      goalies,
      shootout,
      pim,
    };
    return core.reading({ score, lines, team_lines: {}, facts });
  }

  /** {side: Map(number key -> {player: id or null, name, num: as written})}. */
  function readRosters(sheet) {
    const out = {};
    for (const side of SIDES) {
      const rows = get(get(sheet, "roster"), side) || [];
      out[side] = new Map();
      for (const row of rows) {
        const key = isMap(row) ? numKey(get(row, "num")) : null;
        if (key !== null && !out[side].has(key)) {
          out[side].set(key, { player: get(row, "player"), name: get(row, "name"), num: get(row, "num") });
        }
      }
    }
    return out;
  }

  function who(rosters, side, key) {
    const row = key !== null && rosters[side].has(key) ? rosters[side].get(key) : null;
    return { num: row ? row.num : null, player: row ? row.player : null, name: row ? row.name : null };
  }

  /** The goal lines in time order (by period, then the clock, then the order written), each with its running score. */
  function readGoals(sheet, ctx, rosters) {
    const rows = [];
    (get(sheet, "goals") || []).forEach((row, i) => {
      const g = goalRow(row, ctx);
      if (g === null || g.side === null || g.period === null) return;
      g.index = i;
      g.period_index = g.period;
      g.raw_period = g.period;
      g.time = get(row, "time");
      g.written_period = get(row, "period");
      rows.push(g);
    });
    rows.sort((a, b) => a.period_index - b.period_index || timeKey(a.secs, ctx) - timeKey(b.secs, ctx) || a.index - b.index);
    const score = { home: 0, away: 0 };
    for (const g of rows) {
      score[g.side] += 1;
      g.number = score[g.side];
      g.score = { home: score.home, away: score.away };
      g.scorer = who(rosters, g.side, g.num);
      g.helpers = g.assists.filter((a) => a !== null).map((a) => who(rosters, g.side, a));
      g.gwg = false;
    }
    return rows;
  }

  /** The goal that gave the winner one more than the loser's final total (none after a tie or a shootout). */
  function markGwg(goals, soPlayed) {
    if (soPlayed || !goals.length) return;
    const total = {};
    for (const s of SIDES) total[s] = goals.filter((g) => g.side === s).length;
    if (total.home === total.away) return;
    const winner = total.home > total.away ? "home" : "away";
    const needed = total[other(winner)] + 1;
    for (const g of goals) if (g.side === winner && g.number === needed) g.gwg = true;
  }

  function goalFact(g) {
    return { period: g.written_period, time: g.time, side: g.side, num: g.scorer.num,
      player: g.scorer.player, name: g.scorer.name,
      assists: g.helpers.map((h) => ({ num: h.num, player: h.player, name: h.name })),
      strength: g.strength, en: g.en, ps: g.ps, gwg: g.gwg,
      score: [g.score.home, g.score.away] };
  }

  function readPenalties(sheet, ctx, rosters) {
    const rows = [];
    (get(sheet, "penalties") || []).forEach((row, i) => {
      const p = penaltyRow(row, ctx);
      if (p === null || p.side === null || p.period === null) return;
      Object.assign(p, { index: i, time: get(row, "time"), written_period: get(row, "period"),
        infraction: get(row, "infraction"), who: who(rosters, p.side, p.num), served: who(rosters, p.side, p.served_by) });
      rows.push(p);
    });
    rows.sort((a, b) => a.period - b.period || timeKey(a.secs, ctx) - timeKey(b.secs, ctx) || a.index - b.index);
    return rows;
  }

  function penaltyFact(p) {
    const fact = { period: p.written_period, time: p.time, side: p.side, infraction: p.infraction,
      minutes: p.minutes, bench: p.bench };
    if (p.bench) {
      Object.assign(fact, { num: BENCH, player: null, name: null, served_by: p.served_by !== null ? p.served : null });
    } else {
      Object.assign(fact, { num: p.who.num, player: p.who.player, name: p.who.name, served_by: null });
    }
    return fact;
  }

  /** {side: [{num, key, player, name, ga, shots, decision}]} as written (decision a true/false). */
  function readGoalies(sheet, rosters) {
    const out = { home: [], away: [] };
    for (const side of SIDES) {
      for (const row of get(get(sheet, "goalies"), side) || []) {
        const key = isMap(row) ? numKey(get(row, "num")) : null;
        if (key === null) continue;
        const person = who(rosters, side, key);
        const ga = get(row, "ga");
        const shots = get(row, "shots");
        out[side].push({ num: person.num !== null ? person.num : get(row, "num"), key,
          player: person.player, name: person.name,
          ga: isInt(ga) ? ga : 0, shots: isInt(shots) ? shots : null,
          decision: get(row, "decision") === true });
      }
    }
    return out;
  }

  function readShootout(sheet, rosters) {
    const value = get(sheet, "shootout");
    if (!isMap(value)) return null;
    const shots = {};
    for (const side of SIDES) {
      const rows = get(value, side);
      shots[side] = isList(rows) ? rows.filter((r) => isMap(r) && typeof get(r, "scored") === "boolean") : [];
    }
    if (!shots.home.length && !shots.away.length) return null;
    const first = sideOk(get(value, "first")) ? value.get("first") : "home";
    const second = other(first);
    const attempts = [];
    for (let k = 0; k < Math.max(shots.home.length, shots.away.length); k++) {
      for (const side of [first, second]) {
        if (k < shots[side].length) {
          const row = shots[side][k];
          const person = who(rosters, side, numKey(get(row, "num")));
          attempts.push({ side, num: person.num !== null ? person.num : get(row, "num"),
            player: person.player, name: person.name, scored: row.get("scored") });
        }
      }
    }
    const tally = {};
    for (const s of SIDES) tally[s] = shots[s].filter((r) => r.get("scored")).length;
    const winner = tally.home > tally.away ? "home" : tally.away > tally.home ? "away" : null;
    return { first, attempts, tally, winner };
  }

  function readLines(goals, penalties, goalies, rosters, score, ctx, shootout) {
    const lines = [];
    const playedGoalie = {};
    for (const s of SIDES) playedGoalie[s] = new Set(goalies[s].map((g) => g.key));
    for (const side of SIDES) {
      for (const [key, row] of rosters[side]) {
        if (!pyBool(row.player) || playedGoalie[side].has(key)) continue;
        // owner decision: a backup goalie who did not play gets no game
        if (dressedBackup(row.player, side, key, goals, penalties, shootout, ctx)) continue;
        lines.push(core.line({ side, player: row.player, group: "skater",
          counts: skaterCounts(side, key, goals, penalties) }));
      }
    }
    for (const side of SIDES) {
      const record = goalieOfRecord(goalies[side]);
      const against = goals.filter((g) => g.side === other(side));
      for (const g of goalies[side]) {
        if (!pyBool(g.player)) continue;
        lines.push(core.line({ side, player: g.player, group: "goalie",
          counts: goalieCounts(side, g, g === record, goalies[side], against, goals, penalties, score) }));
      }
    }
    return lines;
  }

  /** A roster row marked as a goalie (position goalie in players.yml) who is not in `goalies`, so did not play in net,
      and did nothing on the sheet as a skater (no goal, assist, penalty or shootout shot). */
  function dressedBackup(player, side, key, goals, penalties, shootout, ctx) {
    const person = isText(player) ? ctx.players.get(player) : null;
    if (!person || person.position !== "goalie") return false;
    if (goals.some((g) => g.side === side && (g.num === key || g.assists.includes(key)))) return false;
    if (penalties.some((p) => p.side === side && (p.num === key || p.served_by === key))) return false;
    if (shootout && shootout.attempts.some((a) => a.side === side && numKey(a.num) === key)) return false;
    return true;
  }

  const pimOf = (side, key, penalties) =>
    sum(penalties.filter((p) => p.side === side && p.num === key && !p.bench).map((p) => p.minutes));

  function skaterCounts(side, key, goals, penalties) {
    const mine = goals.filter((g) => g.side === side && g.num === key);
    const helped = goals.filter((g) => g.side === side && g.assists.includes(key)).length;
    const scored = mine.length;
    return { g: scored, a: helped, pts: scored + helped, pim: pimOf(side, key, penalties),
      ppg: mine.filter((g) => g.strength === "PP").length,
      shg: mine.filter((g) => g.strength === "SH").length,
      gwg: mine.filter((g) => g.gwg).length };
  }

  function goalieOfRecord(rows) {
    if (rows.length === 1) return rows[0];
    return rows.find((g) => g.decision) || null;
  }

  function goalieCounts(side, row, isRecord, sideRows, against, goals, penalties, score) {
    const key = row.key;
    const counts = { w: 0, l: 0, t: 0, otl: 0, ga: row.ga, sa: row.shots || 0, sho: 0,
      a: goals.filter((g) => g.side === side && g.assists.includes(key)).length,
      pim: pimOf(side, key, penalties) };
    if (isRecord) {
      const mine = score.final[side];
      const theirs = score.final[other(side)];
      if (mine > theirs) {
        counts.w = 1;
      } else if (mine < theirs) {
        counts.l = 1;
        counts.otl = score.decided_in !== "regulation" ? 1 : 0;
      } else {
        counts.t = 1;
      }
    }
    if (sideRows.length === 1 && !against.length) counts.sho = 1;
    return counts;
  }

  return { check, read, readable };
});
