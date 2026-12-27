"""What to print: `_data/computed/print.json` (docs/score-sheets-spec.md, 4.1). `build.py` plans, `make_sheets.py`
draws; this module never imports reportlab, so a league that only runs build.py needs nothing new.

    sheet_plan(league, data, spec, *, paper, demo=False) -> dict      the contents of print.json
    fingerprint(sheet) -> str                                          6 hex characters for a resolved print sheet

print.json (keys in this order; FORMAT says which shape):

    format        1
    paper         "letter" | "a4"
    form          {code, title}                       from sheet.yml
    fingerprint   "3f9a0c": a hash of the resolved sheet with its print block and the engine's ENGINE number; two
                  leagues with different options (8 or 10 ends) differ, and so does a sheet the engine lays out anew
    league        {name, code}
    sport         {id, name}
    words         {surface: "Sheet" | null, visitors: "Visitors", home: "Home"}
    sides_order   ["home", "away"] or ["away", "home"] (slo-pitch: visitors first), as league.json
    matchup       "vs" | "at"
    season        {id, label, today}                  today: the date the days start from (a sample season's as_of)
    sheet         sports/<id>/sheet.yml resolved for the season's options with print=True (sheet_spec.resolve; an
                  option the league has not decided prints as "[placeholder]" where the sheet's words name it)
    blank         {file: "blank.pdf"}
    days          [{date, file: "<date>.pdf", games: [game, ...]}]   each game day from today on (a demo: the next
                  one only); a day with no game that can be printed is left out
    game          {game_id, date, date_label ("Fri Nov 20, 2026"), time ("7:00 PM"), venue, surface (or null),
                   type ("Regular", or the playoff round, else "Playoff"),
                   away: team, home: team}
    team          {id, name, code, players: [{num, name}]}   players: only when a section says prefill: players;
                  the team's regulars (not subs) by jersey number (none last, then by name), num "" for none

Games are left out when cancelled or when their teams are not known yet (a playoff slot); a day's games are in
schedule order (time, then the file's order).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from typing import Any

from scripts.core.fmt import MONTHS, WEEKDAYS, format_time
from scripts.core.loader import LoadedData, ScheduleRow
from scripts.core.model import League, Player, Team
from scripts.core.sheet_spec import resolve
from scripts.core.sports import SIDES_ORDER

FORMAT = 1
ENGINE = 2                  # raise when layout.py moves a box: the fingerprint (and so the geometry key) changes
PAPERS = ("letter", "a4")
FILE = "print.json"
BLANK = "blank.pdf"
VISITORS, HOME = "Visitors", "Home"


def fingerprint(sheet: dict) -> str:
    """6 hex characters for a resolved print sheet (resolve(..., print=True)) and this engine."""
    text = json.dumps({"engine": ENGINE, "sheet": sheet}, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:6]


def date_label(d: dt.date) -> str:
    """'Fri Nov 20, 2026'."""
    return f"{WEEKDAYS[d.weekday()][:3]} {MONTHS[d.month - 1][:3]} {d.day}, {d.year}"


def _number_key(p: Player) -> tuple:
    n = p.number
    return (n is None, int(n) if n is not None else 0, len(n or ""), p.name, p.id)


def roster(players: dict[str, Player], team: str) -> list[dict]:
    """A team's regulars, as printed: by jersey number (no number last, then by name)."""
    regulars = sorted((p for p in players.values() if p.team == team and not p.sub), key=_number_key)
    return [{"num": p.number if p.number is not None else "", "name": p.name} for p in regulars]


def _type_word(row: ScheduleRow) -> str:
    if row.type == "regular":
        return "Regular"
    return row.round or "Playoff"


def _team(team: Team, players: dict[str, Player] | None) -> dict:
    out: dict[str, Any] = {"id": team.id, "name": team.name, "code": team.code}
    if players is not None:
        out["players"] = roster(players, team.id)
    return out


def sheet_plan(league: League, data: LoadedData, spec: dict, *, paper: str = "letter", demo: bool = False) -> dict:
    """print.json for the active season. `spec` is the sport's checked sheet.yml; `paper` "letter" or "a4"; `demo`
    (a sport demo) plans the next game day only."""
    if paper not in PAPERS:
        raise ValueError(f"paper must be one of {PAPERS}, not {paper!r}")
    sport = league.sport_def
    loaded = data.loaded[data.active]
    settings = loaded.settings
    undecided = {ph.setting.split(".", 1)[1] for ph in settings.placeholders if ph.setting.startswith("rules.")}
    sheet = resolve(spec, settings.rules, print=True, undecided=undecided)
    prefill = any(s["print"].get("prefill") == "players" for s in sheet["sections"])
    venue = loaded.season.venue
    surface_word = sport.spec["words"].get("surface") or None
    today = loaded.today
    rows = [r for r in loaded.schedule
            if r.date >= today and not r.cancelled and r.teams_known
            and r.home in loaded.teams and r.away in loaded.teams]
    rows.sort(key=lambda r: (r.date, r.time, r.row))
    days: list[dict] = []
    for row in rows:
        if not days or days[-1]["date"] != row.date.isoformat():
            if demo and days:
                break
            days.append({"date": row.date.isoformat(), "file": f"{row.date.isoformat()}.pdf", "games": []})
        days[-1]["games"].append({
            "game_id": row.game_id, "date": row.date.isoformat(), "date_label": date_label(row.date),
            "time": format_time(row.time, league.time_format), "venue": row.venue or venue or "",
            "surface": (row.surface or "") if surface_word else None, "type": _type_word(row),
            "away": _team(loaded.teams[row.away], loaded.players if prefill else None),
            "home": _team(loaded.teams[row.home], loaded.players if prefill else None),
        })
    matchup = sport.spec["display"]["matchup"]
    return {
        "format": FORMAT,
        "paper": paper,
        "form": dict(sheet["form"]),
        "fingerprint": fingerprint(sheet),
        "league": {"name": league.name, "code": league.code},
        "sport": {"id": sport.id, "name": sport.name},
        "words": {"surface": surface_word, "visitors": VISITORS, "home": HOME},
        "sides_order": list(SIDES_ORDER[matchup]),
        "matchup": matchup,
        "season": {"id": loaded.season.id, "label": loaded.season.label, "today": today.isoformat()},
        "sheet": sheet,
        "blank": {"file": BLANK},
        "days": days,
    }
