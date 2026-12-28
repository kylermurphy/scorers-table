/* The entry page's model of a score sheet (docs/stage-7-spec.md, 2.4): pure functions, no page, no network.

   * resolve(spec, options): a sports/<id>/sheet.yml for one league (scripts/core/sheet_spec.py resolve(), ported:
     `when` applied, `{option: x}` counts filled in, per-side paths naming {side}). The build writes the resolved
     sheet as enter/data/sheet.json; the tests resolve the spec here for each fixture's options.
   * patterns(resolved): every box of a resolved sheet as a path pattern (box_patterns), with what kind of container
     each step of its path is (a Map by key or side, a list by index, a Map by number for the running score).
   * findBox, holds, locate(resolved, at): where a problem's path lands on the page: a box, a row, a side, a
     section, the sheet, the envelope (the save panel) or "other" (a path that names no box at all).
   * getAt, setAt, removeAt: the page's model IS the game file (a Map as core.readYaml gives it); typing in a box
     writes that box's path, clearing it removes the key (and any block left empty, never a row in the middle).
   * parseValue / showValue: what a typed text means for each of the twelve inputs, and back.
   * boxValues, rebuild: every box a sheet fills, and the same sheet written back box by box (the round trip).
   * newFile, githubNewFileUrl: an empty game file for a schedule row; the prefilled github.com "new file" link.

   In a browser this is window.ST.sheet (after core.js); in Node, require() it. tests/js/sheet.test.mjs runs it on
   every sport's fixtures. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("./core.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.sheet = factory(root.ST.core);
  }
})(typeof self !== "undefined" ? self : this, function (core) {
  "use strict";
  const { isMap, isList, isInt, pyEq, pyStr, mapHas, mapGet } = core;

  const SIDES = ["home", "away"];
  const PER_SIDE = ["record", "boxes", "rows", "running"];
  const COMPOUND = ["numbers"];                        // inputs whose value is a list (its items are not boxes)
  const ENVELOPE = ["game_id", "status", "home", "away", "scorekeeper", "checked_by", "forfeit", "photo", "notes",
    "review"];
  const MAX_URL = 8000;                                // a longer github.com link fails: Copy and open GitHub instead

  // ------------------------------------------------------------------ resolving sheet.yml for one league

  function whenMatches(when, options) {
    if (!when) return true;
    return Object.entries(when).every(([name, values]) => values.some((v) => pyEq(v, options[name])));
  }

  /** The sheet for these league options (sheet_spec.resolve). `spec` is plain JSON (core.toPlain of sheet.yml). */
  function resolve(spec, options, allVariants) {
    const keep = (item) => allVariants || whenMatches(item.when, options);
    const count = (v) => {
      if (v && typeof v === "object") {
        const n = options[v.option];
        if (!isInt(n)) throw new Error(`the option ${v.option} is ${pyStr(n)}, not a whole number`);
        return n;
      }
      return v;
    };
    const copy = (v) => JSON.parse(JSON.stringify(v));
    const box = (item) => {
      const out = {};
      for (const [k, v] of Object.entries(item)) if (k !== "when") out[k] = copy(v);
      if ("count" in out) out.count = count(out.count);
      return out;
    };
    const withSide = (p) => (p.split(".").includes("{side}") ? p : p + ".{side}");
    const sections = [];
    for (const section of spec.sections) {
      if (!keep(section)) continue;
      const out = {};
      for (const [k, v] of Object.entries(section)) if (k !== "when") out[k] = copy(v);
      if (PER_SIDE.includes(out.kind) || (out.kind === "field" && out.sides === true)) out.path = withSide(out.path);
      if ("count" in out) out.count = count(out.count);
      for (const key of ["box", "value"]) if (key in out) out[key] = box(out[key]);
      for (const key of ["fields", "columns"]) if (key in out) out[key] = section[key].filter(keep).map(box);
      if (out.markers) {
        out.markers.count = count(out.markers.count);
        out.markers.path = withSide(out.markers.path);
      }
      sections.push(out);
    }
    const resolved = { form: copy(spec.form), blocks: [...spec.blocks], sections };
    if (spec.print) resolved.print = copy(spec.print);
    return resolved;
  }

  // ------------------------------------------------------------------ boxes as path patterns

  /* A segment is {t: "key", k}, {t: "side"} or {t: "index", lo, hi (null: the page may add more), list (true: a
     list by index; false: a Map by number, the running score)}. */
  function segments(path) {
    return path.split(".").map((p) => (p === "{side}" ? { t: "side" } : { t: "key", k: p }));
  }

  /** Every box of a resolved sheet, in reading order: {template, segs, input, box, section, kind}. */
  function patterns(resolved) {
    const out = [];
    const add = (segs, template, box, section) => out.push({ template, segs, input: box.input, box, section,
      kind: section.kind });
    for (const s of resolved.sections) {
      const base = segments(s.path);
      if (s.kind === "field") add(base, s.path, s.box, s);
      else if (s.kind === "record") s.fields.forEach((f) => add([...base, { t: "key", k: f.key }], `${s.path}.${f.key}`, f, s));
      else if (s.kind === "boxes") {
        add([...base, { t: "index", lo: 0, hi: s.more ? null : s.count - 1, list: true }], `${s.path}.{n}`, s.box, s);
      } else if (s.kind === "rows" || s.kind === "log") {
        const word = s.kind === "rows" ? "{row}" : "{n}";
        s.columns.forEach((c) => {
          add([...base, { t: "index", lo: 0, hi: s.count - 1, list: true }, { t: "key", k: c.key }],
            `${s.path}.${word}.${c.key}`, c, s);
          if (c.input === "player" && c.write_in) {          // the name of someone not in players.yml (drafts only)
            add([...base, { t: "index", lo: 0, hi: s.count - 1, list: true }, { t: "key", k: c.write_in }],
              `${s.path}.${word}.${c.write_in}`, { input: "text", key: c.write_in, label: "Name as written", writeIn: true }, s);
          }
        });
      } else if (s.kind === "running") {
        add([...base, { t: "index", lo: 1, hi: s.to, list: false }], `${s.path}.{number}`, s.value, s);
        if (s.markers) {
          const m = s.markers;
          add([...segments(m.path), { t: "index", lo: 0, hi: m.count - 1, list: true }], `${m.path}.{n}`,
            { input: "count", label: m.label }, s);
        }
      }
    }
    return out;
  }

  const INDEX_RE = /^(0|[1-9][0-9]*)$/;
  function segMatch(seg, part) {
    if (seg.t === "key") return part === seg.k;
    if (seg.t === "side") return SIDES.includes(part);
    if (!INDEX_RE.test(part)) return false;
    const n = Number(part);
    return n >= seg.lo && (seg.hi === null || n <= seg.hi);
  }
  const split = (path) => (path === "" || path === null || path === undefined ? [] : String(path).split("."));
  function matches(p, parts) {
    return parts.length === p.segs.length && p.segs.every((s, i) => segMatch(s, parts[i]));
  }

  /** The box a path (relative to `sheet`) names: itself, or a compound box that holds it (an assist inside
      `goals.0.assists`). null when no box of the sheet holds it. */
  function findBox(pats, path) {
    const parts = split(path);
    for (const p of pats) {
      if (matches(p, parts)) return p;
      const n = p.segs.length;
      if (COMPOUND.includes(p.input) && parts.length > n && matches(p, parts.slice(0, n))) return p;
    }
    return null;
  }

  /** True when the path names a box or a place that holds boxes (a section, a side, a row); "" always. */
  function holds(pats, path) {
    const parts = split(path);
    return pats.some((p) => parts.length <= p.segs.length && parts.every((part, i) => segMatch(p.segs[i], part))) ||
      findBox(pats, path) !== null;
  }

  /**
   * Where a problem's path (from the top of the game file: "sheet.final.home", "checked_by") lands on the page:
   * {where, path, box}. where is "box" (path = the box's own path, from the top), "place" (a row, a side or a
   * section: path = that place), "sheet" (the whole sheet), "envelope" (a key of the file outside the sheet: the
   * save panel) or "other" (a path that names no box at all: an unknown key in a pasted file). A circle of a marks
   * or tally box (`...ft.20`) lands on its box.
   */
  function locate(pats, at) {
    const parts = split(at);
    if (!parts.length) return { where: "sheet", path: "sheet", box: null };
    if (parts[0] !== "sheet") return { where: "envelope", path: at, box: null };
    const rel = parts.slice(1).join(".");
    if (!rel) return { where: "sheet", path: "sheet", box: null };
    const box = findBox(pats, rel);
    if (box) return { where: "box", path: "sheet." + parts.slice(1, 1 + box.segs.length).join("."), box };
    if (holds(pats, rel)) return { where: "place", path: at, box: null };
    if (parts.length > 2) {                            // a circle or tally box inside a box: `ft.20`
      const inside = findBox(pats, parts.slice(1, -1).join("."));
      if (inside && ["marks", "tally"].includes(inside.input) && INDEX_RE.test(parts[parts.length - 1])) {
        return { where: "box", path: "sheet." + parts.slice(1, -1).join("."), box: inside };
      }
    }
    return { where: "other", path: at, box: null };
  }

  // ------------------------------------------------------------------ reading and writing the file

  function child(container, part, kind) {
    if (isMap(container)) {
      const key = kind === "number" && INDEX_RE.test(part) ? Number(part) : part;
      return mapHas(container, key) ? mapGet(container, key) : (INDEX_RE.test(part) && mapHas(container, Number(part))
        ? mapGet(container, Number(part)) : undefined);
    }
    if (isList(container) && INDEX_RE.test(part)) return container[Number(part)];
    return undefined;
  }

  /** What the container at each step of a path should be: "map", "list" or "number" (a Map by number). */
  function kindsFor(pats, parts) {
    const p = pats.find((x) => x.segs.length <= parts.length && x.segs.every((s, i) => segMatch(s, parts[i]))) ||
      pats.find((x) => parts.length <= x.segs.length && parts.every((part, i) => segMatch(x.segs[i], part)));
    return parts.map((_, i) => {
      const seg = p && p.segs[i];
      if (seg && seg.t === "index") return seg.list ? "list" : "number";
      return "map";
    });
  }

  /** The value at a path from the top of the file ("sheet.final.home"), or undefined. */
  function getAt(file, path) {
    let v = file;
    for (const part of split(path)) {
      v = child(v, part, null);
      if (v === undefined) return undefined;
    }
    return v;
  }

  function put(container, part, kind, value) {
    if (isList(container)) {
      const i = Number(part);
      while (container.length < i) container.push(null);
      container[i] = value;
    } else {
      let key = kind === "number" ? Number(part) : part;
      if (INDEX_RE.test(part)) {                       // keep the key's type if the file already has it
        for (const k of container.keys()) if (pyStr(k) === part) key = k;
      }
      container.set(key, value);
    }
  }

  /** Write a value at a path from the top of the file, making the blocks, rows and lists on the way. */
  function setAt(file, pats, path, value) {
    const parts = split(path);
    const kinds = kindsFor(pats, parts.slice(1));      // parts[0] is "sheet" (or an envelope key)
    let v = file;
    for (let i = 0; i < parts.length - 1; i++) {
      let next = child(v, parts[i], i ? kinds[i - 1] : null);
      if (!isMap(next) && !isList(next)) {
        next = i === 0 ? new Map() : (kinds[i] === "list" ? [] : new Map());
        put(v, parts[i], i ? kinds[i - 1] : null, next);
      }
      v = next;
    }
    put(v, parts[parts.length - 1], parts.length > 1 ? kinds[parts.length - 2] : null, value);
  }

  /** Remove the value at a path; a block or list left empty goes too, up to `sheet` (never a row in the middle
      of a list: an empty row there stays `{}`, so the rows after it keep their numbers). */
  function removeAt(file, path) {
    const parts = split(path);
    const chain = [file];
    for (const part of parts.slice(0, -1)) {
      const next = child(chain[chain.length - 1], part, null);
      if (!isMap(next) && !isList(next)) return;
      chain.push(next);
    }
    for (let i = parts.length - 1; i >= 0; i--) {
      const container = chain[i];
      const part = parts[i];
      if (isMap(container)) {
        for (const k of [...container.keys()]) if (pyStr(k) === part) container.delete(k);
      } else if (isList(container)) {
        const n = Number(part);
        if (n === container.length - 1) {
          container.pop();
          while (container.length && container[container.length - 1] === null) container.pop();
        } else if (n < container.length) container[n] = null;
      }
      const empty = isMap(container) ? container.size === 0 : container.length === 0;
      if (!empty || i <= 1) break;                     // keep `sheet` itself
      if (isList(chain[i - 1]) && Number(parts[i - 1]) !== chain[i - 1].length - 1) break;
    }
  }

  // ------------------------------------------------------------------ typed text and values

  const DIGITS = /^[0-9]+$/;
  /** What the text typed in a box means: a whole number, text, true/false, or undefined (the box is empty). A value
      the rules will not accept is kept as typed (text), so the check can say what is wrong with it. */
  function parseValue(box, text) {
    const input = box.input;
    if (input === "tick") return text ? true : undefined;
    if (text === undefined || text === null) return undefined;
    const t = String(text).trim();
    if (t === "") return undefined;
    if (input === "count" || input === "int") {
      if ((box.allow || []).some((a) => a === t)) return t;
      if (DIGITS.test(t)) return t.length > 1 && t[0] === "0" ? t : Number(t);
      if (input === "int" && /^-[0-9]+$/.test(t)) return Number(t);
      return t;
    }
    if (input === "jersey") return DIGITS.test(t) && !(t.length > 1 && t[0] === "0") ? Number(t) : t;
    if (input === "time") return formatTime(t);
    if (input === "choice") {
      const found = (box.values || []).find((v) => pyStr(v) === t);
      return found === undefined ? t : found;
    }
    return String(text);
  }

  /** A time as typed (412, 4.12, 4:12) written m:ss. */
  function formatTime(t) {
    const digits = t.replace(/[^0-9]/g, "");
    if (/^[0-9]{1,3}[:.][0-9]{2}$/.test(t)) return t.replace(".", ":");
    if (DIGITS.test(t) && t.length >= 3 && t.length <= 4) return digits.slice(0, -2) + ":" + digits.slice(-2);
    return t;
  }

  /** The text a box shows for a value. */
  function showValue(value) {
    if (value === undefined || value === null) return "";
    if (isList(value)) return value.map(pyStr).join(" ");
    if (isMap(value)) return "";
    return pyStr(value);
  }

  // ------------------------------------------------------------------ every box of a sheet, and the round trip

  /** Every box a sheet (the `sheet:` Map) fills: [{path (from the top), value, pattern}], in the file's order. */
  function boxValues(sheet, pats) {
    const out = [];
    const walk = (v, parts) => {
      const p = findBox(pats, parts.join("."));
      if (p && findBox(pats, parts.join(".")).segs.length === parts.length) {
        out.push({ path: ["sheet", ...parts].join("."), value: v, pattern: p });
        return;
      }
      if (isMap(v)) for (const [k, x] of v) walk(x, [...parts, pyStr(k)]);
      else if (isList(v)) v.forEach((x, i) => walk(x, [...parts, String(i)]));
      else if (parts.length) out.push({ path: ["sheet", ...parts].join("."), value: v, pattern: null });
    };
    walk(sheet, []);
    return out;
  }

  /** The sheet written again box by box through setAt, as the page does when a person types every box in the
      paper's order (the round trip of spec 2.5). */
  function rebuild(sheet, pats) {
    const file = new Map([["sheet", new Map()]]);
    for (const { path, value } of boxValues(sheet, pats)) {
      setAt(file, pats, path, value);              // a box written empty (`ot: null`) stays as written
    }
    return file.get("sheet");
  }

  /** A row of a rows or log section, and the side it belongs to: from a box path such as sheet.players.home.3.pts. */
  function rowOf(pattern, path) {
    const parts = split(path);
    const i = pattern.segs.findIndex((s) => s.t === "index");
    if (i < 0) return null;
    const side = pattern.segs.findIndex((s) => s.t === "side");
    return { path: parts.slice(0, i + 2).join("."), index: Number(parts[i + 1]), side: side >= 0 ? parts[side + 1] : null };
  }

  // ------------------------------------------------------------------ a new file, and GitHub's new-file link

  /** An empty game file for a schedule row: the envelope from the schedule, an empty sheet. */
  function newFile(row) {
    return new Map([["game_id", row.game_id], ["status", "draft"], ["home", row.home], ["away", row.away],
      ["sheet", new Map()]]);
  }

  /** github.com's "new file" page with the path and the text filled in (the volunteer presses Commit changes). */
  function githubNewFileUrl(repo, branch, filePath, text) {
    const slash = filePath.lastIndexOf("/");
    const dir = filePath.slice(0, slash).split("/").map(encodeURIComponent).join("/");
    return `https://github.com/${repo}/new/${encodeURIComponent(branch)}/${dir}` +
      `?filename=${encodeURIComponent(filePath.slice(slash + 1))}` + (text ? `&value=${encodeURIComponent(text)}` : "");
  }

  return {
    SIDES, ENVELOPE, MAX_URL, resolve, whenMatches, patterns, findBox, holds, locate, getAt, setAt, removeAt,
    parseValue, formatTime, showValue, boxValues, rebuild, rowOf, newFile, githubNewFileUrl, split,
  };
});
