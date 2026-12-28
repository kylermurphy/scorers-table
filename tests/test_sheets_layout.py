"""The printed sheet's layout (scripts/sheets/layout.py, docs/score-sheets-spec.md 5.1), checked on the placed boxes,
without opening a PDF:

* coverage both ways: every box of the resolved sheet is printed, every printed box is a box of the sheet, and the
  counts match (every box of a run, every total of a running score once a team, every circle, exactly print.rows
  rows), for every sport under the default options, every `when` variant and both ends of every count's range;
* fit: every box inside the content area and clear of the corner squares, no two boxes overlapping, the handwriting
  minimums, and every printed text fitting its place at the longest names the checks allow; each section on its
  `print.page` and no page past `print.pages` (sports still waiting for their print: keys are listed in FIT_PENDING);
* paper words: nothing printed says tap, press, button or "Add a" (WORDING_PENDING, the same way);
* the layout never depends on the game: a per-game sheet has the blank's boxes in the blank's places.

Needs reportlab (requirements.txt) for the fonts' widths: skipped without it on a computer, failed in CI.
"""
import copy
import itertools
import re

import pytest

from scripts.core.sheet_spec import box_patterns, find_box, resolve
from scripts.core.sports import SIDES_ORDER
from scripts.sheets.plan import fingerprint
from tests.parity.site import skip_unless_ci
from tests.test_sheet_spec import WITH_SHEET, defaults, sport_and_sheet

try:
    import reportlab  # noqa: F401
    from scripts.sheets import layout as L
    from scripts.sheets import style as S
except ImportError:                                 # pragma: no cover - CI always has it
    L = S = None

# Sports whose print: keys come with their own package (docs/score-sheets-spec.md, 6, 2a-2d). Take a sport off when
# its sheet fits its pages and speaks paper words: the tests below fail while a listed sport already passes.
FIT_PENDING = set()
WORDING_PENDING = set()

FORBIDDEN = re.compile(r"\b(tap|taps|tapping|press|presses|button|buttons)\b|\bAdd a\b", re.IGNORECASE)


@pytest.fixture(autouse=True)
def _needs_reportlab():
    if L is None:
        skip_unless_ci("reportlab is not installed (pip install -r requirements.txt); CI always runs these tests")


def plan_for(sport_id, options=None, *, name="Example League", code="EL"):
    sport, spec = sport_and_sheet(sport_id)
    opts = {**defaults(sport), **(options or {})}
    sheet = resolve(spec, opts, print=True)
    matchup = sport.spec["display"]["matchup"]
    return {"format": 1, "paper": "letter", "form": dict(sheet["form"]), "fingerprint": fingerprint(sheet),
            "league": {"name": name, "code": code}, "sport": {"id": sport.id, "name": sport.name},
            "words": {"surface": sport.spec["words"].get("surface") or None, "visitors": "Visitors", "home": "Home"},
            "sides_order": list(SIDES_ORDER[matchup]), "matchup": matchup,
            "season": {"id": "s", "label": "S", "today": "2026-11-20"}, "sheet": sheet,
            "blank": {"file": "blank.pdf"}, "days": []}, spec, opts


def variants(sport_id):
    """(name, options): the defaults, each value of every choice option a `when` names, and both ends of every
    whole-number option a count names."""
    sport, spec = sport_and_sheet(sport_id)
    found_when, found_count, found_values = set(), set(), set()

    def walk(node):
        if isinstance(node, dict):
            for key in ("when", "unless"):                  # a section's, a box's or a how-to line's
                if isinstance(node.get(key), dict):
                    for name, values in node[key].items():
                        if sport.spec["options"][name].get("type") == "int":
                            found_count.add(name)         # both ends of its range, and the values named
                            found_values.update((name, v) for v in values)
                        else:
                            found_when.add(name)
            if isinstance(node.get("count"), dict) and "option" in node["count"]:
                found_count.add(node["count"]["option"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(spec)
    out = [("defaults", {})]
    for name in sorted(found_when):
        for value in sport.spec["options"][name].get("values") or [True, False]:
            out.append((f"{name}={value}", {name: value}))
    for name in sorted(found_count):
        option = sport.spec["options"][name]
        named = sorted(v for n, v in found_values if n == name)
        for value in dict.fromkeys([option.get("min"), option.get("max")] + named):
            if value is not None:
                out.append((f"{name}={value}", {name: value}))
    return out


CASES = [(s, n, o) for s in WITH_SHEET for n, o in variants(s)]
IDS = [f"{s}-{n}" for s, n, _ in CASES]


LONG = "Northwestern Thunder Bay Wolverines Masters Hockey Club Association"


def longest(n):
    """A realistic name of exactly n characters (all W would be wider than any real one)."""
    return (LONG * 2)[:n].rstrip() + "W" * (n - len((LONG * 2)[:n].rstrip()))


def long_game(plan):
    """A game with the longest names the checks allow, every roster row filled."""
    team = lambda tid: {"id": tid, "name": longest(S.LONGEST_TEAM), "code": "WWWW",
                        "players": [{"num": "00", "name": "Maximiliano W."} for _ in range(40)]}
    return {"game_id": "2026-12-31-10", "date": "2026-12-30", "date_label": "Wed Sep 30, 2026", "time": "12:30 PM",
            "venue": longest(S.LONGEST_VENUE), "surface": "Diamond 10" if plan["words"]["surface"] else None,
            "type": "Championship final", "away": team("a"), "home": team("h")}


# ------------------------------------------------------------------ coverage

@pytest.mark.parametrize("sport_id, name, options", CASES, ids=IDS)
def test_every_box_is_printed_and_every_printed_box_is_a_box(sport_id, name, options):
    plan, spec, opts = plan_for(sport_id, options)
    sheet = plan["sheet"]
    patterns = box_patterns(resolve(spec, opts))
    printed = L.layout(plan).boxes
    # 2. nothing extra: every printed box is a box of the sheet, under its own pattern
    for box in printed:
        found = find_box(patterns, box.path)
        assert found is not None and found.template == box.pattern, (box.path, box.pattern)
    # 1. every box of the sheet is printed (a write-in name shares the player's line; the running score's end lines
    #    are drawn under its totals by hand: both by rule)
    by_rule = set()
    for s in sheet["sections"]:
        for c in s.get("columns") or []:
            if c["input"] == "player" and c.get("write_in"):
                word = "{row}" if s["kind"] == "rows" else "{n}"
                by_rule.add(f"{s['path']}.{word}.{c['write_in']}")
        if s["kind"] == "running" and s.get("markers"):
            by_rule.add(f"{s['markers']['path']}.{{n}}")
    templates = {b.pattern for b in printed}
    for p in patterns:
        assert p.template in templates or p.template in by_rule, f"{p.template} is not printed"
    # 3. the counts
    for s in sheet["sections"]:
        mine = [b for b in printed if b.section == s["id"] and not b.repeat]
        kind = s["kind"]
        for side in plan["sides_order"]:
            base = s["path"].replace("{side}", side)
            if kind == "boxes":
                got = sorted(int(b.path.rsplit(".", 1)[1]) for b in mine if b.path.startswith(base + "."))
                assert got == list(range(s["count"] + s["print"]["extra"])), (s["id"], side, got)
            elif kind == "running":
                got = sorted(int(b.path.rsplit(".", 1)[1]) for b in mine if b.path.startswith(base + "."))
                assert got == list(range(1, s["to"] + 1)), (s["id"], side)
            elif kind == "rows":
                got = {int(b.path[len(base) + 1:].split(".")[0]) for b in mine if b.path.startswith(base + ".")}
                assert got == set(range(s["print"]["rows"])), (s["id"], side, sorted(got))
        if kind == "log":
            got = {int(b.path[len(s["path"]) + 1:].split(".")[0]) for b in mine}
            assert got == set(range(s["print"]["rows"])), s["id"]
        for c in s.get("columns") or []:
            if c["input"] in ("tally", "marks"):
                cells: dict[str, list] = {}
                for b in printed:
                    if b.pattern.endswith("." + c["key"]) and b.section == s["id"]:
                        cells.setdefault(b.path, []).append((b.first, len(b.cells)))
                for path, parts in cells.items():
                    assert sum(n for _, n in parts) == c["count"], (path, parts)
                    starts = sorted(parts)
                    assert [f for f, _ in starts] == list(itertools.accumulate([1] + [n for _, n in starts[:-1]])), path


# ------------------------------------------------------------------ fit

def _inside(rect, box, eps=0.01):
    x, y, w, h = rect
    bx, by, bw, bh = box
    return x >= bx - eps and y >= by - eps and x + w <= bx + bw + eps and y + h <= by + bh + eps


def _overlap(a, b, eps=0.01):
    return a[0] + a[2] > b[0] + eps and b[0] + b[2] > a[0] + eps and a[1] + a[3] > b[1] + eps and b[1] + b[3] > a[1] + eps


def check_fit(lay, plan):
    """Every way the layout can fail to fit, as a list of messages."""
    bad = []
    content = L.content_box(lay.orient)
    boxes = [(b.page, b.path, b.rect) for b in lay.boxes] + [(h.page, "header." + h.key, h.rect) for h in lay.header]
    for page, path, rect in boxes:
        if not _inside(rect, content):
            bad.append(f"page {page}: {path} is outside the printable area")
        for corner in L.corners(lay.orient):
            if _overlap(rect, corner):
                bad.append(f"page {page}: {path} is on a corner square")
    for page in {p for p, _, _ in boxes}:
        here = sorted((r[1], r[0], path, r) for p, path, r in boxes if p == page)
        for i, (_, _, path, rect) in enumerate(here):
            for _, _, other, rect2 in here[i + 1:]:
                if rect2[1] >= rect[1] + rect[3]:
                    break
                if _overlap(rect, rect2):
                    bad.append(f"page {page}: {path} overlaps {other}")
    for b in lay.boxes:
        if b.rect[3] < S.MIN_ROW_H - 0.01:
            bad.append(f"{b.path}: {b.rect[3]} pt high (the least is {S.MIN_ROW_H})")
        if b.input in ("count", "int", "jersey", "time") and b.rect[2] < S.MIN_DIGIT_W:
            bad.append(f"{b.path}: {b.rect[2]} pt wide (the least is {S.MIN_DIGIT_W})")
        for cell in b.cells or []:
            if b.input in ("tick", "side", "tally", "marks") and min(cell[2], cell[3]) < S.MIN_TICK - 0.01:
                bad.append(f"{b.path}: a {cell[2]} pt box to tick (the least is {S.MIN_TICK})")
    for t in lay.texts():
        if t["max_w"] is not None and L.text_width(t["s"], t["font"], t["size"]) > t["max_w"] + 0.01:
            bad.append(f"{t['s']!r} does not fit {t['max_w']:.1f} pt at {t['size']} pt")
    return bad


def check_pages(lay, plan):
    bad = []
    declared = plan["sheet"]["print"]["pages"]
    if len(lay.pages) != declared:
        bad.append(f"{len(lay.pages)} pages, not {declared} (print.pages)")
    for s in plan["sheet"]["sections"]:
        pages = {b.page for b in lay.boxes if b.section == s["id"] and not b.repeat}
        own = s["print"]["page"]
        last = own + max([len(s["print"].get("split") or [1])] +
                         [len(c["print"].get("per_page") or [1]) for c in s.get("columns") or []]) - 1
        if pages and not pages <= set(range(own, last + 1)):
            bad.append(f"{s['id']} is on page(s) {sorted(pages)}, not {own}" + (f" to {last}" if last > own else ""))
    return bad


@pytest.mark.parametrize("sport_id, name, options", CASES, ids=IDS)
def test_the_sheet_fits_the_paper_at_the_longest_names(sport_id, name, options):
    plan, _, _ = plan_for(sport_id, options, name=longest(S.LONGEST_LEAGUE), code="WWWW")
    for game in (None, long_game(plan)):
        assert check_fit(L.layout(plan, game), plan) == []


@pytest.mark.parametrize("sport_id, name, options", CASES, ids=IDS)
def test_each_section_is_on_its_page(sport_id, name, options):
    plan, _, _ = plan_for(sport_id, options)
    bad = check_pages(L.layout(plan), plan)
    if sport_id in FIT_PENDING:
        if name == "defaults":
            assert bad, f"{sport_id} fits its pages now: take it off FIT_PENDING"
        pytest.skip(f"{sport_id} waits for its print: keys: " + "; ".join(bad[:3]))
    assert bad == []


def test_the_handwriting_minimums_hold_in_the_style_table():
    assert S.ROW_H >= S.MIN_ROW_H >= 15
    assert S.TICK >= S.MIN_TICK >= 9 and S.CELL >= S.MIN_TICK
    assert L.digits_w(1) >= S.MIN_DIGIT_W >= 11


# ------------------------------------------------------------------ words

@pytest.mark.parametrize("sport_id", WITH_SHEET)
def test_nothing_printed_speaks_of_a_phone(sport_id):
    plan, _, _ = plan_for(sport_id)
    words = [t["s"] for t in L.layout(plan, long_game(plan)).texts() if FORBIDDEN.search(t["s"])]
    if sport_id in WORDING_PENDING:
        assert words, f"{sport_id} speaks paper words now: take it off WORDING_PENDING"
        pytest.skip(f"{sport_id} waits for its print.help: {words[0]!r}")
    assert words == []


def test_the_word_check_catches_phone_words():
    assert all(FORBIDDEN.search(s) for s in ("Tap the team", "press Bench", "the + button", "Add a box"))
    assert not any(FORBIDDEN.search(s) for s in ("Tick the team", "Write B", "Pressure", "adds up"))


# ------------------------------------------------------------------ the game changes only the text

@pytest.mark.parametrize("sport_id", WITH_SHEET)
def test_a_game_sheet_has_the_blanks_boxes(sport_id):
    plan, _, _ = plan_for(sport_id)
    blank, game = L.layout(plan), L.layout(plan, long_game(plan))
    assert [b.as_json() for b in blank.boxes] == [b.as_json() for b in game.boxes]
    assert [h.as_json() for h in blank.header] == [h.as_json() for h in game.header]
    assert len(blank.pages) == len(game.pages)


def test_a_pre_printed_roster_takes_the_top_rows_with_numbers():
    plan, _, _ = plan_for("stub")
    game = long_game(plan)
    game["home"]["players"] = [{"num": "0", "name": "Ann B."}, {"num": "00", "name": "Bo C."}, {"num": "", "name": "Cy D."}]
    texts = [t["s"] for t in L.layout(plan, game).texts()]
    assert ["Ann B.", "Bo C.", "Cy D."] == [s for s in texts if s in ("Ann B.", "Bo C.", "Cy D.")]
    blank_texts = [t["s"] for t in L.layout(plan).texts()]
    assert "Ann B." not in blank_texts and "Visitors" in blank_texts and "Home" in blank_texts


# ------------------------------------------------------------------ the engine on what no sport uses yet

def test_split_circles_and_a_split_running_score_continue_on_page_2():
    """print.per_page and print.split (what basketball will use): the rest of the circles on page 2 with the # and
    name printed again, and the running score's later totals on page 2."""
    plan, spec, opts = plan_for("basketball")
    raw = copy.deepcopy(spec)
    raw["print"] = {"pages": 2}
    players = next(s for s in raw["sections"] if s["id"] == "players")
    players["print"] = {"rows": 12, "prefill": "players"}
    next(c for c in players["columns"] if c["key"] == "ft")["print"] = {"per_page": [10, 10]}
    next(s for s in raw["sections"] if s["id"] == "running")["print"] = {"split": [60, 250], "area": "full"}
    for s in raw["sections"]:
        if s["id"] in ("boxes", "notes"):
            s["print"] = {"page": 2, "rows": 4} if s["id"] == "notes" else {"page": 2}
    plan["sheet"] = resolve(raw, opts, print=True)
    lay = L.layout(plan, long_game(plan))
    ft = [b for b in lay.boxes if b.path == "players.home.0.ft"]
    assert [(b.page, b.first, len(b.cells)) for b in ft] == [(1, 1, 10), (2, 11, 10)]
    again = [b for b in lay.boxes if b.repeat]
    assert again and {b.page for b in again} == {2} and {b.input for b in again} == {"jersey", "player"}
    running = {b.page for b in lay.boxes if b.path == "running.home.60"}, \
        {b.page for b in lay.boxes if b.path == "running.home.61"}
    assert running == ({1}, {2})
    assert check_fit(lay, plan) == []


# ------------------------------------------------------------------ the engine's later keys (each gap a sport found)

def missing_glyphs(lay):
    """(character, text) for every printed character its embedded font has no glyph for (it would print blank)."""
    from reportlab.pdfbase import pdfmetrics
    out = []
    for t in lay.texts():
        cmap = pdfmetrics.getFont(t["font"]).face.charToGlyph
        out.extend((ch, t["s"]) for ch in t["s"] if not ch.isspace() and ord(ch) not in cmap)
    return out


@pytest.mark.parametrize("sport_id, name, options", CASES, ids=IDS)
def test_every_printed_character_is_in_its_font(sport_id, name, options):
    plan, _, _ = plan_for(sport_id, options, name="Les Habitués de Saint-Rémi", code="HSR")
    game = long_game(plan)
    game["home"]["name"], game["venue"] = "Côte-Nord Éclair", "Aréna Jean-Béliveau"
    game["home"]["players"][0]["name"] = "Zoë Ł."
    for g in (None, game):
        assert missing_glyphs(L.layout(plan, g)) == []


def test_the_glyph_check_catches_a_tick_mark():
    plan, _, _ = plan_for("curling", name="Tick \u2713 League")
    assert ("\u2713", "Tick \u2713 League") in missing_glyphs(L.layout(plan))


def _area(lay, *sections, page=1):
    rects = [b.rect for b in lay.boxes if b.section in sections and b.page == page]
    return min(r[0] for r in rects), max(r[0] + r[2] for r in rects)


def test_a_width_share_gives_the_left_area_its_part_of_the_page():
    plan, _, _ = plan_for("slopitch")
    lay = L.layout(plan)
    x, w = L.content_box(lay.orient)[0], L.content_box(lay.orient)[2]
    left, _ = L.area_widths(w, 0.58)
    assert _area(lay, "runs", "totals")[1] == pytest.approx(x + left)       # the line score fills the left area
    assert _area(lay, "bats_first")[0] >= x + left + S.COL_GAP - 0.01      # and the fields sit right of it


def test_a_table_without_a_flexible_column_fills_its_area():
    plan, _, _ = plan_for("hockey")
    lay = L.layout(plan)
    x, _, w, _ = L.content_box(lay.orient)
    assert _area(lay, "goals") == (pytest.approx(x), pytest.approx(x + L.area_widths(w, None)[0]))
    period = next(b for b in lay.boxes if b.path == "goals.0.period")
    assert period.rect[2] >= 2 * L.digits_w(2)                            # P and # have room for a pen now


def test_scale_makes_rows_taller_and_boxes_wider():
    plan, _, _ = plan_for("curling")
    lay = L.layout(plan)
    end = next(b for b in lay.boxes if b.path == "ends.home.0")
    assert end.rect[3] == pytest.approx(S.ROW_H * 2) and end.rect[2] >= 1.5 * L.digits_w(2)
    plan, _, _ = plan_for("curling", {"ends": 10})            # too wide at twice the width: they give some back
    lay = L.layout(plan)
    ends = [b for b in lay.boxes if b.section == "ends"]
    assert all(b.rect[2] >= L.digits_w(2) for b in ends) and check_fit(lay, plan) == []
    player = next(b for b in lay.boxes if b.path == "lineups.home.0.player")
    assert player.rect[3] == pytest.approx(S.ROW_H * 2)


def test_joined_sections_print_on_the_same_team_lines():
    """Curling's ends, extra ends and Total in one table (print.join), each under its own title."""
    plan, _, _ = plan_for("curling")
    lay = L.layout(plan)
    for side in ("home", "away"):
        y = {round(b.rect[1], 2) for b in lay.boxes if b.path in (f"ends.{side}.0", f"extra.{side}.0", f"final.{side}")}
        assert len(y) == 1, side
    last_end = next(b for b in lay.boxes if b.path == "ends.home.7")
    first_extra = next(b for b in lay.boxes if b.path == "extra.home.0")
    total = next(b for b in lay.boxes if b.path == "final.home")
    assert last_end.rect[0] < first_extra.rect[0] < total.rect[0]
    titles = {t["s"] for t in lay.texts()}
    assert {"Ends", "Extra ends", "Total"} <= titles


def test_a_box_print_label_wins_over_its_short_heading():
    plan, _, _ = plan_for("curling")
    heads = [t["s"] for t in L.layout(plan).texts()]
    assert "Position" in heads and "Pos" not in heads


def test_split_circles_are_headed_by_the_numbers_on_each_page():
    plan, _, _ = plan_for("basketball")
    lay = L.layout(plan)
    on = {p.number: {i["s"] for i in p.items if i["t"] == "text"} for p in lay.pages}
    assert "FT 1-10" in on[1] and "FT 11-20" in on[2] and "FT 11-20" not in on[1]


def test_numbered_rows_print_their_numbers_beside_them():
    plan, _, _ = plan_for("slopitch")
    lay = L.layout(plan)
    rows = [b for b in lay.boxes if b.section == "batting" and b.path.endswith(".player")]
    texts = [t for t in lay.texts() if t["s"].isdigit()]
    for b in rows:
        number = str(int(b.path.split(".")[2]) + 1)
        assert any(t["s"] == number and t["x"] < b.rect[0] and b.rect[1] < t["y"] < b.rect[1] + b.rect[3]
                   for t in texts), b.path


def _how_to(lay, page):
    p = lay.pages[page - 1]
    return " ".join(i["s"] for i in p.items if i["t"] == "text")


def test_printed_words_name_the_leagues_options():
    """Slo-pitch's how-to says the run limit, and only when there is one; an undecided one is a placeholder."""
    plan, spec, opts = plan_for("slopitch", {"run_limit": 6})
    assert "stops at 6 runs" in _how_to(L.layout(plan), 1)
    plan["sheet"] = resolve(spec, opts, print=True, undecided={"run_limit"})
    assert "stops at [placeholder] runs" in _how_to(L.layout(plan), 1)
    plan, _, _ = plan_for("slopitch", {"run_limit": 0})
    words = _how_to(L.layout(plan), 1)
    assert "stops at" not in words and "no run limit" not in words
    plan, _, _ = plan_for("slopitch", {"team_hits": "none", "team_errors": "kept"})
    assert "R: the team's runs. E: its errors." in _how_to(L.layout(plan), 1)


def test_how_to_lines_print_on_their_own_page():
    plan, _, _ = plan_for("hockey")
    lay = L.layout(plan)
    one, two = _how_to(lay, 1), _how_to(lay, 2)
    assert "How to fill in this sheet" in one and "Str: PP or SH" in one and "Str: PP or SH" not in two
    assert "Shootout: tick the team" in two and "Shootout: tick the team" not in one


def test_notes_lines_are_ruled_above_the_how_to_and_are_no_box_of_the_sheet():
    """print.notes (curling's card): a titled, ruled area on the last page; the boxes are the same without it."""
    plan, spec, opts = plan_for("curling")
    lay = L.layout(plan)
    titles = {t["s"]: t["y"] for t in lay.texts()}
    assert titles["Notes"] < titles["How to fill in this sheet"] and len(lay.pages) == 1
    with_notes = [b.path for b in lay.boxes]
    lines = sum(i["t"] == "line" for i in lay.pages[0].items)
    plan["sheet"] = resolve({**spec, "print": {}}, opts, print=True)
    bare = L.layout(plan)
    assert [b.path for b in bare.boxes] == with_notes
    assert "Notes" not in {t["s"] for t in bare.texts()}
    assert lines - sum(i["t"] == "line" for i in bare.pages[0].items) == 8


def test_the_render_tool_clears_old_pages(tmp_path):
    from scripts import render_sheets
    (tmp_path / "hockey-letter-blank-3.png").write_bytes(b"old")
    (tmp_path / "notes.txt").write_text("kept")
    render_sheets.clear(tmp_path)
    assert [p.name for p in tmp_path.iterdir()] == ["notes.txt"]
