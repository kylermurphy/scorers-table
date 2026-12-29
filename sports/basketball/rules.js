/* The rules of basketball in JavaScript: check, read and readable, ported line for line from rules.py (same order of
   checks, same messages, same paths, same numbers). tests/js/sport_fixtures.test.mjs runs both on
   sports/basketball/fixtures/. Change rules.py first, rewrite the fixtures
   (UPDATE_FIXTURES=1 python -m pytest tests/test_basketball_fixtures.py), then this file. present and derive are not
   ported: only the site's pages use them.

   The sheet arrives as the core's YAML reader gives it: blocks are Maps (keys keep their type and order, so the
   running score's totals are numbers), whole numbers are numbers, decimals PyFloat. In a browser this is
   window.ST.sports.basketball (after core.js); in Node, require() it. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../../assets/js/entry/core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sports = root.ST.sports || {};
    root.ST.sports.basketball = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isInt, isMap, isList, isText, pyRepr, pyStr, pyBool, pyEq, problem } = core;

  const SIDES = ["home", "away"];
  const SHEET_KEYS = ["players", "running", "lines", "boxes", "notes"];
  const ROW_KEYS = ["player", "name", "num", "here", "ft", "fouls", "tech"];
  const NOTE_KEYS = ["side", "num", "q", "kind", "text"];
  const NOTE_KINDS = ["flagrant", "note"];
  const MAX_ROWS = 15;          // roster rows on a sheet (a sanity limit until a printed sheet supplies its own)
  const MAX_CIRCLES = 20;       // free-throw circles for one player
  const MAX_TECH = 2;           // technical-foul boxes for one player
  const MAX_TOTAL = 250;        // the most a running score holds
  const DEFAULT_PERIODS = 4;
  const DEFAULT_FOUL_LIMIT = 5;
  const FT_RE = /^[MX]*$/;
  const JERSEY_RE = /^[0-9]{1,2}$/;
  // Python's str.strip() whitespace.
  const STRIP_RE = /^[\t-\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+|[\t-\r\u001c-\u001f \u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+$/g;

  // ------------------------------------------------------------------ small helpers

  const count = (v) => isInt(v) && v >= 0;
  const has = (m, k) => isMap(m) && m.has(k);
  const get = (m, k) => (has(m, k) ? m.get(k) : null);
  const sum = (list) => list.reduce((a, b) => a + b, 0);
  const path = (...parts) => parts.map(pyStr).join(".");

  /** A jersey number as text ("4", "00"), or null if it is not one. */
  function jersey(num) {
    if (isInt(num)) num = String(num);
    if (isText(num)) {
      const text = num.replace(STRIP_RE, "");
      if (JERSEY_RE.test(text)) return text;
    }
    return null;
  }

  /** How many quarters a game has (sport.yml line_score.periods). */
  function periodCount(ctx) {
    const line = ctx.sport.line_score || {};
    let value = "periods" in line ? line.periods : DEFAULT_PERIODS;
    if (isText(value)) value = value in ctx.options ? ctx.options[value] : DEFAULT_PERIODS;
    return isInt(value) && value > 0 ? value : DEFAULT_PERIODS;
  }

  /** The quarter boxes' keys: the period word's short form, lower case, then the number (q1, q2, q3, q4). */
  function boxKeys(ctx) {
    const short = ctx.sport.words.period.short.toLowerCase();
    return Array.from({ length: periodCount(ctx) }, (_, i) => `${short}${i + 1}`);
  }

  function foulLimit(ctx) {
    const v = "foul_limit" in ctx.options ? ctx.options.foul_limit : DEFAULT_FOUL_LIMIT;
    return isInt(v) ? v : DEFAULT_FOUL_LIMIT;
  }

  const overtimeAllowed = (ctx) => ("overtime" in ctx.options ? ctx.options.overtime : "overtime") === "overtime";

  const sideTeam = (ctx, side) => (Object.prototype.hasOwnProperty.call(ctx.sides, side) ? ctx.sides[side] : null);

  function teamName(ctx, side) {
    const team = ctx.teams.get(sideTeam(ctx, side));
    return team ? team.name : side.charAt(0).toUpperCase() + side.slice(1).toLowerCase();
  }

  /** Collects the problems of one check() call. `gap` is the level of a box left empty: a draft may do it,
      a finished sheet may not. */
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
        out.error(pyStr(key), `'${pyStr(key)}' isn't part of a score sheet. Use one of: ${SHEET_KEYS.join(", ")}.`);
      }
    }
    const roster = checkPlayers(out, sheet);
    if (roster === null) return out.problems;
    const [rows, byNum] = roster;
    const running = checkRunning(out, sheet, rows, byNum);
    if (running === null) return out.problems;
    const [jumps, last, totalsSeen] = running;
    checkFreeThrows(out, rows, jumps);
    const ends = checkBoxes(out, sheet, last, totalsSeen);
    if (ends !== null) checkOvertime(out, ends);
    checkNotes(out, sheet, rows, byNum);
    return out.problems;
  }

  /** `value` must be a block with only home and away in it. Returns it, or null (after reporting) when it is
      missing or not a block. Unknown sides are reported and skipped. */
  function sidesBlock(out, value, at, what) {
    if (value === null) {
      out.empty(at, `is empty. Fill in ${what}, for ${out.team("home")} and ${out.team("away")}.`);
      return null;
    }
    if (!isMap(value)) {
      out.error(at, `should list ${what} for home and away, like 'home: ...' and 'away: ...'.`);
      return null;
    }
    for (const key of value.keys()) {
      if (!SIDES.includes(key)) out.error(path(at, key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
    }
    return value;
  }

  /** Returns [{side: [[row index, row, jersey, circles]]}, {side: Map(jersey -> row index)}], or null when the
      rosters are missing and the later checks mean nothing. */
  function checkPlayers(out, sheet) {
    const block = sidesBlock(out, get(sheet, "players"), "players", "each team's roster rows");
    if (block === null) return null;
    const rows = {};
    const byNum = {};
    const seenPlayers = new Map();
    let stop = false;
    for (const side of SIDES) {
      const team = out.team(side);
      const base = path("players", side);
      rows[side] = [];
      byNum[side] = new Map();
      const listed = get(block, side);
      if (listed === null) {
        out.empty(base, `is empty. List ${team}'s players, one per roster row.`);
        stop = true;
        continue;
      }
      if (!isList(listed) || !listed.length) {
        out.error(base, `list ${team}'s players, one per roster row`);
        continue;
      }
      if (listed.length > MAX_ROWS) out.error(base, `${team} has ${listed.length} rows; the sheet has ${MAX_ROWS}`);
      listed.forEach((row, i) => {
        const at = path(base, i);
        if (!isMap(row)) {
          out.error(at, "a row looks like {player: dave-m, num: 4, here: true, ft: MMX, fouls: 2}");
          return;
        }
        for (const key of row.keys()) {
          if (!ROW_KEYS.includes(key)) out.error(path(at, key), `'${pyStr(key)}' isn't part of a roster row`);
        }
        const num = jersey(get(row, "num"));
        if (num === null) {
          out.error(path(at, "num"), `jersey number ${pyRepr(get(row, "num"))} should be 0 to 99 (or "00")`);
        } else if (byNum[side].has(num)) {
          out.error(path(at, "num"), `#${num} is on two ${team} rows (rows ${byNum[side].get(num) + 1} and ${i + 1}); ` +
            "the running score can't tell them apart");
        } else byNum[side].set(num, i);
        checkPlayerId(out, row, at, side, num, seenPlayers);
        if (typeof get(row, "here") !== "boolean") out.error(path(at, "here"), "here should be true (ticked) or false");
        let ft = row.has("ft") ? row.get("ft") : "";
        if (!isText(ft) || !FT_RE.test(ft)) {
          out.error(path(at, "ft"), `ft ${pyRepr(ft)} should be the circles in order: M for made (filled), ` +
            "X for missed (slashed), like MMXM");
          ft = "";
        } else if (ft.length > MAX_CIRCLES) {
          out.error(path(at, "ft", MAX_CIRCLES), `${ft.length} free throws; the sheet has ${MAX_CIRCLES} circles`);
        }
        for (const [key, most] of [["fouls", foulLimit(out.ctx)], ["tech", MAX_TECH]]) {
          const v = row.has(key) ? row.get(key) : 0;
          if (!count(v) || v > most) {
            out.error(path(at, key), `${key} ${pyRepr(v)} should be a whole number from 0 to ${most}`);
          }
        }
        rows[side].push([i, row, num, ft]);
      });
      if (!rows[side].some(([, row]) => get(row, "here") === true)) out.error(base, `nobody on ${team} is ticked Here`);
    }
    return stop ? null : [rows, byNum];
  }

  function checkPlayerId(out, row, at, side, num, seen) {
    const ctx = out.ctx;
    const pid = get(row, "player");
    const pat = path(at, "player");
    if (pid === null) {
      const name = get(row, "name");
      const who = pyBool(name) ? pyStr(name) : `#${pyStr(num)}`;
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
    if (!player.sub && player.team !== sideTeam(ctx, side)) {
      out.warning(pat, `${player.label} is not on ${out.team(side)}. If a spare filled in, mark them sub: true ` +
        "in players.yml");
    }
  }

  /** Running-score keys in order: whole numbers by size, anything else after them (in the order written). */
  function totalOrder(a, b) {
    if (isInt(a) !== isInt(b)) return isInt(a) ? -1 : 1;
    return isInt(a) ? a - b : 0;
  }

  /** Returns [{side: Map(row index -> scoring jumps)}, {side: last total}, {side: Set of totals with a box}], or
      null. */
  function checkRunning(out, sheet, rows, byNum) {
    const block = sidesBlock(out, get(sheet, "running"), "running", "the running score");
    if (block === null) return null;
    let stop = false;
    for (const side of SIDES) {
      const value = get(block, side);
      if (value === null) {
        out.empty(path("running", side), `is empty. Fill in ${out.team(side)}'s running score: the jersey number beside each new total.`);
        stop = true;
      } else if (!isMap(value)) {
        out.error(path("running", side), "the running score is total: jersey number, like {2: 4, 5: 10}");
        stop = true;
      }
    }
    if (stop) return null;
    const jumps = {};
    const last = {};
    const totalsSeen = {};
    for (const side of SIDES) {
      const team = out.team(side);
      const byRow = new Map(rows[side].map(([i, row]) => [i, row]));
      const boxes = block.get(side);
      jumps[side] = new Map();
      let prev = 0;
      const totals = [];
      for (const total of [...boxes.keys()].sort(totalOrder)) {
        const at = path("running", side, total);
        if (!isInt(total) || !(total >= 1 && total <= MAX_TOTAL)) {
          out.error(at, `${pyRepr(total)} isn't a running-score box (1 to ${MAX_TOTAL})`);
          continue;
        }
        const jump = total - prev;
        if (!(jump >= 1 && jump <= 3)) {
          out.error(at, `${team} goes from ${prev} to ${total}, a jump of ${jump}; a score is 1, 2 or 3`);
        }
        const num = jersey(boxes.get(total));
        if (num === null) {
          out.error(at, `${pyRepr(boxes.get(total))} isn't a jersey number`);
        } else if (!byNum[side].has(num)) {
          out.error(at, `#${num} scored for ${team}, but no ${team} row has #${num}`);
        } else {
          const i = byNum[side].get(num);
          const row = byRow.get(i);
          if (get(row, "here") !== true) {
            const who = [get(row, "player"), get(row, "name")].find(pyBool);
            out.error(at, `#${num} scored, but row ${i + 1} (${who === undefined ? "#" + num : pyStr(who)}) ` +
              "isn't ticked Here");
          }
          if (jump >= 1 && jump <= 3) jumps[side].set(i, (jumps[side].get(i) || 0) + 1);
        }
        totals.push(total);
        prev = total;
      }
      last[side] = prev;
      totalsSeen[side] = new Set([...totals, 0]);
    }
    return [jumps, last, totalsSeen];
  }

  /** Made circles cannot outnumber the player's scores in the running score (a warning: worth a look). */
  function checkFreeThrows(out, rows, jumps) {
    for (const side of SIDES) {
      for (const [i, , num, ft] of rows[side]) {
        const made = ft.split("M").length - 1;
        const scores = jumps[side].get(i) || 0;
        if (made > scores) {
          out.warning(path("players", side, i, "ft"),
            `${made} free throws made, but the running score has ${scores} score${scores === 1 ? "" : "s"} ` +
            `for #${pyStr(num)}`);
        }
      }
    }
  }

  /** The quarter lines and score boxes. Returns {side: {q: [...], ot: box, final: last total}}, or null when a
      quarter box is not a count (the later checks would only repeat it). */
  function checkBoxes(out, sheet, last, totalsSeen) {
    const keys = boxKeys(out.ctx);
    const upper = keys.map((k) => k.toUpperCase());
    const block = sidesBlock(out, get(sheet, "boxes"), "boxes", "the score boxes");
    if (block === null) return null;
    const lines = get(sheet, "lines");
    const linesBad = lines !== null && !isMap(lines);
    if (lines === null) {
      out.empty("lines", "is empty. Give the running total each end-of-quarter line was drawn under, for " +
        `${out.team("home")} and ${out.team("away")}.`);
    } else if (linesBad) {
      out.error("lines", "should list each team's end-of-quarter lines for home and away, like 'home: [5, 12, 17, 22]'");
    } else {
      for (const key of lines.keys()) {
        if (!SIDES.includes(key)) out.error(path("lines", key), `'${pyStr(key)}' isn't a side. Use 'home' or 'away'.`);
      }
    }
    let stop = false;
    const ends = {};
    for (const side of SIDES) {
      const team = out.team(side);
      const box = get(block, side);
      if (box === null) {
        out.empty(path("boxes", side), `is empty. Fill in ${team}'s score boxes: ${keys.join(", ")}, ot and final.`);
        stop = true;
        continue;
      }
      if (!isMap(box)) {
        out.error(path("boxes", side), `${team}'s score boxes look like {${keys.map((k) => k + ": ..").join(", ")}, ` +
          "ot: null, final: ..}");
        stop = true;
        continue;
      }
      for (const key of box.keys()) {
        if (!keys.includes(key) && key !== "ot" && key !== "final") {
          out.error(path("boxes", side, key), `'${pyStr(key)}' isn't a score box. Use ${keys.join(", ")}, ot or final.`);
        }
      }
      let line = [];
      if (lines !== null && !linesBad) {
        const given = get(lines, side);
        if (given === null) {
          out.empty(path("lines", side), `where were ${team}'s end-of-quarter lines drawn? ` +
            `Give the running total at each: [${upper.join(", ")}]`);
        } else if (!isList(given) || given.length !== keys.length || !given.every(count)) {
          out.error(path("lines", side), `lines for ${team} should be ${keys.length} running totals, one per quarter`);
        } else line = given;
      }
      line.forEach((x, q) => {
        if (!totalsSeen[side].has(x)) {
          out.error(path("lines", side, q), `the ${upper[q]} line is under ${x}, but ${team} has no box with that total`);
        }
        if (q && x < line[q - 1]) {
          out.error(path("lines", side, q), `the ${upper[q]} line (${x}) is above the ${upper[q - 1]} line (${line[q - 1]})`);
        }
      });
      const quarters = [];
      keys.forEach((key, q) => {
        const v = get(box, key);
        if (!count(v)) {
          out.error(path("boxes", side, key), `the ${upper[q]} box should hold ${team}'s running total at the end of ` +
            `that quarter, not ${pyRepr(v)}`);
          quarters.push(null);
          return;
        }
        quarters.push(v);
        if (q < line.length && v !== line[q]) {
          out.error(path("boxes", side, key), `the ${upper[q]} box says ${v}, but the ${upper[q]} line is under ${line[q]}`);
        }
        if (q && quarters[q - 1] !== null && v < quarters[q - 1]) {
          out.error(path("boxes", side, key), `the ${upper[q]} box (${v}) is less than ${upper[q - 1]} (${quarters[q - 1]})`);
        }
      });
      const final = get(box, "final");
      if (!count(final)) {
        out.error(path("boxes", side, "final"), `the Final box should hold ${team}'s final score, not ${pyRepr(final)}`);
      } else if (final !== last[side]) {
        out.error(path("boxes", side, "final"), `the Final box says ${final}, but the running score ends at ${last[side]}`);
      }
      // From here on the running score is the final: a wrong Final box is one problem, not several.
      ends[side] = { q: quarters, ot: get(box, "ot"), final: last[side] };
    }
    if (stop || SIDES.some((side) => ends[side].q.includes(null))) return null;
    return ends;
  }

  /** Overtime against the quarter boxes and the final, and the tie that needs overtime. */
  function checkOvertime(out, ends) {
    const ctx = out.ctx;
    const keys = boxKeys(ctx);
    const key4 = keys[keys.length - 1];
    const K4 = key4.toUpperCase();
    const q4 = {};
    const final = {};
    for (const s of SIDES) {
      q4[s] = ends[s].q[ends[s].q.length - 1];
      final[s] = ends[s].final;
    }
    // Overtime: a final above a tied Q4, or (a scoreless overtime) both OT boxes filled in.
    const wentOt = SIDES.some((s) => q4[s] !== final[s]) || (q4.home === q4.away && SIDES.every((s) => ends[s].ot !== null));
    const allowed = overtimeAllowed(ctx);
    for (const side of SIDES) {
      const team = out.team(side);
      const ot = ends[side].ot;
      if (q4[side] > final[side]) {
        out.error(path("boxes", side, key4), `the ${K4} box (${q4[side]}) is more than the Final box (${final[side]})`);
      }
      if (!allowed) {
        if (ot !== null) {
          out.error(path("boxes", side, "ot"), "the OT box is filled in, but this league plays no overtime");
        } else if (q4[side] < final[side]) {
          out.error(path("boxes", side, key4), `the ${K4} box says ${q4[side]}, but the running score ends at ` +
            `${final[side]} and this league plays no overtime: ${K4} should equal the final score`);
        }
      } else if (wentOt) {
        if (!pyEq(ot, final[side])) {
          out.error(path("boxes", side, "ot"), `after overtime the OT box should hold ${team}'s total, ${final[side]}`);
        }
      } else if (ot !== null) {
        out.error(path("boxes", side, "ot"), `the OT box is filled in, but ${K4} already equals the final score`);
      }
    }
    if (allowed && wentOt && q4.home !== q4.away) {
      out.error(path("boxes", "home", key4), `${K4} (${out.team("home")} ${q4.home}, ${out.team("away")} ${q4.away}) ` +
        `isn't tied, so there was no overtime: ${K4} should equal the final score`);
    }
    // Level after Q4 needs overtime. (Still level after overtime, and a tied playoff game, are the core's to report.)
    if (allowed && final.home === final.away && !wentOt) {
      out.error(path("boxes", "home", "final"), `the final score is tied ${final.home}-${final.away} after ${K4}; ` +
        "a tied game goes to overtime (fill in the OT boxes)");
    }
  }

  /** Notes: the kinds, and each flagrant foul against a roster row and its foul boxes. */
  function checkNotes(out, sheet, rows, byNum) {
    const notes = get(sheet, "notes");
    if (notes === null) return;
    if (!isList(notes)) {
      out.error("notes", "notes should be a list, like - {side: away, num: 7, q: 3, kind: flagrant, text: elbow}");
      return;
    }
    const periods = periodCount(out.ctx);
    const flagrants = { home: new Map(), away: new Map() };
    notes.forEach((note, n) => {
      const at = path("notes", n);
      if (!isMap(note)) {
        out.error(at, "a note looks like {side: away, num: 7, q: 3, kind: flagrant, text: elbow}");
        return;
      }
      for (const key of note.keys()) {
        if (!NOTE_KEYS.includes(key)) {
          out.error(path(at, key), `'${pyStr(key)}' isn't part of a note. Use ${NOTE_KEYS.join(", ")}.`);
        }
      }
      const kind = note.has("kind") ? note.get("kind") : "note";
      if (!NOTE_KINDS.includes(kind)) out.error(path(at, "kind"), `kind should be flagrant or note, not ${pyRepr(kind)}`);
      if (kind !== "flagrant") return;
      const side = get(note, "side");
      const num = jersey(get(note, "num"));
      if (!SIDES.includes(side)) {
        out.error(path(at, "side"), `side ${pyRepr(side)} should be home or away`);
      } else if (num === null || !byNum[side].has(num)) {
        out.error(path(at, "num"), `no ${out.team(side)} row has #${pyStr(get(note, "num"))}`);
      } else {
        const i = byNum[side].get(num);
        flagrants[side].set(i, (flagrants[side].get(i) || 0) + 1);
      }
      const q = get(note, "q");
      if (!(q === "OT" || (isInt(q) && q >= 1 && q <= periods))) {
        out.error(path(at, "q"), `q should be the quarter, 1 to ${periods} (or OT), not ${pyRepr(q)}`);
      }
    });
    for (const side of SIDES) {
      for (const [i, row] of rows[side]) {
        const f = flagrants[side].get(i) || 0;
        const boxes = row.has("fouls") ? row.get("fouls") : 0;
        if (f && count(boxes) && f > boxes) {
          out.error(path("players", side, i, "fouls"),
            `${f} flagrant foul${f > 1 ? "s" : ""} in Notes, but only ${boxes} foul box` +
            `${boxes !== 1 ? "es" : ""} slashed; a flagrant is also a personal foul`);
        }
      }
    }
  }

  // ------------------------------------------------------------------ readable

  /** May `read` be called on a sheet `check` gave these problems? No error, and (a draft) no block or side left
      out: a draft with warnings only for a sub's missing id or a missing line still reads. */
  function readable(sheet, ctx, problems) {
    const leftOut = problems.some((p) => p.level === "warning" &&
      ["players", "running", "boxes"].includes(p.at.split(".")[0]) && p.at.split(".").length <= 2);
    return !problems.some((p) => p.level === "error") && !leftOut;
  }

  // ------------------------------------------------------------------ read

  /** The numbers of a sheet `check` accepted (warnings allowed). Arithmetic only. */
  function read(sheet, ctx) {
    const keys = boxKeys(ctx);
    const rows = {};
    const byNum = {};
    const pts = {};
    const final = {};
    const quarters = {};
    const periods = {};
    const q4 = {};
    for (const side of SIDES) {
      rows[side] = sheet.get("players").get(side);
      byNum[side] = new Map(rows[side].map((row, i) => [jersey(get(row, "num")), i]));
      pts[side] = new Map();
      let prev = 0;
      const boxes = sheet.get("running").get(side);
      const totals = [...boxes.keys()].sort((a, b) => a - b);
      for (const total of totals) {
        const i = byNum[side].get(jersey(boxes.get(total)));
        if (i !== undefined) pts[side].set(i, (pts[side].get(i) || 0) + total - prev);
        prev = total;
      }
      final[side] = totals.length ? totals[totals.length - 1] : 0;
      quarters[side] = keys.map((k) => sheet.get("boxes").get(side).get(k));
      periods[side] = quarters[side].map((q, n) => q - (n ? quarters[side][n - 1] : 0));
      q4[side] = quarters[side][quarters[side].length - 1];
    }
    const wentOt = SIDES.some((s) => q4[s] !== final[s]) ||
      (q4.home === q4.away && SIDES.every((s) => get(sheet.get("boxes").get(s), "ot") !== null));
    const extra = {};
    if (wentOt) for (const s of SIDES) extra[s] = [final[s] - q4[s]];
    const score = core.score({ final, periods, extra, decided_in: wentOt ? "overtime" : "regulation",
      final_at: { home: "sheet.boxes.home.final", away: "sheet.boxes.away.final" } });
    const flagrants = { home: new Map(), away: new Map() };
    const flagrantFacts = [];
    const notes = get(sheet, "notes");
    for (const note of pyBool(notes) ? notes : []) {
      if (get(note, "kind") !== "flagrant") continue;
      const side = note.get("side");
      const i = byNum[side].get(jersey(note.get("num")));
      flagrants[side].set(i, (flagrants[side].get(i) || 0) + 1);
      const row = rows[side][i];
      flagrantFacts.push({ side, player: get(row, "player"), num: jersey(note.get("num")), q: note.get("q") });
    }
    const lines = [];
    const technicals = [];
    for (const side of SIDES) {
      rows[side].forEach((row, i) => {
        if (get(row, "here") !== true || !pyBool(get(row, "player"))) return;
        const ft = row.has("ft") ? row.get("ft") : "";
        const fouls = row.has("fouls") ? row.get("fouls") : 0;
        const tech = row.has("tech") ? row.get("tech") : 0;
        lines.push(core.line({ side, player: row.get("player"), group: "player", counts: {
          pts: pts[side].get(i) || 0, ftm: ft.split("M").length - 1, fta: ft.length, pf: fouls, tech,
          flagrant: flagrants[side].get(i) || 0 } }));
        if (tech) technicals.push({ side, player: row.get("player"), num: jersey(get(row, "num")), count: tech });
      });
    }
    return core.reading({ score, lines, team_lines: {}, facts: { technicals, flagrants: flagrantFacts } });
  }

  return { check, read, readable };
});
