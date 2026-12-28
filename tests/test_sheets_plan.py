"""The plan of the printed sheets: `_data/computed/print.json` (scripts/sheets/plan.py, docs/score-sheets-spec.md 4.1):
which games, which players, from which day, and when there is none. No reportlab needed. The per-sport golden files
(tests/golden/<sport>/_data/computed/print.json) pin the rest."""
import json

from scripts import build
from scripts.core.config import load_league
from scripts.core.loader import load_data
from scripts.core.model import Player
from scripts.core.sheet_spec import load_sheet_spec, resolve
from scripts.sheets.plan import ENGINE, fingerprint, roster, sheet_plan
from tests.test_build import computed, make_repo, run


def plan_of(out):
    return computed(out, "print.json")


def test_regulars_print_in_number_order_without_the_subs():
    players = {p.id: p for p in [
        Player("a", "Ann B.", "t", "12"), Player("b", "Bo C.", "t", "00"), Player("c", "Cy D.", "t", "0"),
        Player("d", "Di E.", "t", None), Player("e", "Ed F.", "t", "7"), Player("f", "Flo G.", "t", "3", sub=True),
        Player("g", "Al H.", "t", None), Player("h", "Hal I.", "other", "1")]}
    assert roster(players, "t") == [{"num": "0", "name": "Cy D."}, {"num": "00", "name": "Bo C."},
                                    {"num": "7", "name": "Ed F."}, {"num": "12", "name": "Ann B."},
                                    {"num": "", "name": "Al H."}, {"num": "", "name": "Di E."}]
    assert roster(players, "nobody") == []


def test_the_build_plans_each_game_day_from_today_on(tmp_path):
    root, out = make_repo(tmp_path), tmp_path / "out"
    assert run(root, out, today="2026-11-20")[0] == 0
    plan = plan_of(out)
    assert list(plan) == ["format", "paper", "form", "fingerprint", "league", "sport", "words", "sides_order",
                          "matchup", "season", "sheet", "blank", "days"]
    assert plan["paper"] == "letter" and plan["form"]["code"] == "ST-ST1" and plan["blank"] == {"file": "blank.pdf"}
    assert plan["season"]["today"] == "2026-11-20"
    dates = [d["date"] for d in plan["days"]]
    assert dates == sorted(dates) and dates[0] >= "2026-11-20" and all(d["file"] == f"{d['date']}.pdf"
                                                                       for d in plan["days"])
    game = plan["days"][0]["games"][0]
    assert list(game) == ["game_id", "date", "date_label", "time", "venue", "surface", "type", "away", "home"]
    assert game["type"] == "Regular" and game["venue"] == "[Venue]"
    # the stub prints its players in (print: prefill: players): each team carries its regulars
    assert all("players" in g["home"] and "players" in g["away"] for d in plan["days"] for g in d["games"])
    assert plan["fingerprint"] == fingerprint(plan["sheet"]) and len(plan["fingerprint"]) == 6
    # playoff slots whose teams are not known yet get no sheet (the sample's are all TBD)
    ids = {g["game_id"] for d in plan["days"] for g in d["games"]}
    assert not any(i.startswith("2027-01") for i in ids)


def test_cancelled_games_and_unknown_teams_are_left_out_and_an_empty_roster_still_prints(tmp_path):
    root, out = make_repo(tmp_path), tmp_path / "out"
    schedule = root / "data" / "sample-2026-27" / "schedule.csv"
    lines = schedule.read_text(encoding="utf-8").splitlines()
    header, rows = lines[0].split(","), [line.split(",") for line in lines[1:]]
    status, home = header.index("status"), header.index("home")
    future = [r for r in rows if r[1] >= "2026-11-20" and r[header.index("type")] == "regular"]
    future[0][status] = "cancelled"
    players = root / "data" / "sample-2026-27" / "players.yml"
    team = future[1][home]
    lines = players.read_text(encoding="utf-8").splitlines()       # every player of the team a sub: no regulars
    players.write_text("\n".join(line[:-1] + ", sub: true}" if f"team: {team}," in line or f"team: {team}}}" in line
                                 else line for line in lines) + "\n", encoding="utf-8")
    schedule.write_text("\n".join(",".join(r) for r in [header] + rows) + "\n", encoding="utf-8")
    assert run(root, out, today="2026-11-20")[0] == 0
    games = {g["game_id"]: g for d in plan_of(out)["days"] for g in d["games"]}
    assert future[0][0] not in games
    assert games[future[1][0]]["home"]["players"] == []


def test_today_is_the_sample_seasons_as_of(tmp_path):
    root, out = make_repo(tmp_path), tmp_path / "out"
    assert run(root, out, today=None)[0] == 0
    assert plan_of(out)["season"]["today"] == "2026-11-20"           # data/seasons.yml as_of


def test_a_demo_plans_only_the_next_game_day(tmp_path):
    root = make_repo(tmp_path)
    league, _ = load_league(root / "league.yml", sports_root=root / "sports", root=root)
    data = load_data(root, league, league.sport_def)
    sheet, _ = load_sheet_spec(league.sport_def.folder, "sports/stub", league.sport_def.spec)
    full = sheet_plan(league, data, sheet)
    demo = sheet_plan(league, data, sheet, demo=True)
    assert len(full["days"]) > 1 and demo["days"] == full["days"][:1]
    assert sheet_plan(league, data, sheet, paper="a4")["paper"] == "a4"


def test_score_sheets_false_writes_no_plan_and_removes_an_old_one(tmp_path, monkeypatch):
    root, out = make_repo(tmp_path), tmp_path / "out"
    assert run(root, out)[0] == 0 and (out / "_data" / "computed" / "print.json").is_file()
    monkeypatch.setattr(build, "_paper", lambda league: False)
    assert run(root, out)[0] == 0
    assert not (out / "_data" / "computed" / "print.json").exists()


def test_the_fingerprint_follows_the_options_and_the_engine(monkeypatch):
    from scripts.core.sports import SPORTS_ROOT, load_sport
    sport, _ = load_sport("curling", SPORTS_ROOT)
    spec, _ = load_sheet_spec(sport.folder, "sports/curling", sport.spec)
    options = {k: o["default"] for k, o in sport.spec["options"].items()}
    eight = fingerprint(resolve(spec, {**options, "ends": 8}, print=True))
    ten = fingerprint(resolve(spec, {**options, "ends": 10}, print=True))
    assert eight != ten and eight == fingerprint(resolve(spec, {**options, "ends": 8}, print=True))
    monkeypatch.setattr("scripts.sheets.plan.ENGINE", ENGINE + 1)
    assert fingerprint(resolve(spec, {**options, "ends": 8}, print=True)) != eight


def test_the_plan_is_json_without_reportlab():
    """build.py imports plan.py, which never imports reportlab (a league that only runs build.py needs nothing new)."""
    import subprocess
    import sys
    code = ("import sys; sys.modules['reportlab'] = None; import scripts.build, scripts.sheets.plan; "
            "print(json.dumps('ok'))")
    result = subprocess.run([sys.executable, "-c", "import json; " + code], cwd=build.ROOT, capture_output=True,
                            text=True)
    assert result.returncode == 0 and json.loads(result.stdout) == "ok", result.stderr
