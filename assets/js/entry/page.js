/* The score sheet entry page (/enter/; docs/stage-7-spec.md, section 4): draws a sport's sheet from its resolved
   sheet spec (enter/data/sheet.json), edits the game file itself (the page's model IS the file, as core.readYaml
   gives it), checks it on every change with the core and the sport's rules.js, shows each problem on its box,
   keeps unsaved work on this device, and saves through github.com (a prefilled "new file" link) or Copy and
   Download. It never sends the game file anywhere itself; a pasted answer is read as data only.

   window.ST.entryParts are the builders of the design-system parts (the entry box, circles and tally boxes, the
   side switch, problem messages and the problem list, the bottom bar, the save panel, the match list):
   scripts/design_system/specimens_entry.py draws the same markup, and tests/test_entry_page.py compares the two
   in Chromium. Needs core.js, sheet.js and import.js first. */
(function () {
  "use strict";
  const ST = window.ST;
  const C = ST.core;
  const SH = ST.sheet;
  const IM = ST.importer;
  const { isMap, isList, pyStr } = C;

  // ------------------------------------------------------------------ small DOM helpers

  function h(tag, attrs, ...kids) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v === null || v === undefined || v === false) continue;
      if (k === "text") node.textContent = v;
      else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : String(v));
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      node.appendChild(typeof kid === "string" ? document.createTextNode(kid) : kid);
    }
    return node;
  }
  const $ = (sel, el) => (el || document).querySelector(sel);
  const $all = (sel, el) => Array.from((el || document).querySelectorAll(sel));
  const svg = (markup) => {
    const t = document.createElement("template");
    t.innerHTML = markup;                              // only the fixed icons below, never pasted text
    return t.content.firstChild;
  };

  const ICONS = {
    error: '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">' +
      '<circle cx="8" cy="8" r="7" fill="currentColor"></circle><path d="M8 4v5M8 11.5v.5" stroke="var(--st-surface)" ' +
      'stroke-width="2" stroke-linecap="round"></path></svg>',
    warning: '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">' +
      '<path d="M8 1.5 15 14H1z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"></path>' +
      '<path d="M8 6v4M8 12v.3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"></path></svg>',
    flag: '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">' +
      '<path d="M3 15V2M3 2.5h9l-2 3 2 3H3" fill="none" stroke="currentColor" stroke-width="1.8" ' +
      'stroke-linejoin="round" stroke-linecap="round"></path></svg>',
  };
  const KIND_WORD = { error: "Error:", warning: "Check:", flag: "Flagged:" };

  // ------------------------------------------------------------------ the design-system parts

  /** Problem messages under a box: <ul class="st-entry-msgs" id> with one item per message. */
  function msgList(id, messages) {
    return h("ul", { class: "st-entry-msgs", id },
      messages.map((m) => msgItem(m)));
  }
  function msgItem(m) {
    return h("li", { class: `st-entry-msg st-entry-msg--${m.level}` }, svg(ICONS[m.level]),
      h("span", { class: "st-entry-msg__kind", text: KIND_WORD[m.level] }), " " + m.text);
  }

  /** The flag mark on a flagged box. */
  function flagMark(note) {
    return h("span", { class: "st-entry-flag" }, svg(ICONS.flag),
      h("span", { class: "st-visually-hidden", text: `Flagged: ${note}` }));
  }

  /** Put a box's state on it: error or warning outline and messages, the flag mark, aria-invalid and the
      message tied to the control. `messages` [{level, text}], `flag` a note or null. */
  function decorate(wrap, control, messages, flag) {
    wrap.classList.remove("is-error", "is-warning", "is-flagged");
    $all(":scope > .st-entry-msgs, :scope > .st-entry-flag", wrap).forEach((n) => n.remove());
    control.removeAttribute("aria-invalid");
    control.removeAttribute("aria-describedby");
    const worst = messages.some((m) => m.level === "error") ? "error" : messages.length ? "warning" : null;
    if (worst) wrap.classList.add(`is-${worst}`);
    if (flag !== null && flag !== undefined) {
      wrap.classList.add("is-flagged");
      wrap.appendChild(flagMark(flag));
    }
    if (messages.length) {
      const id = (control.id || wrap.getAttribute("data-at").replace(/\W/g, "-")) + "-msg";
      if (worst === "error") control.setAttribute("aria-invalid", "true");
      control.setAttribute("aria-describedby", id);
      wrap.appendChild(msgList(id, messages));
    }
  }

  /** The entry box: a control (input, select, buttons) with its label, state, flag and messages. */
  function box({ at, id, label, cell, control, messages, flag, disabled, extra }) {
    const cls = ["st-entry-box"];
    if (cell) cls.push("st-entry-box--cell");
    if (extra) cls.push(extra);
    if (disabled) cls.push("is-disabled");
    const wrap = h("div", { class: cls.join(" "), "data-at": at },
      !cell && label ? h("label", { class: "st-entry-box__label", for: id, text: label }) : null, control);
    decorate(wrap, control, messages || [], flag === undefined ? null : flag);
    return wrap;
  }

  /** A text box: numbers get the number keyboard; size is the characters it holds. */
  function input({ id, value, size, numeric, label, max, disabled }) {
    const el = h("input", { class: "st-entry-box__input", id, type: "text", inputmode: numeric ? "numeric" : null,
      autocomplete: "off", spellcheck: numeric ? null : "false", enterkeyhint: "next", "aria-label": label || null,
      maxlength: max || null, disabled: disabled || null });
    el.style.setProperty("--st-entry-size", String(size || 3));
    el.setAttribute("value", value || "");
    return el;
  }

  /** A number box with words beside it (`words:` in sheet.yml): the input, then one button per word, pressed while
      the box holds that word (hockey's penalty "Bench": a phone's number keyboard cannot type it). */
  function inputWords({ input: field, id, label, words, value }) {
    return h("div", { class: "st-entry-choice st-entry-words", role: "group", "aria-label": label, id: id + "-words" },
      field, words.map((w) => h("button", { class: "st-entry-choice__opt", type: "button", "data-word": w.value,
        "aria-pressed": String(value === w.value), text: w.label })));
  }

  /** Circles (`marks`): one button per circle; each tap cycles empty, then each symbol. */
  function marks({ label, symbols, count, value }) {
    const order = Object.keys(symbols);
    return h("div", { class: "st-entry-marks", role: "group", "aria-label": label },
      Array.from({ length: count }, (_, i) => {
        const ch = i < value.length ? value[i] : "";
        const word = ch ? symbols[ch] || ch : "empty";
        return h("button", { class: "st-entry-mark" + (ch ? ` is-${order.indexOf(ch) === 0 ? "on" : "off"}` : ""),
          type: "button", "data-i": i, "aria-label": `${i + 1}: ${word}`, text: ch });
      }));
  }

  /** How many circles of a `marks` box to draw: the filled ones and the rest of their row of five, plus one empty
      row while there is room (at least five), never more than the spec's count. Twenty circles at 44 px would make
      every roster row four circles tall; the paper's other circles appear as the volunteer fills them. */
  const MARKS_ROW = 5;
  const marksShown = (count, value) => Math.min(count, Math.max(MARKS_ROW,
    Math.ceil((value.length + 1) / MARKS_ROW) * MARKS_ROW));

  /** Tally boxes: N buttons; the count is how many are slashed. */
  function tally({ label, count, value }) {
    return h("div", { class: "st-entry-tally", role: "group", "aria-label": label },
      Array.from({ length: count }, (_, i) => h("button", { class: "st-entry-tick" + (i < value ? " is-on" : ""),
        type: "button", "data-i": i, "aria-pressed": String(i < value), "aria-label": `${i + 1} of ${count}` })));
  }

  /** The side switch: the two team names in sides order, each with its number of problems. */
  function sideSwitch({ label, sides }) {
    return h("div", { class: "st-entry-switch", role: "group", "aria-label": label },
      sides.map((s) => h("button", { class: "st-entry-switch__side", type: "button", "data-side": s.side,
        "aria-pressed": String(!!s.pressed) }, s.name, countChip(s.count, s.level))));
  }
  function countChip(count, level) {
    if (!count) return null;
    return h("span", { class: `st-entry-count st-entry-count--${level || "error"}` }, String(count),
      h("span", { class: "st-visually-hidden", text: count === 1 ? " problem" : " problems" }));
  }

  /** The problem list: every problem as a link to its box. items [{href, level, where, text, go}]. */
  function problemList({ title, items, id }) {
    return h("div", { class: "st-entry-problems", id: id || null },
      h("h2", { class: "st-entry-problems__title", text: title }),
      h("ul", { class: "st-entry-problems__list" }, items.map((it) =>
        h("li", { class: `st-entry-problems__item st-entry-problems__item--${it.level}` },
          h("a", { class: "st-entry-problems__link", href: it.href, "data-go": it.go || null }, svg(ICONS[it.level]),
            h("span", { class: "st-entry-msg__kind", text: KIND_WORD[it.level] }), " ",
            it.where ? h("span", { class: "st-entry-problems__where", text: it.where }) : null,
            it.where ? " " : null, it.text)))));
  }

  /** The bar fixed at the bottom: the box in focus and its problem, Flag, the counts and Save. */
  function bar({ where, problem, errors, warnings, flags }) {
    return h("div", { class: "st-entry-bar", role: "region", "aria-label": "Checks and saving" },
      h("div", { class: "st-entry-bar__focus" },
        h("p", { class: "st-entry-bar__where", "data-bar-where": "", text: where }),
        h("p", { class: "st-entry-bar__problem", "data-bar-problem": "", text: problem })),
      h("div", { class: "st-entry-bar__actions" },
        h("button", { class: "st-button st-button--quiet st-entry-bar__flag", type: "button", "data-bar-flag": "" },
          svg(ICONS.flag), "Flag"),
        h("button", { class: "st-button st-button--quiet st-entry-bar__count", type: "button", "data-bar-count": "",
          text: countWords(errors, warnings, flags) }),
        h("button", { class: "st-button st-entry-bar__save", type: "button", "data-bar-save": "", text: "Save" })));
  }
  function countWords(errors, warnings, flags) {
    const out = [`${errors} ${errors === 1 ? "error" : "errors"}`, `${warnings} ${warnings === 1 ? "warning" : "warnings"}`];
    if (flags) out.push(`${flags} ${flags === 1 ? "flag" : "flags"}`);
    return out.join(" · ");
  }

  /** The save panel: the file's path, numbered steps, the buttons, a note and the file itself. */
  function savePanel({ path, steps, buttons, text }) {
    return h("div", { class: "st-entry-save" },
      h("p", { class: "st-entry-save__path" }, h("code", { text: path })),
      h("ol", { class: "st-entry-save__steps" }, steps.map((s) => h("li", null, ...s))),
      h("div", { class: "st-entry-save__buttons" }, buttons),
      h("p", { class: "st-entry-save__note", role: "status", "data-save-note": "" }),
      h("details", { class: "st-entry-save__file" }, h("summary", { text: "Show the file" }), h("pre", { text })));
  }

  const MATCH_WORD = { matched: "Matched", confirmed: "Confirmed", check: "Check", unmatched: "Not matched" };
  const MATCH_ICON = { matched: null, confirmed: null, check: "warning", unmatched: "flag" };
  /** The match list after a paste: what the sheet said, the player chosen (a list to change it), the result. */
  function matchList({ caption, rows }) {
    return h("div", { class: "st-table-wrap", role: "region", "aria-label": caption, tabindex: "0" },
      h("table", { class: "st-table st-entry-match" },
        h("caption", { class: "st-visually-hidden", text: caption }),
        h("thead", null, h("tr", null, ["On the sheet", "Player", "Match"].map((t) =>
          h("th", { scope: "col", class: t === "Match" ? null : "is-left", text: t })))),
        h("tbody", null, rows.map((r) => h("tr", { class: `is-${r.status}` },
          h("td", { class: "is-left", text: r.written }),
          h("td", { class: "is-left" }, r.select),
          h("td", null, h("span", { class: `st-entry-tag st-entry-tag--${r.status}` },
            MATCH_ICON[r.status] ? svg(ICONS[MATCH_ICON[r.status]]) : null, MATCH_WORD[r.status])))))));
  }

  ST.entryParts = { h, msgList, flagMark, decorate, box, input, inputWords, marks, tally, sideSwitch, countChip, problemList, bar,
    savePanel, matchList, ICONS };

  // ------------------------------------------------------------------ the page's state

  const S = {
    base: "", season: null, resolved: null, sport: null, rules: null, pats: [], prompt: null,
    file: null, origin: null, side: null, controls: new Map(), places: new Map(), stash: null,
    draft: { problems: [], reading: null }, final: { problems: [] }, matches: null, timer: null, focus: null,
    files: { games: new Set(), drafts: new Map(), live: false }, lastCount: null, announceTimer: null, photoName: null,
  };

  const seasonCtx = () => ({ rows: S.season.schedule, rejected: [], sport: S.sport, options: S.season.options,
    teams: S.season.teams, players: S.season.players, ties: S.season.ties });
  const teamOf = (side) => (S.file && S.file.has(side) ? pyStr(S.file.get(side)) : null);
  const teamName = (id) => ((S.season.teams || []).find((t) => t.id === id) || { name: id || "?" }).name;
  const sideName = (side) => teamName(teamOf(side));
  const rowOf = (id) => S.season.schedule.find((r) => r.game_id === id) || null;
  const playerLabel = (p) => (p.number !== null && p.number !== undefined ? `#${p.number} ${p.name}` : p.name);
  const storeKey = (id) => `st-entry:${S.season.season.id}:${id}`;
  const seasonPath = (folder, id) => `${S.season.season.folder}/${folder}/${id}.yml`;
  const fileId = () => (S.file && S.file.has("game_id") ? pyStr(S.file.get("game_id")) : "");

  function status(text, error) {
    const el = $("[data-entry-status]");
    el.hidden = !text;
    el.textContent = text || "";
    el.classList.toggle("st-entry-status--error", !!error);
  }

  function getText(url) {
    return fetch(url, { cache: "no-cache" }).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`);
      return r.text();
    });
  }
  const getJSON = (url) => getText(url).then(JSON.parse);

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    }
    return fallbackCopy(text);
  }
  function fallbackCopy(text) {
    return new Promise((resolve, reject) => {
      const area = h("textarea", { class: "st-visually-hidden", readonly: "" });
      area.value = text;
      document.body.appendChild(area);
      area.select();
      const ok = document.execCommand && document.execCommand("copy");
      area.remove();
      if (ok) resolve(); else reject(new Error("copy"));
    });
  }

  // ------------------------------------------------------------------ unsaved work on this device

  const store = {
    get(id) {
      try { return JSON.parse(localStorage.getItem(storeKey(id)) || "null"); } catch (e) { return null; }
    },
    set(id, text, leftOut) {
      try { localStorage.setItem(storeKey(id), JSON.stringify({ saved: new Date().toISOString(), text, leftOut })); } catch (e) { /* full or off */ }
    },
    drop(id) { try { localStorage.removeItem(storeKey(id)); } catch (e) { /* off */ } },
    all() {
      const out = [];
      const prefix = storeKey("");
      try {
        for (let i = 0; i < localStorage.length; i++) {
          const k = localStorage.key(i);
          if (k && k.startsWith(prefix)) {
            const v = JSON.parse(localStorage.getItem(k) || "null");
            if (v && typeof v.text === "string") out.push({ id: k.slice(prefix.length), saved: v.saved, text: v.text, leftOut: v.leftOut });
          }
        }
      } catch (e) { /* storage off */ }
      return out.sort((a, b) => (a.saved < b.saved ? 1 : -1));
    },
  };
  const dumpFile = (file) => C.dump(file, { sheet: S.resolved, sides: S.season.sides_order });
  const when = (iso) => {
    try { return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }); } catch (e) { return iso; }
  };

  // ------------------------------------------------------------------ starting up

  function init() {
    const rootEl = $("[data-entry]");
    if (!rootEl) return;
    S.base = rootEl.getAttribute("data-base");
    status("Loading the score sheet…");             // said here, not in the page: with JavaScript off it never loads
    const data = S.base + "data/";
    Promise.all([getJSON(data + "season.json"), getJSON(data + "sport.json"),
      getJSON(data + "sheet.json").catch(() => null)]).then(([season, sport, resolved]) => {
      S.season = season;
      S.sport = sport;
      if (!resolved) {
        status(`The entry page is not ready for ${season.sport.name} yet: this sport has no sheet spec (sheet.yml). ` +
          "Type the game file by hand for now (the sport's README says how).", true);
        return null;
      }
      S.resolved = resolved;
      S.pats = SH.patterns(resolved);
      return loadScript(data + "rules.js").then(() => {
        S.rules = (ST.sports || {})[season.sport.id];
        if (!S.rules) throw new Error("rules.js did not load");
        S.files.games = new Set(season.files.games);
        S.files.drafts = new Map(season.files.drafts.map((d) => [d.id, d.flags]));
        if (season.prompt) getText(data + "prompt.txt").then((t) => { S.prompt = t; showPrompt(); }, () => showPrompt());
        setUpStart();
        setUpWork();
        status("");
        listLiveFiles();
        const want = new URLSearchParams(location.search).get("game");
        if (want) openGame(want); else showStart();
      });
    }).catch((e) => {
      status("The entry page could not load its data (" + e.message + "). Reload the page to try again.", true);
      if (window.console) console.error(e);
    });
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const el = h("script", { src });
      el.onload = resolve;
      el.onerror = () => reject(new Error("could not load " + src));
      document.head.appendChild(el);
    });
  }

  /** The current list of games and drafts from GitHub (a public repository), so a draft saved a minute ago is
      there; otherwise the build's list ("as of the last build"). */
  function listLiveFiles() {
    const gh = S.season.github;
    const note = $("[data-files-note]");
    if (!gh || S.season.demo) { note.textContent = ""; return; }
    note.textContent = "As of the last build.";
    const api = `https://api.github.com/repos/${gh.repo}/contents/${S.season.season.folder}`;
    const ref = "?ref=" + encodeURIComponent(gh.branch);
    // The season folder first: GitHub answers 404 for a private (or misspelt) repository as for a missing folder,
    // so only a folder the season folder lists may count as empty; a 404 there means "GitHub did not answer".
    getJSON(api + ref).then((season) => {
      if (!Array.isArray(season)) throw new Error("not a folder");
      const has = (name) => season.some((f) => f.name === name && f.type === "dir");
      const list = (folder) => (has(folder) ? getJSON(`${api}/${folder}${ref}`) : Promise.resolve([]));
      return Promise.all([list("games"), list("drafts")]);
    }).then(([games, drafts]) => {
      const ids = (items) => items.filter((f) => /\.yml$/.test(f.name)).map((f) => f.name.slice(0, -4));
      S.files.games = new Set(ids(games));
      const before = S.files.drafts;
      S.files.drafts = new Map(ids(drafts).map((id) => [id, before.has(id) ? before.get(id) : null]));
      S.files.live = true;
      note.textContent = "Up to date with GitHub.";
      if (!$("[data-start]").hidden) renderStartLists();
    }).catch(() => { note.textContent = "As of the last build (GitHub did not answer)."; });
  }

  /** Can a file of games/ or drafts/ be opened here? From GitHub (a public repository with `github:` set; never in a
      demo), or from the build's own copy (enter/data/files/: every game file, and a demo's drafts). */
  const fromGithub = () => !!S.season.github && !S.season.demo;
  const hasCopy = (folder, id) => (S.season.files.copies || []).includes(folder) &&
    (folder === "games" ? S.season.files.games.includes(id) : S.season.files.drafts.some((d) => d.id === id));
  const canOpen = (folder, id) => fromGithub() || hasCopy(folder, id);

  /** The build's public copies leave out who kept and who checked a sheet (season.json `stripped`). The labels of
      those envelope boxes: */
  const LEFT_OUT = { scorekeeper: "Scorekeeper", checked_by: "Checked against the paper by" };
  /** The keys a game must be given again: left out of the copy it was opened from, and still empty. */
  const stillLeftOut = () => (S.origin.leftOut || []).filter((k) => !S.file.has(k));

  /** A game file as {text, leftOut}: from raw.githubusercontent.com (a public repository: the newest, whole), else the
      build's copy. */
  function fetchFile(folder, id) {
    const copy = () => getText(`${S.base}data/files/${folder}/${encodeURIComponent(id)}.yml`)
      .then((text) => ({ text, leftOut: (S.season.stripped || {})[`${folder}/${id}`] || [] }));
    if (!fromGithub()) return hasCopy(folder, id) ? copy() : Promise.reject(new Error("no copy on the site"));
    const gh = S.season.github;
    return getText(`https://raw.githubusercontent.com/${gh.repo}/${encodeURIComponent(gh.branch)}/` +
      `${S.season.season.folder}/${folder}/${id}.yml`).then((text) => ({ text, leftOut: [] }),
      (e) => (hasCopy(folder, id) ? copy() : Promise.reject(e)));
  }

  /** What to do with a draft or game the page cannot open itself (no `github:`, or not in the build's copies). */
  const downloadHint = (folder, id) => `Open the league's repository on github.com, download ${S.season.season.folder}/` +
    `${folder}/${id}.yml, and open it here with “Choose a file”.`;

  // ------------------------------------------------------------------ the start screen

  function showStart() {
    $("[data-start]").hidden = false;
    $("[data-work]").hidden = true;
    $("[data-bar-slot]").hidden = true;
    document.body.classList.remove("st-entry-working");
    renderStartLists();
  }

  /** The games the schedule list offers: played games with no file yet. In a demo ("try it"), where every played
      game has its file, every played game: it starts again from an empty sheet. */
  function playedWithoutFile() {
    const today = S.season.season.today;
    return S.season.schedule.filter((r) => r.date <= today && r.status !== "cancelled" && r.teams_known !== false &&
      (S.season.demo || (!S.files.games.has(r.game_id) && !S.files.drafts.has(r.game_id))))
      .sort((a, b) => (a.date === b.date ? (a.time < b.time ? 1 : -1) : a.date < b.date ? 1 : -1));
  }
  const gameTitle = (r) => (S.season.sides_order[0] === "away" ? `${teamName(r.away)} at ${teamName(r.home)}`
    : `${teamName(r.home)} vs ${teamName(r.away)}`);
  const gameText = (r) => `${r.date} · ${gameTitle(r)}`;

  function pickItem(title, sub, actions) {
    return h("li", { class: "st-entry-pick" },
      h("p", { class: "st-entry-pick__text" }, h("strong", { text: title }), h("span", { class: "st-entry-pick__sub", text: sub })),
      actions.length ? h("div", { class: "st-entry-pick__actions" }, actions) : null);
  }

  function renderStartLists() {
    const local = store.all();
    $("[data-local]").hidden = !local.length;
    const localList = $("[data-local-list]");
    localList.textContent = "";
    for (const item of local) {
      const row = rowOf(item.id);
      const done = S.files.games.has(item.id);
      localList.appendChild(pickItem(row ? gameTitle(row) : item.id, `${item.id} · last edited ${when(item.saved)}` +
        (done ? " · this game now has a file on the site: you can discard this copy" : ""), [
        h("button", { class: "st-button", type: "button", text: "Open", onclick: () => openLocal(item) }),
        h("button", { class: "st-button st-button--quiet", type: "button", text: "Discard",
          "aria-label": `Discard the unsaved work on ${item.id}`, onclick: () => { store.drop(item.id); renderStartLists(); } })]));
    }
    const drafts = [...S.files.drafts.entries()].filter(([id]) => !S.files.games.has(id)).sort();
    const draftList = $("[data-drafts]");
    draftList.textContent = "";
    $("[data-drafts-empty]").hidden = drafts.length > 0;
    for (const [id, flags] of drafts) {
      const row = rowOf(id);
      const open = canOpen("drafts", id);
      draftList.appendChild(pickItem(row ? gameTitle(row) : id, id + (flags === null || flags === undefined ? "" :
        ` · ${flags} ${flags === 1 ? "flag" : "flags"}`) + (open ? "" : ` · to open it: ${downloadHint("drafts", id)}`), open ? [
        h("button", { class: "st-button", type: "button", text: "Open", "aria-label": `Open the draft of ${id}`,
          onclick: () => openStored("drafts", id) })] : []));
    }
    const pick = $("[data-game-pick]");
    const games = playedWithoutFile();
    pick.textContent = "";
    pick.appendChild(h("option", { value: "", text: games.length ? "Choose a game…" : "No played game is waiting for a sheet" }));
    for (const r of games) pick.appendChild(h("option", { value: r.game_id, text: gameText(r) }));
    $("[data-game-open]").disabled = !games.length;
    $("[data-game-demo]").hidden = !S.season.demo;
    $("[data-game-note]").hidden = !!S.season.demo;
  }

  function showPrompt() {
    const box = $("[data-prompt]");
    if (box) box.hidden = !S.prompt;
    const slot = $("[data-prompt-link]");                // a link only once there is a prompt.txt
    if (slot && S.prompt && !slot.firstChild) slot.appendChild(h("a", { href: S.base + "data/prompt.txt", text: "See the prompt as text" }));
  }

  function setUpStart() {
    if (S.season.demo) $("[data-demo-note]").hidden = false;
    if (S.season.season.sample && !S.season.demo) {
      $("[data-sample-note]").hidden = false;
      $("[data-sample-folder]").textContent = S.season.season.folder + "/";
    }
    $("[data-game-open]").addEventListener("click", () => {
      const id = $("[data-game-pick]").value;
      if (id) openGame(id, { empty: S.season.demo });
    });
    $("[data-file]").addEventListener("change", (e) => {
      const f = e.target.files[0];
      e.target.value = "";
      if (f) f.text().then((t) => openText(t, f.name));
    });
    const drop = $("[data-drop]");
    drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("is-over"); });
    drop.addEventListener("dragleave", () => drop.classList.remove("is-over"));
    drop.addEventListener("drop", (e) => {
      e.preventDefault();
      drop.classList.remove("is-over");
      const f = e.dataTransfer && e.dataTransfer.files[0];
      if (f) f.text().then((t) => openText(t, f.name));
    });
    $("[data-paste-open]").addEventListener("click", () => openText($("[data-paste]").value, null));
    $("[data-prompt-copy]").addEventListener("click", () => {
      const note = $("[data-prompt-note]");
      copyText(S.prompt || "").then(() => { note.textContent = "Copied. Paste it into the chat with a photo of the sheet."; },
        () => { note.textContent = "Could not copy: open the prompt as text and copy it from there."; });
    });
  }

  function startMessage(text) {
    const el = $("[data-start-msg]");
    el.hidden = !text;
    el.textContent = text || "";
  }

  // ------------------------------------------------------------------ opening a game

  /** ?game=<id>, or a game chosen from the schedule: its draft or file if there is one, else an empty sheet.
      `empty`: an empty sheet whatever there is (a demo's schedule list: try typing a game that has its file). */
  function openGame(id, { empty = false } = {}) {
    const row = rowOf(id);
    if (!row) {
      showStart();
      startMessage(`${id} is not a game on this season's schedule. Add it to schedule.csv first; then it can be entered here.`);
      return;
    }
    if (empty) { open(SH.newFile(row), { folder: "new", label: "A new sheet" }); return; }
    for (const folder of ["games", "drafts"]) {
      if (!(folder === "games" ? S.files.games.has(id) : S.files.drafts.has(id))) continue;
      if (canOpen(folder, id)) { openStored(folder, id); return; }
      showStart();
      startMessage(`${id} already has ${folder === "games" ? "a game file" : "a draft"}, and this page cannot read it ` +
        `(the league has no github: in league.yml). ${downloadHint(folder, id)}`);
      return;
    }
    open(SH.newFile(row), { folder: "new", label: "A new sheet" });
  }

  function openStored(folder, id) {
    status(fromGithub() ? "Reading the file from GitHub…" : "Reading the file…");
    fetchFile(folder, id).then(({ text, leftOut }) => {
      status("");
      const { data, problems } = C.readYaml(text);
      if (problems.length || !isMap(data)) throw new Error(problems.length ? problems[0].message : "not a game file");
      open(data, { folder, label: folder === "drafts" ? "The draft" : "The game file", leftOut });
    }).catch((e) => {
      status("");
      showStart();
      startMessage(`Could not read ${folder}/${id}.yml${fromGithub() ? " from GitHub" : ""} (${e.message}). ` +
        downloadHint(folder, id));
    });
  }

  function folderOf(id) { return S.files.games.has(id) ? "games" : S.files.drafts.has(id) ? "drafts" : "new"; }

  function openLocal(item) {
    const { data, problems } = C.readYaml(item.text);
    if (problems.length || !isMap(data)) { startMessage("That unsaved copy can no longer be read."); return; }
    open(data, { folder: folderOf(item.id), label: "Your unsaved work", local: true, leftOut: item.leftOut });
  }

  /** A file chosen or dropped, or pasted text: a game file, or a chat answer (always a draft then). */
  function openText(text, fileName) {
    startMessage("");
    if (!String(text || "").trim()) { startMessage("Nothing was pasted."); return; }
    const { data, problems } = C.readYaml(IM.findYaml(text));
    const known = !problems.length && isMap(data) && data.has("game_id") && rowOf(pyStr(data.get("game_id"))) &&
      S.season.teams.some((t) => t.id === pyStr(data.get("home"))) && !/```/.test(text);
    if (fileName || known) {
      if (problems.length) { startMessage(problems[0].message); return; }
      if (!isMap(data)) { startMessage("That file is not a game file (no 'key: value' lines)."); return; }
      const id = data.has("game_id") ? pyStr(data.get("game_id")) : "";
      open(data, { folder: folderOf(id), label: fileName ? `The file ${fileName}` : "The pasted file" });
      return;
    }
    const answer = IM.readAnswer(text, S.season, S.resolved);
    if (answer.error) { startMessage(answer.error); return; }
    if (!answer.game) {
      ask("Which game is it?", "More than one game on the schedule fits these teams.",
        answer.candidates.map((r) => ({ label: gameText(r), value: r })), (row) => {
          if (row) finishAnswer(IM.pickGame(answer, row, S.season, S.resolved));
        });
      return;
    }
    finishAnswer(answer);
  }

  function finishAnswer(answer) {
    S.matches = answer.matches.length ? answer.matches : null;
    open(answer.file, { folder: folderOf(answer.game.game_id),
      label: "A pasted chat answer: a draft, check every flag against the photo", pasted: true });
  }

  function open(file, origin) {
    S.file = file;
    S.origin = origin;
    S.stash = null;
    S.focus = null;
    S.side = S.season.sides_order[0];             // the side listed first (slo-pitch: the visitors)
    if (!origin.pasted) S.matches = null;
    if (!S.file.has("status")) S.file.set("status", "draft");
    startMessage("");
    $("[data-start]").hidden = true;
    $("[data-work]").hidden = false;
    $("[data-bar-slot]").hidden = false;
    document.body.classList.add("st-entry-working");
    const id = fileId();
    const saved = id && !origin.local ? store.get(id) : null;
    const resume = $("[data-resume]");
    resume.hidden = true;
    if (saved && saved.text !== dumpFile(file)) {
      resume.hidden = false;
      $("[data-resume-text]").textContent = `This device has unsaved work on this game from ${when(saved.saved)}.`;
      $("[data-resume-use]").onclick = () => openLocal({ id, saved: saved.saved, text: saved.text, leftOut: saved.leftOut });
      $("[data-resume-drop]").onclick = () => { store.drop(id); resume.hidden = true; };
    }
    renderWork();
    window.scrollTo(0, 0);
  }

  // ------------------------------------------------------------------ the sheet

  function setUpWork() {
    $("[data-change-game]").addEventListener("click", () => { closePhoto(); showStart(); });
    $("[data-forfeit]").addEventListener("click", forfeit);
    const work = $("[data-work]");
    work.addEventListener("input", onInput);
    work.addEventListener("change", onChange);
    work.addEventListener("click", onClick);
    work.addEventListener("keydown", onKey);
    document.addEventListener("focusin", onFocus);
    setUpPhoto();
    const slot = $("[data-bar-slot]");
    slot.appendChild(bar({ where: "", problem: "", errors: 0, warnings: 0, flags: 0 }));
    $("[data-bar-flag]").addEventListener("click", addFlag);
    $("[data-bar-count]").addEventListener("click", nextProblem);
    $("[data-bar-save]").addEventListener("click", openSave);
    $("[data-ask-close]").addEventListener("click", () => $("[data-ask]").close());
    $("[data-save-close]").addEventListener("click", () => $("[data-save]").close());
  }

  function renderWork() {
    const id = fileId();
    const row = rowOf(id);
    $("[data-work-title]").textContent = row ? gameTitle(row) : id || "A game";
    $("[data-work-sub]").textContent = [row ? row.date : null, id, S.origin.label].filter(Boolean).join(" · ");
    $("[data-form]").textContent = `${S.resolved.form.code} · ${S.resolved.form.title}`;
    renderMatches();
    renderEnvelope();
    renderSheet();
    check(true);
  }

  function renderSheet() {
    const root = $("[data-sheet]");
    root.textContent = "";
    S.controls = new Map();
    S.places = new Map();
    const forfeitCard = $("[data-forfeit-card]");
    if (S.file.has("forfeit")) {
      forfeitCard.hidden = false;
      forfeitCard.textContent = "";
      forfeitCard.appendChild(h("p", null, h("strong", { text: `${teamName(pyStr(S.file.get("forfeit")))} forfeited this game.` }),
        " A forfeit has no sheet; the standings count it with the league's forfeit score."));
      forfeitCard.appendChild(h("button", { class: "st-button st-button--quiet", type: "button", text: "Undo the forfeit",
        "data-undo-forfeit": "" }));
      $("[data-forfeit]").hidden = true;
      return;
    }
    forfeitCard.hidden = true;
    $("[data-forfeit]").hidden = false;
    if (!S.file.has("sheet") || !isMap(S.file.get("sheet"))) S.file.set("sheet", new Map());
    for (const section of S.resolved.sections) root.appendChild(drawSection(section));
    showSide(S.side);
  }

  const sidesOrder = () => S.season.sides_order;
  function sectionPrefix(s) {
    const parts = s.path.split(".");
    const i = parts.indexOf("{side}");
    return "sheet." + (i >= 0 ? parts.slice(0, i) : parts).join(".");
  }
  const withSide = (template, side) => "sheet." + template.replace("{side}", side);
  const perSide = (s) => s.path.split(".").includes("{side}");
  const placeOf = (path, el) => { if (!S.places.has(path)) S.places.set(path, el); };

  function drawSection(s) {
    const card = h("section", { class: "st-card st-entry-section", "aria-labelledby": `sec-${s.id}`, "data-section": s.id },
      h("div", { class: "st-entry-section__head" },
        h("h2", { class: "st-entry-section__title", id: `sec-${s.id}`, text: s.label }),
        h("span", { class: "st-entry-section__count", "data-count": "" })),
      s.help ? h("p", { class: "st-note st-entry-section__help", text: s.help }) : null,
      h("ul", { class: "st-entry-msgs st-entry-section__msgs", "data-place-msgs": "", hidden: "" }));
    placeOf(sectionPrefix(s), card);
    if (!perSide(s)) {
      const body = h("div", { class: "st-entry-section__body" });
      card.appendChild(body);
      drawKind(s, body, null);
      return card;
    }
    card.appendChild(sideSwitch({ label: `${s.label}: team`, sides: sidesOrder().map((side) => ({ side,
      name: sideName(side), pressed: side === S.side })) }));
    for (const side of sidesOrder()) {
      const panel = h("div", { class: "st-entry-section__body st-entry-side", "data-side-panel": side,
        role: "group", "aria-label": `${sideName(side)}: ${s.label}` },
      h("ul", { class: "st-entry-msgs st-entry-section__msgs", "data-place-msgs": "", hidden: "" }));
      placeOf(withSide(s.path, side), panel);
      const parts = s.path.split(".");
      placeOf("sheet." + parts.slice(0, parts.indexOf("{side}") + 1).join(".").replace("{side}", side), panel);
      card.appendChild(panel);
      drawKind(s, panel, side);
    }
    return card;
  }

  function drawKind(s, into, side) {
    const path = side ? withSide(s.path, side) : "sheet." + s.path;
    const who = side ? sideName(side) + ", " : "";
    if (s.kind === "field") {
      into.appendChild(control(s.box, path, s.label, { aria: who + s.label, side }));
    } else if (s.kind === "record") {
      into.appendChild(h("div", { class: "st-entry-grid" },
        s.fields.map((f) => control(f, `${path}.${f.key}`, f.label, { aria: `${who}${s.label}, ${f.label}`, side }))));
    } else if (s.kind === "boxes") {
      const have = SH.getAt(S.file, path);
      const n = Math.max(s.count, s.more && isList(have) ? have.length : 0);
      const grid = h("div", { class: "st-entry-grid" });
      for (let i = 0; i < n; i++) {
        const lab = (s.labels && s.labels[i]) || `${s.short || s.label} ${i + 1}`;
        grid.appendChild(control(s.box, `${path}.${i}`, lab, { aria: `${who}${s.label}, ${i + 1}`, side }));
      }
      into.appendChild(grid);
      if (s.more) into.appendChild(h("button", { class: "st-button st-button--quiet st-entry-add", type: "button",
        "data-add-box": path, text: `Add a box (${s.label})` }));
    } else if (s.kind === "rows" || s.kind === "log") {
      drawTable(s, into, path, side);
    } else if (s.kind === "running") {
      drawRunning(s, into, path, side);
    }
  }

  function drawTable(s, into, path, side) {
    const have = SH.getAt(S.file, path);
    const n = isList(have) ? have.length : 0;
    const who = side ? sideName(side) + ", " : "";
    const caption = `${who}${s.label}`;
    const tbody = h("tbody");
    for (let i = 0; i < n; i++) {
      const rowPath = `${path}.${i}`;
      const tr = h("tr", { "data-row": rowPath });
      placeOf(rowPath, tr);
      for (const col of s.columns) {
        tr.appendChild(h("td", { class: "is-left" },
          control(col, `${rowPath}.${col.key}`, col.label, { cell: true, aria: `${who}row ${i + 1}, ${col.label}`, side })));
      }
      tr.appendChild(h("td", null, h("button", { class: "st-entry-remove", type: "button", "data-remove": rowPath,
        "aria-label": `Remove row ${i + 1}`, text: "✕" })));
      tbody.appendChild(tr);
    }
    const table = h("table", { class: "st-table st-entry-table" },
      h("caption", { class: "st-visually-hidden", text: caption }),
      h("thead", null, h("tr", null, s.columns.map((c) => h("th", { scope: "col", class: "is-left",
        title: c.short ? c.label : null, text: c.short || c.label })), h("th", { scope: "col" },
        h("span", { class: "st-visually-hidden", text: "Remove" })))),
      tbody);
    if (n) into.appendChild(h("div", { class: "st-table-wrap", role: "region", "aria-label": caption, tabindex: "0" }, table));
    else into.appendChild(h("p", { class: "st-note", text: "Nothing written here yet." }));
    if (n < s.count) {
      into.appendChild(h("button", { class: "st-button st-button--quiet st-entry-add", type: "button", "data-add-row": path,
        text: s.add || (s.kind === "log" ? "Add an entry" : "Add a row") }));
    }
  }

  const RUN_BLOCK = 50;
  function drawRunning(s, into, path, side) {
    const who = side ? sideName(side) + ", " : "";
    const have = SH.getAt(S.file, path);
    let highest = 0;
    if (isMap(have)) for (const k of have.keys()) if (Number(k) > highest) highest = Number(k);
    const markersPath = s.markers ? withSide(s.markers.path, side) : null;
    const lines = markersPath ? SH.getAt(S.file, markersPath) : null;
    const marked = new Map();
    if (isList(lines)) lines.forEach((v, i) => { if (typeof v === "number" && !marked.has(v)) marked.set(v, i); });
    const shown = Math.max(RUN_BLOCK, Math.ceil(highest / RUN_BLOCK) * RUN_BLOCK);
    for (let start = 1; start <= s.to; start += RUN_BLOCK) {
      const end = Math.min(s.to, start + RUN_BLOCK - 1);
      const block = h("div", { class: "st-entry-run", "data-run-block": `${path}:${start}` });
      block.hidden = start > shown;
      for (let n = start; n <= end; n++) {
        const c = control(s.value, `${path}.${n}`, String(n), { aria: `${who}running score, box ${n}`, side });
        c.classList.add("st-entry-box--run");
        if (marked.has(n)) {
          const lab = (s.markers.labels && s.markers.labels[marked.get(n)]) || `${s.markers.label} ${marked.get(n) + 1}`;
          c.classList.add("is-marked");
          c.appendChild(h("span", { class: "st-entry-run__marker", text: lab }));
        }
        block.appendChild(c);
      }
      into.appendChild(block);
      if (end < s.to) {
        const more = h("button", { class: "st-button st-button--quiet st-entry-add", type: "button",
          "data-run-more": `${path}:${end + 1}`, text: `Show ${end + 1}–${Math.min(s.to, end + RUN_BLOCK)}` });
        more.hidden = end + 1 <= shown || end + 1 > shown + 1;
        into.appendChild(more);
      }
    }
    if (s.markers) {
      const m = s.markers;
      into.appendChild(h("h3", { class: "st-label st-entry-section__sub", text: m.label }));
      into.appendChild(h("p", { class: "st-note", text: "The number of the box each line is drawn under." }));
      into.appendChild(h("div", { class: "st-entry-grid" }, Array.from({ length: m.count }, (_, i) => {
        const lab = (m.labels && m.labels[i]) || `${m.label} ${i + 1}`;
        return control({ input: "count", size: 3 }, `${markersPath}.${i}`, lab, { aria: `${who}${m.label}, ${lab}`, side });
      })));
    }
  }

  /** One box of the sheet: the control for its input, wrapped in the entry box. */
  function control(boxSpec, path, label, opts) {
    const o = opts || {};
    const id = "b-" + path.replace(/\W/g, "-");
    const value = SH.getAt(S.file, path);
    const input = boxSpec.input;
    const aria = o.aria || label;
    let ctl;
    if (["count", "int", "jersey", "time", "text"].includes(input)) {
      ctl = input_({ id, value: SH.showValue(value), size: boxSpec.size || (input === "text" ? 14 : 3),
        numeric: input !== "text", label: o.cell || aria !== label ? aria : null,
        max: input === "text" ? boxSpec.max : null });
      if (boxSpec.words) {
        ctl = inputWords({ input: ctl, id, label: aria, value: SH.showValue(value),
          words: Object.entries(boxSpec.words).map(([w, text]) => ({ value: w, label: text })) });
      }
    } else if (input === "tick") {
      ctl = h("input", { class: "st-entry-box__tick", id, type: "checkbox", "aria-label": aria });
      if (value === true) ctl.setAttribute("checked", "");
    } else if (input === "player") {
      ctl = playerSelect(id, boxSpec, path, value, aria, o);
    } else if (input === "side" || (input === "choice" && (boxSpec.values || []).length <= 4)) {
      const values = input === "side" ? sidesOrder() : boxSpec.values;
      ctl = h("div", { class: "st-entry-choice", role: "group", "aria-label": aria, id },
        values.map((v) => h("button", { class: "st-entry-choice__opt", type: "button",
          "data-value": pyStr(v), "aria-pressed": String(value !== undefined && value !== null && pyStr(value) === pyStr(v)),
          text: input === "side" ? sideName(v) : choiceLabel(boxSpec, v) })));
    } else if (input === "choice") {
      ctl = h("select", { class: "st-entry-box__input st-entry-box__select", id, "aria-label": aria },
        h("option", { value: "", text: "—" }), boxSpec.values.map((v) => h("option", { value: pyStr(v), text: choiceLabel(boxSpec, v) })));
      ctl.value = value === undefined || value === null ? "" : pyStr(value);
    } else if (input === "tally") {
      ctl = tally({ label: aria, count: boxSpec.count, value: Number.isInteger(value) ? value : 0 });
      ctl.id = id;
    } else if (input === "marks") {
      const v = typeof value === "string" ? value : "";
      ctl = marks({ label: aria, symbols: boxSpec.symbols, count: marksShown(boxSpec.count, v), value: v });
      ctl.id = id;
    } else if (input === "numbers") {
      const list = isList(value) ? value : [];
      ctl = h("div", { class: "st-entry-numbers", role: "group", "aria-label": aria, id },
        Array.from({ length: boxSpec.count }, (_, i) => {
          const el = input_({ id: `${id}-${i}`, value: SH.showValue(list[i]), size: 2, numeric: true, label: `${aria} ${i + 1}` });
          el.setAttribute("data-item", i);
          return el;
        }));
    } else {
      ctl = h("span", { id, text: SH.showValue(value) });
    }
    const wrap = box({ at: path, id, label: o.cell ? null : label, cell: o.cell, control: ctl,
      extra: `st-entry-box--${input}` });
    S.controls.set(path, { wrap, ctl, box: boxSpec, label: aria, side: o.side || null });
    return wrap;
  }
  const input_ = input;
  /** A choice's words for a value: its `labels:` in sheet.yml (hockey's shootout: Scored, Missed), else the value. */
  const choiceLabel = (boxSpec, v) => {
    const i = boxSpec.values.indexOf(v);
    return boxSpec.labels && i >= 0 && boxSpec.labels[i] !== undefined ? String(boxSpec.labels[i]) : pyStr(v);
  };

  function playerSelect(id, boxSpec, path, value, aria, o) {
    const rowPath = path.split(".").slice(0, -1).join(".");
    const row = SH.getAt(S.file, rowPath);
    let side = o.side;
    if (!side && isMap(row) && row.has("side")) side = pyStr(row.get("side"));
    const team = side ? teamOf(side) : null;
    const players = S.season.players;
    const own = players.filter((p) => (team ? p.team === team : true) && !p.sub);
    const subs = players.filter((p) => p.sub);
    const sel = h("select", { class: "st-entry-box__input st-entry-box__select", id, "aria-label": aria,
      "data-player": "" }, h("option", { value: "", text: "—" }),
    own.map((p) => h("option", { value: p.id, text: playerLabel(p) })),
    subs.length ? h("optgroup", { label: "Spares" }, subs.map((p) => h("option", { value: p.id, text: playerLabel(p) }))) : null,
    team ? h("optgroup", { label: "Other teams" }, players.filter((p) => !p.sub && p.team !== team)
      .map((p) => h("option", { value: p.id, text: `${playerLabel(p)} (${teamName(p.team)})` }))) : null,
    boxSpec.write_in ? h("option", { value: "__other", text: "Someone else…" }) : null);
    sel.style.setProperty("--st-entry-size", String(boxSpec.size || 10));
    const name = isMap(row) && row.has("name") ? pyStr(row.get("name")) : null;
    if (value !== undefined && value !== null && !players.some((p) => p.id === pyStr(value))) {
      sel.appendChild(h("option", { value: pyStr(value), text: `${pyStr(value)} (not in players.yml)` }));
    }
    sel.value = name !== null && boxSpec.write_in && (value === undefined || value === null) ? "__other"
      : value === undefined || value === null ? "" : pyStr(value);
    if (!boxSpec.write_in) return sel;
    const other = h("input", { class: "st-entry-box__input st-entry-box__other", type: "text", autocomplete: "off",
      "aria-label": `${aria}: the name as written (First L.)`, "data-write-in": rowPath + ".name", placeholder: "First L." });
    other.style.setProperty("--st-entry-size", "10");
    other.setAttribute("value", name || "");
    other.hidden = sel.value !== "__other";
    const wrap = h("div", { class: "st-entry-player" }, sel, other);
    wrap.id = id + "-player";
    return wrap;
  }

  // ------------------------------------------------------------------ editing

  function write(path, value) {
    if (value === undefined) SH.removeAt(S.file, path);
    else SH.setAt(S.file, S.pats, path, value);
  }

  function changed() {
    clearTimeout(S.timer);
    S.timer = setTimeout(() => check(false), 120);
  }

  function infoOf(el) {
    const wrap = el.closest(".st-entry-box");
    return wrap ? S.controls.get(wrap.getAttribute("data-at")) : null;
  }

  function onInput(e) {
    const t = e.target;
    if (t.matches("[data-env]")) {
      const key = t.getAttribute("data-env");
      if (t.value.trim()) S.file.set(key, t.value.trim()); else S.file.delete(key);
      changed();
      return;
    }
    if (t.matches("[data-write-in]")) {
      write(t.getAttribute("data-write-in"), t.value.trim() ? t.value.trim() : undefined);
      changed();
      return;
    }
    const info = infoOf(t);
    if (!info || t.tagName !== "INPUT" || t.type === "checkbox") return;
    const path = info.wrap.getAttribute("data-at");
    if (info.box.input === "numbers") {
      const items = $all("input", info.ctl).map((i) => SH.parseValue({ input: "jersey" }, i.value)).filter((v) => v !== undefined);
      write(path, items.length ? items : undefined);
    } else {
      write(path, SH.parseValue(info.box, t.value));
      if (info.box.words) $all("[data-word]", info.ctl).forEach((b) =>
        b.setAttribute("aria-pressed", String(b.getAttribute("data-word") === t.value.trim())));
    }
    changed();
  }

  function onChange(e) {
    const t = e.target;
    if (t.matches("[data-env], [data-write-in]")) return;
    const info = infoOf(t);
    if (!info) return;
    const path = info.wrap.getAttribute("data-at");
    if (t.type === "checkbox") {
      write(path, t.checked ? true : undefined);
    } else if (t.matches("[data-player]")) {
      const rowPath = path.split(".").slice(0, -1).join(".");
      const other = $(".st-entry-box__other", info.wrap);
      if (t.value === "__other") {
        write(path, undefined);
        if (other) { other.hidden = false; padTables(); other.focus(); if (other.value.trim()) write(rowPath + ".name", other.value.trim()); }
      } else {
        if (other) { other.hidden = true; padTables(); write(rowPath + ".name", undefined); }
        write(path, t.value || undefined);
      }
    } else if (t.tagName === "SELECT") {
      write(path, SH.parseValue(info.box, t.value));
    } else if (info.box.input === "time" && t.tagName === "INPUT") {
      const v = SH.parseValue(info.box, t.value);
      if (typeof v === "string") t.value = v;
      return;
    } else return;
    changed();
  }

  function onClick(e) {
    const t = e.target.closest("button");
    if (!t) {
      const go = e.target.closest("[data-go]");
      if (go) { e.preventDefault(); goTo(go.getAttribute("data-go")); }
      return;
    }
    if (t.hasAttribute("data-undo-forfeit")) { undoForfeit(); return; }
    const sideBtn = t.closest(".st-entry-switch__side");
    if (sideBtn) { showSide(sideBtn.getAttribute("data-side")); return; }
    if (t.hasAttribute("data-add-row")) {
      const path = t.getAttribute("data-add-row");
      const have = SH.getAt(S.file, path);
      const n = isList(have) ? have.length : 0;
      SH.setAt(S.file, S.pats, `${path}.${n}`, new Map());
      rerender(() => focusFirst(`${path}.${n}`));
      return;
    }
    if (t.hasAttribute("data-add-box")) {
      const path = t.getAttribute("data-add-box");
      const have = SH.getAt(S.file, path);
      SH.setAt(S.file, S.pats, `${path}.${isList(have) ? have.length : 0}`, null);
      rerender();
      return;
    }
    if (t.hasAttribute("data-remove")) {
      const rowPath = t.getAttribute("data-remove");
      const parts = rowPath.split(".");
      const listPath = parts.slice(0, -1).join(".");
      const list = SH.getAt(S.file, listPath);
      if (isList(list)) list.splice(Number(parts[parts.length - 1]), 1);
      if (isList(list) && !list.length) SH.removeAt(S.file, listPath);
      rerender();
      return;
    }
    if (t.hasAttribute("data-run-more")) {
      const [path, start] = t.getAttribute("data-run-more").split(":");
      const block = $(`[data-run-block="${path}:${start}"]`);
      if (block) block.hidden = false;
      t.hidden = true;
      const next = $(`[data-run-more="${path}:${Number(start) + RUN_BLOCK}"]`);
      if (next) next.hidden = false;
      const first = block && $("input", block);
      if (first) first.focus();
      return;
    }
    const info = infoOf(t);
    if (!info) return;
    const path = info.wrap.getAttribute("data-at");
    const input = info.box.input;
    if (t.hasAttribute("data-word")) {                 // a word beside a number box: it goes in the box
      const word = t.getAttribute("data-word");
      const was = t.getAttribute("aria-pressed") === "true";
      write(path, was ? undefined : word);
      $("input", info.ctl).value = was ? "" : word;
      $all("[data-word]", info.ctl).forEach((b) => b.setAttribute("aria-pressed", String(!was && b === t)));
    } else if (t.classList.contains("st-entry-choice__opt")) {
      const values = input === "side" ? SH.SIDES : info.box.values;
      const v = values.find((x) => pyStr(x) === t.getAttribute("data-value"));
      const was = t.getAttribute("aria-pressed") === "true";
      write(path, was ? undefined : v);
      $all(".st-entry-choice__opt", info.ctl).forEach((b) => b.setAttribute("aria-pressed", String(!was && b === t)));
      if (input === "side") {                          // the row's player list follows its side
        const rowPath = path.split(".").slice(0, -1).join(".");
        const playerCtl = [...S.controls.entries()].find(([p, x]) => p.startsWith(rowPath + ".") && x.box.input === "player");
        if (playerCtl) { rerender(() => focusPath(path)); return; }
      }
    } else if (t.classList.contains("st-entry-tick")) {
      const i = Number(t.getAttribute("data-i"));
      const cur = SH.getAt(S.file, path);
      const n = Number.isInteger(cur) ? cur : 0;
      const next = n === i + 1 ? i : i + 1;
      write(path, next ? next : undefined);
      $all(".st-entry-tick", info.ctl).forEach((b, k) => {
        b.classList.toggle("is-on", k < next);
        b.setAttribute("aria-pressed", String(k < next));
      });
    } else if (t.classList.contains("st-entry-mark")) {
      const cur = SH.getAt(S.file, path);
      let s = typeof cur === "string" ? cur : "";
      const order = Object.keys(info.box.symbols);
      const i = Number(t.getAttribute("data-i"));
      if (i >= s.length) s += order[0];
      else {
        const k = order.indexOf(s[i]);
        s = k >= 0 && k < order.length - 1 ? s.slice(0, i) + order[k + 1] + s.slice(i + 1) : s.slice(0, i) + s.slice(i + 1);
      }
      write(path, s ? s : undefined);
      const fresh = marks({ label: info.label, symbols: info.box.symbols, count: marksShown(info.box.count, s), value: s });
      fresh.id = info.ctl.id;
      for (const a of ["aria-invalid", "aria-describedby"]) if (info.ctl.hasAttribute(a)) fresh.setAttribute(a, info.ctl.getAttribute(a));
      info.ctl.replaceWith(fresh);
      info.ctl = fresh;
      const again = $all(".st-entry-mark", fresh)[Math.min(i, Math.max(0, s.length - (i < s.length ? 0 : 1)))];
      if (again) again.focus();
    } else return;
    changed();
  }

  function onKey(e) {
    if (e.key !== "Enter" || e.target.tagName !== "INPUT" || e.target.closest("dialog")) return;
    e.preventDefault();
    const all = $all("input:not([type=file]), select", $("[data-work]")).filter((x) => x.offsetParent !== null && !x.disabled);
    const i = all.indexOf(e.target);
    if (i >= 0 && i < all.length - 1) all[i + 1].focus();
  }

  function rerender(then) {
    const y = window.scrollY;
    renderSheet();
    check(false);                                  // an edit (a row added or removed): keep it on the device
    window.scrollTo(0, y);
    if (then) then();
  }

  function focusFirst(path) {
    const found = [...S.controls.entries()].find(([p]) => p.startsWith(path + "."));
    if (found) focusControl(found[1]);
  }

  function showSide(side) {
    S.side = side;
    $all("[data-side-panel]").forEach((p) => { p.hidden = p.getAttribute("data-side-panel") !== side; });
    $all(".st-entry-switch__side").forEach((b) => b.setAttribute("aria-pressed", String(b.getAttribute("data-side") === side)));
    padTables();
  }

  /** A box that gets the focus ("Next" on the keyboard, a problem's link) scrolls clear of a table's fixed first
      column instead of under it: each shown table's scroll padding is that column's width. */
  function padTables() {
    for (const wrap of $all("[data-sheet] .st-table-wrap")) {
      const first = $("tbody td", wrap);
      if (first && first.offsetWidth) wrap.style.scrollPaddingInlineStart = `${first.offsetWidth}px`;
    }
  }

  // ------------------------------------------------------------------ the envelope (who checked it)

  function renderEnvelope() {
    for (const input of $all("[data-env]")) {
      const key = input.getAttribute("data-env");
      input.value = S.file.has(key) ? pyStr(S.file.get(key)) : "";
    }
  }

  // ------------------------------------------------------------------ checking

  function runChecks() {
    const id = fileId();
    const draftFile = new Map(S.file);
    draftFile.set("status", "draft");
    const draft = C.checkFile(draftFile, { stem: id, folder: "drafts", season: seasonCtx(), rules: S.rules });
    const finalFile = new Map(S.file);
    finalFile.set("status", "final");
    finalFile.delete("review");
    const final = C.checkFile(finalFile, { stem: id, folder: "games", season: seasonCtx(), rules: S.rules });
    return { draft, final };
  }

  function check(immediate) {
    clearTimeout(S.timer);
    const { draft, final } = runChecks();
    S.draft = { problems: C.sortProblems(draft.problems), reading: draft.reading };
    S.final = { problems: final.problems.filter((p) => p.level === "error") };
    applyProblems();
    renderReading();
    updateBar();
    if (!immediate || S.origin.pasted || S.origin.local) {
      const id = fileId();
      if (id) store.set(id, dumpFile(S.file), S.origin.leftOut);
    }
    announce();
  }

  const flagsOf = () => (isList(S.file.get("review")) ? S.file.get("review") : [])
    .map((r, i) => ({ i, at: isMap(r) && r.has("at") ? pyStr(r.get("at")) : "", note: isMap(r) && r.has("note") ? pyStr(r.get("note")) : "" }));

  /** Where a path lands: the box's control, or an envelope box, or a drawn place (row, side, section). */
  function placeFor(at) {
    const loc = SH.locate(S.pats, at);
    if (loc.where === "box" && S.controls.has(loc.path)) return { loc, info: S.controls.get(loc.path) };
    if (loc.where === "envelope") {
      const input = $(`[data-env="${at.split(".")[0]}"]`);
      return { loc, input, env: input ? input.closest(".st-entry-box") : null };
    }
    if (loc.where === "box" || loc.where === "place") {
      const parts = loc.path.split(".");
      for (let n = parts.length; n > 1; n--) {
        const p = parts.slice(0, n).join(".");
        if (S.places.has(p)) return { loc, place: S.places.get(p) };
      }
    }
    return { loc };
  }

  function describeWhere(at) {
    const where = placeFor(at);
    if (where.info) return where.info.label;
    if (where.env) return $(".st-entry-box__label", where.env).textContent;
    if (where.place) {
      if (where.place.tagName === "TR") {
        const table = where.place.closest("table");
        const cap = table ? $("caption", table).textContent : "";
        return `${cap}, row ${Number(where.place.getAttribute("data-row").split(".").pop()) + 1}`;
      }
      return where.place.getAttribute("aria-label") || ($("h2", where.place) || { textContent: "" }).textContent;
    }
    if (where.loc.where === "sheet") return "The sheet";
    if (where.loc.where === "other" || where.loc.where === "envelope") return at;
    return "";
  }

  function tally_(map, key, level) {
    const c = map.get(key) || { n: 0, error: false };
    c.n += 1;
    c.error = c.error || level === "error";
    map.set(key, c);
  }

  /** A rule's message is written to follow its path ("players.home: is empty. Fill in ..."). Shown on its own, under a
      box or a section, it gets a subject: "This box is empty. ...", "Players is empty. ...". Other messages only get
      a capital letter. */
  const NEEDS_SUBJECT = /^(is|are|was|were|has|have|must|should|needs?|isn't|aren't|can't|cannot)\b/;
  function sentence(message, subject) {
    const text = String(message || "");
    if (NEEDS_SUBJECT.test(text)) return `${subject} ${text}`;
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  function applyProblems() {
    const byBox = new Map();
    const byPlace = new Map();
    const top = [];
    const other = [];
    const sideCount = new Map();
    const sectionCount = new Map();
    const flags = flagsOf();
    const flagByBox = new Map();
    for (const f of flags) {
      const where = placeFor(f.at);
      if (where.info) flagByBox.set(where.loc.path, f.note);
    }
    for (const p of S.draft.problems) {
      const where = placeFor(p.at);
      const msg = { level: p.level, text: sentence(p.message, where.info || where.env ? "This box" :
        where.place && where.place.tagName === "TR" ? "This row" : describeWhere(p.at) || "This section") };
      const href = where.info ? "#" + (where.info.ctl.id || where.info.wrap.id) : where.input ? "#" + where.input.id : "#entry-problems";
      const item = { level: p.level, text: p.message, where: describeWhere(p.at), href, go: p.at };
      let el = null;
      if (where.info) {
        byBox.set(where.loc.path, [...(byBox.get(where.loc.path) || []), msg]);
        el = where.info.wrap;
      } else if (where.env) {
        const key = "env:" + p.at.split(".")[0];
        byBox.set(key, [...(byBox.get(key) || []), msg]);
      } else if (where.place) {
        byPlace.set(where.place, [...(byPlace.get(where.place) || []), msg]);
        el = where.place;
      } else if (where.loc.where === "other" || where.loc.where === "envelope") {
        other.push({ ...item, where: p.at });
        continue;
      }
      top.push(item);
      if (el) {
        const panel = el.matches("[data-side-panel]") ? el : el.closest("[data-side-panel]");
        const section = el.closest("[data-section]");
        if (section) tally_(sectionCount, section, p.level);
        if (panel && section) tally_(sideCount, section.getAttribute("data-section") + ":" + panel.getAttribute("data-side-panel"), p.level);
      }
    }
    for (const [path, info] of S.controls) {
      decorate(info.wrap, info.ctl, byBox.get(path) || [], flagByBox.has(path) ? flagByBox.get(path) : null);
    }
    for (const input of $all("[data-env]")) {
      decorate(input.closest(".st-entry-box"), input, byBox.get("env:" + input.getAttribute("data-env")) || [], null);
    }
    $all("[data-place-msgs]").forEach((ul) => { ul.textContent = ""; ul.hidden = true; });
    $all("tr.is-error, tr.is-warning").forEach((tr) => tr.classList.remove("is-error", "is-warning"));
    for (const [place, msgs] of byPlace) {
      if (place.tagName === "TR") {
        place.classList.add(msgs.some((m) => m.level === "error") ? "is-error" : "is-warning");
        const first = $(".st-entry-box", place);
        if (first) {
          const info = S.controls.get(first.getAttribute("data-at"));
          if (info) decorate(info.wrap, info.ctl, [...(byBox.get(info.wrap.getAttribute("data-at")) || []), ...msgs],
            flagByBox.get(info.wrap.getAttribute("data-at")) ?? null);
        }
        continue;
      }
      const ul = $(":scope > [data-place-msgs]", place);
      if (!ul) continue;
      ul.hidden = false;
      for (const m of msgs) ul.appendChild(msgItem(m));
    }
    for (const section of $all(".st-entry-section[data-section]")) {
      const c = sectionCount.get(section);
      const slot = $("[data-count]", section);
      slot.textContent = "";
      if (c) slot.appendChild(countChip(c.n, c.error ? "error" : "warning"));
      for (const b of $all(".st-entry-switch__side", section)) {
        $all(".st-entry-count", b).forEach((x) => x.remove());
        const sc = sideCount.get(section.getAttribute("data-section") + ":" + b.getAttribute("data-side"));
        if (sc) b.appendChild(countChip(sc.n, sc.error ? "error" : "warning"));
      }
    }
    const listSlot = $("[data-problems]");
    listSlot.textContent = "";
    if (top.length) {
      listSlot.appendChild(problemList({ id: "entry-problems",
        title: `${top.length} ${top.length === 1 ? "thing" : "things"} to look at`, items: top }));
    }
    const otherSlot = $("[data-other]");
    otherSlot.textContent = "";
    if (other.length) otherSlot.appendChild(problemList({ title: "Other problems (not on a box of the sheet)", items: other }));
    renderFlags(flags);
  }

  function renderFlags(flags) {
    const slot = $("[data-flags]");
    slot.textContent = "";
    slot.hidden = !flags.length;
    if (!flags.length) return;
    slot.appendChild(h("h2", { class: "st-entry-problems__title", text: `${flags.length} ${flags.length === 1 ? "flag" : "flags"} to clear` }));
    slot.appendChild(h("p", { class: "st-note", text: "Check each flagged box against the paper or the photo, then clear the flag. A game cannot be saved as final while it has flags." }));
    slot.appendChild(h("ul", { class: "st-entry-flags" }, flags.map((f) => h("li", { class: "st-entry-flags__item" },
      svg(ICONS.flag),
      h("p", { class: "st-entry-flags__text" }, h("a", { href: "#", "data-go": f.at, text: describeWhere(f.at) || f.at }),
        " " + f.note),
      h("button", { class: "st-button st-button--quiet", type: "button", text: "Clear", "data-clear-flag": f.i,
        "aria-label": `Clear the flag on ${describeWhere(f.at) || f.at}`, onclick: () => clearFlag(f.i) })))));
  }

  function clearFlag(i) {
    const review = S.file.get("review");
    if (isList(review)) {
      review.splice(i, 1);
      if (!review.length) S.file.delete("review");
    }
    check(false);
  }

  function goTo(at) {
    const where = placeFor(at);
    if (where.info) { focusControl(where.info); return; }
    if (where.input) { where.input.focus(); return; }
    const el = where.place;
    if (el) {
      const panel = el.matches("[data-side-panel]") ? el : el.closest("[data-side-panel]");
      if (panel) showSide(panel.getAttribute("data-side-panel"));
      el.scrollIntoView({ block: "center" });
      const first = $("input, select, button", el);
      if (first) first.focus();
    }
  }

  function focusControl(info) {
    const panel = info.wrap.closest("[data-side-panel]");
    if (panel && panel.hidden) showSide(panel.getAttribute("data-side-panel"));
    const block = info.wrap.closest("[data-run-block]");
    if (block && block.hidden) block.hidden = false;
    const target = info.ctl.matches("input, select") ? info.ctl : $("input, select, button", info.ctl) || info.ctl;
    target.focus();
    info.wrap.scrollIntoView({ block: "center" });
  }

  function focusPath(path) { if (S.controls.has(path)) focusControl(S.controls.get(path)); }

  function nextProblem() {
    const boxes = $all(".st-entry-box.is-error, .st-entry-box.is-warning", $("[data-sheet]"));
    if (!boxes.length) {
      const list = $("#entry-problems");
      if (list) { list.scrollIntoView({ block: "start" }); const a = $("a", list); if (a) a.focus(); }
      return;
    }
    const current = S.focus ? boxes.findIndex((b) => b.getAttribute("data-at") === S.focus) : -1;
    const next = boxes[(current + 1) % boxes.length];
    const info = S.controls.get(next.getAttribute("data-at"));
    if (info) focusControl(info);
  }

  function onFocus(e) {
    const wrap = e.target.closest && e.target.closest(".st-entry-box");
    if (!wrap || !$("[data-work]").contains(wrap)) return;
    S.focus = wrap.getAttribute("data-at");
    updateBar();
  }

  function updateBar() {
    const errors = S.draft.problems.filter((p) => p.level === "error").length;
    const warnings = S.draft.problems.length - errors;
    $("[data-bar-count]").textContent = countWords(errors, warnings, flagsOf().length);
    const info = S.focus ? S.controls.get(S.focus) : null;
    const env = S.focus && !info ? $(`[data-env="${S.focus}"]`) : null;
    $("[data-bar-where]").textContent = info ? info.label.split(", ").join(" · ") :
      env ? $(".st-entry-box__label", env.closest(".st-entry-box")).textContent : "Tap a box to start";
    const msgs = info ? $all(":scope > .st-entry-msgs > .st-entry-msg", info.wrap).map((li) => li.textContent.trim()) : [];
    $("[data-bar-problem]").textContent = msgs.length ? msgs[0] + (msgs.length > 1 ? ` (and ${msgs.length - 1} more)` : "") : "";
    $("[data-bar-flag]").disabled = !info;
  }

  function announce() {
    const n = S.draft.problems.length;
    clearTimeout(S.announceTimer);
    S.announceTimer = setTimeout(() => {
      if (n === S.lastCount) return;
      S.lastCount = n;
      $("[data-announce]").textContent = n ? `${n} ${n === 1 ? "problem" : "problems"} on the sheet.` : "No problems on the sheet.";
    }, 1500);
  }

  // ------------------------------------------------------------------ what the site will show

  /** The headings of a score's extra columns: `score.extra` is {side: [one number per extra column]}. Innings and
      ends go on counting (8, 9); other sports say "OT" (the sport's `words.extra.short`), "OT2"...; a game decided
      in a shootout has the shootout last ("SO"). */
  function extraHeads(score, n, word) {
    const count = Math.max(0, ...Object.values(score.extra || {}).map((v) => (Array.isArray(v) ? v.length : 0)));
    const so = score.decided_in === "shootout" && count > 0;
    const extraWord = (S.sport.words && S.sport.words.extra && S.sport.words.extra.short) || "OT";
    const counting = ["innings", "ends"].includes((S.sport.line_score || {}).shape);
    return Array.from({ length: count }, (_, i) => {
      if (so && i === count - 1) return "SO";
      if (counting) return `${word}${n + i + 1}`;
      return i === 0 ? extraWord : `${extraWord}${i + 1}`;
    });
  }

  function renderReading() {
    const slot = $("[data-reading]");
    slot.textContent = "";
    const r = S.draft.reading;
    if (!r) {
      slot.appendChild(h("p", { class: "st-note", text: "Once the sheet reads without errors, the score and each player's numbers appear here, worked out the way the site will show them." }));
      return;
    }
    const sides = sidesOrder();
    const periods = r.score.periods || {};
    const n = Math.max(0, ...sides.map((s) => (periods[s] || []).length));
    const word = S.sport.words && S.sport.words.period ? S.sport.words.period.short || "" : "";
    const extras = extraHeads(r.score, n, word);
    const head = [...Array.from({ length: n }, (_, i) => `${word}${i + 1}`), ...extras, "Final"];
    const cell = (v) => (v === undefined || v === null ? "" : pyStr(v));
    const caption = "The score, as the site will show it";
    slot.appendChild(h("div", { class: "st-table-wrap", role: "region", "aria-label": caption, tabindex: "0" },
      h("table", { class: "st-table" }, h("caption", { class: "st-visually-hidden", text: caption }),
        h("thead", null, h("tr", null, h("th", { scope: "col", text: "Team" }), head.map((t) => h("th", { scope: "col", text: t })))),
        h("tbody", null, sides.map((s) => h("tr", null, h("td", { text: sideName(s) }),
          Array.from({ length: n }, (_, i) => h("td", { text: cell((periods[s] || [])[i]) })),
          extras.map((x, i) => h("td", { text: cell(((r.score.extra || {})[s] || [])[i]) })),
          h("td", { class: "is-key", text: cell(r.score.final[s]) })))))));
    for (const s of sides) {
      const lines = (r.lines || []).filter((l) => l.side === s);
      if (!lines.length) continue;
      const keys = [...new Set(lines.flatMap((l) => Object.keys(l.counts)))];
      const cap = `${sideName(s)}: each player's numbers`;
      slot.appendChild(h("div", { class: "st-table-wrap", role: "region", "aria-label": cap, tabindex: "0" },
        h("table", { class: "st-table" }, h("caption", { class: "st-visually-hidden", text: cap }),
          h("thead", null, h("tr", null, h("th", { scope: "col", text: sideName(s) }), keys.map((k) => h("th", { scope: "col", text: k.toUpperCase() })))),
          h("tbody", null, lines.map((l) => {
            const p = S.season.players.find((x) => x.id === l.player);
            return h("tr", null, h("td", { text: p ? playerLabel(p) : cell(l.player) }), keys.map((k) => h("td", { text: cell(l.counts[k]) })));
          })))));
    }
  }

  // ------------------------------------------------------------------ flags

  function addFlag() {
    const info = S.focus ? S.controls.get(S.focus) : null;
    if (!info) return;
    const at = S.focus;
    askText("Flag this box", `${info.label.split(", ").join(" · ")}: a note for whoever checks it.`,
      "Check this box against the photo.", (note) => {
        if (!note) return;
        const review = isList(S.file.get("review")) ? S.file.get("review") : [];
        review.push(new Map([["at", at], ["note", note]]));
        S.file.set("review", review);
        check(false);
        focusPath(at);
      });
  }

  // ------------------------------------------------------------------ a small dialog that asks one thing

  function ask(title, text, choices, done) {
    const dlg = $("[data-ask]");
    $("[data-ask-title]").textContent = title;
    $("[data-ask-text]").textContent = text;
    const body = $("[data-ask-body]");
    body.textContent = "";
    let answered = false;
    for (const c of choices) {
      body.appendChild(h("button", { class: "st-button", type: "button", text: c.label,
        onclick: () => { answered = true; dlg.close(); done(c.value); } }));
    }
    dlg.onclose = () => { if (!answered) { answered = true; done(null); } };
    dlg.showModal();
  }

  function askText(title, text, initial, done) {
    const dlg = $("[data-ask]");
    $("[data-ask-title]").textContent = title;
    $("[data-ask-text]").textContent = text;
    const body = $("[data-ask-body]");
    body.textContent = "";
    const field = h("input", { class: "st-entry-box__input st-entry-ask__input", type: "text", "aria-label": "Note",
      maxlength: "200" });
    field.value = initial;
    let answered = false;
    const ok = () => { answered = true; dlg.close(); done(field.value.trim()); };
    field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ok(); } });
    body.appendChild(field);
    body.appendChild(h("button", { class: "st-button", type: "button", text: "Add the flag", onclick: ok }));
    dlg.onclose = () => { if (!answered) { answered = true; done(null); } };
    dlg.showModal();
    field.select();
  }

  // ------------------------------------------------------------------ forfeit

  function forfeit() {
    const choices = sidesOrder().map((side) => ({ label: sideName(side), value: teamOf(side) }));
    ask("Which team forfeited?", "A forfeit has no sheet: the boxes are put aside (Undo brings them back).", choices, (team) => {
      if (!team) return;
      S.stash = S.file.get("sheet");
      S.file.delete("sheet");
      S.file.set("forfeit", team);
      renderSheet();
      check(false);
    });
  }

  function undoForfeit() {
    S.file.delete("forfeit");
    S.file.set("sheet", S.stash || new Map());
    S.stash = null;
    renderSheet();
    check(false);
  }

  // ------------------------------------------------------------------ the match list after a paste

  function renderMatches() {
    const slot = $("[data-matches]");
    slot.textContent = "";
    slot.hidden = !S.matches;
    if (!S.matches) return;
    slot.appendChild(h("h2", { class: "st-entry-problems__title", text: "Players from the pasted answer" }));
    slot.appendChild(h("p", { class: "st-note", text: "Each name on the sheet and the player it was matched to. A match marked Check or Not matched has a flag: confirm or change it here." }));
    const rows = S.matches.map((m) => {
      const pool = S.season.players.filter((p) => !m.team || p.team === m.team || p.sub);
      const sel = h("select", { class: "st-entry-box__input st-entry-box__select", "aria-label": `Player for ${m.written}` },
        h("option", { value: "", text: "Leave as written" }), pool.map((p) => h("option", { value: p.id, text: playerLabel(p) })));
      sel.value = m.player || "";
      sel.addEventListener("change", () => {
        IM.setMatch(S.file, m, sel.value || null);
        renderMatches();
        rerender();
      });
      return { written: m.written, select: sel, status: m.status };
    });
    slot.appendChild(matchList({ caption: "Player matches", rows }));
  }

  // ------------------------------------------------------------------ saving

  function openSave() {
    const dlg = $("[data-save]");
    const body = $("[data-save-body]");
    body.textContent = "";
    const id = fileId();
    const flags = flagsOf().length;
    const blockers = [];
    for (const p of S.final.problems) blockers.push(`${describeWhere(p.at) || p.at}: ${p.message}`);
    const leftOut = stillLeftOut();
    if (leftOut.includes("scorekeeper")) blockers.push("Fill in Scorekeeper again: the game file has a name, which the public copy leaves out.");
    if (!S.file.has("checked_by") && !S.final.problems.some((p) => p.at === "checked_by")) blockers.push("Fill in Checked by (First L.): who checked the file against the paper.");
    if (flags) blockers.push(`Clear the ${flags === 1 ? "flag" : `${flags} flags`}: check each flagged box, then Clear.`);
    const finalOk = !blockers.length && !!id;
    body.appendChild(h("p", { class: "st-note", text: "A draft can be saved any time: the site never reads drafts. A final file is what the site shows." }));
    if (leftOut.length) {
      body.appendChild(h("p", { class: "st-entry-save__why", "data-save-left-out": "",
        text: `${leftOut.map((k) => `“${LEFT_OUT[k]}”`).join(" and ")} ${leftOut.length === 1 ? "was" : "were"} left out of ` +
          "the public copy this game was opened from. Fill " + (leftOut.length === 1 ? "it" : "them") +
          " in again, or the file you save will not have " + (leftOut.length === 1 ? "that name." : "those names.") }));
    }
    if (!finalOk) {
      body.appendChild(h("p", { class: "st-entry-save__why", text: "To save as final:" }));
      body.appendChild(h("ul", { class: "st-entry-save__blockers" }, blockers.slice(0, 8).map((b) => h("li", { text: b })),
        blockers.length > 8 ? h("li", { text: `and ${blockers.length - 8} more (the list at the top of the sheet has them all).` }) : null));
    }
    body.appendChild(h("div", { class: "st-entry-save__buttons" },
      h("button", { class: "st-button st-button--quiet", type: "button", text: "Save as a draft", "data-save-draft": "",
        onclick: () => saveAs("draft") }),
      h("button", { class: "st-button", type: "button", text: "Save as final", "data-save-final": "", disabled: finalOk ? null : "",
        onclick: () => saveAs("final") })));
    body.appendChild(h("div", { "data-save-panel": "" }));
    dlg.showModal();
  }

  function saveAs(kind) {
    const id = fileId();
    const out = new Map(S.file);
    out.set("status", kind === "final" ? "final" : "draft");
    if (kind === "final") out.delete("review");
    const text = dumpFile(out);
    const folder = kind === "final" ? "games" : "drafts";
    const path = seasonPath(folder, id);
    const gh = S.season.demo ? null : S.season.github;
    const exists = folder === "games" ? S.files.games.has(id) : S.files.drafts.has(id);
    const draftToo = kind === "final" && S.files.drafts.has(id);
    const base = gh ? `https://github.com/${gh.repo}` : "";
    const steps = [];
    const buttons = [];
    let noteEl = null;
    const note = (t) => { if (noteEl) noteEl.textContent = t; };
    const copy = () => copyText(text).then(() => note(`Copied the file (${text.length} characters).`),
      () => note("Could not copy: use Download, or Show the file below."));
    const download = () => {
      const a = h("a", { href: URL.createObjectURL(new Blob([text], { type: "text/yaml" })), download: `${id}.yml` });
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
      note(`Downloaded ${id}.yml.`);
    };
    const link = (href, t) => h("a", { href, target: "_blank", rel: "noopener", text: t });
    const b = (t) => h("b", { text: t });
    if (!gh) {
      steps.push(["Press ", b("Copy"), " or ", b("Download"), "."]);
      steps.push(S.season.demo ? ["This is a made-up demo league: nothing is saved anywhere. In a league's own site the file goes to ",
        h("code", { text: path }), " in its repository."] : ["Put the file at ", h("code", { text: path }), " in the league's repository."]);
    } else if (exists) {
      steps.push(["Press ", b("Copy"), "."]);
      steps.push(["Open ", link(`${base}/edit/${encodeURIComponent(gh.branch)}/${path}`, "the file in GitHub's editor"), " (sign in if asked)."]);
      steps.push(["Select everything in the editor and paste over it."]);
      steps.push(["Press ", b("Commit changes"), "."]);
    } else {
      const url = SH.githubNewFileUrl(gh.repo, gh.branch, path, text);
      if (url.length <= SH.MAX_URL) {
        buttons.push(h("a", { class: "st-button", href: url, target: "_blank", rel: "noopener", text: "Save to GitHub", "data-save-github": "" }));
        steps.push(["Press ", b("Save to GitHub"), ": GitHub opens a new file with the name and the contents filled in (sign in if asked)."]);
      } else {
        buttons.push(h("a", { class: "st-button", href: SH.githubNewFileUrl(gh.repo, gh.branch, path, ""), target: "_blank",
          rel: "noopener", text: "Copy and open GitHub", "data-save-github": "", onclick: () => { copy(); } }));
        steps.push(["Press ", b("Copy and open GitHub"), ": the file is too long for a link, so it is copied and GitHub opens an empty new file with the name filled in."]);
        steps.push(["Paste the file into GitHub's editor."]);
      }
      steps.push(["Press ", b("Commit changes"), "."]);
    }
    if (gh) steps.push(["If the league protects its main branch, choose “Create a new branch and start a pull request” in the same GitHub dialog."]);
    if (draftToo && gh) {
      steps.push(["Then delete the draft: open ", link(`${base}/delete/${encodeURIComponent(gh.branch)}/${seasonPath("drafts", id)}`,
        "the draft's delete page"), " and commit it the same way."]);
    }
    steps.push([kind === "final" ? "The site rebuilds itself in a few minutes; the game, the standings and the stats update then."
      : "A draft is not shown on the site. Open it here again to finish it."]);
    if (S.season.season.sample && !S.season.demo) steps.push([`This is the sample season (made-up data), so the file goes in its folder, ${S.season.season.folder}/.`]);
    if (gh && S.photoName) {
      const ext = (S.photoName.match(/\.[A-Za-z0-9]+$/) || [".jpg"])[0].toLowerCase();
      steps.push(["The photo: upload it on ", link(`${base}/upload/${encodeURIComponent(gh.branch)}/${S.season.season.folder}/sheets`,
        "GitHub's upload page for sheets/"), `, named ${id}${ext}.`]);
    }
    buttons.push(h("button", { class: "st-button st-button--quiet", type: "button", text: "Copy", "data-save-copy": "", onclick: copy }));
    buttons.push(h("button", { class: "st-button st-button--quiet", type: "button", text: "Download", "data-save-download": "", onclick: download }));
    const panel = savePanel({ path, steps, buttons, text });
    noteEl = $("[data-save-note]", panel);
    const slot = $("[data-save-panel]");
    slot.textContent = "";
    slot.appendChild(h("h3", { class: "st-entry-save__title", text: kind === "final" ? "Save the final file" : "Save the draft" }));
    slot.appendChild(panel);
    if (kind === "final") S.saved = true;
    slot.scrollIntoView({ block: "start" });
  }

  // ------------------------------------------------------------------ the photo (never leaves the browser)

  const photo = { url: null, s: 1, x: 0, y: 0, r: 0 };
  function setUpPhoto() {
    const input = $("[data-photo-file]");
    const panel = $("[data-photo]");
    const view = $("[data-photo-view]");
    const img = h("img", { class: "st-entry-photo__img", alt: "The score sheet photo" });
    view.appendChild(img);
    const apply = () => { img.style.transform = `translate(${photo.x}px, ${photo.y}px) scale(${photo.s}) rotate(${photo.r}deg)`; };
    input.addEventListener("change", (e) => {
      const f = e.target.files[0];
      e.target.value = "";
      if (!f) return;
      if (photo.url) URL.revokeObjectURL(photo.url);
      photo.url = URL.createObjectURL(f);
      S.photoName = f.name;
      Object.assign(photo, { s: 1, x: 0, y: 0, r: 0 });
      img.src = photo.url;
      apply();
      panel.hidden = false;
    });
    $("[data-zoom-in]").addEventListener("click", () => { photo.s = Math.min(6, photo.s * 1.25); apply(); });
    $("[data-zoom-out]").addEventListener("click", () => { photo.s = Math.max(0.5, photo.s / 1.25); apply(); });
    $("[data-rotate]").addEventListener("click", () => { photo.r = (photo.r + 90) % 360; apply(); });
    $("[data-photo-close]").addEventListener("click", closePhoto);
    let drag = null;
    view.addEventListener("pointerdown", (e) => { drag = { x: e.clientX - photo.x, y: e.clientY - photo.y }; view.setPointerCapture(e.pointerId); });
    view.addEventListener("pointermove", (e) => { if (drag) { photo.x = e.clientX - drag.x; photo.y = e.clientY - drag.y; apply(); } });
    view.addEventListener("pointerup", () => { drag = null; });
    view.addEventListener("keydown", (e) => {
      const step = 30;
      const moves = { ArrowLeft: [step, 0], ArrowRight: [-step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
      if (moves[e.key]) { photo.x += moves[e.key][0]; photo.y += moves[e.key][1]; apply(); e.preventDefault(); }
      if (e.key === "+" || e.key === "=") { photo.s = Math.min(6, photo.s * 1.25); apply(); }
      if (e.key === "-") { photo.s = Math.max(0.5, photo.s / 1.25); apply(); }
    });
  }
  function closePhoto() {
    const panel = $("[data-photo]");
    if (!panel) return;
    panel.hidden = true;
    const img = $(".st-entry-photo__img", panel);
    if (img) img.removeAttribute("src");
    if (photo.url) URL.revokeObjectURL(photo.url);
    photo.url = null;
  }

  // read-only hooks for the browser tests (tests/test_entry_page.py, scripts/check_entry.py)
  ST.entryPage = {
    state: () => S,
    text: () => (S.file ? dumpFile(S.file) : null),
    problems: () => S.draft.problems.map((p) => ({ level: p.level, at: p.at, message: p.message })),
    timeCheck: () => { const t = performance.now(); runChecks(); return performance.now() - t; },
    sentence,
  };

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
