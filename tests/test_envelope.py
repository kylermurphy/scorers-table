"""The envelope (the top of a game file) and the standings' check of a finished score, against the shared fixtures in
tests/fixtures/envelope/ (docs/stage-7-spec.md 3.1 and 3.3). The entry page's JavaScript runs the same files
(tests/js/core.test.mjs), so the build and the page agree on every message.

Each case is `<name>.yml` (`fixture: {stem, folder, photos}` and `file:`, the game file) with `<name>.expected.json`
(`problems`, and `envelope`: what the check read). `standings.yml` is a list of finished scores with
`standings.expected.json`. `UPDATE_FIXTURES=1 python -m pytest tests/test_envelope.py` rewrites the expected files;
read the diff before committing it.
"""
import json
import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from scripts.core.envelope import check_envelope
from scripts.core.model import Score
from scripts.core.problems import parse_yaml
from scripts.core.standings import score_problems

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "envelope"
CASES = sorted(p.name[:-len(".yml")] for p in FIXTURES.glob("*.yml") if p.name not in ("context.yml", "standings.yml"))
UPDATE = bool(os.environ.get("UPDATE_FIXTURES"))


@dataclass(frozen=True)
class Row:
    """A schedule row as the envelope reads one (the loader's ScheduleRow has these and more)."""
    game_id: str
    home: str
    away: str
    type: str = "regular"
    status: str = ""
    teams_known: bool = True

    @property
    def cancelled(self) -> bool:
        return self.status == "cancelled"


def context():
    raw = parse_yaml((FIXTURES / "context.yml").read_text(encoding="utf-8"))
    rows = {r["game_id"]: Row(**r) for r in raw["rows"]}
    return rows, set(raw["rejected"]), set(raw["photos"])


def run(name):
    case = parse_yaml((FIXTURES / f"{name}.yml").read_text(encoding="utf-8"))
    fixture = case["fixture"]
    rows, rejected, photos = context()
    exists = photos.__contains__ if fixture.get("photos", True) else None
    env, problems = check_envelope(case["file"], stem=fixture["stem"], folder=fixture["folder"], rows=rows,
                                   rejected=rejected, photo_exists=exists)
    envelope = {"readable": env.readable, "row": env.row.game_id if env.row else None, "checked_by": env.checked_by,
                "scorekeeper": env.scorekeeper, "notes": env.notes, "photo": env.photo, "forfeit": env.forfeit,
                "sheet": env.sheet}
    return [{"level": p.level, "at": p.at, "message": p.message} for p in problems], envelope


def dump(value):
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def test_there_are_cases_and_each_has_its_expected_file():
    assert len(CASES) >= 40
    if not UPDATE:
        assert {p.name[:-len(".expected.json")] for p in FIXTURES.glob("*.expected.json")} == {*CASES, "standings"}


@pytest.mark.parametrize("name", CASES)
def test_envelope_case(name):
    problems, envelope = run(name)
    path = FIXTURES / f"{name}.expected.json"
    if UPDATE:
        path.write_text(dump({"problems": problems, "envelope": envelope}), encoding="utf-8")
        return
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert problems == expected["problems"]
    assert envelope == expected["envelope"]


def standings_results():
    cases = parse_yaml((FIXTURES / "standings.yml").read_text(encoding="utf-8"))
    out = []
    for case in cases:
        score = Score(final=case["final"], periods={"home": [], "away": []}, final_at=case["final_at"])
        found = score_problems(score, case["game_type"], case["ties"])
        out.append({"name": case["name"], "problems": [{"level": p.level, "at": p.at, "message": p.message}
                                                       for p in found]})
    return out


def test_standings_cases():
    got = standings_results()
    path = FIXTURES / "standings.expected.json"
    if UPDATE:
        path.write_text(dump(got), encoding="utf-8")
        return
    assert got == json.loads(path.read_text(encoding="utf-8"))


def test_a_draft_is_never_stricter_than_a_finished_file_where_both_can_be_written():
    """The same file checked as a draft has no error a finished file would not have, except for its status."""
    rows, rejected, photos = context()
    for name in CASES:
        case = parse_yaml((FIXTURES / f"{name}.yml").read_text(encoding="utf-8"))
        file = case["file"]
        if not isinstance(file, dict):
            continue
        stem = case["fixture"]["stem"]
        as_final = {**file, "status": "final"}
        as_draft = {**file, "status": "draft"}
        _, final = check_envelope(as_final, stem=stem, folder="games", rows=rows, rejected=rejected,
                                  photo_exists=photos.__contains__)
        _, draft = check_envelope(as_draft, stem=stem, folder="drafts", rows=rows, rejected=rejected,
                                  photo_exists=photos.__contains__)
        errors = lambda found: {p.at for p in found if p.level == "error"}
        assert errors(draft) <= errors(final), name
