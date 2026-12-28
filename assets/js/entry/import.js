/* Paste from a chat (docs/stage-7-spec.md, section 5.2): a chat assistant's answer, read into a draft game file.

   readAnswer(text, season, resolved) -> {error} or {file, candidates, game, matches, notes}

   1. Finds the YAML: the first code block that reads as a game file, else the whole text. It is read with the strict
      reader only: a paste is untrusted text, never run, never put into the page as HTML, and it loads nothing.
   2. Finds the game: `home` and `away` may be team ids, names or codes (case and spacing ignored); a `date:` line
      narrows it; a `game_id` that is on the schedule wins. More than one game fits: `candidates` lists them and
      `game` is null (the page asks; pickGame() finishes the file).
   3. Matches every player box within that side's team plus the season's spares: number and name together, or number
      alone or name alone when only one player fits. Anything else stays a written-in name (`name:`) with a flag.
      It never picks between two possible players. `matches` lists every one for the volunteer to confirm.
      Only a row's own player column (the one with `write_in`, else its first player column) is the row's player and
      reads `name:` and `num:`; another player column of the row (curling's `spare_for`) is matched on its own value
      alone and keeps what was written when nothing fits.
   4. Always a draft: `status: draft`, the chat's own flags kept, a flag added for every match to check.

   `season` is enter/data/season.json; `resolved` is enter/data/sheet.json. In a browser: window.ST.importer (after
   core.js and sheet.js); in Node, require() it. tests/js/sheet.test.mjs runs the paste fixtures
   (sports/<id>/fixtures/paste/). */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("./core.js"), require("./sheet.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.importer = factory(root.ST.core, root.ST.sheet);
  }
})(typeof self !== "undefined" ? self : this, function (core, sheetLib) {
  "use strict";
  const { isMap, isList, isInt, pyStr } = core;

  const FENCE_RE = /```[^\n`]*\n([\s\S]*?)```/g;
  const norm = (s) => String(s === null || s === undefined ? "" : s).toLowerCase().normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]/g, "");

  /** The YAML text of an answer: the first fenced block that reads as a mapping, else the whole text. */
  function findYaml(text) {
    const blocks = [];
    let m;
    FENCE_RE.lastIndex = 0;
    while ((m = FENCE_RE.exec(text)) !== null) blocks.push(m[1]);
    for (const block of blocks) {
      const { data } = core.readYaml(block);
      if (isMap(data)) return block;
    }
    return blocks.length ? blocks[0] : text;
  }

  /** A team id from what an answer wrote: the id, the name or the code. */
  function teamId(value, teams) {
    if (value === null || value === undefined) return null;
    const n = norm(value);
    if (!n) return null;
    const found = teams.filter((t) => [t.id, t.name, t.code].some((x) => norm(x) === n));
    return found.length === 1 ? found[0].id : null;
  }

  const teamName = (season, id) => ((season.teams || []).find((t) => t.id === id) || { name: id }).name;

  /** "First L." from a name as written ("Mike Rogers", "mike r", "Mike R."). */
  function firstLast(name) {
    const words = String(name || "").trim().split(/\s+/).filter(Boolean);
    if (words.length < 2) return norm(name);
    return norm(words[0] + words[words.length - 1][0]);
  }

  function sameName(written, player) {
    if (!written) return false;
    const w = norm(written);
    return w === norm(player.name) || firstLast(written) === norm(player.name);
  }
  const sameNumber = (num, player) => num !== null && num !== undefined && player.number !== null &&
    player.number !== undefined && pyStr(num) === pyStr(player.number);

  /** The key of a row's own player column: the one a written-in name stands for (`write_in`), else the first. */
  function ownKey(section, key) {
    const cols = (section.columns || []).filter((c) => c.input === "player");
    return cols.length ? (cols.find((c) => c.write_in) || cols[0]).key : key;
  }

  /** Every row (a Map) that holds a player box, with its path, side, the box's key, whether that key is the row's
      own player (`own`) and the column's label. The rows' own players come first. */
  function playerRows(sheet, pats) {
    const out = [];
    for (const p of pats.filter((x) => x.input === "player")) {
      const last = p.segs.length - 1;
      const key = p.segs[last].k;
      const own = ownKey(p.section, key) === key;
      const col = (p.section.columns || []).find((c) => c.key === key);
      const walk = (v, i, parts, side) => {
        if (i === last) {
          if (isMap(v)) out.push({ row: v, path: parts.join("."), key, side, section: p.section, own,
            column: col ? col.label : null });
          return;
        }
        const seg = p.segs[i];
        if (seg.t === "key") {
          if (isMap(v) && v.has(seg.k)) walk(v.get(seg.k), i + 1, [...parts, seg.k], side);
        } else if (seg.t === "side") {
          if (isMap(v)) for (const s of sheetLib.SIDES) if (v.has(s)) walk(v.get(s), i + 1, [...parts, s], s);
        } else if (isList(v)) {
          v.forEach((x, n) => walk(x, i + 1, [...parts, String(n)], side));
        }
      };
      walk(sheet, 0, ["sheet"], null);
    }
    return [...out.filter((r) => r.own), ...out.filter((r) => !r.own)];
  }

  /** The players a row of this side may name: that team's players and the season's spares. */
  function poolFor(season, teamOfSide) {
    return (season.players || []).filter((p) => p.team === teamOfSide || p.sub === true);
  }

  /**
   * Match one row. Returns {player, status, note}: status "matched" (number and name agree), "check" (only one
   * player fits the number alone or the name alone) or "unmatched" (none or more than one: never a guess).
   */
  function matchRow(written, num, pool, taken) {
    const free = pool.filter((p) => !taken.has(p.id));
    const byName = written ? free.filter((p) => sameName(written, p)) : [];
    const byNum = num !== null && num !== undefined ? free.filter((p) => sameNumber(num, p)) : [];
    const both = byName.filter((p) => byNum.includes(p));
    if (both.length === 1) return { player: both[0].id, status: "matched", note: "" };
    if (both.length > 1) return { player: null, status: "unmatched", note: "More than one player fits this name and number." };
    if (written && num !== null && num !== undefined && byName.length && byNum.length) {
      return { player: null, status: "unmatched", note: "The name and the number point to different players." };
    }
    if (byName.length === 1 && (num === null || num === undefined || byNum.length === 0)) {
      const why = num === null || num === undefined ? "Matched by name only" : `Matched by name; #${pyStr(num)} fits no player`;
      return { player: byName[0].id, status: "check", note: why + ": check it against the sheet." };
    }
    if (byNum.length === 1 && byName.length === 0) {
      const why = written ? `Matched by number; no player is called ${JSON.stringify(String(written))}` : "Matched by number only";
      return { player: byNum[0].id, status: "check", note: why + ": check it against the sheet." };
    }
    if (byName.length > 1 || byNum.length > 1) {
      return { player: null, status: "unmatched", note: "More than one player fits: choose the right one." };
    }
    return { player: null, status: "unmatched", note: "No player of this team fits: choose one, or leave the name as written." };
  }

  function label(name, num) {
    return [num !== null && num !== undefined && num !== "" ? "#" + pyStr(num) : "", name || ""].filter(Boolean).join(" ") || "(blank)";
  }

  /** The schedule games the answer may be: same home and away (and date, when it gave one); a game_id on the
      schedule wins. */
  function gamesFor(season, home, away, date, gameId) {
    const rows = (season.schedule || []).filter((r) => r.status !== "cancelled");
    if (gameId !== null && gameId !== undefined) {
      const row = rows.find((r) => r.game_id === pyStr(gameId));
      if (row) return [row];
    }
    return rows.filter((r) => r.home === home && r.away === away && (!date || r.date === date));
  }

  /**
   * Read a pasted answer. Returns {error: text} when nothing usable is in it, else {file, candidates, game,
   * matches, notes}: `file` is the draft (a Map) once `game` is known, else null (call pickGame with one of the
   * candidates).
   */
  function readAnswer(text, season, resolved) {
    const yaml = findYaml(String(text || ""));
    const { data, problems } = core.readYaml(yaml);
    if (problems.length) return { error: problems[0].message };
    if (!isMap(data)) return { error: "The pasted text has no game file in it: no block of 'key: value' lines was found." };
    const teams = season.teams || [];
    const home = teamId(data.get("home"), teams);
    const away = teamId(data.get("away"), teams);
    const notes = [];
    const gameId = data.has("game_id") ? data.get("game_id") : null;
    const date = data.has("date") ? pyStr(data.get("date")) : null;
    let candidates = gamesFor(season, home, away, date, gameId);
    if (!candidates.length && (home === null || away === null) && gameId === null) {
      const which = home === null ? data.get("home") : data.get("away");
      return { error: `The pasted file's team ${JSON.stringify(pyStr(which))} is not a team of this season. ` +
        "Use the team's name or id from the schedule." };
    }
    if (!candidates.length) {
      const swapped = gamesFor(season, away, home, date, null).length;
      return { error: `No game on the schedule has ${teamName(season, away)} at ${teamName(season, home)}` +
        (date ? ` on ${date}` : "") + "." + (swapped ? " The schedule has these teams the other way round: check home and away." : " Add the game to schedule.csv first.") };
    }
    const result = { file: null, candidates, game: null, matches: [], notes, data };
    if (candidates.length > 1) return result;
    return pickGame(result, candidates[0], season, resolved);
  }

  /** Finish an answer for one schedule game: the draft file and its matches. */
  function pickGame(result, row, season, resolved) {
    const data = result.data;
    const pats = sheetLib.patterns(resolved);
    const file = new Map([["game_id", row.game_id], ["status", "draft"], ["home", row.home], ["away", row.away]]);
    for (const [k, v] of data) {
      if (["game_id", "status", "home", "away", "date", "review", "sheet"].includes(k)) continue;
      file.set(k, v);
    }
    const review = [];
    const flag = (at, note) => review.push(new Map([["at", at], ["note", note]]));
    if (isList(data.get("review"))) {
      for (const item of data.get("review")) {
        if (!isMap(item)) continue;
        let at = item.has("at") ? pyStr(item.get("at")) : "sheet";
        if (at !== "sheet" && !at.startsWith("sheet.") && !sheetLib.ENVELOPE.includes(at.split(".")[0])) at = "sheet." + at;
        flag(at, item.has("note") ? pyStr(item.get("note")) : "Check this box against the photo.");
      }
    }
    const sheet = data.has("forfeit") ? null : (isMap(data.get("sheet")) ? data.get("sheet") : new Map());
    if (sheet) file.set("sheet", sheet);
    const matches = [];
    if (sheet) {
      const ids = new Set((season.players || []).map((p) => p.id));
      const taken = new Set();
      const rows = playerRows(sheet, pats);
      // a row that already names a real player keeps it (and takes it)
      for (const r of rows) {
        const v = r.row.get(r.key);
        if (r.own && typeof v === "string" && ids.has(v) && !r.row.has("name")) taken.add(v);
      }
      for (const r of rows) {
        if (!r.own) {
          // another player column (a spare's `spare_for`): its own value only, never the row's name or number
          const raw = r.row.has(r.key) ? r.row.get(r.key) : null;
          if (raw === null || ids.has(pyStr(raw))) continue;
          const side = r.side || (r.row.has("side") ? pyStr(r.row.get("side")) : null);
          const team = side === "home" ? row.home : side === "away" ? row.away : null;
          const pool = team ? poolFor(season, team) : (season.players || []);
          const m = matchRow(pyStr(raw), null, pool, taken);
          const at = r.path + "." + r.key;
          if (m.player) r.row.set(r.key, m.player);
          if (m.status !== "matched") flag(at, m.note);
          matches.push({ at, side, team, written: (r.column ? r.column + ": " : "") + label(pyStr(raw), null),
            player: m.player, status: m.status, note: m.note, own: false, raw });
          continue;
        }
        const written = r.row.has("name") ? pyStr(r.row.get("name")) :
          (r.row.has(r.key) && !ids.has(pyStr(r.row.get(r.key))) ? pyStr(r.row.get(r.key)) : null);
        const num = r.row.has("num") ? r.row.get("num") : null;
        if (written === null && num === null) continue;
        const side = r.side || (r.row.has("side") ? pyStr(r.row.get("side")) : null);
        const team = side === "home" ? row.home : side === "away" ? row.away : null;
        const pool = team ? poolFor(season, team) : (season.players || []);
        const m = matchRow(written, num, pool, taken);
        const hasNum = (r.section.columns || []).some((c) => c.key === "num");
        const at = r.path + "." + r.key;
        if (m.player) {
          taken.add(m.player);
          const rebuilt = new Map();
          for (const [k, v] of r.row) {
            if (k === "name") continue;
            if (k === "num" && !hasNum) continue;
            if (k === r.key) continue;
            rebuilt.set(k, v);
          }
          r.row.clear();
          r.row.set(r.key, m.player);
          for (const [k, v] of rebuilt) r.row.set(k, v);
        } else if (written !== null) {
          r.row.delete(r.key);
          r.row.set("name", written);
          if (!hasNum) r.row.delete("num");
        }
        if (m.status !== "matched") flag(at, m.note);
        matches.push({ at, side, team, written: label(written, num), player: m.player, status: m.status, note: m.note,
          own: true });
      }
    } else {
      const forfeit = teamId(data.get("forfeit"), season.teams || []);
      file.set("forfeit", forfeit || data.get("forfeit"));
    }
    if (review.length) file.set("review", review);
    return { ...result, file, game: row, matches };
  }

  /** Change one match (the volunteer chose another player, or none): the file's row and its flag follow. */
  function setMatch(file, match, playerId) {
    const rowPath = match.at.split(".").slice(0, -1).join(".");
    const key = match.at.split(".").pop();
    const row = sheetLib.getAt(file, rowPath);
    if (!isMap(row)) return;
    const name = row.has("name") ? row.get("name") : null;
    if (match.own === false) {
      // another player column (spare_for): only its own box changes; none puts back what was written
      row.set(key, playerId || match.raw);
    } else if (playerId) {
      const rest = [...row].filter(([k]) => k !== "name" && k !== key);
      row.clear();
      row.set(key, playerId);
      for (const [k, v] of rest) row.set(k, v);
    } else {
      row.delete(key);
      row.set("name", name || match.written);
    }
    match.player = playerId || null;
    match.status = playerId ? "confirmed" : "unmatched";
    const review = file.get("review");
    if (isList(review)) {
      const kept = review.filter((r) => !(isMap(r) && r.get("at") === match.at));
      if (kept.length) file.set("review", kept);
      else file.delete("review");
    }
  }

  return { findYaml, teamId, readAnswer, pickGame, setMatch, matchRow, norm };
});
