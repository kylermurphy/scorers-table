"""Specimens for the Entry group: the parts of the score sheet entry page (/enter/, stage 7; docs/design.md,
"Entry parts"). The page draws them with JavaScript (assets/js/entry/page.js, `ST.entryParts`), not with Jekyll
includes, so each specimen is a list of builder calls (SPECIMENS) that this module renders in Python and
tests/test_entry_page.py renders with the page's own builders in Chromium, comparing the two node by node
(tests/parity/htmlcompare.py). Colours come from assets/css/parts-entry.css (roles only).

A call is {"part": <builder>, "args": {...}}; an argument that is itself markup is a call too, or a plain element
{"el": tag, "attrs": {...}, "kids": [...]} (kids are text or more of the same).
"""
from __future__ import annotations

from .model import Ctx, Part, esc

ICONS = {
    "error": '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
             '<circle cx="8" cy="8" r="7" fill="currentColor"></circle><path d="M8 4v5M8 11.5v.5" stroke="var(--st-surface)" '
             'stroke-width="2" stroke-linecap="round"></path></svg>',
    "warning": '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
               '<path d="M8 1.5 15 14H1z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"></path>'
               '<path d="M8 6v4M8 12v.3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"></path></svg>',
    "flag": '<svg class="st-entry-icon" width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">'
            '<path d="M3 15V2M3 2.5h9l-2 3 2 3H3" fill="none" stroke="currentColor" stroke-width="1.8" '
            'stroke-linejoin="round" stroke-linecap="round"></path></svg>',
}
KIND_WORD = {"error": "Error:", "warning": "Check:", "flag": "Flagged:"}


# ----------------------------------------------------------------- the builders, as page.js has them

def _attrs(attrs: dict) -> str:
    out = []
    for k, v in attrs.items():
        if v is None or v is False:
            continue
        out.append(f' {k}=""' if v is True else f' {k}="{esc(v)}"')
    return "".join(out)


def el(tag: str, attrs: dict | None = None, *kids: str) -> str:
    body = "".join(kids)
    if tag == "input":
        return f"<input{_attrs(attrs or {})}>"
    return f"<{tag}{_attrs(attrs or {})}>{body}</{tag}>"


def msg_item(level: str, text: str) -> str:
    return el("li", {"class": f"st-entry-msg st-entry-msg--{level}"}, ICONS[level],
              el("span", {"class": "st-entry-msg__kind"}, KIND_WORD[level]), esc(" " + text))


def msg_list(id_: str, messages: list[dict]) -> str:
    return el("ul", {"class": "st-entry-msgs", "id": id_}, *[msg_item(m["level"], m["text"]) for m in messages])


def flag_mark(note: str) -> str:
    return el("span", {"class": "st-entry-flag"}, ICONS["flag"],
              el("span", {"class": "st-visually-hidden"}, esc(f"Flagged: {note}")))


def box(at, id=None, label=None, cell=False, control=None, messages=(), flag=None, disabled=False, extra=None):
    """`control` is (html, id, attrs to add): decorate() puts aria-invalid / aria-describedby on the control."""
    messages = list(messages or [])
    cls = ["st-entry-box"] + (["st-entry-box--cell"] if cell else []) + ([extra] if extra else []) + \
        (["is-disabled"] if disabled else [])
    worst = "error" if any(m["level"] == "error" for m in messages) else ("warning" if messages else None)
    if worst:
        cls.append(f"is-{worst}")
    if flag is not None:
        cls.append("is-flagged")
    ctl_html, ctl_id = control
    extra_attrs = {}
    if messages:
        if worst == "error":
            extra_attrs["aria-invalid"] = "true"
        extra_attrs["aria-describedby"] = f"{ctl_id}-msg"
    if extra_attrs:                                   # add the attributes to the control's first tag
        head_end = ctl_html.index(">")
        ctl_html = ctl_html[:head_end] + _attrs(extra_attrs) + ctl_html[head_end:]
    kids = []
    if not cell and label:
        kids.append(el("label", {"class": "st-entry-box__label", "for": id}, esc(label)))
    kids.append(ctl_html)
    if flag is not None:
        kids.append(flag_mark(flag))
    if messages:
        kids.append(msg_list(f"{ctl_id}-msg", messages))
    return el("div", {"class": " ".join(cls), "data-at": at}, *kids)


def input_(id=None, value="", size=3, numeric=False, label=None, max=None, disabled=False):
    return el("input", {"class": "st-entry-box__input", "id": id, "type": "text",
                        "inputmode": "numeric" if numeric else None, "autocomplete": "off",
                        "spellcheck": None if numeric else "false", "enterkeyhint": "next", "aria-label": label,
                        "maxlength": max, "disabled": True if disabled else None,
                        "style": f"--st-entry-size: {size or 3};", "value": value or ""})


def input_words(input, id, label, words, value=""):
    """A number box with words beside it: `input` is the box's markup, `words` [{value, label}]."""
    return el("div", {"class": "st-entry-choice st-entry-words", "role": "group", "aria-label": label, "id": f"{id}-words"},
              input, *[el("button", {"class": "st-entry-choice__opt", "type": "button", "data-word": w["value"],
                                     "aria-pressed": "true" if value == w["value"] else "false"}, esc(w["label"]))
                       for w in words])


def marks(label, symbols, count, value):
    order = list(symbols)
    buttons = []
    for i in range(count):
        ch = value[i] if i < len(value) else ""
        word = symbols.get(ch, ch) if ch else "empty"
        state = f" is-{'on' if order.index(ch) == 0 else 'off'}" if ch else ""
        buttons.append(el("button", {"class": "st-entry-mark" + state, "type": "button", "data-i": i,
                                     "aria-label": f"{i + 1}: {word}"}, esc(ch)))
    return el("div", {"class": "st-entry-marks", "role": "group", "aria-label": label}, *buttons)


def tally(label, count, value):
    return el("div", {"class": "st-entry-tally", "role": "group", "aria-label": label}, *[
        el("button", {"class": "st-entry-tick" + (" is-on" if i < value else ""), "type": "button", "data-i": i,
                      "aria-pressed": "true" if i < value else "false", "aria-label": f"{i + 1} of {count}"})
        for i in range(count)])


def count_chip(count, level="error"):
    if not count:
        return ""
    return el("span", {"class": f"st-entry-count st-entry-count--{level or 'error'}"}, str(count),
              el("span", {"class": "st-visually-hidden"}, " problem" if count == 1 else " problems"))


def side_switch(label, sides):
    return el("div", {"class": "st-entry-switch", "role": "group", "aria-label": label}, *[
        el("button", {"class": "st-entry-switch__side", "type": "button", "data-side": s["side"],
                      "aria-pressed": "true" if s.get("pressed") else "false"},
           esc(s["name"]), count_chip(s.get("count", 0), s.get("level")))
        for s in sides])


def problem_list(title, items, id=None):
    lis = []
    for it in items:
        where = [el("span", {"class": "st-entry-problems__where"}, esc(it["where"])), " "] if it.get("where") else []
        lis.append(el("li", {"class": f"st-entry-problems__item st-entry-problems__item--{it['level']}"},
                      el("a", {"class": "st-entry-problems__link", "href": it["href"], "data-go": it.get("go")},
                         ICONS[it["level"]], el("span", {"class": "st-entry-msg__kind"}, KIND_WORD[it["level"]]),
                         " ", *where, esc(it["text"]))))
    return el("div", {"class": "st-entry-problems", "id": id},
              el("h2", {"class": "st-entry-problems__title"}, esc(title)),
              el("ul", {"class": "st-entry-problems__list"}, *lis))


def _count_words(errors, warnings, flags):
    out = [f"{errors} {'error' if errors == 1 else 'errors'}", f"{warnings} {'warning' if warnings == 1 else 'warnings'}"]
    if flags:
        out.append(f"{flags} {'flag' if flags == 1 else 'flags'}")
    return " · ".join(out)


def bar(where, problem, errors, warnings, flags):
    return el("div", {"class": "st-entry-bar", "role": "region", "aria-label": "Checks and saving"},
              el("div", {"class": "st-entry-bar__focus"},
                 el("p", {"class": "st-entry-bar__where", "data-bar-where": True}, esc(where)),
                 el("p", {"class": "st-entry-bar__problem", "data-bar-problem": True}, esc(problem))),
              el("div", {"class": "st-entry-bar__actions"},
                 el("button", {"class": "st-button st-button--quiet st-entry-bar__flag", "type": "button",
                               "data-bar-flag": True}, ICONS["flag"], "Flag"),
                 el("button", {"class": "st-button st-button--quiet st-entry-bar__count", "type": "button",
                               "data-bar-count": True}, esc(_count_words(errors, warnings, flags))),
                 el("button", {"class": "st-button st-entry-bar__save", "type": "button", "data-bar-save": True},
                    "Save")))


def save_panel(path, steps, buttons, text):
    return el("div", {"class": "st-entry-save"},
              el("p", {"class": "st-entry-save__path"}, el("code", None, esc(path))),
              el("ol", {"class": "st-entry-save__steps"}, *[el("li", None, *s) for s in steps]),
              el("div", {"class": "st-entry-save__buttons"}, *buttons),
              el("p", {"class": "st-entry-save__note", "role": "status", "data-save-note": True}),
              el("details", {"class": "st-entry-save__file"}, el("summary", None, "Show the file"),
                 el("pre", None, esc(text))))


MATCH_WORD = {"matched": "Matched", "confirmed": "Confirmed", "check": "Check", "unmatched": "Not matched"}
MATCH_ICON = {"matched": None, "confirmed": None, "check": "warning", "unmatched": "flag"}


def match_list(caption, rows):
    head = el("tr", None, *[el("th", {"scope": "col", "class": None if t == "Match" else "is-left"}, t)
                           for t in ("On the sheet", "Player", "Match")])
    body = [el("tr", {"class": f"is-{r['status']}"},
               el("td", {"class": "is-left"}, esc(r["written"])),
               el("td", {"class": "is-left"}, r["select"]),
               el("td", None, el("span", {"class": f"st-entry-tag st-entry-tag--{r['status']}"},
                                 ICONS[MATCH_ICON[r["status"]]] if MATCH_ICON[r["status"]] else "",
                                 MATCH_WORD[r["status"]])))
            for r in rows]
    return el("div", {"class": "st-table-wrap", "role": "region", "aria-label": caption, "tabindex": "0"},
              el("table", {"class": "st-table st-entry-match"},
                 el("caption", {"class": "st-visually-hidden"}, esc(caption)),
                 el("thead", None, head), el("tbody", None, *body)))


# ----------------------------------------------------------------- calls -> markup

def render(call) -> str | tuple:
    """A call or a plain element as HTML. A box's `control` is rendered with its id kept for decorate()."""
    if isinstance(call, str):
        return esc(call)
    if "el" in call:
        return el(call["el"], call.get("attrs"), *[render(k) for k in call.get("kids", [])])
    args = dict(call.get("args", {}))
    part = call["part"]
    if part == "box":
        ctl = args.pop("control")
        args["control"] = (render(ctl), (ctl.get("args") or ctl.get("attrs") or {}).get("id"))
        return box(**args)
    if part == "input":
        return input_(**args)
    if part == "inputWords":
        return input_words(**{**args, "input": render(args["input"])})
    if part == "marks":
        return marks(**args)
    if part == "tally":
        return tally(**args)
    if part == "sideSwitch":
        return side_switch(**args)
    if part == "msgList":
        return msg_list(args["id"], args["messages"])
    if part == "problemList":
        return problem_list(**args)
    if part == "bar":
        return bar(**args)
    if part == "savePanel":
        return save_panel(args["path"], [[render(k) for k in step] for step in args["steps"]],
                          [render(b) for b in args["buttons"]], args["text"])
    if part == "matchList":
        return match_list(args["caption"], [{**r, "select": render(r["select"])} for r in args["rows"]])
    raise ValueError(f"unknown part {part}")


# ----------------------------------------------------------------- the specimens (made-up names)

def _num(id_, value, label=None, size=3):
    return {"part": "input", "args": {"id": id_, "value": value, "size": size, "numeric": True, "label": label}}


def _player_select(id_, label, chosen):
    options = [("", "Leave as written"), ("ann-b", "#7 Ann B."), ("joe-k", "Joe K."), ("sam-p", "Sam P.")]
    return {"el": "select", "attrs": {"class": "st-entry-box__input st-entry-box__select", "aria-label": label,
                                      "id": id_},
            "kids": [{"el": "option", "attrs": {"value": v, "selected": True if v == chosen else None}, "kids": [t]}
                     for v, t in options]}


SPECIMENS: dict[str, list[dict]] = {
    "entry-box": [
        {"part": "box", "args": {"at": "sheet.final.home", "id": "sx-final", "label": "Final", "extra": "st-entry-box--count",
                                 "control": _num("sx-final", "24")}},
        {"part": "box", "args": {"at": "sheet.final.away", "id": "sx-focus", "label": "Focused",
                                 "extra": "st-entry-box--count is-focus", "control": _num("sx-focus", "22")}},
        {"part": "box", "args": {"at": "sheet.periods.home.0", "id": "sx-error", "label": "H1", "extra": "st-entry-box--count",
                                 "control": _num("sx-error", "1o"),
                                 "messages": [{"level": "error", "text": "must be a whole number from 0 to 99, not '1o'."}]}},
        {"part": "box", "args": {"at": "sheet.periods.home.1", "id": "sx-warn", "label": "H2", "extra": "st-entry-box--count",
                                 "control": _num("sx-warn", ""),
                                 "messages": [{"level": "warning", "text": "is empty. Fill in the points for each half."}]}},
        {"part": "box", "args": {"at": "sheet.final.home", "id": "sx-flag", "label": "Flagged", "extra": "st-entry-box--count",
                                 "control": _num("sx-flag", "21"), "flag": "1 or 7? Looks like 1."}},
        {"part": "box", "args": {"at": "sheet.overtime.home", "id": "sx-off", "label": "Disabled", "extra": "st-entry-box--count",
                                 "disabled": True, "control": {"part": "input", "args": {"id": "sx-off", "value": "",
                                                                                          "numeric": True, "disabled": True}}}},
        {"part": "box", "args": {"at": "sheet.penalties.0.num", "id": "sx-words", "label": "# (a word beside the number)",
                                 "control": {"part": "inputWords", "args": {
                                     "input": _num("sx-words", "bench", size=5), "id": "sx-words", "label": "Penalty 1, #",
                                     "value": "bench", "words": [{"value": "bench", "label": "Bench"}]}}}},
        {"part": "box", "args": {"at": "sheet.time_called", "id": "sx-tick", "label": "Time called",
                                 "control": {"el": "input", "attrs": {"class": "st-entry-box__tick", "id": "sx-tick",
                                                                     "type": "checkbox", "aria-label": "Time called"}}}},
    ],
    "entry-marks": [
        {"part": "box", "args": {"at": "sheet.players.home.0.ft", "id": "sx-ft", "cell": True, "extra": "st-entry-box--marks",
                                 "control": {"part": "marks", "args": {"label": "Otters, row 1, free throws",
                                                                       "symbols": {"M": "made", "X": "missed"},
                                                                       "count": 5, "value": "MXM"}}}},
        {"part": "box", "args": {"at": "sheet.players.home.0.fouls", "id": "sx-fouls", "cell": True,
                                 "extra": "st-entry-box--tally",
                                 "control": {"part": "tally", "args": {"label": "Otters, row 1, fouls", "count": 5,
                                                                       "value": 2}}}},
    ],
    "entry-switch": [
        {"part": "sideSwitch", "args": {"label": "Players: team", "sides": [
            {"side": "home", "name": "Otters", "pressed": True, "count": 2, "level": "error"},
            {"side": "away", "name": "Ravens", "pressed": False, "count": 1, "level": "warning"}]}},
        {"part": "sideSwitch", "args": {"label": "Final: team", "sides": [
            {"side": "home", "name": "Otters", "pressed": False}, {"side": "away", "name": "Ravens", "pressed": True}]}},
    ],
    "entry-problems": [
        {"part": "msgList", "args": {"id": "sx-msgs", "messages": [
            {"level": "error", "text": "the Final box says 24, but the halves add up to 23."},
            {"level": "warning", "text": "is empty. Fill in the Final box."}]}},
        {"part": "problemList", "args": {"title": "2 things to look at", "items": [
            {"level": "error", "where": "Otters, Final", "text": "the Final box says 24, but the halves add up to 23.",
             "href": "#sx-final", "go": "sheet.final.home"},
            {"level": "warning", "where": "Ravens: Points by half", "text": "is empty. Fill in the points for each half.",
             "href": "#sx-warn", "go": "sheet.periods.away"}]}},
    ],
    "entry-bar": [
        {"part": "bar", "args": {"where": "Otters · row 3 · Points", "problem": "Error: must be a whole number.",
                                 "errors": 1, "warnings": 3, "flags": 1}},
    ],
    "entry-save": [
        {"part": "savePanel", "args": {
            "path": "data/2026-27/drafts/2026-11-05-1.yml",
            "steps": [["Press ", {"el": "b", "kids": ["Save to GitHub"]},
                       ": GitHub opens a new file with the name and the contents filled in (sign in if asked)."],
                      ["Press ", {"el": "b", "kids": ["Commit changes"]}, "."]],
            "buttons": [{"el": "a", "attrs": {"class": "st-button", "href": "#", "target": "_blank", "rel": "noopener"},
                         "kids": ["Save to GitHub"]},
                        {"el": "button", "attrs": {"class": "st-button st-button--quiet", "type": "button"}, "kids": ["Copy"]},
                        {"el": "button", "attrs": {"class": "st-button st-button--quiet", "type": "button"},
                         "kids": ["Download"]}],
            "text": "game_id: 2026-11-05-1\nstatus: draft\nhome: otters\naway: ravens\nsheet:\n  final: {home: 24, away: 22}\n"}},
    ],
    "entry-match": [
        {"part": "matchList", "args": {"caption": "Player matches", "rows": [
            {"written": "#7 Ann B.", "status": "matched", "select": _player_select("sx-m1", "Player for #7 Ann B.", "ann-b")},
            {"written": "Joe K.", "status": "check", "select": _player_select("sx-m2", "Player for Joe K.", "joe-k")},
            {"written": "#5", "status": "unmatched", "select": _player_select("sx-m3", "Player for #5", "")}]}},
    ],
}


def _render_part(part_id: str):
    def render_it(ctx: Ctx) -> str:
        return '<div class="ds-pad"><div class="st-list">' + \
            "".join(render(c) for c in SPECIMENS[part_id]) + "</div></div>"
    return render_it


PARTS = [
    Part(id="entry-box", title="Entry box", group="Entry", render=_render_part("entry-box"), sports=("basketball",),
         note="New in stage 7 (the entry page). A box at least 44 px with 16 px text: normal, focused (the focus ring), "
              "error (solid hot outline, an icon and 'Error:'), warning (dashed accent outline, 'Check:'), flagged "
              "(the flag mark, its note for screen readers), disabled, a number box with a word beside it (hockey's Bench) and a tick box."),
    Part(id="entry-marks", title="Circles and tally boxes", group="Entry", render=_render_part("entry-marks"),
         sports=("basketball",),
         note="Circles (free throws): each tap cycles empty, made (filled), missed (outlined X). Tally boxes (fouls): "
              "the count is how many are slashed. Every one is a 44 px button that says its state."),
    Part(id="entry-switch", title="Side switch", group="Entry", render=_render_part("entry-switch"), sports=("basketball",),
         note="One side of a section at a time: the two team names (aria-pressed), each with its number of problems."),
    Part(id="entry-problems", title="Problem messages and list", group="Entry", render=_render_part("entry-problems"),
         sports=("basketball",),
         note="The messages under a box (tied to it with aria-describedby) and the list at the top of the sheet, each "
              "a link to its box."),
    Part(id="entry-bar", title="Bottom bar", group="Entry", render=_render_part("entry-bar"), sports=("basketball",),
         note="Fixed at the bottom of the entry page: the box in focus and its problem, Flag, the counts (a button "
              "that jumps to the next problem) and Save."),
    Part(id="entry-save", title="Save panel", group="Entry", render=_render_part("entry-save"), sports=("basketball",),
         note="The file's path, numbered steps, Save to GitHub (a prefilled github.com link), Copy and Download, "
              "and the file itself."),
    Part(id="entry-match", title="Match list", group="Entry", render=_render_part("entry-match"), sports=("basketball",),
         note="After a pasted chat answer: each name on the sheet, the player it matched (a list to change it) and "
              "how sure the match is; Check and Not matched carry an icon and a flag."),
]
