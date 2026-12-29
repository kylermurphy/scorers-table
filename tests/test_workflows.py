"""The workflows work in every state (docs/stage-8-spec.md, sections 5 and 6), the Pages check, `github:` filled in
by the workflow, and the five steps."""
from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path

import pytest
import yaml

from scripts import build, pages_check
from scripts.core import mode, progress
from scripts.core.model import LAYOUTS
from scripts.core.sports import demo_sports
from scripts.setup import files, setup_league
from tests import template_root

ROOT = Path(__file__).resolve().parent.parent
BUILD = yaml.safe_load((ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8"))
SETUP = yaml.safe_load((ROOT / ".github" / "workflows" / "setup.yml").read_text(encoding="utf-8"))
NIGHTLY = yaml.safe_load((ROOT / ".github" / "workflows" / "nightly.yml").read_text(encoding="utf-8"))
TEMPLATE_ONLY = ("Cache the Playwright browser", "Install Chromium", "Run the JavaScript tests", "Run tests",
                 "Check colour contrast", "Check the CSS fallbacks", "Check the demos for sideways scroll",
                 "Check the entry pages")


def on(workflow: dict) -> dict:
    return workflow[True]                                    # YAML 1.1 reads the key `on` as true


def steps() -> list[dict]:
    return BUILD["jobs"]["build"]["steps"]


def test_the_forms_boxes_are_the_scripts_options_and_its_sports_are_the_demo_sports():
    inputs = on(SETUP)["workflow_dispatch"]["inputs"]
    args = setup_league.parse_args(["--sport", "x", "--name", "x", "--timezone", "x"])
    assert set(inputs) == {"sport", "name", "timezone", "season", "look", "paper"} <= set(vars(args))
    assert [s.lower().replace("-", "") for s in inputs["sport"]["options"]] == sorted(demo_sports(ROOT / "sports")) \
        or set(setup_league.SPORTS) == set(demo_sports(ROOT / "sports"))
    assert inputs["sport"]["options"] == list(setup_league.SPORTS.values())
    looks = inputs["look"]["options"]
    assert looks[0] == setup_league.OWN_LOOK and sorted(x.lower().replace("-", "") for x in looks[1:]) == sorted(LAYOUTS)
    assert [x.lower() for x in inputs["paper"]["options"]] == list(setup_league.PAPERS)
    assert inputs["season"]["default"] == setup_league.SHIPPED_SEASON


def test_setup_calls_the_build_on_the_commit_it_made_with_what_the_build_needs():
    assert "ref" in on(BUILD)["workflow_call"]["inputs"]
    publish = SETUP["jobs"]["publish"]
    assert publish["uses"] == "./.github/workflows/build.yml" and "needs.setup.outputs.sha" in publish["with"]["ref"]
    for key, value in wanted_permissions().items():
        assert publish["permissions"][key] in (value, "write"), key
    assert SETUP["jobs"]["setup"]["permissions"]["contents"] == "write"
    for job in ("gate", "build"):
        checkout = next(s for s in BUILD["jobs"][job]["steps"] if s.get("uses", "").startswith("actions/checkout"))
        assert checkout["with"]["ref"] == "${{ inputs.ref }}"


def wanted_permissions() -> dict:
    """What build.yml's jobs ask for, together: a caller must grant at least this."""
    wanted = {}
    for job in BUILD["jobs"].values():
        for key, value in (job.get("permissions") or BUILD["permissions"]).items():
            if wanted.get(key) != "write":
                wanted[key] = value
    return wanted


def test_the_schedule_is_in_a_workflow_of_its_own_that_calls_the_build():
    # GitHub switches a scheduled workflow off after 60 days without a commit in a public repository, and a
    # switched-off workflow runs for no event: with the schedule in build.yml a league's first push after the
    # off-season would publish nothing. In nightly.yml only the nightly run stops (docs/setup.md says how to restart).
    assert "schedule" not in on(BUILD)
    assert set(on(NIGHTLY)) == {"schedule"} and on(NIGHTLY)["schedule"] == [{"cron": "23 * * * *"}]
    job = NIGHTLY["jobs"]["build"]
    assert job["uses"] == "./.github/workflows/build.yml" and "with" not in job
    for key, value in wanted_permissions().items():
        assert job["permissions"][key] in (value, "write"), key
    assert NIGHTLY["permissions"] == {"contents": "read"}
    # the nightly skips still key on the event, which a called workflow sees as the caller's (`schedule`)
    assert "github.event_name == 'schedule'" in BUILD["concurrency"]["group"]
    guide = (ROOT / "docs" / "setup.md").read_text(encoding="utf-8")
    assert f"**Actions**, **{NIGHTLY['name']}**" in guide and "**Enable workflow**" in guide


def test_no_workflow_shares_a_concurrency_group_with_the_build_it_calls():
    # A caller and its called workflow in one group wait for each other for ever (or cancel each other).
    for caller in (SETUP, NIGHTLY):
        group = (caller.get("concurrency") or {}).get("group", "")
        assert not group.startswith("pages-"), group


def test_the_templates_own_checks_never_run_in_a_copy():
    named = {s.get("name"): s for s in steps()}
    for name in TEMPLATE_ONLY:
        assert named[name]["if"].startswith("env.TEMPLATE == 'true' && hashFiles("), name
    node = next(s for s in steps() if s.get("uses", "").startswith("actions/setup-node"))
    assert node["if"].startswith("env.TEMPLATE == 'true'")
    assert "github.event.repository.fork" in BUILD["jobs"]["build"]["env"]["TEMPLATE"]
    assert mode.TEMPLATE_REPO in BUILD["jobs"]["build"]["env"]["TEMPLATE"]
    assert mode.TEMPLATE_REPO in BUILD["jobs"]["build"]["env"]["SHOWCASE"]
    assert f"https://github.com/{mode.TEMPLATE_REPO}" in (ROOT / "landing.yml").read_text(encoding="utf-8")


def test_no_step_that_always_runs_needs_a_file_a_copy_removes():
    manifest = files.load()
    removed = [e for e in manifest["template"]]
    for job in BUILD["jobs"].values():
        for step in job.get("steps", []):
            if "env.TEMPLATE" in step.get("if", ""):
                continue
            run = step.get("run", "")
            used = [e for e in removed if e.rstrip("/") in run and e != "requirements-ci.txt"]
            assert not used, (step.get("name"), used)
    install = next(s for s in steps() if s.get("name") == "Install Python packages")
    assert "[ -f requirements-ci.txt ]" in install["run"]


def test_pages_is_asked_about_before_it_is_set_up_and_nothing_is_published_while_it_is_off():
    names = [s.get("name") for s in steps()]
    assert names.index("Is GitHub Pages on?") < names.index("Set up Pages")
    named = {s.get("name"): s for s in steps()}
    for name in ("Set up Pages", "Upload the site"):
        assert "steps.pages_on.outputs.enabled != 'false'" in named[name]["if"], name
    assert "needs.build.outputs.pages != 'false'" in BUILD["jobs"]["deploy"]["if"]


class Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener(code: int, body: dict | None = None):
    def open_(request, timeout):
        if code != 200:
            raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)
        return Answer(json.dumps(body).encode())
    return open_


def test_pages_on_off_and_an_api_error():
    assert pages_check.ask("a/b", "t", opener=opener(200, {"build_type": "workflow", "html_url": "https://x/"})) \
        == (True, "https://x/")
    assert pages_check.ask("a/b", "t", opener=opener(200, {"build_type": "legacy"}))[0] is False
    assert pages_check.ask("a/b", "t", opener=opener(404)) == (False, "")
    assert pages_check.ask("a/b", "t", opener=opener(500)) == (True, "")


def test_pages_off_says_the_next_step_and_ends_well(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(pages_check, "ask", lambda *a, **k: (False, ""))
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    assert pages_check.main([]) == 0
    assert "enabled=false" in (tmp_path / "out").read_text()
    assert pages_check.NEXT in (tmp_path / "summary").read_text() and "::notice" in capsys.readouterr().out
    (tmp_path / "summary").unlink()
    assert pages_check.main(["--quiet"]) == 0 and not (tmp_path / "summary").exists()


@pytest.mark.parametrize("line, flag, repo", [
    ("", "own/site", "own/site"),
    ("github: false\n", "own/site", None),
    ('github: {repo: "other/one"}\n', "own/site", "other/one"),
    ("", "", None),
])
def test_github_is_filled_in_from_the_repository_unless_league_yml_says(tmp_path, monkeypatch, line, flag, repo):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    root = tmp_path / "site"
    root.mkdir()
    template_root.copy_data(root)
    (root / "sports").symlink_to(ROOT / "sports", target_is_directory=True)
    (root / "league.yml").write_text('name: "A"\nsport: basketball\ntimezone: UTC\n' + line, encoding="utf-8")
    flags = ["--github-repo", flag] if flag else []
    assert build.main(["--root", str(root), "--out", str(tmp_path / "out"), *flags]) == 0
    season = json.loads((tmp_path / "out" / "enter" / "data" / "season.json").read_text(encoding="utf-8"))
    assert (season["github"] or {}).get("repo") == repo


def test_the_five_steps_from_each_state(tmp_path):
    data = tmp_path / "data"
    (data / "2027" / "games").mkdir(parents=True)
    (data / "seasons.yml").write_text('- id: "2027"\n  current: true\n', encoding="utf-8")

    def text(set_up):
        return progress.next_step(data, set_up, "o/r", "main", "https://o.github.io/r")

    assert text(False).startswith("Step 2 of 5 done.") and "actions/workflows/setup.yml" in text(False)
    assert text(True).startswith("Step 3 of 5 done.") and "edit/main/data/2027/teams.yml" in text(True)
    (data / "2027" / "teams.yml").write_text("- {id: a, name: A, code: AA}\n", encoding="utf-8")
    assert progress.season_missing(data) == ["players.yml", "schedule.csv"]
    (data / "2027" / "players.yml").write_text("- {id: a, name: Ann B., team: a}\n", encoding="utf-8")
    (data / "2027" / "schedule.csv").write_text("game_id,date\nx,2027-01-01\n", encoding="utf-8")
    assert text(True).startswith("Step 4 of 5 done.") and "https://o.github.io/r/enter/" in text(True)
    (data / "2027" / "games" / "x.yml").write_text("{}", encoding="utf-8")
    assert text(True) == "All five steps done."


def test_a_failed_runs_summary_is_a_table_of_file_place_and_message(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    root = tmp_path / "site"
    root.mkdir()
    (root / "league.yml").write_text("sports: curling\n", encoding="utf-8")            # a mistyped line
    summary = tmp_path / "summary.md"
    assert build.main(["--root", str(root), "--summary", str(summary)]) == 1
    text = summary.read_text(encoding="utf-8")
    assert "| File | Place | Problem |" in text and "| league.yml | sports |" in text
