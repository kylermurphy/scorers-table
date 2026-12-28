/* The entry page's shared core (docs/stage-7-spec.md, section 3.1): what every sport needs and no sport may change.

   * readYaml / parseYaml: the site's strict YAML reader (scripts/core/problems.py StrictLoader) in JavaScript.
     Mappings come back as Map objects in the order written, with their keys' types kept (the key 2 and the key "2"
     differ, as in Python); whole numbers as numbers, decimals as PyFloat (a Number object, so 9.0 stays a decimal),
     text as strings, `00`, `007`, `12:34` and dates as text, only true/false as booleans, a key written twice an
     error with Python's words. tests/fixtures/yaml/ holds both readers to the same answers.
   * Python's ways of writing values in a message: pyRepr ('abc', None, True, [1, 2], 9.0) and pyStr (str()).
   * Problems ({level, at, message, file}), joinPath, withPrefix, sortProblems; the Checker the envelope uses.
   * The core's checks on a game file: checkEnvelope (scripts/core/envelope.py), scoreProblems
     (scripts/core/standings.py), and checkFile, which runs them with a sport's rules.js the way the build does.
   * context: what a sport's rules receive (Python's SportContext); readable (scripts/core/sports.py).
   * dump: a game file as YAML text, keys in sheet order (the resolved sheet.yml), as a person would write it.

   js-yaml is vendored, pinned: assets/js/lib/js-yaml.min.js is dist/js-yaml.min.js of js-yaml 4.3.3 (npm, published
   2026-12-06; MIT, licence beside it), byte for byte (tests/js/core.test.mjs checks its sha256). Raise it on purpose,
   to a release at least two weeks old, and rerun the YAML fixtures.

   Plain script, no build step: in a browser it is window.ST.core (load assets/js/lib/js-yaml.min.js first); in
   Node, require() it. Python first: change scripts/core/, rewrite the shared fixtures, then this file. */
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) {
    module.exports = factory(require("../lib/js-yaml.min.js"));
  } else {
    root.ST = root.ST || {};
    root.ST.core = factory(root.jsyaml);
  }
})(typeof self !== "undefined" ? self : this, function (jsyaml) {
  "use strict";

  // ------------------------------------------------------------------ Python's values

  /** A YAML decimal (Python float): a Number object, so arithmetic works, but Number.isInteger() and === 1 do not
      take 9.0 for the whole number 9 (Python's isinstance(9.0, int) is False). */
  class PyFloat extends Number {}

  function isFloat(v) { return v instanceof PyFloat; }
  /** Python's isinstance(v, int) and not isinstance(v, bool). */
  function isInt(v) { return typeof v === "number" && Number.isInteger(v); }
  /** A whole number or a decimal, never a boolean. */
  function isNumber(v) { return isInt(v) || isFloat(v) || (typeof v === "number" && Number.isFinite(v)); }
  function isMap(v) { return v instanceof Map; }
  function isList(v) { return Array.isArray(v); }
  function isText(v) { return typeof v === "string"; }

  /** Python's == for the values YAML gives (numbers, decimals, booleans, text, None, lists, Maps). */
  function pyEq(a, b) {
    const num = (v) => (typeof v === "boolean" ? Number(v) : v instanceof PyFloat ? v.valueOf() : v);
    if ((typeof a === "number" || typeof a === "boolean" || a instanceof PyFloat) &&
        (typeof b === "number" || typeof b === "boolean" || b instanceof PyFloat)) return num(a) === num(b);
    if (isList(a) && isList(b)) return a.length === b.length && a.every((x, i) => pyEq(x, b[i]));
    if (isMap(a) && isMap(b)) {
      if (a.size !== b.size) return false;
      for (const [k, v] of a) { if (!mapHas(b, k) || !pyEq(v, mapGet(b, k))) return false; }
      return true;
    }
    return a === b;
  }

  function canonKey(k) {
    if (typeof k === "boolean") return "n:" + Number(k);
    if (typeof k === "number" || k instanceof PyFloat) return "n:" + k.valueOf();
    if (k === null || k === undefined) return "None";
    if (typeof k === "string") return "s:" + k;
    return "o:" + pyRepr(k);
  }
  /** `k in m` and m[k] with Python's equality (1, 1.0 and True are one key; 1 and "1" are two). */
  function mapHas(m, k) {
    if (m.has(k)) return true;
    const c = canonKey(k);
    for (const key of m.keys()) if (canonKey(key) === c) return true;
    return false;
  }
  function mapGet(m, k, fallback) {
    if (m.has(k)) return m.get(k);
    const c = canonKey(k);
    for (const [key, v] of m) if (canonKey(key) === c) return v;
    return fallback === undefined ? undefined : fallback;
  }

  const FLOAT_FIXED_MIN = -4;
  const FLOAT_FIXED_MAX = 16;
  /** Python's repr() of a float: the shortest digits that read back, fixed between 1e-4 and 1e16. */
  function floatRepr(x) {
    if (Number.isNaN(x)) return "nan";
    if (x === Infinity) return "inf";
    if (x === -Infinity) return "-inf";
    if (x === 0) return Object.is(x, -0) ? "-0.0" : "0.0";
    const sign = x < 0 ? "-" : "";
    const [mant, expText] = Math.abs(x).toExponential().split("e");
    const exp = Number(expText);
    const digits = mant.replace(".", "");
    if (exp >= FLOAT_FIXED_MIN && exp < FLOAT_FIXED_MAX) {
      let text;
      if (exp >= digits.length - 1) text = digits + "0".repeat(exp - digits.length + 1) + ".0";
      else if (exp >= 0) text = digits.slice(0, exp + 1) + "." + digits.slice(exp + 1);
      else text = "0." + "0".repeat(-exp - 1) + digits;
      return sign + text;
    }
    const m = digits.length > 1 ? digits[0] + "." + digits.slice(1) : digits;
    return sign + m + "e" + (exp < 0 ? "-" : "+") + String(Math.abs(exp)).padStart(2, "0");
  }

  const NON_PRINTABLE = /[\p{C}\p{Z}]/u;
  /** Python's repr() of a str: single quotes unless the text has ' and no ", escapes for what is not printable. */
  function strRepr(s) {
    const quote = s.includes("'") && !s.includes('"') ? '"' : "'";
    let out = quote;
    for (const ch of s) {
      const cp = ch.codePointAt(0);
      if (ch === quote || ch === "\\") out += "\\" + ch;
      else if (ch === "\t") out += "\\t";
      else if (ch === "\n") out += "\\n";
      else if (ch === "\r") out += "\\r";
      else if (ch !== " " && NON_PRINTABLE.test(ch)) {
        if (cp < 0x100) out += "\\x" + cp.toString(16).padStart(2, "0");
        else if (cp < 0x10000) out += "\\u" + cp.toString(16).padStart(4, "0");
        else out += "\\U" + cp.toString(16).padStart(8, "0");
      } else out += ch;
    }
    return out + quote;
  }

  /** Python's repr() of a value read from YAML (or built by a port): 'abc', None, True, 7, 9.0, [1, 2], {'a': 1}. */
  function pyRepr(v) {
    if (v === null || v === undefined) return "None";
    if (v === true) return "True";
    if (v === false) return "False";
    if (v instanceof PyFloat) return floatRepr(v.valueOf());
    if (typeof v === "number") return Number.isInteger(v) ? String(v) : floatRepr(v);
    if (typeof v === "string") return strRepr(v);
    if (isList(v)) return "[" + v.map(pyRepr).join(", ") + "]";
    if (isMap(v)) return "{" + Array.from(v, ([k, x]) => pyRepr(k) + ": " + pyRepr(x)).join(", ") + "}";
    if (typeof v === "object") return "{" + Object.entries(v).map(([k, x]) => pyRepr(k) + ": " + pyRepr(x)).join(", ") + "}";
    return String(v);
  }

  /** Python's truth value: None, False, 0, 0.0, "", an empty list and an empty block are false. */
  function pyBool(v) {
    if (v === null || v === undefined || v === false) return false;
    if (typeof v === "number" || v instanceof PyFloat) return v.valueOf() !== 0;
    if (typeof v === "string" || isList(v)) return v.length > 0;
    if (isMap(v)) return v.size > 0;
    return true;
  }

  /** Python's str(): text as it is, everything else as repr. */
  function pyStr(v) { return typeof v === "string" ? v : pyRepr(v); }

  // ------------------------------------------------------------------ the strict YAML reader

  // Scalars come out of js-yaml wrapped, so a mapping's keys keep their type and their order (a plain object would
  // sort number-like keys first): the property name is "\u0001" + type + the text as written.
  const KEY_MARK = "\u0001";
  let keyLog = [];                    // every key stored by the current parse, for the line numbers of a repeat
  class Scalar {
    constructor(t, value, raw) { this.t = t; this.value = value; this.raw = raw; this.at = null; }
    get [Symbol.toStringTag]() { return "STScalar"; }
    toString() { keyLog.push(this); return KEY_MARK + this.t + this.raw; }
  }

  const INT_RE = /^[-+]?(?:0|[1-9][0-9]*)$/;
  const FLOAT_RE = /^[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][-+]?[0-9]+)?$/;
  const BOOL_RE = /^(?:true|True|TRUE|false|False|FALSE)$/;
  const NULL_RE = /^(?:~|null|Null|NULL|)$/;
  const scalarType = (tag, re, t, make) => new jsyaml.Type("tag:yaml.org,2002:" + tag, {
    kind: "scalar",
    resolve: (data) => typeof data === "string" ? re.test(data) : (tag === "null" && data === null),
    construct: (data) => new Scalar(t, make(data === null ? "" : data), data === null ? "" : data),
  });
  const SCHEMA = jsyaml.FAILSAFE_SCHEMA.extend({
    implicit: [
      scalarType("null", NULL_RE, "n", () => null),
      scalarType("bool", BOOL_RE, "b", (d) => d.toLowerCase() === "true"),
      scalarType("int", INT_RE, "i", (d) => Number(d) || 0),
      scalarType("float", FLOAT_RE, "f", (d) => new PyFloat(Number(d))),
      jsyaml.types.merge,
    ],
  });

  class YamlProblem extends Error {
    constructor(kind, message) { super(message); this.kind = kind; }
  }

  function unwrap(scalar) {
    if (scalar.t === "s") return scalar.value;
    return scalar.value;
  }

  function keyFromName(name) {
    if (name === "null") return null;                      // an empty key (`? ` with nothing after it)
    if (!name.startsWith(KEY_MARK) || name.indexOf(KEY_MARK, 1) !== -1) {
      throw new YamlProblem("invalid", "found unhashable key");      // a list or a block as a key
    }
    const t = name[1];
    const raw = name.slice(2);
    if (t === "s") return raw;
    if (t === "i") return Number(raw) || 0;
    if (t === "f") return new PyFloat(Number(raw));
    if (t === "b") return raw.toLowerCase() === "true";
    return null;
  }

  function convert(node, memo) {
    if (node instanceof Scalar) return unwrap(node);
    if (node === null || node === undefined || typeof node !== "object") return node === undefined ? null : node;
    if (memo.has(node)) return memo.get(node);
    if (isList(node)) {
      const out = [];
      memo.set(node, out);
      for (const item of node) out.push(convert(item, memo));
      return out;
    }
    const out = new Map();
    memo.set(node, out);
    const canon = new Map();                      // canonical key -> the key as first written
    const byRaw = new Map();                      // the key's text -> its type letter (a repeat of the text is an error)
    for (const name of Object.keys(node)) {
      const key = keyFromName(name);
      if (name.startsWith(KEY_MARK)) {
        const raw = name.slice(2);
        if (byRaw.has(raw) && byRaw.get(raw) !== name[1]) throw duplicateKey(raw, byRaw.get(raw), name[1]);
        byRaw.set(raw, name[1]);
      }
      const value = convert(node[name], memo);
      const c = canonKey(key);
      if (canon.has(c)) out.set(canon.get(c), value);  // 1 and +1: one key, the later value (as a Python dict)
      else { canon.set(c, key); out.set(key, value); }
    }
    return out;
  }

  let source = "";
  function lineOf(scalar) { return scalar.at ? scalar.at.line : 0; }

  /** Python's message for a key written twice: at the repeat, naming the line of the first. */
  function duplicateMessage(raw, line, firstLine) {
    return `Line ${line + 1}: the key ${strRepr(raw)} is written twice in one block (also on line ${firstLine + 1}). ` +
      "Keep one of them.";
  }

  /** True when `position` is inside a flow block or list ({...} or [...]) of the text being read. */
  function insideFlow(position) {
    let depth = 0;
    for (let i = position - 1; i >= 0; i--) {
      const ch = source[i];
      if (ch === "}" || ch === "]") depth += 1;
      else if (ch === "{" || ch === "[") {
        if (depth === 0) return true;
        depth -= 1;
      }
    }
    return false;
  }

  /** The key logged before `dup` that `dup` repeats: the same text, in the same block (a block key at the same
      column with no line in between indented less; a flow key with its braces balanced in between). */
  function firstOf(dup, same) {
    const at = dup.at;
    if (!at) return null;
    const lineStart = source.lastIndexOf("\n", at.position - 1) + 1;
    const block = !insideFlow(at.position);
    const startOf = (k) => source.lastIndexOf("\n", k.at.position - 1) + 1;
    for (let i = keyLog.indexOf(dup) - 1; i >= 0; i--) {
      const k = keyLog[i];
      if (!k.at || k.at.position >= at.position || !same(k)) continue;
      if (block) {
        const explicit = source[startOf(k) + at.column] === "?" && /^[\s-]*$/.test(source.slice(startOf(k), startOf(k) + at.column));
        if (k.at.column !== at.column && !explicit) continue;
        const between = source.slice(k.at.position, lineStart).split("\n").slice(1);
        if (between.some((l) => l.trim() && !l.trim().startsWith("#") && l.search(/\S/) < at.column &&
            !/^[\s-]*$/.test(l.slice(0, at.column)))) continue;
        return k;
      }
      let depth = 0;
      let low = 0;
      for (const ch of source.slice(k.at.position, at.position)) {
        if (ch === "{" || ch === "[") depth += 1;
        else if (ch === "}" || ch === "]") { depth -= 1; low = Math.min(low, depth); }
      }
      if (depth === 0 && low === 0) return k;
    }
    return null;
  }

  function duplicateKey(raw, firstType, secondType) {
    const second = [...keyLog].reverse().find((k) => k.raw === raw && k.t === secondType);
    const first = second && firstOf(second, (k) => k.raw === raw && k.t === firstType);
    return new YamlProblem("duplicate", duplicateMessage(raw, second ? lineOf(second) : 0,
      first ? lineOf(first) : (second ? lineOf(second) : 0)));
  }

  const YAML_HINTS = [
    ["missed comma between flow collection entries", "A comma is probably missing between two 'key: value' pairs " +
      "inside { }, or a value with a comma or colon in it needs quotes."],
    ["bad indentation of a mapping entry", "A line is probably indented too far, or a value with ': ' in it needs quotes."],
    ["tab characters must not be used", "The line starts with a tab: indent with spaces only."],
  ];

  /** Parse YAML text the way the site's Python reader does. Throws a YamlProblem (kind "duplicate" or "invalid"). */
  function parseYaml(text) {
    keyLog = [];
    source = text;
    const stack = [];
    const listener = (event, state) => {
      if (event === "open") {
        stack.push({ line: state.line, column: state.position - state.lineStart, position: state.position });
        return;
      }
      const at = stack.pop();
      if (typeof state.result === "string") state.result = new Scalar("s", state.result, state.result);
      if (state.result instanceof Scalar && !state.result.at) state.result.at = at;
    };
    let doc;
    try {
      doc = jsyaml.load(text, { schema: SCHEMA, listener });
    } catch (err) {
      if (err instanceof YamlProblem) throw err;
      if (err && err.reason === "duplicated mapping key") {
        const dup = keyLog[keyLog.length - 1];
        const first = dup && firstOf(dup, (k) => k.raw === dup.raw && k.t === dup.t);
        const line = dup && dup.at ? dup.at.line : (err.mark ? err.mark.line : 0);
        throw new YamlProblem("duplicate", duplicateMessage(dup ? dup.raw : "", line, first ? lineOf(first) : line));
      }
      const mark = err && err.mark;
      const where = mark ? ` (line ${mark.line + 1}, column ${mark.column + 1})` : "";
      const reason = (err && err.reason) || "invalid YAML";
      const hint = (YAML_HINTS.find(([key]) => reason.includes(key)) || [null, "Check the indentation and colons."])[1];
      throw new YamlProblem("invalid", `This file is not valid YAML${where}: ${reason}. ${hint}`);
    }
    try {
      return convert(doc, new Map());
    } finally {
      keyLog = [];
      source = "";
    }
  }

  /** read_yaml_text: {data, problems}; data is null when there is a problem. A leading byte-order mark is dropped. */
  function readYaml(text, file) {
    file = file || "";
    if (text.startsWith("\ufeff")) text = text.slice(1);
    try {
      return { data: parseYaml(text), problems: [] };
    } catch (err) {
      if (!(err instanceof YamlProblem)) throw err;
      const message = err.kind === "invalid" && !err.message.startsWith("This file")
        ? `This file is not valid YAML: ${err.message}. Check the indentation and colons.` : err.message;
      return { data: null, problems: [problem("error", "", message, file)] };
    }
  }

  /** A YAML value as plain JSON (Maps to objects with str() keys, PyFloat to numbers): for sport.json-like data. */
  function toPlain(v) {
    if (v instanceof PyFloat) return v.valueOf();
    if (isList(v)) return v.map(toPlain);
    if (isMap(v)) {
      const out = {};
      for (const [k, x] of v) out[pyStr(k)] = toPlain(x);
      return out;
    }
    return v;
  }

  /** Plain JSON as YAML values (objects to Maps): for a game file kept as JSON. */
  function fromPlain(v) {
    if (isList(v)) return v.map(fromPlain);
    if (v && typeof v === "object" && !(v instanceof PyFloat) && !isMap(v)) {
      return new Map(Object.entries(v).map(([k, x]) => [k, fromPlain(x)]));
    }
    return v;
  }

  // ------------------------------------------------------------------ problems

  const LEVELS = ["error", "warning"];
  function problem(level, at, message, file) {
    if (!LEVELS.includes(level)) throw new Error(`Problem level must be one of error, warning, not ${level}`);
    return { level, at, message, file: file || "" };
  }
  /** join_path: pieces joined with dots, "" and None left out, each written as Python's str(). */
  function joinPath(...parts) {
    return parts.filter((p) => p !== "" && p !== null && p !== undefined).map(pyStr).join(".");
  }
  function withPrefix(problems, prefix) { return problems.map((p) => ({ ...p, at: joinPath(prefix, p.at) })); }
  function withFile(problems, file) { return problems.map((p) => (p.file ? p : { ...p, file })); }
  function hasErrors(problems) { return problems.some((p) => p.level === "error"); }

  function cmp(a, b) {
    if (typeof a === "string" && typeof b === "string") {
      const x = Array.from(a, (c) => c.codePointAt(0));
      const y = Array.from(b, (c) => c.codePointAt(0));
      for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
      return x.length - y.length;
    }
    if (isList(a) && isList(b)) {
      for (let i = 0; i < Math.min(a.length, b.length); i++) { const c = cmp(a[i], b[i]); if (c) return c; }
      return a.length - b.length;
    }
    return a < b ? -1 : a > b ? 1 : 0;
  }
  const FILE_ORDER = { "league.yml": 0, "seasons.yml": 1, "teams.yml": 2, "players.yml": 3, "schedule.csv": 4 };
  function natural(at) {
    return at.split(".").map((p) => (/^[0-9]+$/.test(p) ? [0, Number(p), ""] : [1, 0, p]));
  }
  function fileKey(file) {
    const i = file.lastIndexOf("/");
    const folder = i < 0 ? "" : file.slice(0, i);
    const name = file.slice(i + 1);
    return [folder, name in FILE_ORDER ? FILE_ORDER[name] : 5, name];
  }
  /** sort_problems: errors first, then by file, then by path (numbers in order), then by message. */
  function sortProblems(problems) {
    const key = (p) => [p.level !== "error" ? 1 : 0, fileKey(p.file || ""), natural(p.at), p.message];
    return problems.map((p, i) => [key(p), i, p]).sort((a, b) => cmp(a[0], b[0]) || a[1] - b[1]).map((x) => x[2]);
  }
  function formatProblem(p) { return [p.file, p.at, p.message].filter(Boolean).join(": "); }

  // ------------------------------------------------------------------ difflib.get_close_matches (for "Did you mean")

  function matchingBlocks(a, b) {
    const n = b.length;
    const b2j = new Map();
    b.forEach((ch, j) => { if (!b2j.has(ch)) b2j.set(ch, []); b2j.get(ch).push(j); });
    if (n >= 200) {
      const ntest = Math.floor(n / 100) + 1;
      for (const [ch, idx] of [...b2j]) if (idx.length > ntest) b2j.delete(ch);
    }
    const longest = (alo, ahi, blo, bhi) => {
      let besti = alo, bestj = blo, bestsize = 0;
      let j2len = new Map();
      for (let i = alo; i < ahi; i++) {
        const next = new Map();
        for (const j of b2j.get(a[i]) || []) {
          if (j < blo) continue;
          if (j >= bhi) break;
          const k = (j2len.get(j - 1) || 0) + 1;
          next.set(j, k);
          if (k > bestsize) { besti = i - k + 1; bestj = j - k + 1; bestsize = k; }
        }
        j2len = next;
      }
      while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) { besti--; bestj--; bestsize++; }
      while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) bestsize++;
      return [besti, bestj, bestsize];
    };
    const queue = [[0, a.length, 0, b.length]];
    const blocks = [];
    while (queue.length) {
      const [alo, ahi, blo, bhi] = queue.pop();
      const [i, j, k] = longest(alo, ahi, blo, bhi);
      if (k) {
        blocks.push([i, j, k]);
        if (alo < i && blo < j) queue.push([alo, i, blo, j]);
        if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
      }
    }
    blocks.sort((x, y) => x[0] - y[0] || x[1] - y[1]);
    return blocks;
  }
  function ratio(a, b) {
    const matches = matchingBlocks(a, b).reduce((s, blk) => s + blk[2], 0);
    return a.length + b.length ? (2 * matches) / (a.length + b.length) : 1;
  }
  function quickRatio(a, b) {
    const avail = new Map();
    for (const ch of b) avail.set(ch, (avail.get(ch) || 0) + 1);
    let matches = 0;
    for (const ch of a) { const n = avail.get(ch) || 0; if (n > 0) { matches++; avail.set(ch, n - 1); } }
    return a.length + b.length ? (2 * matches) / (a.length + b.length) : 1;
  }
  /** suggest: the allowed word that looks most like `word` (difflib.get_close_matches, n=1, cutoff 0.6), or null. */
  function suggest(word, options) {
    const b = Array.from(pyStr(word));
    let best = null;
    for (const x of options) {
      const xs = String(x);
      const a = Array.from(xs);
      const la = a.length, lb = b.length;
      const real = la + lb ? (2 * Math.min(la, lb)) / (la + lb) : 1;
      if (real < 0.6 || quickRatio(a, b) < 0.6) continue;
      const r = ratio(a, b);
      if (r < 0.6) continue;
      if (!best || r > best[0] || (r === best[0] && cmp(xs, best[1]) > 0)) best = [r, xs];
    }
    return best ? best[1] : null;
  }

  // ------------------------------------------------------------------ the Checker (scripts/core/problems.py)

  const ID_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;
  function describe(v) {
    if (v === null || v === undefined) return "empty";
    if (isMap(v)) return "a block of keys";
    if (isList(v)) return "a list";
    return pyRepr(v);
  }
  function quoteHint(v) { return isNumber(v) ? " Put it in quotes if it is meant as text." : ""; }
  function oneOf(options) { return options.map(pyStr).join(", "); }
  function pyStrip(s) { return s.replace(/^[\s\u001c-\u001f\u0085]+|[\s\u001c-\u001f\u0085]+$/gu, ""); }

  class Checker {
    constructor(file) { this.file = file || ""; this.problems = []; }
    add(level, at, message) { this.problems.push(problem(level, at, message, this.file)); }
    error(at, message) { this.add("error", at, message); }
    warning(at, message) { this.add("warning", at, message); }
    get ok() { return !hasErrors(this.problems); }
    mapping(value, at, { allowed = [], required = [], anyKeys = false } = {}) {
      if (!isMap(value)) { this.error(at, `must be a block of 'key: value' lines, not ${describe(value)}.`); return null; }
      const known = [...new Set([...required, ...allowed])];
      for (const key of value.keys()) {
        if (!known.some((k) => pyEq(k, key)) && !anyKeys) {
          const hint = suggest(key, known);
          this.error(joinPath(at, key), `${strRepr(pyStr(key))} is not a known key here.` +
            (hint ? ` Did you mean ${strRepr(hint)}?` : "") +
            (known.length ? ` Allowed: ${oneOf(known)}.` : " This section takes no keys."));
        }
      }
      for (const key of required) if (!mapHas(value, key)) this.error(joinPath(at, key), `is required. Add a '${key}:' line.`);
      return value;
    }
    text(value, at, { allowEmpty = false } = {}) {
      if (typeof value === "string" && (pyStrip(value) || allowEmpty)) return value;
      this.error(at, "must be some text" + (allowEmpty ? "" : " (not empty)") + `, not ${describe(value)}.` + quoteHint(value));
      return null;
    }
    ident(value, at) {
      if (isInt(value) && value >= 0) value = String(value);
      if (typeof value === "string" && ID_RE.test(value)) return value;
      const fixed = typeof value === "string" ? pyStrip(value).toLowerCase().replace(/[\s_]+/gu, "-") : "";
      this.error(at, "must be an id: lower-case letters and digits, words joined by single hyphens (like " +
        `'otters' or 'ann-b'), not ${describe(value)}.` + (ID_RE.test(fixed) ? ` Did you mean ${strRepr(fixed)}?` : ""));
      return null;
    }
    boolean(value, at) {
      if (typeof value === "boolean") return value;
      this.error(at, `must be true or false, not ${describe(value)}.`);
      return null;
    }
    choice(value, at, options) {
      if ((typeof value === "string" || isInt(value)) && options.some((o) => pyEq(o, value))) return value;
      const hint = typeof value === "string" ? suggest(value, options.map(pyStr)) : null;
      this.error(at, `${describe(value)} is not allowed.` + (hint ? ` Did you mean ${strRepr(hint)}?` : "") +
        ` Use one of: ${oneOf(options)}.`);
      return null;
    }
    sequence(value, at) {
      if (isList(value)) return value;
      this.error(at, `must be a list (one '- item' per line), not ${describe(value)}.`);
      return null;
    }
  }

  // ------------------------------------------------------------------ "First L." (scripts/core/fmt.py)

  const PLACEHOLDER = "[placeholder]";
  function isFirstLast(name) {
    if (name === PLACEHOLDER) return true;
    if (typeof name !== "string" || !name.includes(" ")) return false;
    const cut = name.lastIndexOf(" ");
    const first = name.slice(0, cut);
    const last = Array.from(name.slice(cut + 1));
    return Boolean(pyStrip(first)) && Array.from(first).every((c) => /\p{L}/u.test(c) || " '’-.".includes(c)) &&
      last.length === 2 && /\p{Lu}/u.test(last[0]) && last[1] === ".";
  }

  // ------------------------------------------------------------------ the envelope (scripts/core/envelope.py)

  const ENVELOPE_KEYS = ["game_id", "status", "home", "away", "checked_by", "scorekeeper", "notes", "review", "photo",
    "forfeit", "sheet"];
  const REQUIRED = { games: ["game_id", "status", "home", "away", "checked_by"], drafts: ["game_id", "status", "home", "away"] };
  const PHOTO_SUFFIXES = [".jpg", ".jpeg", ".png", ".pdf"];

  function rowOf(rows, id) {
    if (!rows) return null;
    if (isMap(rows)) return rows.has(id) ? rows.get(id) : null;
    if (isList(rows)) return rows.find((r) => r.game_id === id) || null;
    return Object.prototype.hasOwnProperty.call(rows, id) ? rows[id] : null;
  }
  function rowIds(rows) {
    if (!rows) return [];
    if (isMap(rows)) return [...rows.keys()];
    if (isList(rows)) return rows.map((r) => r.game_id);
    return Object.keys(rows);
  }
  function cancelled(row) { return row.cancelled === true || row.status === "cancelled"; }

  /** PurePosixPath(text): its parts and its as_posix(). */
  function posixPath(text) {
    const absolute = text.startsWith("/");
    const parts = text.split("/").filter((p) => p !== "" && p !== ".");
    const lead = absolute ? (text.startsWith("//") && !text.startsWith("///") ? "//" : "/") : "";
    return { absolute, parts, posix: lead + parts.join("/") || (absolute ? lead : ".") };
  }

  /**
   * check_envelope: everything in a game file but its sheet. `raw` is the parsed file (Maps). Options: stem (the
   * file name without .yml), folder ("games" or "drafts"), rows (schedule rows by game id: a Map, an object or a
   * list of {game_id, home, away, type, cancelled or status, teams_known}), rejected (game ids), photoExists
   * (path => bool; leave it out on the page). Returns {envelope, problems}; problems have no file.
   */
  function checkEnvelope(raw, opts) {
    const { stem, folder = "games", rows = null, rejected = [], photoExists = null } = opts || {};
    if (!(folder in REQUIRED)) throw new Error(`folder must be games or drafts, not ${folder}`);
    const c = new Checker("");
    const env = { readable: false, row: null, checked_by: null, scorekeeper: null, notes: [], photo: null,
      forfeit: null, sheet: null };
    if (raw === null || raw === undefined) {
      c.error("", "This file is empty. A game file starts with game_id, status, home, away and checked_by.");
      return { envelope: env, problems: c.problems };
    }
    if (c.mapping(raw, "", { allowed: ENVELOPE_KEYS, required: REQUIRED[folder] }) === null) {
      return { envelope: env, problems: c.problems };
    }
    env.readable = true;
    const has = (k) => raw.has(k);
    // game_id against the file name and the schedule
    const gid = has("game_id") ? c.ident(raw.get("game_id"), "game_id") : null;
    if (gid !== null && gid !== stem) {
      c.error("game_id", `${strRepr(gid)} does not match the file name ${stem}.yml. Name the file after the game_id.`);
    }
    const row = rowOf(rows, stem);
    const rejectedHas = (id) => (rejected instanceof Set ? rejected.has(id) : Array.from(rejected || []).includes(id));
    if (row === null && rejectedHas(stem)) {
      c.error("game_id", `${strRepr(stem)} is on a row of schedule.csv that has a problem (see schedule.csv). Fix that ` +
        "row; this file is checked again once it is.");
    } else if (row === null && gid !== null) {
      const hint = suggest(stem, rowIds(rows));
      c.error("game_id", `${strRepr(stem)} is not a game in schedule.csv.` + (hint ? ` Did you mean ${strRepr(hint)}?` : "") +
        " Add the game to the schedule first.");
    } else if (row !== null && cancelled(row)) {
      c.error("game_id", `${strRepr(row.game_id)} is marked cancelled in schedule.csv, so it cannot have a game file. ` +
        "Delete this file, or clear the cancelled status.");
    }
    env.row = row;
    // status against the folder
    if (has("status")) {
      const status = raw.get("status");
      if (folder === "games") {
        if (status === "draft") {
          c.error("status", "is 'draft', but the build reads only finished sheets. Move the file to drafts/, " +
            "or finish it and write 'status: final'.");
        } else c.choice(status, "status", ["final"]);
      } else if (status === "final") {
        c.error("status", "is 'final', but the file is in drafts/, which the build never reads. Move it to games/, " +
          "or write 'status: draft'.");
      } else c.choice(status, "status", ["draft"]);
    }
    // home and away against the schedule
    const sides = ["home", "away"].map((k) => (has(k) ? c.ident(raw.get(k), k) : null));
    if (row !== null && !sides.includes(null) && (row.home !== sides[0] || row.away !== sides[1])) {
      c.error("home", `${sides[0]}/${sides[1]} doesn't match schedule.csv (${row.home}/${row.away}). ` +
        "Fix the file, or the schedule row.");
    }
    const nameField = (key) => {
      if (!has(key)) return null;
      if (isFirstLast(raw.get(key))) return raw.get(key);
      c.error(key, `${pyRepr(raw.get(key))} should be 'First L.' (a first name and the last initial, never a full name).`);
      return null;
    };
    env.checked_by = nameField("checked_by");
    env.scorekeeper = nameField("scorekeeper");
    // notes
    const notes = has("notes") ? c.sequence(raw.get("notes"), "notes") || [] : [];
    notes.forEach((note, i) => {
      if (c.mapping(note, joinPath("notes", i), { required: ["text"] }) !== null && note.has("text")) {
        const text = c.text(note.get("text"), joinPath("notes", i, "text"));
        if (text) env.notes.push(text);
      }
    });
    // review: flags belong to drafts
    const items = has("review") ? c.sequence(raw.get("review"), "review") : null;
    (items || []).forEach((item, i) => {
      if (c.mapping(item, joinPath("review", i), { required: ["at", "note"] }) !== null) {
        for (const k of ["at", "note"]) if (item.has(k)) c.text(item.get(k), joinPath("review", i, k));
      }
    });
    if (items && items.length && folder === "games") {
      c.warning("review", "still has review notes. They belong to drafts; clear them once the sheet is checked.");
    }
    // the photo
    if (has("photo")) {
      const text = c.text(raw.get("photo"), "photo");
      if (text !== null) {
        const path = posixPath(text);
        if (path.absolute || path.parts.includes("..") || text.startsWith("/")) {
          c.error("photo", `${strRepr(text)} must be a path inside the season folder, like sheets/${stem}.jpg (no leading '/').`);
        } else if (photoExists === null) {
          env.photo = path.posix;
        } else if (!photoExists(path.posix)) {
          c.warning("photo", `${strRepr(text)} is not in the season folder. Add the photo there, or remove the 'photo:' line.`);
        } else env.photo = path.posix;
      }
    } else if (photoExists !== null) {
      const found = PHOTO_SUFFIXES.find((suffix) => photoExists(`sheets/${stem}${suffix}`));
      env.photo = found ? `sheets/${stem}${found}` : null;
    }
    // a forfeit, then the sheet
    if (has("forfeit")) {
      const team = c.ident(raw.get("forfeit"), "forfeit");
      if (team !== null && row !== null && team !== row.home && team !== row.away) {
        c.error("forfeit", `${strRepr(team)} is not one of the two teams in this game (${row.home}, ${row.away}). ` +
          "Write the id of the team that forfeited.");
      } else env.forfeit = team;
      if (has("sheet")) {
        c.error("sheet", "must not be here: a forfeited game has no sheet. Remove the 'sheet:' block, or the 'forfeit:' line.");
      }
    } else if (!has("sheet")) {
      c.add(folder === "games" ? "error" : "warning", "sheet",
        "is required. Add the 'sheet:' block with the scores, or 'forfeit: <team id>' for a forfeit.");
    } else {
      env.sheet = c.mapping(raw.get("sheet"), "sheet", { anyKeys: true });
    }
    return { envelope: env, problems: c.problems };
  }

  // ------------------------------------------------------------------ the standings' check (scripts/core/standings.py)

  /** score_problems: both Final boxes hold a whole number; a playoff game is never tied; a regular-season game is
      tied only when the league allows ties. At most one error, at the home side's Final box. */
  function scoreProblems(score, gameType, ties) {
    const finalAt = score.final_at || {};
    const at = finalAt.home || Object.values(finalAt)[0] || "";
    const home = (score.final || {}).home;
    const away = (score.final || {}).away;
    if (!isInt(home) || !isInt(away)) {
      return [problem("error", at, "This game has no final score for both sides; fill in the Final boxes.")];
    }
    if (home === away) {
      if (gameType === "playoff") {
        return [problem("error", at, `A playoff game cannot end tied (${home}-${away}); ` +
          "check the Final boxes and the overtime boxes.")];
      }
      if (!ties) {
        return [problem("error", at, "This league does not allow tied games, but this one ended " +
          `${home}-${away}; check the Final boxes and the overtime boxes.`)];
      }
    }
    return [];
  }

  // ------------------------------------------------------------------ the context a sport's rules receive

  function team(t) {
    return Object.freeze({ id: t.id, name: t.name, code: t.code, slot: t.slot === undefined ? 1 : t.slot,
      colour: t.colour === undefined ? null : t.colour });
  }
  function player(p) {
    const number = p.number === undefined ? null : p.number;
    return Object.freeze({ id: p.id, name: p.name, team: p.team === undefined ? null : p.team, number,
      sub: p.sub === undefined ? false : p.sub, position: p.position === undefined ? null : p.position,
      label: number !== null ? `#${number} ${p.name}` : p.name });
  }
  function byId(items, make) {
    const out = new Map();
    const list = isMap(items) ? [...items.values()] : isList(items) ? items : Object.values(items || {});
    for (const item of list) {
      const plain = isMap(item) ? toPlain(item) : item;
      out.set(plain.id, make(plain));
    }
    return out;
  }

  /**
   * Python's SportContext: {sport, options, teams, players, sides, game_type, folder}. `sport` (sport.yml) and
   * `options` are plain objects; `teams` and `players` are Maps by id of frozen records (a player has `label`,
   * "#7 Ann B."), so `ctx.players.has(pid)` is Python's `pid in ctx.players` (a number is never a player id).
   * Teams and players may be given as lists or Maps of plain objects (or of YAML Maps).
   */
  function context({ sport, options, teams, players, sides, game_type, folder }) {
    return Object.freeze({
      sport: isMap(sport) ? toPlain(sport) : sport,
      options: Object.freeze(isMap(options) ? toPlain(options) : { ...(options || {}) }),
      teams: byId(teams, team),
      players: byId(players, player),
      sides: Object.freeze(isMap(sides) ? toPlain(sides) : { ...sides }),
      game_type: game_type || "regular",
      folder: folder || "games",
    });
  }
  /** dataclasses.replace(ctx, ...): the same context with some fields changed. */
  function replace(ctx, changes) { return Object.freeze({ ...ctx, ...changes }); }
  /** The option defaults of a sport.yml (a plain object or a YAML Map). */
  function optionDefaults(sport) {
    const spec = isMap(sport) ? toPlain(sport) : sport;
    const out = {};
    for (const [key, opt] of Object.entries((spec && spec.options) || {})) out[key] = opt.default;
    return out;
  }

  /** May `read` be called? The sport's own readable(sheet, ctx, problems), else: no error. */
  function readable(rules, sheet, ctx, problems) {
    if (rules && typeof rules.readable === "function") {
      const answer = rules.readable(sheet, ctx, problems);
      if (typeof answer !== "boolean") throw new Error(`readable() must return true or false, not ${pyRepr(answer)}`);
      return answer;
    }
    return !hasErrors(problems);
  }

  /**
   * One game file, checked the way the build checks it (the loader, then the standings): the envelope, the sport's
   * check (paths gain `sheet.`), its read when readable says so, then the standings' check of the score. `season`
   * is {rows, rejected, sport, options, teams, players, ties}; `rules` the sport's rules.js. Returns
   * {problems, envelope, context, reading}; problems carry `file` when opts.file is given.
   */
  function checkFile(raw, { stem, folder = "games", season, rules, photoExists = null, file = "" }) {
    const { envelope, problems } = checkEnvelope(raw, { stem, folder, rows: season.rows, rejected: season.rejected || [],
      photoExists });
    const row = envelope.row;
    let ctx = null;
    let reading = null;
    if (row && row.teams_known !== false) {
      ctx = context({ sport: season.sport, options: season.options, teams: season.teams, players: season.players,
        sides: { home: row.home, away: row.away }, game_type: row.type || "regular", folder });
    }
    if (envelope.sheet !== null && ctx !== null) {
      const found = rules.check(envelope.sheet, ctx);
      problems.push(...withPrefix(found, "sheet"));
      if (readable(rules, envelope.sheet, ctx, found)) {
        reading = rules.read(envelope.sheet, ctx);
        problems.push(...scoreProblems(reading.score, ctx.game_type, season.ties !== false));
      }
    }
    return { problems: file ? withFile(problems, file) : problems, envelope, context: ctx, reading };
  }

  // ------------------------------------------------------------------ what read() returns (scripts/core/model.py)

  /** Score: final and periods per side, extra (overtime, extra ends...), decided_in, final_at (paths from the top of
      the file, "sheet.final.home"). The same keys as Python's dataclass, so a reading compares with expected.json. */
  function score({ final, periods, extra = {}, decided_in = "regulation", final_at = {} }) {
    return { final, periods, extra, decided_in, final_at };
  }
  /** Line: one player's counting stats in one game. */
  function line({ side, player, group = "player", counts = {} }) { return { side, player, group, counts }; }
  /** Reading: what read() returns. Plain objects and arrays only (no Map), numbers as numbers. */
  function reading({ score: s, lines = [], team_lines = {}, facts = {} }) { return { score: s, lines, team_lines, facts }; }

  // ------------------------------------------------------------------ dump: a game file as YAML text

  const DUMP_ENVELOPE = ["game_id", "status", "home", "away", "scorekeeper", "checked_by", "forfeit", "photo", "notes",
    "review"];
  // What any common YAML reader (1.1 or 1.2) might take for something other than text: these are written in quotes.
  const AMBIGUOUS = [
    /^(?:~|null|Null|NULL)$/,
    /^(?:y|Y|yes|Yes|YES|n|N|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF)$/,
    /^[-+]?(?:0b[01_]+|0o?[0-7_]+|0x[0-9a-fA-F_]+|[0-9][0-9_]*|[1-9][0-9_]*(?::[0-5]?[0-9])+)$/,
    /^[-+]?(?:[0-9][0-9_]*)?(?:\.[0-9_]*)?(?:[eE][-+]?[0-9]+)?$/,
    /^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*$/,
    /^[-+]?\.(?:inf|Inf|INF)$|^\.(?:nan|NaN|NAN)$/,
    /^[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}(?:(?:[Tt]|[ \t]+)[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]*)?(?:[ \t]*(?:Z|[-+][0-9]{1,2}(?::[0-9]{2})?))?)?$/,
    /^(?:<<|=)$/,
  ];
  const PLAIN_RE = /^[\p{L}\p{N}_(][\p{L}\p{N}\p{M} _.\-'’/()+&]*$/u;
  function textOut(s) {
    const plain = s !== "" && PLAIN_RE.test(s) && !/\s$/.test(s) && !AMBIGUOUS.some((re) => re.test(s));
    if (plain) return s;
    return JSON.stringify(s).replace(/[\u0085\u2028\u2029\ufeff]/g, (ch) => "\\u" + ch.charCodeAt(0).toString(16).padStart(4, "0"));
  }
  function scalarOut(v) {
    if (v === null || v === undefined) return "null";
    if (v === true) return "true";
    if (v === false) return "false";
    if (v instanceof PyFloat || (typeof v === "number" && !Number.isInteger(v))) {
      const x = v.valueOf();
      if (!Number.isFinite(x)) throw new Error(`a game file cannot hold the number ${floatRepr(x)}`);
      const text = floatRepr(x);
      return text.includes(".") ? text : text.replace("e", ".0e");
    }
    if (typeof v === "number") return String(v);
    return textOut(String(v));
  }
  const isScalar = (v) => !isMap(v) && !isList(v);
  const flatList = (v) => isList(v) && v.every(isScalar);
  /** One flow line: a block whose values are all single values or lists of single values, or such a list. */
  function flowable(v) {
    if (isList(v)) return v.every(isScalar);
    if (isMap(v)) return [...v.values()].every((x) => isScalar(x) || flatList(x));
    return true;
  }

  /** The key order and `omit` values a sheet.yml (resolved or not: only its sections' paths and boxes are read)
      gives each place in the file. */
  function orderTree(sheetSpec) {
    const node = () => ({ keys: [], children: new Map(), side: null, item: null, numeric: false, omit: undefined,
      style: null });
    const top = node();
    if (!sheetSpec) return top;
    top.keys = [...sheetSpec.blocks];
    const walk = (template, box, style) => {
      let n = top;
      for (const part of template.split(".")) {
        if (part === "{side}") {
          if (!n.keys.includes("{side}")) n.keys.push("{side}");     // where the sides go among named keys
          n = n.side || (n.side = node());
        }
        else if (part === "{row}" || part === "{n}" || part === "{number}") {
          if (part === "{number}") n.numeric = true;
          n = n.item || (n.item = node());
        } else {
          if (!n.keys.includes(part)) n.keys.push(part);
          if (!n.children.has(part)) n.children.set(part, node());
          n = n.children.get(part);
        }
      }
      if (box && "omit" in box) n.omit = box.omit;
      return n;
    };
    const PER_SIDE = ["record", "boxes", "rows", "running"];
    const withSide = (p, perSide) => (perSide && !p.split(".").includes("{side}") ? p + ".{side}" : p);
    for (const s of sheetSpec.sections) {
      const path = withSide(s.path, PER_SIDE.includes(s.kind) || (s.kind === "field" && s.sides === true));
      if (s.kind === "field") walk(path, s.box);
      else if (s.kind === "record") s.fields.forEach((f) => walk(path + "." + f.key, f));
      else if (s.kind === "boxes") walk(path + ".{n}", s.box);
      else if (s.kind === "rows" || s.kind === "log") {
        const word = s.kind === "rows" ? "{row}" : "{n}";
        s.columns.forEach((col) => {
          walk(path + "." + word + "." + col.key, col);
          if (col.input === "player" && col.write_in) walk(path + "." + word + "." + col.write_in);   // right after it
        });
        walk(path).style = s.style || "flow";
      } else if (s.kind === "running") {
        walk(path + ".{number}", s.value);
        if (s.markers) walk(withSide(s.markers.path, true) + ".{n}");
      }
    }
    return top;
  }

  function orderedEntries(map, n, sides) {
    const entries = [...map.entries()];
    if (!n) return entries;
    const rank = new Map();
    // the sides stand where the spec first named {side}: hockey's shootout is {first, home, away}
    const keys = n.side ? (n.keys.includes("{side}") ? n.keys : ["{side}", ...n.keys]).flatMap((k) => (k === "{side}" ? sides : [k]))
      : n.keys;
    keys.forEach((k, i) => rank.set(canonKey(k), i));
    const known = entries.filter(([k]) => rank.has(canonKey(k))).sort((a, b) => rank.get(canonKey(a[0])) - rank.get(canonKey(b[0])));
    let rest = entries.filter(([k]) => !rank.has(canonKey(k)));
    if (n.numeric) {
      const nums = rest.filter(([k]) => isInt(k)).sort((a, b) => a[0] - b[0]);
      rest = [...nums, ...rest.filter(([k]) => !isInt(k))];
    }
    return [...known, ...rest].filter(([k, v]) => {
      const child = n.children.get(pyStr(k)) || (n.side && sides.includes(pyStr(k)) ? n.side : null) ||
        (n.numeric || n.item ? n.item : null);
      return !(child && child.omit !== undefined && pyEq(v, child.omit));
    });
  }
  function childOf(n, key) {
    if (!n) return null;
    if (typeof key === "string" && n.children.has(key)) return n.children.get(key);
    if (n.side) return n.side;
    return n.item;
  }

  function flowOut(v, n, sides) {
    if (isList(v)) return "[" + v.map((x) => (isScalar(x) ? scalarOut(x) : flowOut(x, n && n.item, sides))).join(", ") + "]";
    if (isMap(v)) {
      return "{" + orderedEntries(v, n, sides).map(([k, x]) =>
        scalarOut(k) + ": " + (isScalar(x) ? scalarOut(x) : flowOut(x, childOf(n, k), sides))).join(", ") + "}";
    }
    return scalarOut(v);
  }

  function blockOut(v, n, sides, indent, lines) {
    const pad = " ".repeat(indent);
    if (isMap(v)) {
      for (const [k, x] of orderedEntries(v, n, sides)) {
        const child = childOf(n, k);
        const head = pad + scalarOut(k) + ":";
        if (isScalar(x)) lines.push(head + " " + scalarOut(x));
        else if ((isMap(x) && x.size === 0) || (isList(x) && x.length === 0)) lines.push(head + (isMap(x) ? " {}" : " []"));
        else if (child && child.style === "inline" && isList(x) && x.every(flowable)) lines.push(head + " " + flowOut(x, child, sides));
        else if (flowable(x) && !(child && child.side && isMap(x) && ![...x.values()].every(isScalar))) {
          lines.push(head + " " + flowOut(x, child, sides));          // a side per line once a side holds a list
        } else { lines.push(head); blockOut(x, child, sides, indent + 2, lines); }
      }
      return;
    }
    for (const x of v) {
      if (isScalar(x)) lines.push(pad + "- " + scalarOut(x));
      else if (flowable(x)) lines.push(pad + "- " + flowOut(x, n && n.item, sides));
      else {
        const sub = [];
        blockOut(x, n && n.item, sides, indent + 2, sub);
        sub[0] = pad + "- " + sub[0].slice(indent + 2);
        lines.push(...sub);
      }
    }
  }

  /**
   * A game file (a Map, as readYaml gives it) as YAML text: the envelope in the usual order (game_id, status, home,
   * away, scorekeeper, checked_by, forfeit, photo, notes, review), then `sheet:` with its blocks and boxes in the order
   * of the resolved sheet.yml (`opts.sheet`), sides in `opts.sides` order (league.json `sides_order`), the running
   * score by number, keys the spec does not know after the ones it does, and a box holding its `omit` value left out.
   * Each row, entry or run of boxes is one flow line; times, "00" and anything another reader could take for a
   * number, a date or true/false are in quotes. readYaml(dump(x)) gives x back.
   */
  function dump(file, opts) {
    const { sheet = null, sides = ["home", "away"] } = opts || {};
    if (isList(file)) {
      if (!file.length || flowable(file)) return flowOut(file, null, sides) + "\n";
      const lines = [];
      blockOut(file, null, sides, 0, lines);
      return lines.join("\n") + "\n";
    }
    if (!isMap(file)) return scalarOut(file) + "\n";
    const top = { keys: [...DUMP_ENVELOPE], children: new Map([["sheet", orderTree(sheet)]]), side: null, item: null,
      numeric: false, omit: undefined, style: null };
    const reordered = new Map();
    for (const k of DUMP_ENVELOPE) if (file.has(k)) reordered.set(k, file.get(k));
    for (const [k, v] of file) if (k !== "sheet" && !reordered.has(k)) reordered.set(k, v);
    if (file.has("sheet")) reordered.set("sheet", file.get("sheet"));
    const lines = [];
    const plainTop = { ...top, keys: [...reordered.keys()].map(pyStr) };
    blockOut(reordered, plainTop, sides, 0, lines);
    return lines.join("\n") + "\n";
  }

  return {
    // values
    PyFloat, isFloat, isInt, isNumber, isMap, isList, isText, pyEq, pyBool, mapHas, mapGet, pyRepr, pyStr, floatRepr,
    // YAML
    readYaml, parseYaml, toPlain, fromPlain, dump, YamlProblem,
    // problems
    problem, joinPath, withPrefix, withFile, hasErrors, sortProblems, formatProblem, suggest, Checker, describe,
    isFirstLast, PLACEHOLDER,
    // the core's checks
    checkEnvelope, scoreProblems, checkFile, ENVELOPE_KEYS,
    // the sport interface
    context, replace, optionDefaults, readable, score, line, reading,
  };
});
