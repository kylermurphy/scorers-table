"""The stub's fixtures (sports/stub/fixtures/): the core's test sport has shared fixtures like the real sports, so the
generic runners (this one in Python, tests/js/sport_fixtures.test.mjs in Node) and the sheet spec coverage tests
(tests/test_sheet_spec.py) are tried on it before any real sport is ported.

Each case is `<name>.yml` (`fixture: {folder, game_type, options}` and `sheet:`) with `<name>.expected.json`
(`problems`, and `reading`: null unless `readable` says the sheet reads). `UPDATE_FIXTURES=1 python -m pytest
tests/test_stub_fixtures.py` rewrites the expected files; read the diff before committing it.
"""
import json
import os
from dataclasses import asdict
from pathlib import Path

import pytest

from scripts.core.model import Player, SportContext, Team
from scripts.core.problems import call_sport, parse_yaml
from scripts.core.sports import SPORTS_ROOT, load_sport, readable

FIXTURES = SPORTS_ROOT / "stub" / "fixtures"
CASES = sorted(p.name[:-len(".yml")] for p in FIXTURES.glob("*.yml") if p.name != "context.yml")
UPDATE = bool(os.environ.get("UPDATE_FIXTURES"))

SPORT, LOAD_PROBLEMS = load_sport("stub", SPORTS_ROOT)


def load_context():
    raw = parse_yaml((FIXTURES / "context.yml").read_text(encoding="utf-8"))
    teams = {t["id"]: Team(t["id"], t["name"], t["code"]) for t in raw["teams"]}
    players = {p["id"]: Player(p["id"], p["name"], p["team"], p.get("number"), p.get("sub", False), p.get("position"))
               for p in raw["players"]}
    return raw, teams, players


def context_for(case):
    raw, teams, players = load_context()
    fixture = case["fixture"]
    defaults = {key: opt["default"] for key, opt in SPORT.spec["options"].items()}
    options = {**defaults, **raw["options"], **fixture["options"]}
    return SportContext(sport=SPORT.spec, options=options, teams=teams, players=players, sides=raw["sides"],
                        game_type=fixture["game_type"], folder=fixture["folder"])


def run(name):
    case = parse_yaml((FIXTURES / f"{name}.yml").read_text(encoding="utf-8"))
    ctx = context_for(case)
    problems = call_sport("check", SPORT.rules.check, case["sheet"], ctx)
    reading = None
    if readable(SPORT.rules, case["sheet"], ctx, problems):
        read = call_sport("read", SPORT.rules.read, case["sheet"], ctx)
        reading = {"score": asdict(read.score), "lines": [asdict(ln) for ln in read.lines], "team_lines": read.team_lines,
                   "facts": read.facts}
    return [{"level": p.level, "at": p.at, "message": p.message} for p in problems], reading


def test_the_stub_has_fixtures():
    assert not LOAD_PROBLEMS
    assert len(CASES) >= 8
    if not UPDATE:
        assert {p.name[:-len(".expected.json")] for p in FIXTURES.glob("*.expected.json")} == set(CASES)


@pytest.mark.parametrize("name", CASES)
def test_fixture(name):
    problems, reading = run(name)
    path = FIXTURES / f"{name}.expected.json"
    if UPDATE:
        path.write_text(json.dumps({"problems": problems, "reading": reading}, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
        return
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert problems == expected["problems"]
    assert reading == expected["reading"]


def test_a_draft_with_an_empty_box_does_not_read_and_a_clean_game_does():
    assert run("draft-without-a-final")[1] is None
    assert run("clean")[1]["score"]["final"] == {"home": 21, "away": 20}
