"""The guide stays true (docs/stage-8-spec.md, sections 4 and 6): every ```text block in docs/setup.md is a message
our code prints, its links resolve on GitHub and on the site, its keys are league.yml's and its five step headings are
the names of the steps; the guide page and its progress box in each state. The Jekyll parts need Ruby and the gems
(skipped without them; CI always runs them)."""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml

from scripts import build, pages_check
from scripts.core import guide, mode, progress
from scripts.core.config import LEAGUE_KEYS
from scripts.core.problems import read_yaml_text
from scripts.setup import files, setup_league
from tests import template_root

ROOT = Path(__file__).resolve().parent.parent
GUIDE = (ROOT / "docs" / "setup.md").read_text(encoding="utf-8")
BLOCKS = [b.strip() for b in re.findall(r"(?ms)^ *```text\n(.*?)\n *```", GUIDE)]


# ------------------------------------------------------------------ the messages

def said(*argv: str, **answers) -> str:
    """What a run of build.py prints."""
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out):
        build.main(list(argv))
    return out.getvalue()


def refused(**answers) -> str:
    values = {"sport": "Hockey", "name": "A", "timezone": "UTC", "season": "2027", "look": "", "paper": "", **answers}
    try:
        setup_league.check_answers(setup_league.parse_args([f"--{k}={v}" for k, v in values.items()]))
    except setup_league.Refused as exc:
        return "\n".join(exc.problems)
    raise AssertionError(f"{answers} was accepted")


def league(root: Path, text: str) -> Path:
    root.mkdir(parents=True)
    template_root.copy_data(root)
    (root / "sports").symlink_to(ROOT / "sports", target_is_directory=True)
    (root / "league.yml").write_text(text, encoding="utf-8")
    return root


def data_messages(tmp: Path) -> str:
    """The build's messages for the mistakes the guide names."""
    head = 'name: "A"\nsport: basketball\ntimezone: UTC\n'
    root = league(tmp / "bad", head)
    season = next(p for p in (root / "data").iterdir() if p.is_dir() and not p.name.startswith("sample"))
    (season / "teams.yml").write_text("- {id: otters, name: Otters, code: OTT}\n", encoding="utf-8")
    (season / "players.yml").write_text("- {id: a-b, name: Ann Brown, team: otter}\n", encoding="utf-8")
    (season / "schedule.csv").write_text("game_id,date,time,home,away\n1-1,01/05/2027,7pm,otter,otters\n",
                                         encoding="utf-8")
    out = said("--root", str(root), "--check")
    (season / "players.yml").write_text("[]\n", encoding="utf-8")
    (season / "schedule.csv").write_text("game_id,date,time,home,away\n", encoding="utf-8")
    sample = sorted((root / "data" / "sample-2026-27" / "games").glob("*.yml"))[0]
    (season / "games").mkdir(exist_ok=True)
    shutil.copy(sample, season / "games" / sample.name)
    out += said("--root", str(root), "--check")
    for name, text in (("tz", head.replace("UTC", "America/Torono")), ("colour", head + 'colour: "#FFFF00"\n'),
                       ("nosport", 'name: "A"\n')):
        other = league(tmp / name, text)
        if name == "nosport":
            games = other / "data" / "2026-27" / "games"
            games.mkdir(parents=True, exist_ok=True)
            shutil.copy(sample, games / sample.name)
        out += said("--root", str(other), "--check")
    _, problems = read_yaml_text("[]\n- {id: a}\n")
    return out + "\n".join(p.message for p in problems)


def switch_messages(tmp: Path) -> str:
    """setup_league.plan's refusals."""
    out = []
    answers = {"sport": "hockey", "season": "2030", "name": "A", "timezone": "UTC", "layout": None, "paper": "letter"}
    root = league(tmp / "switch", 'name: "A"\nsport: basketball\ntimezone: UTC\n')
    games = root / "data" / "2026-27" / "games"
    games.mkdir(parents=True, exist_ok=True)
    (games / "x.yml").write_text("{}", encoding="utf-8")
    for prepare, change in ((None, {}), (lambda: (games / "x.yml").unlink(), {"sport": "basketball"}),
                            (lambda: (root / "data" / "seasons.yml").write_text("x: [", encoding="utf-8"),
                             {"sport": "basketball"}),
                            (lambda: (root / "league.yml").write_text("x: [", encoding="utf-8"), {})):
        if prepare:
            prepare()
        if change and not (root / "data" / "2030").exists() and "x: [" not in (root / "data" / "seasons.yml").read_text():
            (root / "data" / "2030").mkdir()
        try:
            setup_league.plan(root, {**answers, **change}, tmp)
        except setup_league.Refused as exc:
            out += exc.problems
    bare = tmp / "bare"
    (bare / "data").mkdir(parents=True)
    (bare / "league.yml").write_text("sport: basketball\n", encoding="utf-8")
    (bare / "data" / "seasons.yml").write_text("[]\n", encoding="utf-8")
    try:                                                    # no sports folder and no git history
        setup_league.plan(bare, answers, tmp)
    except setup_league.Refused as exc:
        out += exc.problems
    return "\n".join(out)


@pytest.fixture(scope="module")
def messages(tmp_path_factory) -> str:
    tmp = tmp_path_factory.mktemp("guide")
    patch = pytest.MonkeyPatch()
    patch.delenv("GITHUB_ACTIONS", raising=False)
    patch.setenv("GITHUB_REPOSITORY", mode.TEMPLATE_REPO)
    template = io.StringIO()
    with redirect_stderr(template), redirect_stdout(template):
        setup_league.main(["--sport=Hockey", "--name=A", "--timezone=UTC", f"--root={tmp}"])
    patch.delenv("GITHUB_REPOSITORY")
    fresh = league(tmp / "fresh", "# nothing yet\n")
    hand = league(tmp / "hand", 'name: "A"\nsport: basketball\ntimezone: UTC\n')
    done = setup_league.summary({"removed": [], "restored": [], "renamed": None, "season": "2027",
                                 "kept_season": False}, {"sport": "hockey", "name": "A"}, "", "main", "")
    text = "\n".join([
        template.getvalue(), pages_check.NEXT, done,
        progress.problem_table([]),
        said("--root", str(fresh), "--out", str(tmp / "out1")), said("--root", str(hand), "--out", str(tmp / "out2")),
        data_messages(tmp), switch_messages(tmp),
        refused(sport="Golf"), refused(name=" "), refused(name="x" * 101), refused(timezone="America/Torono"),
        refused(timezone="Nowhere"), refused(season="a/b"),
    ])
    patch.undo()
    return text


@pytest.mark.parametrize("block", BLOCKS, ids=[b[:40] for b in BLOCKS])
def test_every_quoted_message_is_one_the_code_prints(messages, block):
    """`…` stands for the variable parts; each piece must appear, in order, on one line of real output."""
    pattern = ".*?".join(re.escape(part) for part in block.split("…"))
    assert re.search(pattern, messages), block


def test_the_guide_quotes_the_messages_that_matter():
    for start in ("Step 1 of 5 done", "Step 3 of 5 done", "This season has", "Time zone", "League name is empty"):
        assert any(b.startswith(start) for b in BLOCKS), start


# ------------------------------------------------------------------ the lines and buttons the guide gives

@pytest.mark.parametrize("sport", list(setup_league.SPORTS))
def test_the_guides_player_and_schedule_lines_are_accepted(tmp_path, sport):
    """The lines a volunteer copies from step 4, for each sport: its own player line, the spare and the schedule rows."""
    name = {"basketball": "Basketball", "curling": "Curling", "hockey": "Hockey", "slopitch": "Slo-pitch"}[sport]
    mine = re.search(rf"(?m)^# {name} .*\n(- .*)$", GUIDE)[1]
    spare = re.search(r"(?m)^- \{id: jim-k.*$", GUIDE)[0]
    rows = re.findall(r"(?m)^2027-01-05-1,.*$", GUIDE)
    assert len(rows) == 2
    for i, row in enumerate(rows):
        root = league(tmp_path / str(i), f'name: "A"\nsport: {sport}\ntimezone: UTC\n')
        season = root / "data" / "2026-27"                  # alone: the committed sample is basketball's
        (root / "data" / "seasons.yml").write_text('- {id: 2026-27, label: "2026-27", current: true}\n', encoding="utf-8")
        (season / "teams.yml").write_text("- {id: otters, name: Otters, code: OTT}\n- {id: pines, name: Pines, code: PIN}\n",
                                          encoding="utf-8")
        (season / "players.yml").write_text(f"{mine}\n{spare}\n", encoding="utf-8")
        header = (ROOT / "data" / "2026-27" / "schedule.csv").read_text(encoding="utf-8").strip().splitlines()[0]
        (season / "schedule.csv").write_text(f"{header}\n{row}\n", encoding="utf-8")
        assert build.main(["--root", str(root), "--check"]) == 0, said("--root", str(root), "--check")


def test_the_entry_pages_buttons_the_guide_names_exist():
    page = (ROOT / "_layouts" / "entry.html").read_text(encoding="utf-8")
    sheets = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "sports").glob("*/sheet.yml"))
    for label in ("A game from the schedule", "Start this game's sheet"):
        assert f"**{label}**" in GUIDE and f">{label}<" in page, label
    for label in ("Add a player", "Add a batter"):
        assert f"**{label}**" in GUIDE and f"add: {label}" in sheets, label


# ------------------------------------------------------------------ the guide itself

def anchors(text: str) -> set[str]:
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"(?m)^#{1,6} (.*)$", text)}


def test_there_are_five_steps_and_they_are_the_names_the_build_uses():
    assert [n for n, _ in re.findall(r"(?m)^## Step (\d)\. (.+)$", GUIDE)] == ["1", "2", "3", "4", "5"]
    assert guide.step_names(GUIDE) == progress.STEPS and len(progress.STEPS) == 5


def test_every_link_of_the_guide_resolves_in_every_sports_copy():
    manifest = files.load()
    for target in re.findall(r"\]\(([^)\s]+)\)", GUIDE):
        if target.startswith("#"):
            assert target[1:] in anchors(GUIDE), target
            continue
        in_template = re.match(rf"https://github\.com/{mode.TEMPLATE_REPO}/blob/main/(.+)$", target)
        if in_template:
            assert (ROOT / in_template[1]).is_file(), target
            continue
        if target.startswith("https://"):
            continue
        path, _, anchor = target.partition("#")
        found = (ROOT / "docs" / path).resolve()
        rel = found.relative_to(ROOT).as_posix()
        assert found.is_file() and files.classify(rel, manifest) in ("keep", "replace"), target
        for sport in setup_league.SPORTS:
            text = found.read_text(encoding="utf-8")
            text = files.cut_sections(text, sport) if rel in files.CUT_DOCS else text
            assert not anchor or anchor in anchors(text), (target, sport)


def test_on_the_site_a_relative_link_goes_to_the_file_on_github():
    out = guide.rewrite_links("[a](data.md#teams) [b](../league.yml) [c](#contents) [d](https://x/y)", "o/r", "main")
    assert out == ("[a](https://github.com/o/r/blob/main/docs/data.md#teams) "
                   "[b](https://github.com/o/r/blob/main/league.yml) [c](#contents) [d](https://x/y)")


def test_every_league_yml_key_the_guide_names_exists():
    keys = set(re.findall(r"`([a-z_]+):(?: [^`]*)?`", GUIDE)) - {"team", "position", "current", "venue", "number", "sub"}
    keys |= {m for block in re.findall(r"(?ms)^```yaml\n(.*?)^```", GUIDE) for m in re.findall(r"(?m)^([a-z_]+):", block)}
    assert keys and keys <= set(LEAGUE_KEYS), keys - set(LEAGUE_KEYS)


def test_the_forms_boxes_and_looks_in_the_guide_are_the_forms():
    form = yaml.safe_load((ROOT / ".github" / "workflows" / "setup.yml").read_text(encoding="utf-8"))
    for box in form[True]["workflow_dispatch"]["inputs"].values():
        assert f"**{box['description']}:**" in GUIDE, box["description"]


# ------------------------------------------------------------------ the page in each state

def built(root: Path, out: Path, *flags: str) -> tuple[dict | None, str | None]:
    assert build.main(["--root", str(root), "--out", str(out), *flags]) == 0
    data = out / "_data" / "computed" / "setup.json"
    page = out / "setup" / "index.md"
    return (json.loads(data.read_text(encoding="utf-8")) if data.is_file() else None,
            page.read_text(encoding="utf-8") if page.is_file() else None)


def test_the_page_and_the_progress_box_in_each_state(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    root = league(tmp_path / "site", "# not set up\n")
    (root / "docs").mkdir()
    shutil.copy(ROOT / "docs" / "setup.md", root / "docs" / "setup.md")
    out = tmp_path / "out"

    data, page = built(root, out, "--github-repo", "o/r")
    assert "permalink: /\n" in page and data["banner_url"] == "" and data["progress"]["headline"].endswith("Step 2 of 5 done.")
    assert data["progress"]["next"]["links"][0]["url"] == "https://github.com/o/r/actions/workflows/setup.yml"
    assert "github.com/o/r/blob/main/docs/data.md" in page

    (root / "league.yml").write_text('name: "A"\nsport: basketball\ntimezone: UTC\n', encoding="utf-8")
    data, page = built(root, out, "--github-repo", "o/r")
    assert "permalink: /setup/" in page and data["banner_url"] == "/setup/"
    assert data["progress"]["headline"].endswith("Step 3 of 5 done.")
    assert [l["label"] for l in data["progress"]["next"]["links"]] == ["Edit teams.yml", "Edit players.yml",
                                                                      "Edit schedule.csv"]
    season = root / "data" / "2026-27"
    for name in ("teams.yml", "players.yml", "schedule.csv"):
        shutil.copy(root / "data" / "sample-2026-27" / name, season / name)
    data, _ = built(root, out)
    assert data["progress"]["headline"].endswith("Step 4 of 5 done.")
    assert data["progress"]["next"]["links"] == [{"label": "Open the entry page", "url": "/enter/", "external": False}]

    game = sorted((root / "data" / "sample-2026-27" / "games").glob("*.yml"))[0]
    (season / "games").mkdir(exist_ok=True)
    shutil.copy(game, season / "games" / game.name)
    assert built(root, out) == (None, None)                                  # the first game: /setup/ is gone

    (season / "games" / game.name).unlink()
    assert built(root, out)[1] and built(root, out, "--sample")[1] is None      # never in the /preview/ copy
    shutil.copy(ROOT / "landing.yml", root / "landing.yml")
    data, page = built(root, out, "--showcase")
    assert data["progress"]["showcase"] and not any(s["done"] for s in data["progress"]["steps"])
    assert data["banner_url"] == "" and "permalink: /setup/" in page


def test_a_page_someone_else_wrote_is_left_alone(tmp_path):
    (tmp_path / "setup").mkdir()
    (tmp_path / "setup" / "index.md").write_text("mine", encoding="utf-8")
    guide.remove_page(tmp_path)
    assert (tmp_path / "setup" / "index.md").is_file()
