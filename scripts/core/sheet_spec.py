"""The sheet spec: `sports/<id>/sheet.yml`, the boxes of a sport's score sheet as data (docs/stage-7-spec.md, 2).

    check_sheet_spec(spec, file, sport_spec) -> problems         the schema (each problem names its path in sheet.yml)
    load_sheet_spec(folder, shown, sport_spec) -> (spec, problems)
    resolve(spec, options, *, all_variants=False, print=False) -> dict   the sheet for one league: counts filled in,
                                                                  `when` applied; `print` keys left out, or (print=True,
                                                                  the PDF) kept with their defaults filled in
    box_patterns(resolved) -> [BoxPattern]                        every box of a resolved sheet, as a path pattern
    find_box(patterns, path) -> BoxPattern | None                 the box a concrete path (relative to `sheet`) names

The entry page draws the resolved sheet (`enter/data/sheet.json`), the PDF stage will print it, and the tests check
that the boxes and the sport's rules agree (tests/test_sheet_spec.py). The spec says which boxes exist, how they are
grouped, what they are called, what kind of value each holds and how big it is; never whether a value is right
(that is `rules.py`).

The format (closed lists, like `present()`'s blocks: a sport that needs something new adds it here, not a one-off):

    form: {code: ST-BB1, title: Basketball score sheet}
    blocks: [players, running, lines, boxes, notes]     # the top-level keys of `sheet:`, in order
    sections:                                            # in reading order (= the key order of a saved file)
      - {id: ..., kind: <kind>, path: <path>, label: ..., [short], [help], [when], [print], ...kind keys}

Kinds and the paths their boxes write (relative to `sheet`; sides are home and away, rows count from 0):

    field    one box (`box:`); with `sides: true` one per side        <path>  /  <path>.{side}
    record   named boxes (`fields:`), once per side                     <path>.{side}.<key>
    boxes    a numbered run (`count`, `box:`), once per side            <path>.{side}.{n}      (n from 0; `more: true`
                                                                                                 lets the page add more)
    rows     a table (`count` rows, `columns:`), once per side          <path>.{side}.{row}.<key>
    log      a table for both teams (`count` entries, `columns:`)       <path>.{n}.<key>
    running  boxes 1 to `to` (`value:` the box), once per side          <path>.{side}.{number}
             `markers: {path, label, count, [labels]}` lines under a total: <markers.path>.{side}.{n}

`path` is dotted and may name `{side}` where the side sits (hockey: `score.{side}.periods`); a kind drawn once per
side that does not name it gets `.{side}` at the end. A box is `{input, ...}` with one of the twelve INPUTS; in a
record, rows or log it also has a `key` and a `label`. Counts (`count` of boxes, rows, log, tally, marks, numbers;
`markers.count`) are a number or `{option: <name>}` (an int option of sport.yml). `when: {<option>: [values]}` (as in
sport.yml) on a section, a record field or a column keeps it only while the league's option is one of those values.
`omit: <value>` leaves the key out of a saved file when it holds that value. A number box (`count`, `int`, `jersey`)
may take `words: {<word>: <button label>}`: words the box also holds, each a button beside it, as a phone's number
keyboard cannot type them (hockey's penalty `num: bench`). A `choice` may take `labels:`, one per value, for its
buttons (hockey's shootout `scored: [true, false]` shows Scored and Missed). A `player` column with `write_in: name` (rows, log) also
has the box `<row>.name` (text: the name of someone not in players.yml, drafts only), right after the player box.

`print:` (docs/score-sheets-spec.md, 3) says how the printed sheet differs from the page; a closed list of keys:

    top level   orient: portrait | landscape (portrait)    pages: 1 | 2 (1)
                how_to: [lines]     the how-to box, in paper words (default: "<label>: <help>" for each section); a
                                    line is text (on the last page) or {text, [page], [when], [unless]}: on that page,
                                    printed only while (when) or unless (unless) the league's options match
                notes: 1..30        ruled lines under "Notes" on the last page, above the how-to, for the game file's
                                    `notes` (no box of the sheet, so it is not in the geometry)
    a section   page: 1..pages (1)  area: full | left | right (full; left and right sections stack in file order)
                width: 0.2..0.8     left, right: the area's share of the page's width (0.5; the other area gets the
                                    rest, so the left and right sections of a page must not disagree)
                label, help         the words printed instead of the section's own (paper words: no "tap", "press")
                scale: 1..2         record, boxes, rows, log, field with sides: rows that much taller, boxes that much
                                    wider (1), for more room to write (a table too wide for its area gives the
                                    extra width back); the fit test holds it to the paper
                join: <section id>  boxes, record, field with sides: printed as more columns at the end of that
                                    section's table, on the same team lines (curling's ends, extra ends and Total);
                                    its page, area, width and scale are the table's
                rows: 1..count      rows/log: the rows printed (count); the page still allows count
                numbered: true      rows/log: each row's number printed before it (a batting order's 1, 2, 3...)
                extra: 0..20        boxes with more: true: boxes printed after the run (1)
                split: [n, ..., to] running: the last total on each page from the section's page on ([to])
                prefill: players    rows: each team's regular players printed in (none)
    a box       label, help         the printed column heading (instead of short and label), and its how-to line
                                    instead of the generated one
                per_page: [n, ...]  marks, tally: how many of `count` on each page from the section's page on ([count]);
                                    the column heading then says which (FT 1-10, FT 11-20)

Printed words (every label, help and how-to line above) may name an option of sport.yml as `{name}`: the league's
value is printed there ("[placeholder]" while the league has not decided it).

The entry page reads the sheet resolved without them (`enter/data/sheet.json` is the same with and without them).

The resolved sheet has the same shape with every `when` applied and removed, every `{option: x}` replaced by its
number and every `path` naming `{side}` for the kinds drawn once per side.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.core.model import SIDES, Problem
from scripts.core.problems import Checker, join_path, read_yaml
from scripts.core.sports import check_when, when_matches

SHEET_FILE = "sheet.yml"
KINDS = ("field", "record", "boxes", "rows", "log", "running")
INPUTS = ("count", "int", "jersey", "player", "side", "choice", "tick", "tally", "marks", "time", "text", "numbers")
PER_SIDE = ("record", "boxes", "rows", "running")          # `field` too, with `sides: true`
COUNTED_INPUTS = ("tally", "marks", "numbers")              # inputs whose box holds `count` small boxes
COMPOUND_INPUTS = ("numbers",)                              # inputs whose value is a list (its items are not boxes)
STYLES = ("flow", "inline")                                 # rows and log: one flow line per row, or the side on one line
WRITE_IN = ("name",)

KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
CODE_RE = re.compile(r"^[A-Z0-9]+(-[A-Z0-9]+)*$")
SIDE_SEGMENT = "{side}"

SECTION_KEYS = ("id", "kind", "path", "label", "short", "help", "when", "print")
KIND_KEYS = {
    "field": ("box", "sides"),
    "record": ("fields",),
    "boxes": ("count", "box", "more", "labels"),
    "rows": ("count", "columns", "style", "add"),
    "log": ("count", "columns", "style", "add"),
    "running": ("to", "value", "markers"),
}
KIND_REQUIRED = {"field": ("box",), "record": ("fields",), "boxes": ("count", "box"), "rows": ("count", "columns"),
                 "log": ("count", "columns"), "running": ("to", "value")}
BOX_KEYS = ("input", "label", "short", "help", "size", "omit", "print")
INPUT_KEYS = {
    "count": ("allow", "max", "words"), "int": ("min", "max", "words"), "jersey": ("words",), "player": ("write_in",),
    "side": (), "choice": ("values", "labels"), "tick": (), "tally": ("count",), "marks": ("count", "symbols"), "time": (),
    "text": ("max",), "numbers": ("count",),
}
INPUT_REQUIRED = {"int": ("min", "max"), "choice": ("values",), "tally": ("count",), "marks": ("count", "symbols"),
                  "numbers": ("count",)}
MARKER_KEYS = ("path", "label", "count", "labels")

# `print:` (docs/score-sheets-spec.md, 3): closed lists, like the rest of the file
ORIENTS = ("portrait", "landscape")
MAX_PAGES = 2
AREAS = ("full", "left", "right")
PREFILLS = ("players",)
SHEET_PRINT_KEYS = ("orient", "pages", "how_to", "notes")
MAX_NOTE_LINES = 30
SECTION_PRINT_KEYS = {"*": ("page", "area", "width", "label", "help"), "rows": ("rows", "prefill", "numbered"),
                      "log": ("rows", "numbered"), "boxes": ("extra",), "running": ("split",)}
LINE_KINDS = ("boxes", "record")                    # one line per team (and `field` with sides: true): scale, join
SCALE_KINDS = LINE_KINDS + ("rows", "log")
BOX_PRINT_KEYS = ("label", "help", "per_page")
HOW_TO_KEYS = ("text", "page", "when", "unless")
PER_PAGE_INPUTS = ("marks", "tally")
MAX_EXTRA = 20
WIDTH_RANGE = (0.2, 0.8)
SCALE_RANGE = (1, 2)
PLACEHOLDER = "[placeholder]"
OPTION_RE = re.compile(r"\{([a-z][a-z0-9_]*)\}")


# ------------------------------------------------------------------ the schema

def check_sheet_spec(spec: Any, file: str, sport_spec: dict | None) -> list[Problem]:
    """Every problem in a parsed sheet.yml, each with its path in that file. `sport_spec` is the sport's sport.yml
    (its `options` are what `{option: x}` and `when` may name)."""
    c = Checker(file)
    options = (sport_spec or {}).get("options") if isinstance(sport_spec, dict) else None
    options = options if isinstance(options, dict) else {}
    if spec is None:
        c.error("", "This file is empty. It needs form, blocks and sections.")
        return c.problems
    if c.mapping(spec, "", allowed=("print",), required=("form", "blocks", "sections")) is None:
        return c.problems
    if "form" in spec and c.mapping(spec["form"], "form", required=("code", "title")) is not None:
        if "code" in spec["form"]:
            c.pattern(spec["form"]["code"], "form.code", CODE_RE, "a form code like 'ST-BB1'")
        if "title" in spec["form"]:
            c.text(spec["form"]["title"], "form.title")
    pages = _check_sheet_print(c, spec["print"], options) if "print" in spec else 1
    blocks: list[str] = []
    for i, block in enumerate(c.sequence(spec["blocks"], "blocks") or [] if "blocks" in spec else []):
        if c.pattern(block, join_path("blocks", i), KEY_RE, "a key of the sheet, like 'players'") is not None:
            if block in blocks:
                c.error(join_path("blocks", i), f"{block!r} is listed twice.")
            else:
                blocks.append(block)
    sections = c.sequence(spec["sections"], "sections") if "sections" in spec else None
    if sections is not None and not sections:
        c.error("sections", "must list at least one section.")
    ids: dict[str, int] = {}
    boxes: dict[str, str] = {}          # box path template -> where in sheet.yml it was defined
    covered: list[str] = []
    for i, section in enumerate(sections or []):
        at = join_path("sections", i)
        for template, where in _check_section(c, section, at, options, blocks, ids, i, pages):
            covered.append(template.split(".")[0])
            _check_unique_box(c, boxes, template, where)
    if sections:
        _check_print_across(c, sections, pages)
    if blocks and sections and not any(p.level == "error" and p.at.startswith("sections") for p in c.problems):
        for block in blocks:
            if block not in covered:
                c.error("blocks", f"{block!r} has no section: add one whose path starts with {block!r}, or take it "
                                  "out of blocks.")
    return c.problems


def _check_unique_box(c: Checker, boxes: dict[str, str], template: str, where: str) -> None:
    for other, other_at in boxes.items():
        if other == template:
            c.error(where, f"writes the same box as {other_at} ({template}). Every box has one path.")
            return
        if template.startswith(other + ".") or other.startswith(template + "."):
            c.error(where, f"{template} and {other} (from {other_at}) are a box inside another box.")
            return
    boxes[template] = where


def _check_section(c: Checker, section: Any, at: str, options: dict, blocks: list[str], ids: dict[str, int],
                   index: int, pages: int = 1) -> list[tuple[str, str]]:
    """Check one section; returns its box templates (paths with {side}, {row}, {n}, {number}) and where each is."""
    kind = section.get("kind") if isinstance(section, dict) else None
    allowed = SECTION_KEYS + KIND_KEYS.get(kind, ())
    if c.mapping(section, at, allowed=allowed, required=("id", "kind", "path", "label")) is None:
        return []
    if "id" in section and c.pattern(section["id"], join_path(at, "id"), KEY_RE, "a name like 'players'") is not None:
        if section["id"] in ids:
            c.error(join_path(at, "id"), f"{section['id']!r} is also the id of sections.{ids[section['id']]}.")
        else:
            ids[section["id"]] = index
    if "kind" in section and c.choice(section["kind"], join_path(at, "kind"), KINDS) is None:
        return []
    for key in KIND_REQUIRED.get(kind, ()):
        if key not in section:
            c.error(join_path(at, key), f"is required in a {kind} section.")
    for key in ("label", "short", "help"):
        if key in section:
            c.text(section[key], join_path(at, key))
    if "when" in section:
        check_when(c, section["when"], join_path(at, "when"), options)
    page = _check_section_print(c, section, at, kind, options, pages) if "print" in section else 1
    left = max(pages - page + 1, 1)                 # pages from the section's own on (split, per_page)
    per_side = kind in PER_SIDE
    if kind == "field" and "sides" in section:
        per_side = bool(c.boolean(section["sides"], join_path(at, "sides")))
    path = _check_path(c, section.get("path"), join_path(at, "path"), blocks, per_side=per_side,
                       log=kind == "log") if "path" in section else None
    if "count" in section:
        _check_count(c, section["count"], join_path(at, "count"), options)
    if "style" in section:
        c.choice(section["style"], join_path(at, "style"), STYLES)
    if "add" in section:
        c.text(section["add"], join_path(at, "add"))
    if "more" in section:
        c.boolean(section["more"], join_path(at, "more"))
    if "labels" in section:
        _check_labels(c, section["labels"], join_path(at, "labels"))
    found: list[tuple[str, str]] = []
    if kind in ("field", "boxes") and "box" in section:
        _check_box(c, section["box"], join_path(at, "box"), options, keyed=False, pages_left=left)
        if path:
            found.append((path if kind == "field" else join_path(path, "{n}"), join_path(at, "box")))
    elif kind == "record" and "fields" in section:
        for key, where in _check_box_list(c, section["fields"], join_path(at, "fields"), options, left):
            if path:
                found.append((join_path(path, key), where))
    elif kind in ("rows", "log") and "columns" in section:
        word = "{row}" if kind == "rows" else "{n}"
        for key, where in _check_box_list(c, section["columns"], join_path(at, "columns"), options, left):
            if path:
                found.append((join_path(path, word, key), where))
                column = next((col for col in section["columns"] if isinstance(col, dict) and col.get("key") == key), {})
                if column.get("input") == "player" and column.get("write_in") in WRITE_IN:
                    found.append((join_path(path, word, column["write_in"]), join_path(where, "write_in")))
    elif kind == "running":
        if "to" in section:
            c.integer(section["to"], join_path(at, "to"), 1, 999)
        if "value" in section:
            _check_box(c, section["value"], join_path(at, "value"), options, keyed=False, pages_left=left)
        if path:
            found.append((join_path(path, "{number}"), join_path(at, "value")))
        if "markers" in section:
            marker = _check_markers(c, section["markers"], join_path(at, "markers"), options, blocks)
            if marker:
                found.append((join_path(marker, "{n}"), join_path(at, "markers")))
    return found


def _check_path(c: Checker, value: Any, at: str, blocks: list[str], *, per_side: bool, log: bool = False) -> str | None:
    """A dotted path of keys, starting with a block, naming {side} at most once. Returns it with {side} added at
    the end when the kind is drawn once per side and the path does not name it."""
    if not isinstance(value, str) or not value:
        c.error(at, "must be a dotted path of keys, like 'players' or 'score.{side}.periods'.")
        return None
    parts = value.split(".")
    if any(p != SIDE_SEGMENT and not KEY_RE.fullmatch(p) for p in parts):
        c.error(at, f"{value!r} must be keys joined by dots (lower-case letters, digits and _), and {SIDE_SEGMENT}.")
        return None
    if parts[0] == SIDE_SEGMENT:
        c.error(at, f"{value!r} must start with a block of the sheet, not {SIDE_SEGMENT}.")
        return None
    if blocks and parts[0] not in blocks:
        c.error(at, f"{parts[0]!r} is not in blocks ({', '.join(blocks)}). Add it there, or fix the path.")
        return None
    sides = parts.count(SIDE_SEGMENT)
    if sides > 1:
        c.error(at, f"{value!r} names {SIDE_SEGMENT} twice.")
        return None
    if sides and not per_side:
        c.error(at, f"{value!r} names {SIDE_SEGMENT}, but this section is " +
                ("one table for both teams (each entry has a side box)." if log else "drawn once, not once per side."))
        return None
    return value if sides or not per_side else join_path(value, SIDE_SEGMENT)


def _check_count(c: Checker, value: Any, at: str, options: dict) -> None:
    """A count: a whole number, or {option: <name>} naming an int option of sport.yml."""
    if isinstance(value, dict):
        if c.mapping(value, at, required=("option",)) is not None and "option" in value:
            name = value["option"]
            option = options.get(name) if isinstance(name, str) else None
            if not isinstance(option, dict):
                c.error(join_path(at, "option"), f"{name!r} is not an option of this sport. Use one of: "
                                                 f"{', '.join(options) if options else '(none listed)'}.")
            elif option.get("type") != "int":
                c.error(join_path(at, "option"), f"{name!r} is not a whole-number option (it is {option.get('type')!r}).")
        return
    c.integer(value, at, 0, 999)


def _check_labels(c: Checker, value: Any, at: str) -> None:
    for i, label in enumerate(c.sequence(value, at) or []):
        c.text(label, join_path(at, i))


def _check_box_list(c: Checker, items: Any, at: str, options: dict, pages_left: int = 1) -> list[tuple[str, str]]:
    """Fields or columns: each a keyed box; keys are unique. Returns [(key, where)]."""
    found: list[tuple[str, str]] = []
    seen: dict[str, int] = {}
    items = c.sequence(items, at)
    if items is not None and not items:
        c.error(at, "must list at least one box.")
    for i, box in enumerate(items or []):
        b_at = join_path(at, i)
        key = _check_box(c, box, b_at, options, keyed=True, pages_left=pages_left)
        if key is None:
            continue
        if key in seen:
            c.error(join_path(b_at, "key"), f"{key!r} is also the key of {join_path(at, seen[key])}.")
            continue
        seen[key] = i
        found.append((key, b_at))
    return found


def _check_box(c: Checker, box: Any, at: str, options: dict, *, keyed: bool, pages_left: int = 1) -> str | None:
    """One box. Returns its key (keyed boxes) or "" (unkeyed) when it is good enough to place."""
    kind = box.get("input") if isinstance(box, dict) else None
    allowed = BOX_KEYS + INPUT_KEYS.get(kind, ()) + (("key", "when") if keyed else ())
    required = ("input",) + (("key", "label") if keyed else ())
    if c.mapping(box, at, allowed=allowed, required=required) is None:
        return None
    if "input" in box and c.choice(box["input"], join_path(at, "input"), INPUTS) is None:
        return None
    for key in INPUT_REQUIRED.get(kind, ()):
        if key not in box:
            c.error(join_path(at, key), f"is required for a {kind} box.")
    for key in ("label", "short", "help"):
        if key in box:
            c.text(box[key], join_path(at, key))
    if "size" in box:
        c.integer(box["size"], join_path(at, "size"), 1, 40)
    if "when" in box:
        check_when(c, box["when"], join_path(at, "when"), options)
    if "print" in box:
        _check_box_print(c, box, join_path(at, "print"), pages_left, options)
    if "omit" in box and isinstance(box["omit"], (dict, list)):
        c.error(join_path(at, "omit"), "must be one value (like 0 or \"\"), not a block or a list.")
    if "count" in box:
        _check_count(c, box["count"], join_path(at, "count"), options)
    if kind == "count":
        if "max" in box:
            c.integer(box["max"], join_path(at, "max"), 0)
        if "allow" in box:
            for i, value in enumerate(c.sequence(box["allow"], join_path(at, "allow")) or []):
                if not isinstance(value, str) or not value:
                    c.error(join_path(at, "allow", i), f"must be a text value like X, not {value!r}.")
    if kind == "int":
        lo = c.integer(box["min"], join_path(at, "min")) if "min" in box else None
        hi = c.integer(box["max"], join_path(at, "max")) if "max" in box else None
        if lo is not None and hi is not None and lo > hi:
            c.error(join_path(at, "max"), f"must be at least min ({lo}).")
    if kind == "text" and "max" in box:
        c.integer(box["max"], join_path(at, "max"), 1)
    if kind == "player" and "write_in" in box:
        c.choice(box["write_in"], join_path(at, "write_in"), WRITE_IN)
    if kind == "choice" and "values" in box:
        values = c.sequence(box["values"], join_path(at, "values"))
        if values is not None and not values:
            c.error(join_path(at, "values"), "must list at least one value.")
        for i, value in enumerate(values or []):
            if isinstance(value, (dict, list)) or value is None:
                c.error(join_path(at, "values", i), f"must be one value, not {value!r}.")
            elif values.index(value) != i:
                c.error(join_path(at, "values", i), f"{value!r} is listed twice.")
    if kind in ("count", "int", "jersey") and "words" in box:
        words = c.mapping(box["words"], join_path(at, "words"), any_keys=True)
        if words is not None and not words:
            c.error(join_path(at, "words"), "must name at least one word, like {bench: Bench}.")
        for word, label in (words or {}).items():
            w_at = join_path(at, "words", word)
            if not isinstance(word, str) or not KEY_RE.fullmatch(word):
                c.error(w_at, f"{word!r} must be a lower-case word, like bench.")
            else:
                c.text(label, w_at)
    if kind == "choice" and "labels" in box:
        labels = c.sequence(box["labels"], join_path(at, "labels"))
        for i, label in enumerate(labels or []):
            c.text(label, join_path(at, "labels", i))
        values = box.get("values")
        if labels is not None and isinstance(values, list) and len(labels) != len(values):
            c.error(join_path(at, "labels"), f"must have one label per value ({len(values)}), not {len(labels)}.")
    if kind == "marks" and "symbols" in box:
        symbols = c.mapping(box["symbols"], join_path(at, "symbols"), any_keys=True)
        if symbols is not None and not symbols:
            c.error(join_path(at, "symbols"), "must name at least one symbol, like {M: made, X: missed}.")
        for symbol, word in (symbols or {}).items():
            s_at = join_path(at, "symbols", symbol)
            if not isinstance(symbol, str) or len(symbol) != 1:
                c.error(s_at, f"{symbol!r} must be one character.")
            else:
                c.text(word, s_at)
    if not keyed:
        return ""
    if "key" not in box:
        return None
    return c.pattern(box["key"], join_path(at, "key"), KEY_RE, "a key like 'num'")


def _check_markers(c: Checker, markers: Any, at: str, options: dict, blocks: list[str]) -> str | None:
    if c.mapping(markers, at, allowed=MARKER_KEYS, required=("path", "label", "count")) is None:
        return None
    if "label" in markers:
        c.text(markers["label"], join_path(at, "label"))
    if "count" in markers:
        _check_count(c, markers["count"], join_path(at, "count"), options)
    if "labels" in markers:
        _check_labels(c, markers["labels"], join_path(at, "labels"))
    return _check_path(c, markers["path"], join_path(at, "path"), blocks, per_side=True) if "path" in markers else None


def _check_sheet_print(c: Checker, value: Any, options: dict) -> int:
    """The top-level `print:`. Returns the number of pages (1 when it is not a good number)."""
    if c.mapping(value, "print", allowed=SHEET_PRINT_KEYS) is None:
        return 1
    if "orient" in value:
        c.choice(value["orient"], "print.orient", ORIENTS)
    pages = c.integer(value["pages"], "print.pages", 1, MAX_PAGES) if "pages" in value else 1
    pages = pages or 1
    if "notes" in value:
        c.integer(value["notes"], "print.notes", 1, MAX_NOTE_LINES)
    if "how_to" in value:
        lines = c.sequence(value["how_to"], "print.how_to")
        if lines is not None and not lines:
            c.error("print.how_to", "must list at least one line (leave how_to out for the lines built from the help).")
        for i, line in enumerate(lines or []):
            at = join_path("print.how_to", i)
            if isinstance(line, dict):
                if c.mapping(line, at, allowed=HOW_TO_KEYS, required=("text",)) is None:
                    continue
                if "text" in line:
                    _check_print_text(c, line["text"], join_path(at, "text"), options)
                if "page" in line:
                    c.integer(line["page"], join_path(at, "page"), 1, pages)
                for key in ("when", "unless"):
                    if key in line:
                        check_when(c, line[key], join_path(at, key), options)
            else:
                _check_print_text(c, line, at, options)
    return pages


def _check_print_text(c: Checker, value: Any, at: str, options: dict) -> None:
    """Printed words: some text, naming only options of the sport as {name}."""
    if c.text(value, at) is None:
        return
    for name in OPTION_RE.findall(value):
        if name not in options:
            c.error(at, f"{{{name}}} is not an option of this sport. Use one of: "
                        f"{', '.join(options) if options else '(none listed)'}.")


def _check_number(c: Checker, value: Any, at: str, lo: float, hi: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lo <= value <= hi:
        c.error(at, f"must be a number from {lo} to {hi}, not {value!r}.")


def _check_print_across(c: Checker, sections: list, pages: int) -> None:
    """What one section's print: says about another: `join` names a section with team lines that joins nothing
    itself; a page's left and right widths do not disagree."""
    by_id = {s["id"]: (i, s) for i, s in enumerate(sections) if isinstance(s, dict) and isinstance(s.get("id"), str)}
    widths: dict[tuple[int, str], tuple[float, str]] = {}
    for i, s in enumerate(sections):
        p = s.get("print") if isinstance(s, dict) else None
        if not isinstance(p, dict):
            continue
        at = join_path("sections", i, "print")
        if "join" in p:
            target = by_id.get(p["join"]) if isinstance(p["join"], str) else None
            if target is None or target[1] is s:
                c.error(join_path(at, "join"), f"{p['join']!r} is not the id of another section.")
            elif not _has_team_lines(target[1]):
                c.error(join_path(at, "join"), f"{p['join']!r} has no team lines to join (it must be boxes, a record "
                                               "or a field with sides: true).")
            elif isinstance(target[1].get("print"), dict) and "join" in target[1]["print"]:
                c.error(join_path(at, "join"), f"{p['join']!r} joins another section itself; join that one.")
            for key in ("page", "area", "width", "scale"):
                if key in p:
                    c.error(join_path(at, key), "comes from the section it joins: leave it out here.")
            continue
        width = p.get("width")
        area = p.get("area", "full")
        if not isinstance(width, (int, float)) or isinstance(width, bool) or area not in ("left", "right"):
            continue
        page = p.get("page", 1) if isinstance(p.get("page"), int) else 1
        left = width if area == "left" else 1 - width
        for other_area in ("left", "right"):
            known = widths.get((page, other_area))
            if known and abs(known[0] - left) > 1e-9:
                c.error(join_path(at, "width"), f"disagrees with {known[1]} (the left and right areas of page {page} "
                                                "share the width: their widths must add up to 1).")
                break
        widths.setdefault((page, area), (left, join_path(at, "width")))


def _has_team_lines(section: Any) -> bool:
    return isinstance(section, dict) and (section.get("kind") in LINE_KINDS or
                                          (section.get("kind") == "field" and section.get("sides") is True))


def _check_section_print(c: Checker, section: dict, at: str, kind: str | None, options: dict, pages: int) -> int:
    """A section's `print:`. Returns its page (1 when it is not a good number)."""
    p_at = join_path(at, "print")
    value = section["print"]
    if kind == "boxes" and not section.get("more"):
        allowed = SECTION_PRINT_KEYS["*"]                  # extra boxes need a run the page can extend
    else:
        allowed = SECTION_PRINT_KEYS["*"] + SECTION_PRINT_KEYS.get(kind, ())
    lines = _has_team_lines(section)
    allowed = allowed + (("scale",) if kind in SCALE_KINDS or lines else ()) + (("join",) if lines else ())
    if c.mapping(value, p_at, allowed=allowed) is None:
        return 1
    page = c.integer(value["page"], join_path(p_at, "page"), 1, pages) if "page" in value else 1
    page = page or 1
    if "area" in value:
        c.choice(value["area"], join_path(p_at, "area"), AREAS)
    if "width" in value:
        _check_number(c, value["width"], join_path(p_at, "width"), *WIDTH_RANGE)
        if value.get("area", "full") not in ("left", "right"):
            c.error(join_path(p_at, "width"), "is for a left or right area (a full-width section has the whole page).")
    if "scale" in value:
        _check_number(c, value["scale"], join_path(p_at, "scale"), *SCALE_RANGE)
    if "numbered" in value:
        c.boolean(value["numbered"], join_path(p_at, "numbered"))
    for key in ("label", "help"):
        if key in value:
            _check_print_text(c, value[key], join_path(p_at, key), options)
    if "rows" in value and c.integer(value["rows"], join_path(p_at, "rows"), 1, 999) is not None:
        count = section.get("count")
        most = count if isinstance(count, int) and not isinstance(count, bool) else _option_max(count, options)
        if most is not None and value["rows"] > most:
            c.error(join_path(p_at, "rows"), f"more than count ({most}).")
    if "extra" in value:
        c.integer(value["extra"], join_path(p_at, "extra"), 0, MAX_EXTRA)
    if "split" in value:
        _check_split(c, value["split"], join_path(p_at, "split"), section.get("to"), pages - page + 1)
    if "prefill" in value and c.choice(value["prefill"], join_path(p_at, "prefill"), PREFILLS) is not None:
        columns = section.get("columns") if isinstance(section.get("columns"), list) else []
        if not any(isinstance(col, dict) and col.get("input") == "player" for col in columns):
            c.error(join_path(p_at, "prefill"), "needs a player column to print the names in.")
    return page


def _option_max(count: Any, options: dict) -> int | None:
    """The largest value a `{option: x}` count can take (its `max` in sport.yml), or None."""
    if isinstance(count, dict) and isinstance(options.get(count.get("option")), dict):
        most = options[count["option"]].get("max")
        return most if isinstance(most, int) else None
    return None


def _check_split(c: Checker, value: Any, at: str, to: Any, pages_left: int) -> None:
    items = c.sequence(value, at)
    if items is None:
        return
    if not items:
        c.error(at, "must list the last total of each page, like [100, 250].")
        return
    if len(items) > pages_left:
        c.error(at, f"lists {len(items)} pages, but the sheet has {pages_left} from this section's page on.")
    last = 0
    for i, n in enumerate(items):
        if c.integer(n, join_path(at, i), 1, 999) is None:
            return
        if n <= last:
            c.error(join_path(at, i), f"must be more than the total before it ({last}).")
            return
        last = n
    if isinstance(to, int) and last != to:
        c.error(join_path(at, len(items) - 1), f"must be the last total, {to} (to).")


def _check_box_print(c: Checker, box: dict, at: str, pages_left: int, options: dict | None = None) -> None:
    value = box["print"]
    if c.mapping(value, at, allowed=BOX_PRINT_KEYS) is None:
        return
    for key in ("label", "help"):
        if key in value:
            _check_print_text(c, value[key], join_path(at, key), options or {})
    if "per_page" not in value:
        return
    p_at = join_path(at, "per_page")
    if box.get("input") not in PER_PAGE_INPUTS:
        c.error(p_at, f"is only for {' and '.join(PER_PAGE_INPUTS)} boxes (circles or boxes split across pages).")
        return
    count = box.get("count")
    if not isinstance(count, int) or isinstance(count, bool):
        c.error(p_at, "needs a count that is a number, not an option.")
        return
    items = c.sequence(value["per_page"], p_at)
    if items is None:
        return
    if not items:
        c.error(p_at, f"must list how many on each page, like [{count}].")
        return
    if len(items) > pages_left:
        c.error(p_at, f"lists {len(items)} pages, but the sheet has {pages_left} from this section's page on.")
    if all(c.integer(n, join_path(p_at, i), 0, 999) is not None for i, n in enumerate(items)) \
            and sum(items) != count:
        c.error(p_at, f"adds up to {sum(items)}, not the count ({count}).")


def load_sheet_spec(folder: Path, shown: str, sport_spec: dict | None) -> tuple[dict | None, list[Problem]]:
    """Read and check `<folder>/sheet.yml` (`shown` is the folder as problems name it). (None, []) when there is
    none; (None, problems) when it has an error."""
    path = Path(folder) / SHEET_FILE
    if not path.is_file():
        return None, []
    file = f"{shown}/{SHEET_FILE}"
    spec, problems = read_yaml(path, file)
    if not problems:
        problems = check_sheet_spec(spec, file, sport_spec)
    if any(p.level == "error" for p in problems):
        return None, problems
    return spec, problems


# ------------------------------------------------------------------ resolving for one league

def resolve(spec: dict, options: dict, *, all_variants: bool = False, print: bool = False,   # noqa: A002
            undecided: Any = ()) -> dict:
    """The sheet for these league options: every `when` applied and removed, every `{option: x}` replaced by the
    option's number, every per-side path naming {side}. With `all_variants` nothing is left out for its `when`
    (every box any league could have; the tests use it). Without `print` every `print:` key is left out (the entry
    page's copy); with it every `print:` is kept with its defaults filled in (the PDF's), its words with each
    `{option}` replaced by the league's value (PLACEHOLDER for an option named in `undecided`), and the how-to's
    lines as {text, page}, those whose when/unless do not match left out. `spec` must have passed
    `check_sheet_spec`."""
    def words(text: Any) -> Any:
        if not isinstance(text, str):
            return text
        def value(m: re.Match) -> str:
            return PLACEHOLDER if m.group(1) in undecided else str(options.get(m.group(1), m.group(0)))
        return OPTION_RE.sub(value, text)

    def keep(item: dict) -> bool:
        return all_variants or when_matches(item.get("when"), options)

    def count(value: Any) -> int:
        if isinstance(value, dict):
            number = options[value["option"]]
            if not isinstance(number, int) or isinstance(number, bool):
                raise ValueError(f"the option {value['option']!r} is {number!r}, not a whole number")
            return number
        return value

    def box(item: dict) -> dict:
        out = {k: copy.deepcopy(v) for k, v in item.items() if k not in ("when", "print")}
        if "count" in out:
            out["count"] = count(out["count"])
        if print:
            out["print"] = _box_print(out, item.get("print") or {}, words)
        return out

    sections = []
    for section in spec["sections"]:
        if not keep(section):
            continue
        out = {k: copy.deepcopy(v) for k, v in section.items() if k not in ("when", "print")}
        kind = out["kind"]
        per_side = kind in PER_SIDE or (kind == "field" and out.get("sides") is True)
        if per_side and SIDE_SEGMENT not in out["path"].split("."):
            out["path"] = join_path(out["path"], SIDE_SEGMENT)
        if "count" in out:
            out["count"] = count(out["count"])
        for key in ("box", "value"):
            if key in out:
                out[key] = box(section[key])
        for key in ("fields", "columns"):
            if key in out:
                out[key] = [box(b) for b in section[key] if keep(b)]
        if "markers" in out:
            markers = out["markers"]
            markers["count"] = count(markers["count"])
            if SIDE_SEGMENT not in markers["path"].split("."):
                markers["path"] = join_path(markers["path"], SIDE_SEGMENT)
        if print:
            out["print"] = _section_print(out, section.get("print") or {}, words)
        sections.append(out)
    resolved = {"form": copy.deepcopy(spec["form"]), "blocks": list(spec["blocks"]), "sections": sections}
    if print:
        given = spec.get("print") or {}
        pages = given.get("pages", 1)
        ids = {s["id"] for s in sections}
        for out in sections:                   # a section joined to one this league leaves out stands on its own
            if out["print"].get("join") is not None and out["print"]["join"] not in ids:
                out["print"]["join"] = None
        how_to = None
        if given.get("how_to"):
            how_to = []
            for line in given["how_to"]:
                line = line if isinstance(line, dict) else {"text": line}
                if all_variants or (when_matches(line.get("when"), options) and
                                    not (line.get("unless") and when_matches(line["unless"], options))):
                    how_to.append({"text": words(line["text"]), "page": line.get("page", pages)})
        resolved["print"] = {"orient": given.get("orient", "portrait"), "pages": pages, "how_to": how_to}
        if given.get("notes"):
            resolved["print"]["notes"] = given["notes"]
    return resolved


def _section_print(section: dict, given: dict, words=lambda text: text) -> dict:
    """A resolved section's `print:` with every default filled in (docs/score-sheets-spec.md, 3)."""
    out = {"page": given.get("page", 1), "area": given.get("area", "full"), "width": given.get("width"),
           "label": words(given.get("label", section["label"])), "help": words(given.get("help", section.get("help"))),
           "scale": given.get("scale", 1)}
    kind = section["kind"]
    if _has_team_lines(section):
        out["join"] = given.get("join")
    if kind in ("rows", "log"):
        out["rows"] = min(given.get("rows", section["count"]), section["count"])
        out["numbered"] = given.get("numbered", False)
    if kind == "rows":
        out["prefill"] = given.get("prefill")
    if kind == "boxes":
        out["extra"] = given.get("extra", 1) if section.get("more") else 0
    if kind == "running":
        out["split"] = list(given.get("split", [section["to"]]))
    return out


def _box_print(box: dict, given: dict, words=lambda text: text) -> dict:
    """A resolved box's `print:`: label None when the box has no print.label (its heading is then short, or label)."""
    out = {"label": words(given.get("label")), "help": words(given.get("help"))}
    if box["input"] in PER_PAGE_INPUTS:
        per_page = list(given.get("per_page", [box["count"]]))
        if sum(per_page) != box["count"]:
            raise ValueError(f"print.per_page {per_page} does not add up to the count {box['count']}")
        out["per_page"] = per_page
    return out


# ------------------------------------------------------------------ boxes as path patterns

@dataclass(frozen=True)
class BoxPattern:
    """One box of a resolved sheet. `segments` are ("key", name), ("side",) or ("index", first, last) with `last`
    None for a run the page may extend; `template` is the path with {side}, {row}, {n} or {number}."""
    template: str
    segments: tuple[tuple, ...]
    input: str
    section: str

    @property
    def compound(self) -> bool:
        """The box's value is a list whose items are not boxes of their own (hockey's assists)."""
        return self.input in COMPOUND_INPUTS


def _segments(path: str) -> list[tuple]:
    return [("side",) if p == SIDE_SEGMENT else ("key", p) for p in path.split(".")]


def box_patterns(resolved: dict) -> list[BoxPattern]:
    """Every box of a resolved sheet, in reading order."""
    out: list[BoxPattern] = []

    def add(segments: list[tuple], template: str, box: dict, section: str) -> None:
        out.append(BoxPattern(template, tuple(segments), box["input"], section))

    for s in resolved["sections"]:
        kind, path, sid = s["kind"], s["path"], s["id"]
        base = _segments(path)
        if kind == "field":
            add(base, path, s["box"], sid)
        elif kind == "record":
            for f in s["fields"]:
                add(base + [("key", f["key"])], join_path(path, f["key"]), f, sid)
        elif kind == "boxes":
            last = None if s.get("more") else s["count"] - 1
            add(base + [("index", 0, last)], join_path(path, "{n}"), s["box"], sid)
        elif kind in ("rows", "log"):
            word = "{row}" if kind == "rows" else "{n}"
            for col in s["columns"]:
                add(base + [("index", 0, s["count"] - 1), ("key", col["key"])], join_path(path, word, col["key"]), col, sid)
                if col["input"] == "player" and col.get("write_in"):       # the name of someone not in players.yml
                    add(base + [("index", 0, s["count"] - 1), ("key", col["write_in"])],
                        join_path(path, word, col["write_in"]), {"input": "text"}, sid)
        elif kind == "running":
            add(base + [("index", 1, s["to"])], join_path(path, "{number}"), s["value"], sid)
            if "markers" in s:
                m = s["markers"]
                add(_segments(m["path"]) + [("index", 0, m["count"] - 1)], join_path(m["path"], "{n}"),
                    {"input": "count"}, sid)
    return out


_INDEX_RE = re.compile(r"^(0|[1-9][0-9]*)$")


def _segment_matches(segment: tuple, part: str) -> bool:
    if segment[0] == "key":
        return part == segment[1]
    if segment[0] == "side":
        return part in SIDES
    if not _INDEX_RE.fullmatch(part):
        return False
    n = int(part)
    return n >= segment[1] and (segment[2] is None or n <= segment[2])


def matches(pattern: BoxPattern, path: str) -> bool:
    """True when `path` (relative to `sheet`) is exactly this box (an instance of it)."""
    parts = path.split(".") if path else []
    return len(parts) == len(pattern.segments) and all(map(_segment_matches, pattern.segments, parts))


def find_box(patterns: list[BoxPattern], path: str) -> BoxPattern | None:
    """The box `path` names: the box itself, or a box of a compound input that holds it (`goals.0.assists.1` is in
    the box `goals.{n}.assists`). None when no box of the sheet holds it."""
    parts = path.split(".") if path else []
    for pattern in patterns:
        if matches(pattern, path):
            return pattern
        n = len(pattern.segments)
        if pattern.compound and len(parts) > n and matches(pattern, ".".join(parts[:n])):
            return pattern
    return None


def holds(patterns: list[BoxPattern], path: str) -> bool:
    """True when `path` names a box or a place that holds boxes (a section, a side, a row): every box
    of the sheet under it counts. `""` (the sheet) always holds boxes."""
    parts = path.split(".") if path else []
    return any(len(parts) <= len(p.segments) and all(map(_segment_matches, p.segments, parts)) for p in patterns) \
        or find_box(patterns, path) is not None
