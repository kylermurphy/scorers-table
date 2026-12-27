"""The sheet spec (`sports/<id>/sheet.yml`, scripts/core/sheet_spec.py; docs/stage-7-spec.md 2.5, tests 1 to 3):

1. the schema: every sport's sheet.yml is clean, and each kind of mistake is reported at its path;
2. every box the rules accept is drawn: each leaf of each fixture's sheet that no error marks is a box of the spec
   resolved for that fixture's options;
3. every box the page draws is accepted somewhere: each box of the spec (every `when` variant) is an accepted leaf
   of at least one fixture.

A leaf is a value that is not a block or a list (or an empty one); an error marks it when the error's path is the
leaf's, inside it (the 21st circle of a free-throw box) or around it (the row, the side, the section). No message text
is matched, so this works for every sport's wording.
"""
import copy
import json
from pathlib import Path

import pytest

from scripts.core.problems import parse_yaml
from scripts.core.sheet_spec import (
    INPUTS, KINDS, box_patterns, check_sheet_spec, find_box, holds, load_sheet_spec, matches, resolve,
)
from scripts.core.sports import SPORTS_ROOT, discover_sports, load_sport

# Sports whose sheet.yml comes with their own stage 7 package. Take a sport off this list when its sheet.yml lands
# (the test below fails until then, so the list cannot go stale).
SHEET_PENDING = set()

SPORTS = discover_sports(SPORTS_ROOT)
WITH_SHEET = [s for s in SPORTS if (SPORTS_ROOT / s / "sheet.yml").is_file()]


def sport_and_sheet(sport_id):
    sport, problems = load_sport(sport_id, SPORTS_ROOT)
    assert sport is not None, problems
    spec, problems = load_sheet_spec(sport.folder, f"sports/{sport_id}", sport.spec)
    assert spec is not None and not problems, problems
    return sport, spec


def defaults(sport):
    return {key: opt["default"] for key, opt in sport.spec["options"].items()}


# ------------------------------------------------------------------ 1. the schema

def test_every_sport_has_a_sheet_spec_or_is_still_pending():
    for sport_id in SPORTS:
        has = (SPORTS_ROOT / sport_id / "sheet.yml").is_file()
        if sport_id in SHEET_PENDING:
            assert not has, f"sports/{sport_id}/sheet.yml exists: take {sport_id!r} off SHEET_PENDING"
        else:
            assert has, f"sports/{sport_id}/ has no sheet.yml (stage 7: every sport needs one)"
    assert "stub" in WITH_SHEET


@pytest.mark.parametrize("sport_id", WITH_SHEET)
def test_the_sheet_spec_is_clean_and_resolves_under_the_defaults(sport_id):
    sport, spec = sport_and_sheet(sport_id)
    resolved = resolve(spec, defaults(sport))
    json.dumps(resolved)                                  # what build.py writes as enter/data/sheet.json
    assert [s["id"] for s in resolved["sections"]]
    for section in resolved["sections"]:
        assert section["kind"] in KINDS and "when" not in section
    assert {b.input for b in box_patterns(resolve(spec, defaults(sport), all_variants=True))} <= set(INPUTS)


STUB_SPEC = {
    "form": {"code": "ST-ST1", "title": "Stub score sheet"},
    "blocks": ["periods", "final"],
    "sections": [
        {"id": "periods", "kind": "boxes", "path": "periods", "label": "Halves", "count": {"option": "periods"},
         "box": {"input": "count"}},
        {"id": "final", "kind": "field", "sides": True, "path": "final", "label": "Final", "box": {"input": "count"}},
    ],
}
STUB_OPTIONS = {"options": {"periods": {"type": "int", "default": 2}, "overtime": {"type": "choice", "default": "none",
                                                                                    "values": ["none", "overtime"]}}}


def broken(change):
    spec = copy.deepcopy(STUB_SPEC)
    change(spec)
    return {(p.at, p.message) for p in check_sheet_spec(spec, "sheet.yml", STUB_OPTIONS) if p.level == "error"}


def section(spec, i):
    return spec["sections"][i]


MISTAKES = [
    ("an unknown kind", lambda s: section(s, 0).update(kind="grid"), "sections.0.kind", "'grid' is not allowed"),
    ("an unknown input", lambda s: section(s, 0)["box"].update(input="dial"), "sections.0.box.input",
     "'dial' is not allowed"),
    ("an option that does not exist", lambda s: section(s, 0).update(count={"option": "halves"}),
     "sections.0.count.option", "'halves' is not an option"),
    ("a choice option as a count", lambda s: section(s, 0).update(count={"option": "overtime"}),
     "sections.0.count.option", "not a whole-number option"),
    ("a when naming an unknown option", lambda s: section(s, 1).update(when={"extra": [True]}),
     "sections.1.when.extra", "'extra' is not an option"),
    ("a when naming a value the option lacks", lambda s: section(s, 1).update(when={"overtime": ["shootout"]}),
     "sections.1.when.overtime.0", "'shootout' is not allowed"),
    ("a block with no section", lambda s: s["blocks"].append("players"), "blocks", "'players' has no section"),
    ("a section outside the blocks", lambda s: s["blocks"].remove("final"), "sections.1.path",
     "'final' is not in blocks"),
    ("a placeholder other than {side}", lambda s: section(s, 1).update(path="periods.{side}.{n}"), "sections.1.path",
     "must be keys joined by dots"),
    ("the same box twice", lambda s: s["sections"].append(dict(section(s, 1), id="again")), "sections.2.box",
     "writes the same box as sections.1.box"),
    ("a box inside a box", lambda s: s["sections"].append(
        {"id": "x", "kind": "field", "path": "final.{side}.extra", "sides": True, "label": "X", "box": {"input": "tick"}}),
     "sections.2.box", "a box inside another box"),
    ("a section key the kind does not take", lambda s: section(s, 1).update(count=3), "sections.1.count",
     "'count' is not a known key here"),
    ("a missing count", lambda s: section(s, 0).pop("count"), "sections.0.count", "is required in a boxes section"),
    ("a keyed box without a key", lambda s: s["sections"].append(
        {"id": "x", "kind": "record", "path": "final", "label": "X", "fields": [{"input": "tick", "label": "T"}]}),
     "sections.2.fields.0.key", "is required"),
    ("a choice without values", lambda s: section(s, 1)["box"].update(input="choice"), "sections.1.box.values",
     "is required for a choice box"),
    ("{side} in a log", lambda s: s["sections"].append(
        {"id": "x", "kind": "log", "path": "final.{side}", "label": "X", "count": 3,
         "columns": [{"key": "a", "input": "tick", "label": "A"}]}), "sections.2.path", "one table for both teams"),
    ("a duplicate section id", lambda s: section(s, 1).update(id="periods"), "sections.1.id",
     "'periods' is also the id of sections.0"),
    ("a bad form code", lambda s: s["form"].update(code="bb 1"), "form.code", "must be a form code"),
    ("marks with a long symbol", lambda s: section(s, 1).update(box={"input": "marks", "count": 3,
                                                                       "symbols": {"MM": "made"}}),
     "sections.1.box.symbols.MM", "must be one character"),
    ("words on a box that is not a number", lambda s: section(s, 1).update(box={"input": "tick", "words": {"x": "X"}}),
     "sections.1.box.words", "'words' is not a known key here"),
    ("a word that is not a word", lambda s: section(s, 1)["box"].update(words={"Bench!": "Bench"}),
     "sections.1.box.words.Bench!", "must be a lower-case word"),
    ("labels that do not fit the values", lambda s: section(s, 1).update(
        box={"input": "choice", "values": [True, False], "labels": ["Scored"]}),
     "sections.1.box.labels", "one label per value (2), not 1"),
]


@pytest.mark.parametrize("what, change, at, words", MISTAKES, ids=[m[0] for m in MISTAKES])
def test_each_mistake_is_reported_at_its_path(what, change, at, words):
    found = broken(change)
    assert any(a == at and words in message for a, message in found), (what, found)


def test_the_example_is_clean():
    assert broken(lambda s: None) == set()


# ------------------------------------------------------------------ the resolver

def test_resolve_fills_counts_applies_when_and_names_the_side():
    _, spec = sport_and_sheet("stub")
    plain = resolve(spec, {"periods": 3, "overtime": "none"})
    assert [s["id"] for s in plain["sections"]] == ["periods", "final", "players"]
    assert plain["sections"][0]["count"] == 3 and plain["sections"][0]["path"] == "periods.{side}"
    assert plain["sections"][1]["path"] == "final.{side}"
    overtime = resolve(spec, {"periods": 2, "overtime": "overtime"})
    assert [s["id"] for s in overtime["sections"]] == ["periods", "overtime", "final", "players"]
    assert "when" not in overtime["sections"][1]
    assert [s["id"] for s in resolve(spec, {"periods": 2, "overtime": "none"}, all_variants=True)["sections"]] == \
        ["periods", "overtime", "final", "players"]
    assert spec["sections"][0]["count"] == {"option": "periods"}          # the spec itself is never changed


def test_paths_find_their_boxes():
    _, spec = sport_and_sheet("stub")
    patterns = box_patterns(resolve(spec, {"periods": 2, "overtime": "none"}))
    assert find_box(patterns, "periods.home.1").template == "periods.{side}.{n}"
    assert find_box(patterns, "periods.home.2") is None                   # two halves: no third box
    assert find_box(patterns, "players.away.14.pts").template == "players.{side}.{row}.pts"
    assert find_box(patterns, "players.away.15.pts") is None
    assert find_box(patterns, "players.zzz.0.pts") is None
    assert find_box(patterns, "players.away.01.pts") is None
    assert holds(patterns, "players.away.3") and holds(patterns, "players") and holds(patterns, "")
    assert not holds(patterns, "fouls") and not holds(patterns, "players.away.3.num")
    assert matches(patterns[1], "final.away") and not matches(patterns[1], "final")


# ------------------------------------------------------------------ 2 and 3: the spec and the rules agree

def leaves(node, at=""):
    """(path, value) for every leaf: a value that is not a block or a list, or an empty one."""
    if isinstance(node, dict) and node:
        for key, value in node.items():
            yield from leaves(value, f"{at}.{key}" if at else str(key))
    elif isinstance(node, list) and node:
        for i, value in enumerate(node):
            yield from leaves(value, f"{at}.{i}" if at else str(i))
    else:
        yield at, node


def related(a, b):
    """One path is the other, or inside it."""
    return a == b or a.startswith(b + ".") or b.startswith(a + ".") or a == "" or b == ""


def fixture_cases(sport):
    folder = sport.folder / "fixtures"
    context = parse_yaml((folder / "context.yml").read_text(encoding="utf-8"))
    for path in sorted(folder.glob("*.yml")):
        if path.name == "context.yml":
            continue
        case = parse_yaml(path.read_text(encoding="utf-8"))
        expected = json.loads(path.with_name(path.name[:-4] + ".expected.json").read_text(encoding="utf-8"))
        options = {**defaults(sport), **context["options"], **case["fixture"]["options"]}
        errors = [p["at"] for p in expected["problems"] if p["level"] == "error"]
        accepted = [(at, value) for at, value in leaves(case["sheet"]) if not any(related(at, e) for e in errors)]
        yield path.stem, options, accepted


COVERED = [s for s in WITH_SHEET if (SPORTS_ROOT / s / "fixtures" / "context.yml").is_file()]


@pytest.mark.parametrize("sport_id", COVERED)
def test_every_box_the_rules_accept_is_drawn(sport_id):
    sport, spec = sport_and_sheet(sport_id)
    missing = []
    for name, options, accepted in fixture_cases(sport):
        patterns = box_patterns(resolve(spec, options))
        for at, value in accepted:
            empty = isinstance(value, (dict, list))
            if not (holds(patterns, at) if empty else find_box(patterns, at)):
                missing.append(f"{name}: {at}")
    assert not missing, "the rules accept these, but sheet.yml has no box for them:\n" + "\n".join(missing)


@pytest.mark.parametrize("sport_id", COVERED)
def test_every_box_the_page_draws_is_accepted_somewhere(sport_id):
    sport, spec = sport_and_sheet(sport_id)
    every = box_patterns(resolve(spec, defaults(sport), all_variants=True))
    seen = set()
    for _, options, accepted in fixture_cases(sport):
        patterns = box_patterns(resolve(spec, options))
        for at, value in accepted:
            box = find_box(patterns, at)
            if box is not None:
                seen.add(box.template)
    unused = [b.template for b in every if b.template not in seen]
    assert not unused, "no fixture fills these boxes with a value the rules accept (add a case, or fix sheet.yml):\n" \
        + "\n".join(unused)


def test_a_player_box_with_write_in_has_the_name_box_beside_it():
    """`write_in: name` (spec 2.2): the row's `name` (someone not in players.yml) is a box of the sheet too, so a
    problem on it lands on the page and the box-coverage tests count it; a separate `name` column clashes with it."""
    sport = {"options": {}}
    spec = {"form": {"code": "ST-X1", "title": "X"}, "blocks": ["players"], "sections": [
        {"id": "players", "kind": "rows", "path": "players", "label": "Players", "count": 3, "columns": [
            {"key": "player", "input": "player", "label": "Player", "write_in": "name"},
            {"key": "pts", "input": "count", "label": "Points"}]}]}
    assert check_sheet_spec(spec, "sheet.yml", sport) == []
    patterns = box_patterns(resolve(spec, {}))
    assert [p.template for p in patterns] == ["players.{side}.{row}.player", "players.{side}.{row}.name",
                                              "players.{side}.{row}.pts"]
    assert find_box(patterns, "players.home.2.name").input == "text"
    clash = copy.deepcopy(spec)
    clash["sections"][0]["columns"].append({"key": "name", "input": "text", "label": "Name"})
    assert any("same box" in p.message for p in check_sheet_spec(clash, "sheet.yml", sport))
