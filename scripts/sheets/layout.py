"""The engine (docs/score-sheets-spec.md, 2.2 to 2.6): a planned sheet (print.json) and one game, or none for the
blank, become pages of placed boxes and drawing items. draw.py draws exactly these; the tests read them; the boxes are
the geometry file.

    layout(plan, game=None) -> Layout
    geometry(plan) -> dict                     the entry of geometry.json for this sheet (see make_sheets.py)

Coordinates are points from the top-left corner of the sheet area (210 x 279 mm, the area Letter and A4 share, turned
for landscape); draw.py centres that area on the paper. Every rect is [x, y, width, height].

A Layout has `pages` (each a Page with `items`, the drawing, and `boxes`, the sheet's boxes on it), `header` (the
boxes of the header: date, time ... checked_by) and `size`. A Box is one box of sheet.yml as printed: its concrete
`path` (`players.home.3.ft`), its `pattern` (`players.{side}.{row}.ft`), section id, input, page, rect, and, for
inputs drawn as several small boxes (side, choice as a field, tick, tally, marks, numbers), the `cells` (a `first`
number for circles split over pages, `values` for the cells of a side or choice). A box printed again on a later page
to say whose row it is (the # and name beside split free-throw circles) has `repeat: true`.

The pages follow `print:`. A section starts on its `page` (or later, when the pages before it are full), in its area
(full width, or a left and a right column); a table, the running score and the how-to continue on the next page when
they do not fit, and a page past `print.pages` is added only when everything does not fit (the fit test fails then).
The layout never depends on the game: a per-game sheet and the blank have the same boxes in the same places.

The engine never tests the sport: it reads kinds, inputs and `print:` keys.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Any, Callable

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from scripts.sheets import style as S

SIDE_LETTERS = {"home": "H", "away": "V"}
INF = 1e9


# ------------------------------------------------------------------ fonts and widths

def register_fonts() -> None:
    known = set(pdfmetrics.getRegisteredFontNames())
    for name, file in S.FONTS.items():
        if name not in known:
            pdfmetrics.registerFont(TTFont(name, str(S.FONT_DIR / file)))


def text_width(s: str, font: str, size: float) -> float:
    return pdfmetrics.stringWidth(s, font, size)


def fit_size(s: str, font: str, size: float, max_w: float, min_size: float) -> float:
    """The largest size from `size` down to `min_size` (in half points) at which `s` fits `max_w`."""
    while size > min_size and text_width(s, font, size) > max_w:
        size = max(min_size, size - 0.5)
    return size


def _digit_w() -> float:
    return text_width("0", "Body", S.WRITE_SIZE)


def _letter_w() -> float:
    letters = "abcdefghijklmnopqrstuvwxyz"
    return text_width(letters, "Body", S.WRITE_SIZE) / len(letters)


def digits_w(n: int) -> float:
    """A box for `n` handwritten digits."""
    return max(S.MIN_DIGIT_W, float(round(n * _digit_w() + 2 * S.PAD)))


def letters_w(n: int) -> float:
    """A line for `n` handwritten letters."""
    return float(round(n * _letter_w() + 2 * S.PAD))


def cells_w(n: int) -> float:
    return n * S.CELL + max(n - 1, 0) * S.CELL_GAP


# ------------------------------------------------------------------ what is placed

@dataclass
class Box:
    path: str
    pattern: str
    section: str
    input: str
    rect: list[float]
    page: int = 0
    cells: list[list[float]] | None = None
    first: int | None = None
    values: list | None = None
    repeat: bool = False

    def moved(self, dx: float, dy: float) -> "Box":
        out = copy.copy(self)
        out.rect = _move(self.rect, dx, dy)
        out.cells = [_move(c, dx, dy) for c in self.cells] if self.cells is not None else None
        return out

    def as_json(self) -> dict:
        out: dict[str, Any] = {"path": self.path, "pattern": self.pattern, "section": self.section,
                               "input": self.input, "page": self.page, "rect": _round(self.rect)}
        if self.cells is not None:
            out["cells"] = [_round(c) for c in self.cells]
        if self.first is not None:
            out["first"] = self.first
        if self.values is not None:
            out["values"] = self.values
        if self.repeat:
            out["repeat"] = True
        return out


@dataclass
class HeaderBox:
    key: str
    label: str
    rect: list[float]
    page: int

    def as_json(self) -> dict:
        return {"key": self.key, "page": self.page, "rect": _round(self.rect)}


def _move(rect: list[float], dx: float, dy: float) -> list[float]:
    return [rect[0] + dx, rect[1] + dy, rect[2], rect[3]]


def _round(rect: list[float]) -> list[float]:
    return [round(v, 2) for v in rect]


@dataclass
class Block:
    """Something placed, in its own coordinates (top-left 0, 0)."""
    w: float
    h: float
    items: list[dict] = field(default_factory=list)
    boxes: list[Box] = field(default_factory=list)

    def rect(self, x, y, w, h, weight=S.LIGHT, fill=None, stroke=True):
        self.items.append({"t": "rect", "r": [x, y, w, h], "lw": weight, "fill": fill, "stroke": stroke})

    def line(self, x1, y1, x2, y2, weight=S.LIGHT):
        self.items.append({"t": "line", "p": [x1, y1, x2, y2], "lw": weight})

    def circle(self, cx, cy, r, weight=S.LIGHT):
        self.items.append({"t": "circle", "c": [cx, cy, r], "lw": weight})

    def text(self, x, y, s, font, size, *, anchor="l", grey=S.INK, max_w=None, min_size=None):
        """Text with its baseline at y. With `max_w` it is shrunk (to `min_size` at most) to fit; the fit test
        checks every text with a max_w."""
        if s in (None, ""):
            return
        s = str(s)
        if max_w is not None:
            size = fit_size(s, font, size, max_w, min_size or size)
        self.items.append({"t": "text", "x": x, "y": y, "s": s, "font": font, "size": size, "anchor": anchor,
                           "grey": grey, "max_w": max_w})

    def put(self, other: "Block", dx: float, dy: float) -> None:
        self.items.extend(_move_item(i, dx, dy) for i in other.items)
        self.boxes.extend(b.moved(dx, dy) for b in other.boxes)


def _move_item(item: dict, dx: float, dy: float) -> dict:
    out = dict(item)
    if "r" in out:
        out["r"] = _move(out["r"], dx, dy)
    if "p" in out:
        x1, y1, x2, y2 = out["p"]
        out["p"] = [x1 + dx, y1 + dy, x2 + dx, y2 + dy]
    if "c" in out:
        cx, cy, r = out["c"]
        out["c"] = [cx + dx, cy + dy, r]
    if out["t"] == "text":
        out["x"] += dx
        out["y"] += dy
    return out


@dataclass
class Page:
    number: int
    items: list[dict] = field(default_factory=list)
    boxes: list[Box] = field(default_factory=list)


@dataclass
class Layout:
    size: tuple[float, float]
    orient: str
    pages: list[Page]
    header: list[HeaderBox]
    declared_pages: int

    @property
    def boxes(self) -> list[Box]:
        return [b for p in self.pages for b in p.boxes]

    def texts(self) -> list[dict]:
        return [i for p in self.pages for i in p.items if i["t"] == "text"]


# ------------------------------------------------------------------ the game's words

class Ctx:
    """What a piece needs to know about the sheet and the game (None: the blank)."""

    def __init__(self, plan: dict, game: dict | None):
        self.plan = plan
        self.sheet = plan["sheet"]
        self.game = game
        self.order = list(plan["sides_order"])
        self.words = plan["words"]

    def side_name(self, side: str) -> str:
        if self.game:
            return self.game[side]["name"]
        return self.words["home"] if side == "home" else self.words["visitors"]

    def side_code(self, side: str) -> str:
        return self.game[side]["code"] if self.game else SIDE_LETTERS[side]

    def roster(self, side: str) -> list[dict]:
        return (self.game or {}).get(side, {}).get("players") or []


def _sub(path: str, side: str) -> str:
    return path.replace("{side}", side)


def _heading(box: dict) -> str:
    """A column's printed heading: its print.label when it has one, else short, else label."""
    return (box.get("print") or {}).get("label") or box.get("short") or box.get("label") or ""


# ------------------------------------------------------------------ table columns

@dataclass
class Col:
    key: str
    heading: str
    box: dict
    width: float
    flex: bool = False
    first: int = 1                         # tally/marks: the number of the first cell in this part
    cells: int = 0                         # tally/marks/numbers: how many cells in this part
    repeat: bool = False
    text: Callable[[int], str] | None = None
    # a column of a joined table (print.join): its own section, and its path for a side
    section: str | None = None
    path_of: Callable[[str], str] | None = None
    pattern: str | None = None
    base: float = 0.0                      # the width before print.scale: a table too wide gives back down to it


def input_width(box: dict, cells: int | None = None) -> tuple[float, bool]:
    """(width, flexible) of a box drawn in a table cell or a field."""
    kind = box["input"]
    size = box.get("size")
    if kind in ("count", "int"):
        if size is None:
            size = len(str(box["max"])) if isinstance(box.get("max"), int) else 2
        return digits_w(size), False
    if kind == "jersey":
        return digits_w(size or 2), False
    if kind == "time":
        return digits_w(size or 5), False
    if kind in ("player", "text"):
        return letters_w(size or S.TEXT_SIZE_DEFAULT), True
    if kind == "side":
        code = text_width("WWWW", "CondSemi", S.SMALL)
        return float(round(2 * (S.TICK + 2 + code) + 2 + 2 * S.PAD)), False
    if kind == "choice":
        longest = max(text_width(str(v), "Body", S.WRITE_SIZE) for v in _choice_words(box))
        return float(round(longest + 2 * S.PAD)), False
    if kind == "tick":
        return S.TICK + 2 * S.PAD, False
    if kind in ("tally", "marks"):
        n = box["count"] if cells is None else cells
        return cells_w(n) + 2 * S.PAD, False
    if kind == "numbers":
        return box["count"] * digits_w(box.get("size") or 2), False
    raise ValueError(f"no width for the input {kind!r}")


def _choice_words(box: dict) -> list[str]:
    labels = box.get("labels")
    return [str(v) for v in (labels if labels else box["values"])]


def make_col(box: dict, *, cells: int | None = None, first: int = 1, repeat: bool = False,
             heading: str | None = None, text=None, scale: float = 1) -> Col:
    width, flex = input_width(box, cells)
    heading = _heading(box) if heading is None else heading
    least = float(math.ceil(text_width(heading, "CondSemi", S.COLHEAD_MIN) + 4))
    base = max(width, least)
    if not flex and box["input"] not in ("side", "tick", "tally", "marks"):
        width = float(round(width * scale))           # print.scale: more room to write (ticks and circles keep size)
    n = cells if cells is not None else (box.get("count") or 0)
    return Col(box.get("key", ""), heading, box, max(width, least), flex, first, n, repeat, text, base=base)


def draw_cell(blk: Block, ctx: Ctx, col: Col, x: float, y: float, w: float, h: float, *, path: str, pattern: str,
              section: str, text: str | None = None) -> None:
    """One box in a table cell: what a pen needs, plus the Box."""
    kind = col.box["input"]
    box = Box(path, pattern, section, kind, [x, y, w, h], repeat=col.repeat)
    cy = y + h / 2
    if kind == "side":
        cells, values = [], []
        cx = x + S.PAD
        for side in ctx.order:
            r = [cx, cy - S.TICK / 2, S.TICK, S.TICK]
            blk.rect(*r, weight=S.LIGHT)
            code_w = text_width("WWWW", "CondSemi", S.SMALL)
            blk.text(cx + S.TICK + 1.5, cy + 2.2, ctx.side_code(side), "CondSemi", S.SMALL, grey=S.LABEL,
                     max_w=code_w, min_size=4.5)
            cells.append(r)
            values.append(side)
            cx += S.TICK + 2 + code_w + 2
        box.cells, box.values = cells, values
    elif kind == "tick":
        r = [x + (w - S.TICK) / 2, cy - S.TICK / 2, S.TICK, S.TICK]
        blk.rect(*r, weight=S.LIGHT)
        box.cells = [r]
    elif kind in ("tally", "marks"):
        cells = []
        cx = x + (w - cells_w(col.cells)) / 2
        for _ in range(col.cells):
            r = [cx, cy - S.CELL / 2, S.CELL, S.CELL]
            if kind == "marks":
                blk.circle(cx + S.CELL / 2, cy, S.CELL / 2, weight=S.LIGHT)
            else:
                blk.rect(*r, weight=S.LIGHT)
            cells.append(r)
            cx += S.CELL + S.CELL_GAP
        box.cells, box.first = cells, col.first
    elif kind == "numbers":
        n = col.box["count"]
        cw = w / n
        box.cells = [[x + i * cw, y, cw, h] for i in range(n)]
        for i in range(1, n):
            blk.line(x + i * cw, y + 2, x + i * cw, y + h - 2, weight=S.LIGHT)
    elif kind == "time":
        blk.text(x + w / 2, y + h - 4, ":", "Cond", S.WRITE_SIZE * 0.8, anchor="c", grey=S.FAINT)
    if text not in (None, ""):
        anchor = "l" if kind in ("player", "text") else "c"
        tx = x + S.PAD if anchor == "l" else x + w / 2
        blk.text(tx, _baseline(y, h), text, "BodySemi", S.VALUE_SIZE, anchor=anchor, max_w=w - 2 * S.PAD,
                 min_size=S.VALUE_MIN)
    blk.boxes.append(box)


# ------------------------------------------------------------------ pieces

class Piece:
    page: int = 1
    area: str = "full"
    order: tuple = ()
    width_share: float | None = None        # print.width: the area's share of the page's width

    def render(self, ctx: Ctx, width: float, avail: float) -> tuple[Block | None, "Piece | None"]:
        raise NotImplementedError

    def natural_width(self, ctx: Ctx) -> float:
        return 0.0


def heading_bar(blk: Block, w: float, label: str) -> None:
    blk.rect(0, 0, w, S.HEAD_H, weight=S.LIGHT, fill=S.FILL, stroke=False)
    blk.text(S.PAD, S.HEAD_H - 3.2, label, "Cond", S.HEADING_SIZE, max_w=w - 2 * S.PAD, min_size=6)


def _baseline(y: float, h: float) -> float:
    """The baseline of printed text in a row from y, h high: 4.2 pt above the bottom of a plain row, centred in a
    taller one (print.scale)."""
    return y + h / 2 + S.ROW_H / 2 - 4.2


@dataclass
class Row:
    path: Callable[[str], str]               # column key -> concrete path
    pattern: Callable[[str], str]
    label: str | None = None                 # the row's label (a record's team, a row's number), not a box
    index: int = 0                           # the row's number in its section (pre-printed names)
    side: str | None = None                  # the team of a line (joined tables: each column has its own path)


class TablePiece(Piece):
    """A table: an optional heading, a row of column headings, then rows of boxes. `label_w` > 0 adds a first
    column of row labels (a record's teams)."""

    def __init__(self, section: str, title: str | None, cols: list[Col], rows: list[Row], *, page: int, area: str,
                 order: tuple, split: bool, stretch: bool, label_w: float = 0.0, continued: str | None = None,
                 min_w: float = 0.0, row_h: float = S.ROW_H, numbered: bool = False,
                 groups: list[tuple[str, int]] | None = None, width_share: float | None = None):
        self.section, self.title, self.cols, self.rows = section, title, cols, rows
        self.page, self.area, self.order = page, area, order
        self.split, self.stretch, self.label_w, self.continued = split, stretch, label_w, continued
        self.min_w = min_w                  # room for a title that names a team (never from the game's own names)
        self.row_h = row_h                  # S.ROW_H, times print.scale
        self.numbered = numbered            # the label column holds the rows' numbers (print.numbered)
        self.groups = groups or []          # a joined table: (title, first column) of each section after the first
        self.width_share = width_share

    def natural_width(self, ctx: Ctx) -> float:
        return max(self.min_w, self.label_w + sum(c.base or c.width for c in self.cols))

    def widths(self, width: float) -> list[float]:
        """The columns' widths in `width`: columns print.scale made wider give some back when the table is too wide
        (never below their width before it); a table that stretches gives the spare room to its flexible columns
        (names, text), or, with none, the same to every column; else a table grows only as far as its title needs."""
        widths = [c.width for c in self.cols]
        over = self.label_w + sum(widths) - width
        extra = [c.width - (c.base or c.width) for c in self.cols]
        if over > 0 and sum(extra) > 0:
            cut = min(1.0, over / sum(extra))
            widths = [w - e * cut for w, e in zip(widths, extra)]
        spare = width - self.label_w - sum(widths)
        flex = [i for i, c in enumerate(self.cols) if c.flex]
        if self.stretch and spare > 0 and flex:
            total = sum(widths[i] for i in flex)
            for i in flex:
                widths[i] += spare * widths[i] / total
        elif self.stretch and spare > 0:
            widths = [w + spare / len(widths) for w in widths]
        elif spare > 0 and self.label_w + sum(widths) < self.min_w:
            grow = min(spare, self.min_w - self.label_w - sum(widths)) / len(widths)
            widths = [w + grow for w in widths]
        return widths

    def head_h(self) -> float:
        return (S.HEAD_H if self.title else 0) + S.COLHEAD_H

    def render(self, ctx: Ctx, width: float, avail: float):
        fit = int((avail - self.head_h()) // self.row_h)
        n = len(self.rows)
        if fit >= n:
            take = n
        elif self.split and fit >= min(3, n):
            take = fit
        else:
            return None, self
        rest = None
        if take < n:
            rest = copy.copy(self)
            rest.rows = self.rows[take:]
            rest.title = self.continued or self.title
        widths = self.widths(width)
        tw = self.label_w + sum(widths)
        rh = self.row_h
        blk = Block(tw, self.head_h() + take * rh)
        y = 0.0
        starts = [self.label_w + sum(widths[:k]) for k in range(len(widths) + 1)]
        group_at = {first: title for title, first in self.groups}
        if self.title:
            heading_bar(blk, tw, None if self.groups else self.title)
            if self.groups:                 # the first title only as far as the first joined section, then theirs
                bounds = [0] + [first for _, first in self.groups] + [len(widths)]
                titles = [self.title] + [title for title, _ in self.groups]
                for k, title in enumerate(titles):
                    x0 = 0.0 if k == 0 else starts[bounds[k]]
                    blk.text(x0 + S.PAD, S.HEAD_H - 3.2, title, "Cond", S.HEADING_SIZE,
                             max_w=starts[bounds[k + 1]] - x0 - 2 * S.PAD, min_size=6)
            y = S.HEAD_H
        # column headings (none under a joined section's title when its one column would only say it again)
        for k, (col, w) in enumerate(zip(self.cols, widths)):
            alone = k in group_at and (k + 1 == len(self.cols) or k + 1 in group_at)
            if alone and col.heading == group_at[k]:
                continue
            blk.text(starts[k] + w / 2, y + S.COLHEAD_H - 3, col.heading, "CondSemi", S.COLHEAD_SIZE, anchor="c",
                     grey=S.LABEL, max_w=w - 2, min_size=S.COLHEAD_MIN)
        top = y + S.COLHEAD_H
        for i, row in enumerate(self.rows[:take]):
            ry = top + i * rh
            if self.label_w and self.numbered:
                blk.text(self.label_w / 2, _baseline(ry, rh), row.label, "Cond", S.TOTAL_SIZE + 1, anchor="c",
                         grey=S.LABEL, max_w=self.label_w - 2, min_size=5)
            elif self.label_w:
                blk.text(S.PAD, _baseline(ry, rh), row.label, "BodySemi", S.VALUE_SIZE, max_w=self.label_w - 2 * S.PAD,
                         min_size=S.VALUE_MIN)
            for k, (col, w) in enumerate(zip(self.cols, widths)):
                text = col.text(row.index) if col.text else None
                if col.path_of is not None:
                    path, pattern = col.path_of(row.side), col.pattern
                else:
                    path, pattern = row.path(col.key), row.pattern(col.key)
                draw_cell(blk, ctx, col, starts[k], ry, w, rh, path=path, pattern=pattern,
                          section=col.section or self.section, text=text)
        # the grid
        bottom = top + take * rh
        blk.line(0, top, tw, top, weight=S.LIGHT)
        for i in range(1, take):
            blk.line(0, top + i * rh, tw, top + i * rh, weight=S.LIGHT)
        for k in range(1, len(widths)):
            blk.line(starts[k], y, starts[k], bottom, weight=S.HEAVY if k in group_at else S.LIGHT)
        if self.label_w:
            blk.line(self.label_w, y, self.label_w, bottom, weight=S.LIGHT)
        if self.groups:                     # the joined sections' titles sit in the bar: mark where each begins
            for _, first in self.groups:
                blk.line(starts[first], 0, starts[first], y, weight=S.HEAVY)
        blk.rect(0, y, tw, bottom - y, weight=S.HEAVY)
        return blk, rest


class PairPiece(Piece):
    """Two teams' tables side by side, split together."""

    def __init__(self, left: TablePiece, right: TablePiece):
        self.left, self.right = left, right
        self.page, self.area, self.order = left.page, left.area, left.order
        self.width_share = left.width_share

    def natural_width(self, ctx: Ctx) -> float:
        return self.left.natural_width(ctx) + S.COL_GAP + self.right.natural_width(ctx)

    def render(self, ctx: Ctx, width: float, avail: float):
        half = (width - S.COL_GAP) / 2
        a, rest_a = self.left.render(ctx, half, avail)
        if a is None:
            return None, self
        b, rest_b = self.right.render(ctx, half, avail)
        if b is None or (rest_a is None) != (rest_b is None):
            return None, self
        blk = Block(width, max(a.h, b.h))
        blk.put(a, 0, 0)
        blk.put(b, half + S.COL_GAP, 0)
        rest = PairPiece(rest_a, rest_b) if rest_a is not None else None
        return blk, rest


class FieldsPiece(Piece):
    """Fields (one box each, or a side or choice to tick or circle) on lines, as many on a line as fit."""

    def __init__(self, fields: list[dict], *, page: int, area: str, order: tuple):
        self.fields, self.page, self.area, self.order = fields, page, area, order

    def render(self, ctx: Ctx, width: float, avail: float):
        parts = [self._field(ctx, f) for f in self.fields]
        line_h = S.ROW_H + 6
        lines: list[list[Block]] = [[]]
        used = 0.0
        for part in parts:
            if lines[-1] and used + S.FIELD_GAP + part.w > width:
                lines.append([])
                used = 0.0
            used += (S.FIELD_GAP if lines[-1] else 0) + part.w
            lines[-1].append(part)
        h = len(lines) * line_h - 6
        if h > avail:
            return None, self
        blk = Block(width, h)
        for i, line in enumerate(lines):
            x = 0.0
            for part in line:
                blk.put(part, x, i * line_h)
                x += part.w + S.FIELD_GAP
        return blk, None

    def _field(self, ctx: Ctx, s: dict) -> Block:
        box = s["box"]
        kind = box["input"]
        label = s["print"]["label"]
        lw = text_width(label, "CondSemi", 8.5) + 5
        h = S.ROW_H
        blk = Block(0, h)
        blk.text(0, h - 4.2, label, "CondSemi", 8.5, grey=S.LABEL)
        x = lw
        b = Box(s["path"], s["path"], s["id"], kind, [x, 0, 0, h])
        if kind == "side":
            cells, values = [], []
            name_w = 0.0
            for side in ctx.order:
                r = [x, (h - S.TICK) / 2, S.TICK, S.TICK]
                blk.rect(*r, weight=S.HEAVY)
                cells.append(r)
                values.append(side)
                name_w = S.TEAM_COL
                blk.text(x + S.TICK + 3, h - 4.2, ctx.side_name(side), "BodySemi", S.VALUE_SIZE, max_w=name_w,
                         min_size=S.VALUE_MIN)
                x += S.TICK + 3 + name_w + 6
            b.cells, b.values = cells, values
        elif kind == "tick":
            r = [x, (h - S.TICK) / 2, S.TICK, S.TICK]
            blk.rect(*r, weight=S.HEAVY)
            b.cells = [r]
            x += S.TICK
        elif kind == "choice":
            cells, values = [], []
            for value, word in zip(box["values"], _choice_words(box)):
                w = text_width(word, "Body", 8) + 2 * S.PAD + 2
                r = [x, 1.5, w, h - 3]
                blk.text(x + w / 2, h - 4.5, word, "Body", 8, anchor="c")
                cells.append(r)
                values.append(value)
                x += w + 2
            note = "(circle one)"
            blk.text(x + 2, h - 4.5, note, "Body", S.SMALL, grey=S.LABEL)
            x += text_width(note, "Body", S.SMALL) + 2
            b.cells, b.values = cells, values
        else:
            col = make_col(box, heading="")
            w = col.width
            if kind in ("tally", "marks", "numbers"):
                inner = Block(w, h)
                draw_cell(inner, ctx, col, 0, 0, w, h, path=s["path"], pattern=s["path"], section=s["id"])
                inner.rect(0, 0, w, h, weight=S.HEAVY)
                b = inner.boxes[0]
                blk.put(Block(0, 0, inner.items, []), x, 0)
                b = b.moved(x, 0)
            else:
                blk.rect(x, 0, w, h, weight=S.HEAVY)
                if kind == "time":
                    blk.text(x + w / 2, h - 4, ":", "Cond", S.WRITE_SIZE * 0.8, anchor="c", grey=S.FAINT)
            x += w
        b.rect = [lw, 0, x - lw, h] if kind != "side" else [lw, 0, x - lw - 6, h]
        blk.boxes.append(b)
        blk.w = x
        return blk


class RunningPiece(Piece):
    """Part of a running score: totals `first` to `last`, in columns down the page; each total printed between the
    two teams' boxes (the first side of sides_order on the left)."""

    def __init__(self, s: dict, first: int, last: int, *, page: int, area: str, order: tuple, title: str):
        self.s, self.first, self.last = s, first, last
        self.page, self.area, self.order, self.title = page, area, order, title

    def render(self, ctx: Ctx, width: float, avail: float):
        s = self.s
        box_w = input_width(s["value"])[0]
        num_w = float(math.ceil(text_width("888", "Cond", S.TOTAL_SIZE) + 4))
        group = 2 * box_w + num_w
        gap = 5.0
        groups = max(1, int((width + gap) // (group + gap)))
        count = self.last - self.first + 1
        rows = math.ceil(count / groups)
        fit = int((avail - S.HEAD_H - S.COLHEAD_H) // S.ROW_H)
        if fit < 1:
            return None, self
        rest = None
        if rows > fit:
            if fit < 3:
                return None, self
            rows = fit
            take = groups * rows
            rest = RunningPiece(s, self.first + take, self.last, page=self.page, area=self.area,
                                order=self.order, title=self.title)
            count = take
        used = math.ceil(count / rows)
        blk = Block(width, S.HEAD_H + S.COLHEAD_H + rows * S.ROW_H)
        heading_bar(blk, width, f"{self.title} {self.first}-{self.first + count - 1}")
        base = s["path"]
        top = S.HEAD_H + S.COLHEAD_H
        for j in range(used):
            gx = j * (group + gap)
            n_here = min(rows, count - j * rows)
            # column headings: the two sides' codes over their boxes
            for k, side in enumerate(ctx.order):
                bx = gx + (0 if k == 0 else box_w + num_w)
                blk.text(bx + box_w / 2, S.HEAD_H + S.COLHEAD_H - 3, ctx.side_code(side), "CondSemi", S.COLHEAD_SIZE,
                         anchor="c", grey=S.LABEL, max_w=box_w - 1, min_size=4.5)
            blk.rect(gx + box_w, top, num_w, n_here * S.ROW_H, fill=S.FILL, stroke=False)
            for i in range(n_here):
                number = self.first + j * rows + i
                ry = top + i * S.ROW_H
                blk.text(gx + box_w + num_w / 2, ry + S.ROW_H - 4.5, str(number), "Cond", S.TOTAL_SIZE, anchor="c")
                for k, side in enumerate(ctx.order):
                    bx = gx + (0 if k == 0 else box_w + num_w)
                    blk.boxes.append(Box(f"{_sub(base, side)}.{number}", f"{base}.{{number}}", s["id"],
                                         s["value"]["input"], [bx, ry, box_w, S.ROW_H]))
                if i:
                    blk.line(gx, ry, gx + group, ry, weight=S.LIGHT)
            blk.line(gx + box_w, top, gx + box_w, top + n_here * S.ROW_H, weight=S.LIGHT)
            blk.line(gx + box_w + num_w, top, gx + box_w + num_w, top + n_here * S.ROW_H, weight=S.LIGHT)
            blk.rect(gx, top, group, n_here * S.ROW_H, weight=S.HEAVY)
        return blk, rest


class NotesPiece(Piece):
    """print.notes: ruled lines to write on, above the how-to. Not boxes of the sheet (the game file's `notes`)."""

    def __init__(self, lines: int, *, page: int):
        self.lines, self.page, self.area, self.order = lines, page, "full", (10 ** 6 - 1,)

    def render(self, ctx: Ctx, width: float, avail: float):
        h = S.HEAD_H + self.lines * S.NOTE_LINE
        if h > avail:
            return None, self
        blk = Block(width, h)
        heading_bar(blk, width, "Notes")
        for i in range(1, self.lines + 1):
            y = S.HEAD_H + i * S.NOTE_LINE
            blk.line(0, y, width, y, weight=S.LIGHT)
        return blk, None


class HowToPiece(Piece):
    def __init__(self, lines: list[str], *, page: int, title: str = "How to fill in this sheet"):
        self.lines, self.page, self.area, self.order, self.title = lines, page, "full", (10 ** 6,), title

    def render(self, ctx: Ctx, width: float, avail: float):
        wrapped: list[tuple[str, bool]] = []
        for line in self.lines:
            for k, part in enumerate(_wrap(line, "Body", S.HOWTO_SIZE, width - 14)):
                wrapped.append((part, k == 0))
        fit = int((avail - S.HEAD_H - 4) // S.HOWTO_LINE)
        if fit < min(2, len(wrapped)):
            return None, self
        take = min(fit, len(wrapped))
        rest = None
        if take < len(wrapped):
            rest_lines = []
            # carry the rest on as whole lines: re-join the wrapped parts of a line cut in the middle
            for part, starts in wrapped[take:]:
                if starts or not rest_lines:
                    rest_lines.append(part)
                else:
                    rest_lines[-1] += " " + part
            rest = HowToPiece(rest_lines, page=self.page, title=self.title + " (continued)")
        blk = Block(width, S.HEAD_H + 4 + take * S.HOWTO_LINE)
        heading_bar(blk, width, self.title)
        for i, (part, starts) in enumerate(wrapped[:take]):
            y = S.HEAD_H + 2 + (i + 1) * S.HOWTO_LINE - 2
            if starts:
                blk.text(4, y, "\u2022", "Body", S.HOWTO_SIZE, grey=S.LABEL)
            blk.text(12, y, part, "Body", S.HOWTO_SIZE, grey=S.LABEL, max_w=width - 12)
        return blk, rest


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    for word in words:
        if lines and text_width(lines[-1] + " " + word, font, size) <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines or [""]


# ------------------------------------------------------------------ sections -> pieces

def area_widths(width: float, share: float | None) -> tuple[float, float]:
    """(left, right): the widths of the two areas of a page `width` wide; `share` is the left's (print.width)."""
    left = round((width - S.COL_GAP) * (0.5 if share is None else share), 2)
    return left, width - S.COL_GAP - left


def _area_width(area: str, width: float, share: float | None) -> float:
    if area == "full":
        return width
    left, right = area_widths(width, share)
    return left if area == "left" else right


def page_shares(sheet: dict) -> dict[int, float]:
    """{page: the left area's share of the width} for each page where a section gives print.width."""
    out: dict[int, float] = {}
    for s in sheet["sections"]:
        p = s["print"]
        if p.get("width") is not None and not p.get("join") and p["area"] in ("left", "right"):
            out.setdefault(p["page"], p["width"] if p["area"] == "left" else round(1 - p["width"], 6))
    return out


def build_pieces(ctx: Ctx, width: float) -> list[Piece]:
    pieces: list[Piece] = []
    shares = page_shares(ctx.sheet)
    sections = ctx.sheet["sections"]
    joined = {}                                  # target id -> the sections joined to it (print.join), in file order
    for s in sections:
        if s["print"].get("join"):
            joined.setdefault(s["print"]["join"], []).append(s)
    for index, s in enumerate(sections):
        p = s["print"]
        if p.get("join"):
            continue
        page, area = p["page"], p["area"]
        kind = s["kind"]
        order = (index,)
        share = shares.get(page)
        before = len(pieces)
        if kind == "field" and not s.get("sides"):
            pieces.append(FieldsPiece([s], page=page, area=area, order=order))
        elif kind in ("record", "boxes", "field"):
            pieces.append(_line_table(ctx, [s] + joined.get(s["id"], []), page, area, order))
        elif kind == "rows":
            pieces.extend(_rows_pieces(ctx, s, page, area, order, _area_width(area, width, share)))
        elif kind == "log":
            cols = [make_col(c, scale=p["scale"]) for c in s["columns"]]
            rows = []
            for n in range(p["rows"]):
                rows.append(Row(lambda k, n=n, path=s["path"]: f"{path}.{n}.{k}",
                                lambda k, path=s["path"]: f"{path}.{{n}}.{k}", label=str(n + 1)))
            pieces.append(TablePiece(s["id"], p["label"], cols, rows, page=page, area=area, order=order,
                                     split=True, stretch=True, continued=f"{p['label']} (continued)",
                                     row_h=S.ROW_H * p["scale"], numbered=p["numbered"],
                                     label_w=S.NUM_COL if p["numbered"] else 0.0))
        elif kind == "running":
            first = 1
            for k, last in enumerate(p["split"]):
                pieces.append(RunningPiece(s, first, last, page=page + k, area=area, order=(index, k),
                                           title=p["label"]))
                first = last + 1
        else:
            raise ValueError(f"no layout for the kind {kind!r}")
        for piece in pieces[before:]:
            piece.width_share = shares.get(piece.page)
    # fields one after another on the same page and area share lines
    merged: list[Piece] = []
    for piece in pieces:
        last = merged[-1] if merged else None
        if isinstance(piece, FieldsPiece) and isinstance(last, FieldsPiece) and \
                (last.page, last.area) == (piece.page, piece.area):
            last.fields.extend(piece.fields)
        else:
            merged.append(piece)
    if ctx.sheet["print"].get("notes"):
        merged.append(NotesPiece(ctx.sheet["print"]["notes"], page=ctx.sheet["print"]["pages"]))
    pages: dict[int, list[str]] = {}
    for text, page in how_to_lines(ctx.sheet):
        pages.setdefault(page, []).append(text)
    for page, lines in sorted(pages.items()):
        merged.append(HowToPiece(lines, page=page))
    return merged


def _line_cols(s: dict, scale: float) -> list[Col]:
    """The columns of a section with one line per team (a record, a run of boxes, a field with sides), each with its
    own path, so that sections joined by print.join share the lines."""
    path, kind = s["path"], s["kind"]
    cols = []
    if kind == "record":
        for f in s["fields"]:
            col = make_col(f, scale=scale)
            col.path_of = lambda side, key=f["key"]: f"{_sub(path, side)}.{key}"
            col.pattern = f"{path}.{f['key']}"
            cols.append(col)
    elif kind == "boxes":
        labels = s.get("labels") or []
        for n in range(s["count"] + s["print"]["extra"]):
            heading = str(labels[n]) if n < len(labels) else str(n + 1)
            col = make_col({**s["box"], "key": str(n)}, heading=heading, scale=scale)
            col.path_of = lambda side, n=n: f"{_sub(path, side)}.{n}"
            col.pattern = f"{path}.{{n}}"
            cols.append(col)
    else:                                                       # a field with sides: true
        col = make_col({**s["box"], "key": ""}, heading=s.get("short") or s["print"]["label"], scale=scale)
        col.path_of = lambda side: _sub(path, side)
        col.pattern = path
        cols.append(col)
    for col in cols:
        col.section = s["id"]
    return cols


def _line_table(ctx: Ctx, sections: list[dict], page: int, area: str, order: tuple) -> TablePiece:
    """One line per team: a record (named boxes), a run of boxes or a field with sides, and the sections joined to
    it (print.join) as more columns on the same lines, each under its own title."""
    first = sections[0]
    scale = first["print"]["scale"]
    cols: list[Col] = []
    groups: list[tuple[str, int]] = []
    for k, s in enumerate(sections):
        if k:
            groups.append((s["print"]["label"], len(cols)))
        cols.extend(_line_cols(s, scale))
    rows = [Row(lambda k: "", lambda k: "", ctx.side_name(side), side=side) for side in ctx.order]
    return TablePiece(first["id"], first["print"]["label"], cols, rows, page=page, area=area, order=order,
                      split=False, stretch=True, label_w=S.TEAM_COL, row_h=S.ROW_H * scale, groups=groups)


def _rows_pieces(ctx: Ctx, s: dict, page: int, area: str, order: tuple, area_w: float) -> list[Piece]:
    """A rows section: a table per team (side by side when two fit the area), and a continuation table on each later
    page that holds the rest of a box split by print.per_page (the # and name printed again)."""
    p = s["print"]
    scale = p["scale"]
    parts = max((len(c["print"].get("per_page") or [1]) for c in s["columns"]), default=1)
    out: list[Piece] = []
    for k in range(parts):
        tables = []
        for side in ctx.order:
            cols = []
            for c in s["columns"]:
                per_page = c["print"].get("per_page")
                text = _prefill(ctx, s, c, side)
                if per_page is None:
                    if k == 0:
                        cols.append(make_col(c, text=text, scale=scale))
                    elif c["input"] in ("jersey", "player"):
                        cols.append(make_col(c, repeat=True, text=text, scale=scale))
                    continue
                n = per_page[k] if k < len(per_page) else 0
                if n:
                    first = sum(per_page[:k]) + 1
                    # split over pages: the heading says which of them are here (FT 1-10, FT 11-20)
                    heading = _heading(c) + (f" {first}-{first + n - 1}" if len(per_page) > 1 else "")
                    cols.append(make_col(c, cells=n, first=first, text=text, heading=heading))
            name = ctx.side_name(side)
            label = p["label"] if k == 0 else f"{p['label']} (continued)"
            path = _sub(s["path"], side)
            rows = [Row(lambda key, r=r, path=path: f"{path}.{r}.{key}", lambda key: f"{s['path']}.{{row}}.{key}",
                        label=str(r + 1), index=r) for r in range(p["rows"])]
            room = text_width(f"{p['label']} (continued): ", "Cond", S.HEADING_SIZE) + S.TEAM_COL + 2 * S.PAD
            tables.append(TablePiece(s["id"], f"{label}: {name}", cols, rows, page=page + k, area=area,
                                     order=order + (k,), split=True, stretch=True,
                                     continued=f"{p['label']} (continued): {name}", min_w=float(math.ceil(room)),
                                     row_h=S.ROW_H * scale, numbered=p["numbered"],
                                     label_w=S.NUM_COL if p["numbered"] else 0.0))
        if sum(t.natural_width(ctx) for t in tables) + S.COL_GAP <= area_w:
            out.append(PairPiece(*tables))
        else:
            out.extend(tables)
    return out


def _prefill(ctx: Ctx, s: dict, column: dict, side: str):
    """The pre-printed text of a column (print.prefill: players): the regulars' names and numbers."""
    if s["print"].get("prefill") != "players" or not ctx.game:
        return None
    roster = ctx.roster(side)
    jersey = next((c["key"] for c in s["columns"] if c["input"] == "jersey"), None)
    if column["input"] == "player":
        return lambda r: roster[r]["name"] if r < len(roster) else None
    if column["key"] == jersey:
        return lambda r: roster[r]["num"] if r < len(roster) else None
    return None


# ------------------------------------------------------------------ the how-to

def how_to_lines(sheet: dict) -> list[tuple[str, int]]:
    """The how-to box: [(line, page)]. print.how_to's lines on their pages, else "<label>: <help>" for each section
    with help; then a line for each box whose input needs saying on paper (choices written in a table, circles, boxes
    to slash, words, times, the running score's lines), unless the box has its own print.help. Every line but
    print.how_to's own goes on the last page."""
    last = sheet["print"]["pages"]
    lines: list[tuple[str, int]] = []
    given = sheet["print"].get("how_to")
    if given:
        lines.extend((line["text"], line["page"]) for line in given)
    else:
        for s in sheet["sections"]:
            if s["print"].get("help"):
                lines.append((f"{s['print']['label']}: {s['print']['help']}", last))
    seen: set[str] = {text for text, _ in lines}

    def add(line: str | None) -> None:
        if line and line not in seen:
            seen.add(line)
            lines.append((line, last))

    for s in sheet["sections"]:
        boxes = s.get("columns") or s.get("fields") or [b for b in (s.get("box"), s.get("value")) if b]
        in_table = s["kind"] in ("rows", "log", "record", "boxes", "running") or s.get("sides")
        for b in boxes:
            own = (b.get("print") or {}).get("help")
            if own:
                add(own)
                continue
            add(_input_line(b, s, in_table))
        if s["kind"] == "running" and s.get("markers"):
            m = s["markers"]
            which = f" ({', '.join(str(x) for x in m['labels'])})" if m.get("labels") else ""
            add(f"{m['label']}{which}: draw a line under the team's total.")
    return lines


def _input_line(box: dict, s: dict, in_table: bool) -> str | None:
    kind = box["input"]
    name = _heading(box) or s["print"]["label"]
    if box.get("words"):
        words = " or ".join(f"{w} ({w[0].upper()})" for w in box["words"].values())
        return f"{name}: write {words} in the box when it applies."
    if kind == "choice" and in_table:
        return f"{name}: write {' or '.join(_choice_words(box))}."
    if kind == "marks":
        symbols = list(box["symbols"].values())
        if len(symbols) == 2:
            return f"{name}: one circle for each; fill it for {symbols[0]}, slash it for {symbols[1]}."
        return f"{name}: one circle for each; " + ", ".join(f"{k} for {v}" for k, v in box["symbols"].items()) + "."
    if kind == "tally":
        return f"{name}: slash one box for each."
    if kind == "time":
        return f"{name}: minutes and seconds, like 4:12."
    if kind == "side" and in_table:
        return f"{name}: tick the team's box."
    if kind == "count" and box.get("allow"):
        return f"{name}: write {' or '.join(box['allow'])} when it was not played."
    return None


# ------------------------------------------------------------------ the frame

def content_box(orient: str) -> tuple[float, float, float, float]:
    """(x, y, width, height) of the content area inside the sheet area."""
    w, h = sheet_size(orient)
    return S.MARGIN, S.MARGIN, w - 2 * S.MARGIN, h - 2 * S.MARGIN


def sheet_size(orient: str) -> tuple[float, float]:
    w, h = S.SHEET
    return (w, h) if orient == "portrait" else (h, w)


def corners(orient: str) -> list[list[float]]:
    w, h = sheet_size(orient)
    a, c = S.CORNER_INSET, S.CORNER
    return [[a, a, c, c], [w - a - c, a, c, c], [a, h - a - c, c, c], [w - a - c, h - a - c, c, c]]


def _labelled(blk: Block, header: list[HeaderBox], key: str, label: str, value: str | None, x, y, w, h, page,
              size=S.VALUE_SIZE, font="Body"):
    blk.rect(x, y, w, h, weight=S.HEAVY)
    blk.text(x + 2.5, y + 6.5, label, "CondSemi", S.SMALL, grey=S.LABEL)
    blk.text(x + 3, y + h - 4, value, font, size, max_w=w - 6, min_size=S.VALUE_MIN)
    header.append(HeaderBox(key, label, [x, y, w, h], page))


def header_first(ctx: Ctx, width: float, header: list[HeaderBox]) -> Block:
    plan, g = ctx.plan, ctx.game or {}
    blk = Block(width, 0)
    # the badge and the league
    d = S.BADGE
    blk.circle(d / 2, d / 2, d / 2 - 1, weight=1.6)
    code = plan["league"]["code"]
    blk.text(d / 2, d / 2 + 4, code, "Cond", 13, anchor="c", max_w=d * 0.66, min_size=7)
    left_w = round(width * (0.42 if width < 600 else 0.36))
    nx = d + 8
    blk.text(nx, 16, plan["league"]["name"], "Cond", S.NAME_SIZE, max_w=left_w - nx, min_size=S.NAME_MIN)
    blk.text(nx, 29, plan["form"]["title"], "CondSemi", S.TITLE_SIZE, grey=S.LABEL, max_w=left_w - nx)
    # date, time, game / venue, surface, type
    rx = left_w + 8
    rw = width - rx
    bh = 19.0
    row1 = [("date", "Date", g.get("date_label"), 0.38), ("time", "Time", g.get("time"), 0.22),
            ("game_id", "Game", g.get("game_id"), 0.40)]
    surface = plan["words"].get("surface")
    row2 = [("venue", "Venue", g.get("venue"), 0.5 if surface else 0.7)]
    if surface:
        row2.append(("surface", surface, g.get("surface"), 0.2))
    row2.append(("type", "Game type", g.get("type"), 0.3))
    for r, row in enumerate((row1, row2)):
        x = rx
        for i, (key, label, value, share) in enumerate(row):
            w = rw - (x - rx) if i == len(row) - 1 else round(rw * share)
            _labelled(blk, header, key, label, value, x, r * bh, w, bh, 1)
            x += w
    # the teams, in the league's order
    y = 2 * bh + 6
    th = 23.0
    joint = "at" if plan["matchup"] == "at" else "vs"
    jw = 22.0
    tw = (width - jw) / 2
    for k, side in enumerate(ctx.order):
        x = 0 if k == 0 else tw + jw
        label = plan["words"]["home"] if side == "home" else plan["words"]["visitors"]
        team = g.get(side) or {}
        _labelled(blk, header, side, label, team.get("name"), x, y, tw - 30, th, 1, size=11, font="BodySemi")
        blk.rect(x + tw - 30, y, 30, th, weight=S.HEAVY)
        blk.text(x + tw - 27.5, y + 6.5, "Code", "CondSemi", S.SMALL, grey=S.LABEL)
        blk.text(x + tw - 15, y + th - 4.5, team.get("code"), "Cond", 10, anchor="c", max_w=26, min_size=6)
    blk.text(tw + jw / 2, y + th / 2 + 3.5, joint, "CondSemi", 10, anchor="c", grey=S.LABEL)
    # who kept the sheet
    y += th + 4
    ph = 17.0
    half = (width - 8) / 2
    _labelled(blk, header, "scorekeeper", "Scorekeeper", None, 0, y, half, ph, 1)
    _labelled(blk, header, "checked_by", "Checked by", None, half + 8, y, half, ph, 1)
    blk.h = y + ph
    return blk


def header_later(ctx: Ctx, width: float, header: list[HeaderBox], page: int) -> Block:
    plan, g = ctx.plan, ctx.game or {}
    blk = Block(width, 20)
    gw = 110.0
    blk.text(0, 9, plan["league"]["name"], "Cond", 10, max_w=width * 0.45, min_size=6)
    blk.text(0, 18, plan["form"]["title"], "CondSemi", 7.5, grey=S.LABEL, max_w=width * 0.45)
    if g:
        first, second = (g[s]["name"] for s in ctx.order)
        joint = "at" if plan["matchup"] == "at" else "vs"
        blk.text(width - gw - 8, 15, f"{first} {joint} {second}", "BodySemi", 9, anchor="r",
                 max_w=width * 0.55 - gw - 16, min_size=5)
    _labelled(blk, header, "game_id", "Game", g.get("game_id"), width - gw, 0, gw, 20, page)
    return blk


def footer(ctx: Ctx, blk: Block, width: float, y: float, page: int, pages: int) -> None:
    plan, g = ctx.plan, ctx.game
    left = f"{plan['form']['code']} \u00b7 {plan['fingerprint']} \u00b7 scorers-table"
    blk.text(0, y, left, "Body", S.SMALL, grey=S.LABEL)
    blk.text(width / 2, y, f"page {page} of {pages}", "Body", S.SMALL, anchor="c", grey=S.LABEL)
    blk.text(width, y, f"game {g['game_id']}" if g else "blank sheet", "Body", S.SMALL, anchor="r", grey=S.LABEL,
             max_w=width * 0.3)


# ------------------------------------------------------------------ pagination

class _Pager:
    def __init__(self, ctx: Ctx, orient: str):
        self.ctx = ctx
        self.cx, self.cy, self.w, self.h = content_box(orient)
        self.pages: list[Page] = []
        self.header: list[HeaderBox] = []
        self.new_page()

    def new_page(self) -> None:
        n = len(self.pages) + 1
        page = Page(n)
        self.pages.append(page)
        found: list[HeaderBox] = []
        top = header_first(self.ctx, self.w, found) if n == 1 else header_later(self.ctx, self.w, found, n)
        self._put(top, 0, 0)
        for hb in found:
            hb.rect = _move(hb.rect, self.cx, self.cy)
        self.header.extend(found)
        self.top = self.y = top.h + S.HEADER_GAP
        self.bottom = self.h - S.FOOTER_H

    def _put(self, blk: Block, x: float, y: float) -> None:
        page = self.pages[-1]
        dx, dy = self.cx + x, self.cy + y
        page.items.extend(_move_item(i, dx, dy) for i in blk.items)
        for b in blk.boxes:
            moved = b.moved(dx, dy)
            moved.page = page.number
            page.boxes.append(moved)

    def run(self, pieces: list[Piece]) -> None:
        stream = sorted(pieces, key=lambda p: (p.page, p.order))
        i = 0
        while i < len(stream):
            piece = stream[i]
            while len(self.pages) < piece.page:
                self.new_page()
            if piece.area == "full":
                cols = [(0.0, self.w, [piece])]
                i += 1
            else:
                group = []
                while i < len(stream) and stream[i].area != "full" and stream[i].page == piece.page:
                    group.append(stream[i])
                    i += 1
                share = next((p.width_share for p in group if p.width_share is not None), None)
                left, right = area_widths(self.w, share)
                cols = [(0.0, left, [p for p in group if p.area == "left"]),
                        (left + S.COL_GAP, right, [p for p in group if p.area == "right"])]
            self.band(cols)

    def band(self, cols: list[tuple[float, float, list[Piece]]]) -> None:
        while any(c[2] for c in cols):
            avail = self.bottom - self.y
            empty = self.y <= self.top
            results = [self.flow(pieces, w, avail) for _, w, pieces in cols]
            if not any(placed for placed, _, _ in results):
                if not empty:
                    self.new_page()
                    continue
                # too big for an empty page: placed all the same (it runs off the page; the fit test says so)
                results = [self.flow(pieces, w, INF) if pieces else ([], 0.0, []) for _, w, pieces in cols]
            height = 0.0
            for (x, w, _), (placed, h, _) in zip(cols, results):
                for dy, blk in placed:
                    self._put(blk, x, self.y + dy)
                height = max(height, h)
            self.y += height + S.GAP
            cols = [(x, w, rest) for (x, w, _), (_, _, rest) in zip(cols, results)]
            if any(c[2] for c in cols):
                self.new_page()

    def flow(self, pieces: list[Piece], width: float, avail: float):
        placed: list[tuple[float, Block]] = []
        used = 0.0
        for k, piece in enumerate(pieces):
            blk, rest = piece.render(self.ctx, width, avail - used)
            if blk is None:
                return placed, max(used - S.GAP, 0.0), pieces[k:]
            placed.append((used, blk))
            used += blk.h + S.GAP
            if rest is not None:
                return placed, used - S.GAP, [rest] + pieces[k + 1:]
        return placed, max(used - S.GAP, 0.0), []


def layout(plan: dict, game: dict | None = None) -> Layout:
    """The pages of one game's sheet (game None: the blank sheet)."""
    register_fonts()
    ctx = Ctx(plan, game)
    orient = plan["sheet"]["print"]["orient"]
    pager = _Pager(ctx, orient)
    pager.run(build_pieces(ctx, pager.w))
    pages = len(pager.pages)
    for page in pager.pages:
        blk = Block(pager.w, 0)
        footer(ctx, blk, pager.w, pager.h - 1, page.number, pages)
        for sq in corners(orient):
            blk.items.append({"t": "square", "r": [sq[0] - pager.cx, sq[1] - pager.cy, sq[2], sq[3]]})
        page.items.extend(_move_item(i, pager.cx, pager.cy) for i in blk.items)
    return Layout(sheet_size(orient), orient, pager.pages, pager.header, plan["sheet"]["print"]["pages"])


def geometry(plan: dict) -> dict:
    """This sheet's entry in geometry.json (make_sheets.py): every box of the blank sheet, which is where every game's
    boxes are too."""
    lay = layout(plan)
    w, h = lay.size
    papers = {}
    for name, (pw, ph) in S.PAPERS.items():
        pw, ph = (pw, ph) if lay.orient == "portrait" else (ph, pw)
        papers[name] = {"size": [round(pw, 2), round(ph, 2)], "offset": [round((pw - w) / 2, 2), round((ph - h) / 2, 2)]}
    return {
        "form": plan["form"]["code"],
        "title": plan["form"]["title"],
        "orient": lay.orient,
        "size": [round(w, 2), round(h, 2)],
        "papers": papers,
        "pages": len(lay.pages),
        "corners": [_round(c) for c in corners(lay.orient)],
        "header": [hb.as_json() for hb in lay.header],
        "boxes": [b.as_json() for b in lay.boxes],
    }
