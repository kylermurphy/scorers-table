"""What the score sheet entry page reads: `enter/data/` (docs/stage-7-spec.md, 4.2). Generated, git-ignored, never
edited; `scripts/build.py` writes it on every build while `entry_page` is on (league.yml, default true), except for the
root of a landing-page build, where the page is a league page and is left out.

    entry_files(league, data, root=..., data_dir=...) -> ({file name: text}, problems)

For the active season (the sample season while `sample_data: true`):

    season.json   the season (id, label, folder, sample, today); the sport (id, name) and its words; the league's
                  options as this season has them (`rules`, after the sport's defaults and the season's overrides) and
                  `standings.ties`; `sides_order`; the teams (id, name, code), the players (id, "First L." name, team,
                  number, sub, position) and the schedule rows (game_id, date, time, surface, venue, home, away, type,
                  round, week, status, teams_known); the files there are (`games`: the game ids of games/,
                  `drafts`: [{id, flags}], flags being the length of the draft's `review:` list, or null when the draft
                  cannot be read; `copies`: the folders whose files are copied under files/, below); `github`
                  ({repo, branch}) from league.yml, or null; `demo`: true in a sport demo
                  (/<sport>/enter/, the "try it" page: Copy and Download only, never GitHub); `prompt`: whether
                  prompt.txt is written
    sheet.json    sports/<id>/sheet.yml resolved for those options (scripts/core/sheet_spec.py)   [when there is one]
    sport.json    the sport's sport.yml as the build reads it (defaults filled in): what ctx.sport is to the rules
    rules.js      a copy of sports/<id>/rules.js                                                  [when there is one]
    prompt.txt    the chat prompt: sports/<id>/prompt.md inside docs/entry-prompt.md          [when there is a prompt.md]
    files/games/<game_id>.yml   a public copy of every finished game file, so `?game=<id>` of a filed game opens
                  it without GitHub (a league with no `github:`, a private repository, offline from GitHub)
    files/drafts/<game_id>.yml  a copy of every draft: in a sport demo only (made-up data). A real league's drafts
                  are not on the site (they are unchecked and may name someone not yet in players.yml): the page
                  reads them from GitHub (a public repository with `github:` set), or says to download one

A public copy is the file's data written out again (so its comments are not in it) without PRIVATE_KEYS: who kept and
who checked the sheet. season.json's `stripped` ({"games/<game_id>": [the keys that copy lost]}) tells the page, which
asks for them again before it saves such a game as final.

The prompt: docs/entry-prompt.md (the shared beginning and end; from the repository root, else this template's) holds
the line `{{sport}}` where the sport's own prompt goes; in either file `{{options.<name>}}` is replaced by the league's
value of that option and `{{sport_name}}` by the sport's name. Without docs/entry-prompt.md the sport's prompt is used
alone. Nothing about the league goes into it but those option values.

Nothing here is new to the public: the names and numbers are on the site's pages already. A real league's draft is only
read for its number of flags; a draft that cannot be read never stops the build.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import yaml

from scripts.core.loader import LoadedData, ScheduleRow
from scripts.core.model import League, Problem
from scripts.core.problems import read_yaml
from scripts.core.sheet_spec import load_sheet_spec, resolve
from scripts.core.sports import REPO_ROOT, SIDES_ORDER

FOLDER = Path("enter") / "data"
PROMPT_FRAME = Path("docs") / "entry-prompt.md"
PRIVATE_KEYS = ("scorekeeper", "checked_by")        # game file keys a public copy never carries
_PLACEHOLDER_RE = re.compile(r"\{\{\s*(sport|sport_name|options\.[a-z][a-z0-9_]*)\s*\}\}")


def _json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def _row(row: ScheduleRow) -> dict:
    return {"game_id": row.game_id, "date": row.date.isoformat(), "time": row.time.strftime("%H:%M"),
            "surface": row.surface, "venue": row.venue, "home": row.home, "away": row.away, "type": row.type,
            "round": row.round, "week": row.week, "status": row.status, "teams_known": row.teams_known}


def _drafts(folder: Path) -> list[dict]:
    out = []
    drafts = folder / "drafts"
    for path in sorted(drafts.glob("*.yml")) if drafts.is_dir() else []:
        raw, problems = read_yaml(path, path.name)
        review = raw.get("review") if not problems and isinstance(raw, dict) else None
        flags = len(review) if isinstance(review, list) else (0 if not problems and isinstance(raw, dict) else None)
        out.append({"id": path.stem, "flags": flags})
    return out


def public_copy(path: Path) -> tuple[str, list[str]] | None:
    """A game file as the site publishes it, and the PRIVATE_KEYS it lost; None for a file that cannot be read."""
    raw, problems = read_yaml(path, path.name)
    if problems or not isinstance(raw, dict):
        return None
    lost = [k for k in PRIVATE_KEYS if raw.get(k) not in (None, "")]
    public = {k: v for k, v in raw.items() if k not in PRIVATE_KEYS}
    return yaml.safe_dump(public, sort_keys=False, allow_unicode=True, default_flow_style=None, width=100), lost


def prompt_text(sport_folder: Path, root: Path, options: dict, sport_name: str) -> str | None:
    """The chat prompt for this league, or None when the sport has no prompt.md."""
    own = Path(sport_folder) / "prompt.md"
    if not own.is_file():
        return None
    frame_file = next((p for p in (Path(root) / PROMPT_FRAME, REPO_ROOT / PROMPT_FRAME) if p.is_file()), None)
    sport_text = own.read_text(encoding="utf-8").strip("\n")
    text = frame_file.read_text(encoding="utf-8") if frame_file else "{{sport}}\n"

    def fill(match: re.Match) -> str:
        name = match.group(1)
        if name == "sport":
            return _PLACEHOLDER_RE.sub(fill, sport_text)
        if name == "sport_name":
            return sport_name
        value = options.get(name.split(".", 1)[1], match.group(0))
        return ("yes" if value else "no") if isinstance(value, bool) else str(value)
    return _PLACEHOLDER_RE.sub(fill, text).rstrip("\n") + "\n"


def entry_files(league: League, data: LoadedData, *, root: Path, data_dir: Path | None = None, demo: bool = False
                ) -> tuple[dict[str, str], list[Problem]]:
    """The files of enter/data/ for the active season ({name: text}), and the problems of sheet.yml."""
    sport = league.sport_def
    loaded = data.loaded[data.active]
    settings = loaded.settings
    season = loaded.season
    files: dict[str, str] = {}
    sheet, problems = load_sheet_spec(sport.folder, f"sports/{sport.id}", sport.spec)
    if any(p.level == "error" for p in problems):
        return {}, problems
    season_folder = Path(data_dir or Path(root) / "data") / season.id
    github = None
    if league.github and not demo:
        github = {"repo": league.github["repo"], "branch": league.github.get("branch") or "main"}
    prompt = prompt_text(sport.folder, root, settings.rules, sport.name)
    copies: dict[str, str] = {}
    stripped: dict[str, list[str]] = {}
    paths = [season_folder / "games" / f"{g}.yml" for g in sorted(loaded.games)]
    if demo and (season_folder / "drafts").is_dir():
        paths += sorted((season_folder / "drafts").glob("*.yml"))
    for path in paths:
        copy = public_copy(path) if path.is_file() else None
        if copy is not None:
            name = f"{path.parent.name}/{path.stem}"
            copies[f"files/{name}.yml"] = copy[0]
            if copy[1]:
                stripped[name] = copy[1]
    files["season.json"] = _json({
        "season": {"id": season.id, "label": season.label, "folder": f"data/{season.id}", "sample": season.sample,
                   "today": loaded.today.isoformat()},
        "sport": {"id": sport.id, "name": sport.name},
        "words": sport.spec["words"],
        "options": settings.rules,
        "ties": settings.standings["ties"],
        "sides_order": list(SIDES_ORDER[sport.spec["display"]["matchup"]]),
        "teams": [{"id": t.id, "name": t.name, "code": t.code} for t in loaded.teams.values()],
        "players": [{"id": p.id, "name": p.name, "team": p.team, "number": p.number, "sub": p.sub,
                     "position": p.position} for p in loaded.players.values()],
        "schedule": [_row(r) for r in loaded.schedule],
        "files": {"games": sorted(loaded.games), "drafts": _drafts(season_folder),
                  "copies": ["games", "drafts"] if demo else ["games"]},
        "stripped": stripped,
        "github": github,
        "demo": demo,
        "prompt": prompt is not None,
    })
    if sheet is not None:
        files["sheet.json"] = _json(resolve(sheet, settings.rules))
    files["sport.json"] = _json(sport.spec)
    rules_js = sport.folder / "rules.js"
    if rules_js.is_file():
        files["rules.js"] = rules_js.read_text(encoding="utf-8")
    if prompt is not None:
        files["prompt.txt"] = prompt
    files.update(copies)
    return files, problems
