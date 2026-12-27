"""The basketball paste fixtures (sports/basketball/fixtures/paste/, docs/stage-7-spec.md 5.2): the chat answers the
entry page's importer is tested on. Here the Python side holds the expected drafts to the rules: each is a game file
the rules accept as a draft, with errors only where one of its flags points (or at a jersey number nobody wrote); its match list covers its roster rows;
and each answer's code block reads with the strict reader."""
import re

import pytest

from scripts.core.model import Player, SportContext, Team
from scripts.core.problems import parse_yaml
from scripts.core.sports import SPORTS_ROOT, load_sport

FOLDER = SPORTS_ROOT / "basketball" / "fixtures" / "paste"
NAMES = sorted(p.stem for p in FOLDER.glob("*.txt"))
SPORT, _ = load_sport("basketball", SPORTS_ROOT)


def load_context():
    raw = parse_yaml((FOLDER / "context.yml").read_text(encoding="utf-8"))
    teams = {t["id"]: Team(t["id"], t["name"], t["code"]) for t in raw["teams"]}
    players = {p["id"]: Player(p["id"], p["name"], p["team"], p.get("number"), p.get("sub", False))
               for p in raw["players"]}
    return raw, teams, players


def expected(name):
    return parse_yaml((FOLDER / f"{name}.expected.yml").read_text(encoding="utf-8"))


def test_there_are_paste_fixtures():
    assert len(NAMES) >= 3


@pytest.mark.parametrize("name", NAMES)
def test_the_answer_holds_one_code_block_that_reads(name):
    blocks = re.findall(r"```yaml\n(.*?)```", (FOLDER / f"{name}.txt").read_text(encoding="utf-8"), re.S)
    assert len(blocks) == 1
    parse_yaml(blocks[0])


@pytest.mark.parametrize("name", NAMES)
def test_the_expected_draft_is_one_the_rules_accept(name):
    want = expected(name)
    file = want["file"]
    context, teams, players = load_context()
    options = {**{k: o["default"] for k, o in SPORT.spec["options"].items()}, **context["options"]}
    ctx = SportContext(sport=SPORT.spec, options=options, teams=teams, players=players,
                       sides={"home": file["home"], "away": file["away"]}, game_type="regular", folder="drafts")
    errors = [p for p in SPORT.rules.check(file["sheet"], ctx) if p.level == "error"]
    rows = {f"sheet.players.{side}.{i}": row for side, listed in file["sheet"]["players"].items()
            for i, row in enumerate(listed)}
    for problem in errors:
        at = "sheet." + problem.at
        unwritten = at.endswith(".num") and at[:-4] in rows and "num" not in rows[at[:-4]]
        assert unwritten or any(flag.startswith(at) for flag in want["flags"]), problem
    assert [m["at"] for m in want["matches"]] == [f"{at}.player" for at in rows]
    for match in want["matches"]:
        assert rows[match["at"].removesuffix(".player")].get("player") == match["player"]
        assert match["player"] is None or match["player"] in players
