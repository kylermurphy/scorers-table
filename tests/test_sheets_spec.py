"""The printed sheet's keys in sheet.yml (docs/score-sheets-spec.md, 3; scripts/core/sheet_spec.py): the closed list of
`print:` keys with a path for every problem, the print resolver's defaults, and the entry page's copy, which never
carries them (enter/data/sheet.json is the same with and without them)."""
import copy
import json

import pytest
import yaml

from scripts.core.sheet_spec import check_sheet_spec, resolve
from tests.test_build import make_repo, run
from tests.test_entry_data import entry
from tests.test_sheet_spec import sport_and_sheet, WITH_SHEET, defaults

SPEC = {
    "form": {"code": "ST-ST1", "title": "Stub score sheet"},
    "print": {"orient": "portrait", "pages": 2},
    "blocks": ["periods", "players", "running", "notes"],
    "sections": [
        {"id": "periods", "kind": "boxes", "path": "periods", "label": "Halves", "count": {"option": "periods"},
         "more": True, "box": {"input": "count"}},
        {"id": "players", "kind": "rows", "path": "players", "label": "Players", "count": 15,
         "columns": [{"key": "player", "input": "player", "label": "Player"},
                     {"key": "ft", "input": "marks", "label": "FT", "count": 20, "symbols": {"M": "made"}}]},
        {"id": "running", "kind": "running", "path": "running", "label": "Running score", "to": 250,
         "value": {"input": "jersey"}},
        {"id": "notes", "kind": "log", "path": "notes", "label": "Notes", "count": 20,
         "columns": [{"key": "text", "input": "text", "label": "Note"}]},
    ],
}
OPTIONS = {"options": {"periods": {"type": "int", "default": 2, "min": 2, "max": 4}}}


def problems(change):
    spec = copy.deepcopy(SPEC)
    change(spec)
    return {(p.at, p.message) for p in check_sheet_spec(spec, "sheet.yml", OPTIONS) if p.level == "error"}


def sec(spec, i):
    return spec["sections"][i]


def col(spec, i, j):
    return spec["sections"][i]["columns"][j]


GOOD = [
    ("every key at once", lambda s: (
        s["print"].update(orient="landscape", how_to=["Write in ink."]),
        sec(s, 0).update(print={"page": 1, "area": "left", "label": "Points", "help": "Write the points.", "extra": 2}),
        sec(s, 1).update(print={"rows": 12, "prefill": "players", "area": "right"}),
        col(s, 1, 1).update(print={"per_page": [10, 10], "label": "Free throws", "help": "One circle a shot."}),
        sec(s, 2).update(print={"split": [100, 250], "page": 1}),
        sec(s, 3).update(print={"rows": 6, "page": 2}))),
    ("the layout keys", lambda s: (
        s["print"].update(how_to=["Plain.", {"text": "Up to {periods} halves.", "page": 1, "when": {"periods": [2]},
                                             "unless": {"periods": [4]}}]),
        sec(s, 0).update(print={"area": "left", "width": 0.6, "scale": 1.5, "label": "{periods} halves"}),
        sec(s, 1).update(print={"area": "right", "width": 0.4, "numbered": True, "scale": 2}),
        sec(s, 3).update(print={"numbered": False, "help": "One line a note ({periods})."}))),
    ("a join", lambda s: (s["blocks"].append("total"), s["sections"].insert(1, {
        "id": "total", "kind": "field", "sides": True, "path": "total", "label": "Total",
        "box": {"input": "count"}, "print": {"join": "periods", "label": "Final"}}))),
]

MISTAKES = [
    ("an unknown top key", lambda s: s["print"].update(paper="a4"), "print.paper", "is not a known key"),
    ("a bad orientation", lambda s: s["print"].update(orient="sideways"), "print.orient", "'sideways' is not allowed"),
    ("three pages", lambda s: s["print"].update(pages=3), "print.pages", "from 1 to 2"),
    ("an empty how-to", lambda s: s["print"].update(how_to=[]), "print.how_to", "at least one line"),
    ("an unknown section key", lambda s: sec(s, 0).update(print={"colour": "red"}), "sections.0.print.colour",
     "is not a known key"),
    ("a page past the last", lambda s: sec(s, 0).update(print={"page": 3}), "sections.0.print.page", "from 1 to 2"),
    ("a bad area", lambda s: sec(s, 0).update(print={"area": "middle"}), "sections.0.print.area", "not allowed"),
    ("more rows than count", lambda s: sec(s, 1).update(print={"rows": 25}), "sections.1.print.rows",
     "more than count (15)"),
    ("more rows than an option allows", lambda s: sec(s, 0).update(print={"rows": 3}), "sections.0.print.rows",
     "is not a known key"),
    ("rows on a running score", lambda s: sec(s, 2).update(print={"rows": 3}), "sections.2.print.rows",
     "is not a known key"),
    ("extra boxes on a run the page cannot extend", lambda s: (sec(s, 0).pop("more"), sec(s, 0).update(
        print={"extra": 1})), "sections.0.print.extra", "is not a known key"),
    ("too many extra boxes", lambda s: sec(s, 0).update(print={"extra": 30}), "sections.0.print.extra", "0 to 20"),
    ("a split that does not end at to", lambda s: sec(s, 2).update(print={"split": [100, 200]}),
     "sections.2.print.split.1", "must be the last total, 250"),
    ("a split going down", lambda s: sec(s, 2).update(print={"split": [100, 50, 250]}), "sections.2.print.split.1",
     "more than the total before it"),
    ("a split longer than the pages", lambda s: sec(s, 2).update(print={"split": [80, 160, 250]}),
     "sections.2.print.split", "lists 3 pages"),
    ("a split from the last page", lambda s: sec(s, 2).update(print={"split": [100, 250], "page": 2}),
     "sections.2.print.split", "lists 2 pages, but the sheet has 1"),
    ("a prefill of something else", lambda s: sec(s, 1).update(print={"prefill": "numbers"}),
     "sections.1.print.prefill", "not allowed"),
    ("a prefill without a player column", lambda s: (col(s, 1, 0).update(input="text"), sec(s, 1).update(
        print={"prefill": "players"})), "sections.1.print.prefill", "needs a player column"),
    ("per_page that does not add up", lambda s: col(s, 1, 1).update(print={"per_page": [10, 5]}),
     "sections.1.columns.1.print.per_page", "adds up to 15, not the count (20)"),
    ("per_page on a box that is not circles", lambda s: col(s, 1, 0).update(print={"per_page": [1]}),
     "sections.1.columns.0.print.per_page", "only for marks and tally"),
    ("per_page past the last page", lambda s: col(s, 1, 1).update(print={"per_page": [5, 5, 10]}),
     "sections.1.columns.1.print.per_page", "lists 3 pages"),
    ("an unknown box key", lambda s: col(s, 1, 1).update(print={"rows": 2}), "sections.1.columns.1.print.rows",
     "is not a known key"),
    ("a print that is not a mapping", lambda s: sec(s, 3).update(print=["page", 2]), "sections.3.print",
     "must be a block"),
    ("a width on a full-width section", lambda s: sec(s, 0).update(print={"width": 0.5}), "sections.0.print.width",
     "for a left or right area"),
    ("a width out of range", lambda s: sec(s, 0).update(print={"area": "left", "width": 0.9}),
     "sections.0.print.width", "from 0.2 to 0.8"),
    ("left and right widths that disagree", lambda s: (sec(s, 0).update(print={"area": "left", "width": 0.6}),
                                                      sec(s, 1).update(print={"area": "right", "width": 0.6})),
     "sections.1.print.width", "must add up to 1"),
    ("a scale out of range", lambda s: sec(s, 1).update(print={"scale": 3}), "sections.1.print.scale", "from 1 to 2"),
    ("a scale on a running score", lambda s: sec(s, 2).update(print={"scale": 1.2}), "sections.2.print.scale",
     "is not a known key"),
    ("numbered on boxes", lambda s: sec(s, 0).update(print={"numbered": True}), "sections.0.print.numbered",
     "is not a known key"),
    ("a join to nothing", lambda s: sec(s, 0).update(print={"join": "nope"}), "sections.0.print.join",
     "not the id of another section"),
    ("a join to a table without team lines", lambda s: sec(s, 0).update(print={"join": "players"}),
     "sections.0.print.join", "has no team lines"),
    ("a join on rows", lambda s: sec(s, 1).update(print={"join": "periods"}), "sections.1.print.join",
     "is not a known key"),
    ("a joined section with its own page", lambda s: s["sections"].insert(1, {
        "id": "total", "kind": "field", "sides": True, "path": "total", "label": "Total", "box": {"input": "count"},
        "print": {"join": "periods", "page": 2}}), "sections.1.print.page", "comes from the section it joins"),
    ("an unknown option in printed words", lambda s: sec(s, 0).update(print={"help": "Up to {innings}."}),
     "sections.0.print.help", "{innings} is not an option"),
    ("an unknown option in a box's words", lambda s: col(s, 1, 1).update(print={"label": "FT {fouls}"}),
     "sections.1.columns.1.print.label", "{fouls} is not an option"),
    ("an unknown option in a how-to line", lambda s: s["print"].update(how_to=["{ends} ends."]), "print.how_to.0",
     "{ends} is not an option"),
    ("notes lines out of range", lambda s: s["print"].update(notes=0), "print.notes", "from 1 to 30"),
    ("a how-to line without text", lambda s: s["print"].update(how_to=[{"page": 1}]), "print.how_to.0.text",
     "is required"),
    ("a how-to line past the last page", lambda s: s["print"].update(how_to=[{"text": "x", "page": 3}]),
     "print.how_to.0.page", "from 1 to 2"),
    ("a how-to line for an unknown option", lambda s: s["print"].update(how_to=[{"text": "x", "when": {"ends": [8]}}]),
     "print.how_to.0.when.ends", "not an option"),
]


@pytest.mark.parametrize("what, change", GOOD, ids=[g[0] for g in GOOD])
def test_good_print_keys_are_clean(what, change):
    assert problems(change) == set()


@pytest.mark.parametrize("what, change, at, words", MISTAKES, ids=[m[0] for m in MISTAKES])
def test_each_print_mistake_is_reported_at_its_path(what, change, at, words):
    found = problems(change)
    assert any(a == at and words in message for a, message in found), (what, found)


def test_the_print_resolver_fills_every_default():
    spec = copy.deepcopy(SPEC)
    spec["sections"][1]["columns"][1]["print"] = {"per_page": [10, 10]}
    spec["sections"][3]["print"] = {"rows": 6, "page": 2}
    out = resolve(spec, {"periods": 3}, print=True)
    assert out["print"] == {"orient": "portrait", "pages": 2, "how_to": None}
    periods, players, running, notes = out["sections"]
    assert periods["print"] == {"page": 1, "area": "full", "width": None, "label": "Halves", "help": None, "scale": 1,
                                "join": None, "extra": 1}
    assert players["print"] == {"page": 1, "area": "full", "width": None, "label": "Players", "help": None,
                                "scale": 1, "rows": 15, "numbered": False, "prefill": None}
    assert players["columns"][0]["print"] == {"label": None, "help": None}
    assert players["columns"][1]["print"] == {"label": None, "help": None, "per_page": [10, 10]}
    assert running["print"]["split"] == [250] and running["value"]["print"] == {"label": None, "help": None}
    assert notes["print"]["rows"] == 6 and notes["print"]["page"] == 2
    plain = resolve(spec, {"periods": 3})
    assert "print" not in json.dumps(plain)


def test_printed_words_take_the_leagues_options_and_how_to_lines_their_page_and_when():
    spec = copy.deepcopy(SPEC)
    spec["print"]["how_to"] = ["Always.", {"text": "{periods} halves, front.", "page": 1},
                               {"text": "Only with 2.", "when": {"periods": [2]}},
                               {"text": "Not with 4.", "unless": {"periods": [4]}}]
    spec["sections"][0]["print"] = {"label": "Halves ({periods})"}
    spec["sections"][1]["columns"][1]["print"] = {"help": "Up to {periods}."}
    out = resolve(spec, {"periods": 3}, print=True)
    assert out["print"]["how_to"] == [{"text": "Always.", "page": 2}, {"text": "3 halves, front.", "page": 1},
                                      {"text": "Not with 4.", "page": 2}]
    assert out["sections"][0]["print"]["label"] == "Halves (3)"
    assert out["sections"][1]["columns"][1]["print"]["help"] == "Up to 3."
    out = resolve(spec, {"periods": 4}, print=True, undecided={"periods"})
    assert [line["text"] for line in out["print"]["how_to"]] == ["Always.", "[placeholder] halves, front."]
    assert out["sections"][0]["print"]["label"] == "Halves ([placeholder])"
    everything = resolve(spec, {"periods": 4}, print=True, all_variants=True)
    assert len(everything["print"]["how_to"]) == 4


def test_a_join_to_a_section_the_league_leaves_out_stands_alone():
    spec = copy.deepcopy(SPEC)
    spec["sections"][0]["when"] = {"periods": [2]}
    spec["sections"].insert(1, {"id": "total", "kind": "field", "sides": True, "path": "total", "label": "Total",
                                "box": {"input": "count"}, "print": {"join": "periods"}})
    spec["blocks"].append("total")
    assert check_sheet_spec(spec, "sheet.yml", OPTIONS) == []
    assert resolve(spec, {"periods": 2}, print=True)["sections"][1]["print"]["join"] == "periods"
    assert resolve(spec, {"periods": 3}, print=True)["sections"][0]["print"]["join"] is None


def test_rows_from_an_option_count_never_print_more_than_the_league_has():
    spec = copy.deepcopy(SPEC)
    spec["sections"][1]["count"] = {"option": "periods"}
    spec["sections"][1]["print"] = {"rows": 4}
    assert resolve(spec, {"periods": 3}, print=True)["sections"][1]["print"]["rows"] == 3


@pytest.mark.parametrize("sport_id", WITH_SHEET)
def test_every_sport_resolves_for_print(sport_id):
    sport, spec = sport_and_sheet(sport_id)
    out = resolve(spec, defaults(sport), print=True)
    assert out["print"]["pages"] in (1, 2)
    assert all("print" in s for s in out["sections"])


def strip_print(node):
    if isinstance(node, dict):
        return {k: strip_print(v) for k, v in node.items() if k != "print"}
    if isinstance(node, list):
        return [strip_print(v) for v in node]
    return node


def test_the_entry_page_copy_is_the_same_with_and_without_print_keys(tmp_path):
    """enter/data/sheet.json of the stub (which has print: keys) is byte for byte what a sheet.yml without them gives,
    and every other entry file too."""
    root, out = make_repo(tmp_path), tmp_path / "out-a"               # a stub league
    assert run(root, out)[0] == 0
    with_print = entry(out)
    sheet = root / "sports" / "stub" / "sheet.yml"
    raw = yaml.safe_load(sheet.read_text(encoding="utf-8"))
    assert "print" in raw and any("print" in s for s in raw["sections"])
    sheet.write_text(yaml.safe_dump(strip_print(raw), sort_keys=False), encoding="utf-8")
    out_b = tmp_path / "out-b"
    assert run(root, out_b)[0] == 0
    without = entry(out_b)
    assert with_print and with_print == without
