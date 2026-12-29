"""`sample_data: auto` (the default) and the sample that follows the sport (docs/stage-8-spec.md, 5.3)."""
import json
import re
from pathlib import Path

import pytest

from scripts import build, make_sample
from scripts.core.config import resolve_sample
from tests import template_root

ROOT = Path(__file__).resolve().parent.parent
TODAY = "2026-11-20"


@pytest.fixture(autouse=True)
def not_github(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


def make_root(tmp_path: Path, **lines: str) -> Path:
    """A basketball league with `sample_data` left to its default, and `lines` set in league.yml."""
    root = tmp_path / "site"
    root.mkdir()
    template_root.copy_data(root)
    (root / "sports").symlink_to(ROOT / "sports", target_is_directory=True)
    text = 'name: "A League"\nsport: basketball\ntimezone: UTC\n'
    for key, value in lines.items():
        text = re.sub(rf"(?m)^{key}: .*\n", "", text) + f"{key}: {value}\n"
    (root / "league.yml").write_text(text, encoding="utf-8")
    return root


def run(root: Path, *flags: str) -> int:
    return build.main(["--root", str(root), "--out", str(root / "out"), "--today", TODAY, *flags])


def active(root: Path) -> dict:
    return json.loads((root / "out" / "_data" / "computed" / "active.json").read_text(encoding="utf-8"))


def add_team(root: Path) -> None:
    (root / "data" / "2026-27" / "teams.yml").write_text("- {id: otters, name: Otters, code: OTT}\n", encoding="utf-8")


def test_auto_shows_the_sample_until_the_season_lists_a_team_and_says_why(tmp_path, capsys):
    root = make_root(tmp_path)
    assert run(root) == 0
    assert active(root)["season"] == "sample-2026-27" and active(root)["sample_mode"] is True
    assert "Showing the made-up sample season, sample-2026-27 (sample_data: auto, and 2026-27 lists no team yet)." \
        in capsys.readouterr().out
    add_team(root)
    assert run(root) == 0
    assert active(root)["season"] == "2026-27" and active(root)["sample_mode"] is False
    assert "Showing your own season, 2026-27 (sample_data: auto, and the season lists teams)." in capsys.readouterr().out


@pytest.mark.parametrize("setting, has_team, shown", [("true", True, True), ("false", False, False),
                                                      ("auto", False, True), ("auto", True, False)])
def test_true_and_false_hold_whatever_the_season_lists(tmp_path, setting, has_team, shown):
    root = make_root(tmp_path, sample_data=setting)
    if has_team:
        add_team(root)
    assert run(root) == 0
    assert active(root)["sample_mode"] is shown


def test_auto_without_a_sample_season_shows_the_real_one(tmp_path):
    root = make_root(tmp_path)
    (root / "data" / "seasons.yml").write_text('- id: 2026-27\n  current: true\n', encoding="utf-8")
    assert resolve_sample(root / "data", "auto") is False
    assert run(root) == 0 and active(root)["season"] == "2026-27"


def test_anything_but_auto_true_or_false_is_an_error(tmp_path, capsys):
    root = make_root(tmp_path, sample_data="yes please")
    assert run(root) == 1
    assert "league.yml: sample_data:" in capsys.readouterr().err


@pytest.mark.parametrize("sport", ["curling", "hockey", "slopitch"])
def test_the_sample_follows_a_sport_changed_by_hand_and_the_files_are_left_alone(tmp_path, sport, capsys):
    root = make_root(tmp_path, sport=sport)
    before = make_sample.files_on_disk(root / "data")
    assert run(root) == 0
    out = capsys.readouterr().out
    assert f"The committed sample is basketball's, so a {sport} one was made for this build." in out
    assert "The loader" not in out
    assert make_sample.files_on_disk(root / "data") == before
    assert active(root)["season"] == "sample-2026-27"


def test_a_sample_of_the_leagues_own_sport_is_not_remade_even_when_edited(tmp_path, capsys):
    root = make_root(tmp_path)
    teams = root / "data" / "sample-2026-27" / "teams.yml"
    teams.write_text(teams.read_text(encoding="utf-8").replace("Herons", "Egrets"), encoding="utf-8")
    assert run(root) == 0
    assert "committed sample" not in capsys.readouterr().out
    assert make_sample.foreign_samples("basketball", root / "data", root / "sports") == ""
