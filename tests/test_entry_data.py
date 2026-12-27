"""enter/data/: what the build writes for the score sheet entry page (scripts/core/entry_data.py, docs/stage-7-spec.md
4.2), when it writes it (the `entry_page` switch, the landing page), and that the page's JavaScript core reads a game
file of the built season exactly as the build does (with Node, when it is installed: CI has it)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts.core.entry_data import prompt_text
from scripts.core.problems import parse_yaml
from scripts.core.sheet_spec import resolve
from tests.conftest import set_landing_page
from tests.test_build import make_repo, run

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


def entry(out: Path) -> dict:
    folder = out / "enter" / "data"
    return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*"))
            if p.is_file()} if folder.is_dir() else {}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    base = tmp_path_factory.mktemp("entry")
    root, out = make_repo(base), base / "out"
    drafts = root / "data" / "sample-2026-27" / "drafts"
    drafts.mkdir(exist_ok=True)
    (drafts / "zz-broken.yml").write_text("game_id: [\n", encoding="utf-8")
    code, _, err = run(root, out)
    assert code == 0, err
    return root, out


def test_the_build_writes_the_entry_data_for_the_active_season(built):
    root, out = built
    files = entry(out)
    games = sorted(p.stem for p in (root / "data" / "sample-2026-27" / "games").glob("*.yml"))
    copies = {f"files/games/{g}.yml" for g in games}                                    # no drafts: not a demo
    assert set(files) == {"season.json", "sheet.json", "sport.json", "rules.js"} | copies   # the stub has no prompt.md
    season = json.loads(files["season.json"])
    for g in games:                                     # the copy: the same data, without who kept and checked it
        original = parse_yaml((root / "data" / "sample-2026-27" / "games" / f"{g}.yml").read_text(encoding="utf-8"))
        lost = [k for k in ("scorekeeper", "checked_by") if original.pop(k, None)]
        assert "checked_by" in lost and season["stripped"][f"games/{g}"] == lost
        assert parse_yaml(files[f"files/games/{g}.yml"]) == original
    assert season["season"] == {"id": "sample-2026-27", "label": season["season"]["label"], "folder": "data/sample-2026-27",
                                "sample": True, "today": "2026-11-20"}
    assert season["sport"] == {"id": "stub", "name": "Stub"}
    assert season["options"] == {"periods": 2, "overtime": "none"} and season["ties"] is True
    assert season["sides_order"] == ["home", "away"] and season["github"] is None
    assert [t["id"] for t in season["teams"]] and all(set(t) == {"id", "name", "code"} for t in season["teams"])
    assert all(set(p) == {"id", "name", "team", "number", "sub", "position"} for p in season["players"])
    row = season["schedule"][0]
    assert set(row) == {"game_id", "date", "time", "surface", "venue", "home", "away", "type", "round", "week", "status",
                        "teams_known"}
    assert season["files"]["games"] == games and season["files"]["copies"] == ["games"]
    drafts = {d["id"]: d["flags"] for d in season["files"]["drafts"]}
    assert drafts["zz-broken"] is None and all(isinstance(v, int) for k, v in drafts.items() if k != "zz-broken")
    spec = parse_yaml((ROOT / "sports" / "stub" / "sheet.yml").read_text(encoding="utf-8"))
    assert json.loads(files["sheet.json"]) == resolve(spec, {"periods": 2, "overtime": "none"})
    assert json.loads(files["sport.json"])["words"]["period"]["one"] == "Half"
    assert files["rules.js"] == (ROOT / "sports" / "stub" / "rules.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("sport", ["basketball", "curling", "hockey", "slopitch"])
def test_a_public_copy_of_every_sports_game_keeps_all_but_the_names(sport, tmp_path):
    """Every shared test case that is a game file: the copy reads back to the same data, types included, without the
    keys; the file itself is not touched."""
    from scripts.core.entry_data import public_copy
    seen = 0
    for fixture in sorted((ROOT / "sports" / sport / "fixtures").rglob("*.yml")):
        raw = parse_yaml(fixture.read_text(encoding="utf-8"))
        game = raw.get("file", raw) if isinstance(raw, dict) else None
        if not isinstance(game, dict) or "sheet" not in game:
            continue
        path = tmp_path / "game.yml"
        text = "# kept by Zed Q.\n" + yaml.safe_dump({**game, "scorekeeper": "Zed Q.", "checked_by": "Zed Q."}, sort_keys=False)
        path.write_text(text, encoding="utf-8")
        copy, lost = public_copy(path)
        assert lost == ["scorekeeper", "checked_by"] and path.read_text(encoding="utf-8") == text
        assert "Zed" not in copy and "scorekeeper" not in copy and "checked_by" not in copy
        expected = {k: v for k, v in parse_yaml(text).items() if k not in ("scorekeeper", "checked_by")}
        assert repr(parse_yaml(copy)) == repr(expected), fixture.name
        seen += 1
    assert seen


def test_entry_page_false_writes_none_and_removes_an_old_copy(tmp_path):
    root, out = make_repo(tmp_path), tmp_path / "out"
    assert run(root, out)[0] == 0 and entry(out)
    text = (root / "league.yml").read_text(encoding="utf-8")
    (root / "league.yml").write_text(text + "\nentry_page: false\n", encoding="utf-8")
    assert (out / "enter" / "index.html").read_text(encoding="utf-8").startswith('---\nlayout: "entry"')
    assert run(root, out)[0] == 0
    assert not (out / "enter").exists()                    # neither the page nor its data


def test_the_demo_try_it_page_never_names_github(tmp_path):
    from scripts.core.config import load_league
    from scripts.core.entry_data import entry_files
    from scripts.core.loader import load_data
    root = make_repo(tmp_path)
    text = (root / "league.yml").read_text(encoding="utf-8")
    (root / "league.yml").write_text(text + '\ngithub: {repo: "a-league/site"}\n', encoding="utf-8")
    league, problems = load_league(root / "league.yml", sports_root=root / "sports", root=root)
    data = load_data(root, league, league.sport_def)
    for demo, github in ((False, {"repo": "a-league/site", "branch": "main"}), (True, None)):
        files, _ = entry_files(league, data, root=root, demo=demo)
        season = json.loads(files["season.json"])
        assert season["demo"] is demo and season["github"] == github and season["prompt"] is False
        # a demo's drafts are made up: copied for its "try it" page; a real league's drafts never are
        assert season["files"]["copies"] == (["games", "drafts"] if demo else ["games"])
        drafts = {d["id"] for d in season["files"]["drafts"]}
        assert {n for n in files if n.startswith("files/drafts/")} == ({f"files/drafts/{d}.yml" for d in drafts} if demo else set())


def test_a_landing_page_root_has_no_entry_data_but_check_mode_writes_nothing_at_all(tmp_path):
    root, out = make_repo(tmp_path), tmp_path / "out"
    assert run(root, out, "--check")[0] == 0 and not (out / "enter").exists()
    league = (ROOT / "league.yml").read_text(encoding="utf-8")
    assert "landing_page: true" in league
    landing_root = tmp_path / "landing"
    shutil.copytree(ROOT / "sports", landing_root / "sports", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "data", landing_root / "data")
    shutil.copy(ROOT / "league.yml", landing_root / "league.yml")
    shutil.copy(ROOT / "landing.yml", landing_root / "landing.yml")
    shutil.copy(ROOT / "_config.yml", landing_root / "_config.yml")
    (landing_root / "enter" / "data").mkdir(parents=True)
    (landing_root / "enter" / "data" / "old.json").write_text("{}", encoding="utf-8")
    code, _, err = run(landing_root, landing_root)
    assert code == 0, err
    assert not (landing_root / "enter" / "data").exists()


def test_a_broken_sheet_spec_stops_the_build(tmp_path, capsys):
    root, out = make_repo(tmp_path), tmp_path / "out"
    sheet = root / "sports" / "stub" / "sheet.yml"
    sheet.write_text(sheet.read_text(encoding="utf-8").replace("kind: boxes", "kind: grid"), encoding="utf-8")
    code, _, err = run(root, out, capsys=capsys)
    assert code == 1 and "sports/stub/sheet.yml: sections.0.kind: 'grid' is not allowed" in err


def test_the_prompt_is_the_frame_with_the_sport_inside_and_the_options_filled_in(tmp_path):
    sport = tmp_path / "sports" / "x"
    sport.mkdir(parents=True)
    assert prompt_text(sport, tmp_path, {}, "X") is None
    (sport / "prompt.md").write_text("Read {{options.periods}} halves of {{sport_name}}.\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "entry-prompt.md").write_text("Start.\n\n{{sport}}\n\nOvertime: {{options.overtime}}. "
                                                       "Lineups: {{ options.lineups }}. {{options.nope}}\n", encoding="utf-8")
    text = prompt_text(sport, tmp_path, {"periods": 2, "overtime": "none", "lineups": True}, "Stub")
    assert text == "Start.\n\nRead 2 halves of Stub.\n\nOvertime: none. Lineups: yes. {{options.nope}}\n"


@pytest.mark.skipif(NODE is None, reason="needs Node (CI has it)")
def test_the_javascript_core_reads_the_built_season_as_the_build_does(built):
    """Every finished game and every draft of the built season, checked by core.js checkFile with season.json,
    sheet.json and rules.js as the page gets them: the finished games have no problem (the build passed), and a
    dump of each reads back to the same data."""
    root, out = built
    script = r"""
const fs = require("fs"), path = require("path");
const [rootDir, outDir] = process.argv.slice(1);
const core = require(path.join(process.cwd(), "assets/js/entry/core.js"));
const data = (n) => fs.readFileSync(path.join(outDir, "enter/data", n), "utf8");
const season = JSON.parse(data("season.json"));
const sheet = JSON.parse(data("sheet.json"));
const rules = require(path.join(process.cwd(), "sports", season.sport.id, "rules.js"));   // the same text (above)
const ctxSeason = { rows: season.schedule, sport: JSON.parse(data("sport.json")), options: season.options,
  teams: season.teams, players: season.players, ties: season.ties };
const sorted = (v) => Array.isArray(v) ? v.map(sorted) : v && typeof v === "object"
  ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v;
const same = (a, b) => JSON.stringify(sorted(core.toPlain(a))) === JSON.stringify(sorted(core.toPlain(b)));
const out = {};
for (const folder of ["games", "drafts"]) {
  const dir = path.join(rootDir, season.season.folder, folder);
  for (const f of fs.readdirSync(dir).filter((f) => f.endsWith(".yml")).sort()) {
    const { data: raw, problems } = core.readYaml(fs.readFileSync(path.join(dir, f), "utf8"));
    if (problems.length) { out[folder + "/" + f] = problems.map((p) => p.message); continue; }
    const result = core.checkFile(raw, { stem: f.slice(0, -4), folder, season: ctxSeason, rules });
    const again = core.parseYaml(core.dump(raw, { sheet, sides: season.sides_order }));
    out[folder + "/" + f] = { problems: result.problems.map((p) => [p.level, p.at]),
      same: same(again, raw), reads: result.reading !== null || raw.has("forfeit") };
  }
}
console.log(JSON.stringify(out));
"""
    done = subprocess.run([NODE, "-e", script, str(root), str(out)], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    results = json.loads(done.stdout)
    finished = {k: v for k, v in results.items() if k.startswith("games/")}
    assert finished and all(v["problems"] == [] and v["reads"] and v["same"] for v in finished.values()), finished
    assert results["drafts/zz-broken.yml"][0].startswith("This file is not valid YAML")
    for name, value in results.items():
        if name.startswith("drafts/") and name != "drafts/zz-broken.yml":
            assert not any(level == "error" for level, _ in value["problems"]), (name, value)
