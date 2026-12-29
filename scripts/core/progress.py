"""The five steps of setting a league up, worked out from the repository, and the run's summary page on GitHub
(docs/stage-8-spec.md, sections 4.2, 4.4 and 5.7). The instructions site's progress box uses the same answers."""
from __future__ import annotations

from pathlib import Path

from scripts.core import guide, mode
from scripts.core.problems import read_yaml

_GUIDE = Path(__file__).resolve().parents[2] / guide.FILE
# The guide's own step headings are the names (tests/test_guide.py holds it to five).
STEPS = (guide.step_names(_GUIDE.read_text(encoding="utf-8")) if _GUIDE.is_file() else
         ("Make your copy", "Turn on the site", "Set up my league", "Your season", "Your first game"))


def _current_id(data_dir: Path) -> str | None:
    seasons, problems = (read_yaml(data_dir / "seasons.yml", "data/seasons.yml")
                         if (data_dir / "seasons.yml").is_file() else (None, []))
    if problems or not isinstance(seasons, list):
        return None
    return next((str(s.get("id")) for s in seasons if isinstance(s, dict) and s.get("current") is True), None)


def season_missing(data_dir: Path) -> list[str]:
    """The files of the current season that do not list anything yet (step 4)."""
    season = data_dir / str(_current_id(data_dir))
    missing = []
    for name in ("teams.yml", "players.yml"):
        found, problems = read_yaml(season / name, name) if (season / name).is_file() else (None, [])
        if problems or not found:
            missing.append(name)
    schedule = season / "schedule.csv"
    rows = schedule.read_text(encoding="utf-8-sig").strip().splitlines() if schedule.is_file() else []
    if len(rows) < 2:
        missing.append("schedule.csv")
    return missing


def done(data_dir: Path, set_up: bool) -> list[bool]:
    """Which of the five steps are done. Steps 1 and 2 are, on any site that is being built. Once a league has a game
    file, in any season of its own, all five are: a new season does not start the setup again."""
    if set_up and mode.game_files(data_dir):
        return [True] * 5
    return [True, True, set_up, set_up and not season_missing(data_dir), False]


def box(data_dir: Path, set_up: bool, repo: str, branch: str, *, entry_page: bool = True,
        showcase: bool = False) -> dict:
    """The progress box at the top of the setup guide (setup.json `progress`)."""
    if showcase:
        return {"showcase": True, "steps": [{"n": n, "name": name, "done": False}
                                            for n, name in enumerate(STEPS, 1)]}
    steps = done(data_dir, set_up)
    number = steps.index(False) if False in steps else len(steps)
    github = f"https://github.com/{repo}" if repo else ""
    links, note = [], ""
    if number == 2:
        text = "Next: choose your sport and name your league."
        if github:
            links = [{"label": "Open the Set up my league form", "url": f"{github}/actions/workflows/setup.yml",
                      "external": True}]
        note = "In your repository on GitHub: Actions > Set up my league > Run workflow."
    elif number == 3:
        season = _current_id(data_dir)
        missing = season_missing(data_dir)
        text = f"Next: your season. Still empty in data/{season}/: {', '.join(missing)}."
        if github:
            links = [{"label": f"Edit {name}", "url": f"{github}/edit/{branch}/data/{season}/{name}",
                      "external": True} for name in missing]
    elif number == 4:
        text = "Next: your first game."
        if entry_page:
            links = [{"label": "Open the entry page", "url": "/enter/", "external": False}]
        note = "Step 5 of the guide says how."
    else:
        text = "All five steps done."
    return {"showcase": False, "headline": f"Your site is live. Step {number} of 5 done.",
            "next": {"text": text, "links": links, "note": note},
            "steps": [{"n": n, "name": name, "done": ok} for n, (name, ok) in enumerate(zip(STEPS, steps), 1)]}


def next_step(data_dir: Path, set_up: bool, repo: str, branch: str, site_url: str) -> str:
    """"Step 3 of 5 done. Next: ...", in Markdown."""
    steps = done(data_dir, set_up)
    number = steps.index(False) if False in steps else len(steps)
    head = f"Step {number} of 5 done."
    github = f"https://github.com/{repo}" if repo else ""
    if number == 2:
        form = f"[Set up my league]({github}/actions/workflows/setup.yml)" if github else "Set up my league"
        return f"{head} Next: Actions > {form}."
    if number == 3:
        season = _current_id(data_dir)
        names = [f"[{n}]({github}/edit/{branch}/data/{season}/{n})" if github else f"`data/{season}/{n}`"
                 for n in season_missing(data_dir)]
        return f"{head} Next: your season ({', '.join(names)})."
    if number == 4:
        entry = f"{site_url.rstrip('/')}/enter/" if site_url else "/enter/"
        return f"{head} Next: your first game, on the entry page ({entry})."
    return "All five steps done."


def summary(data_dir: Path, set_up: bool, *, repo: str = "", branch: str = "main", site_url: str = "",
            placeholders=(), sport: str = "") -> str:
    """The summary page of a run that built the site."""
    lines = ["## Your site" if set_up else "## Your instructions site", ""]
    if site_url:
        lines += [f"Address: {site_url}", ""]
    lines += [f"**{next_step(data_dir, set_up, repo, branch, site_url)}**", ""]
    if site_url and set_up and False in done(data_dir, set_up):
        lines += [f"Your progress, and the guide: {site_url.rstrip('/')}/setup/", ""]
    lines += [f"{n}. {'✅' if ok else '⬜'} {name}" for n, (name, ok) in
              enumerate(zip(STEPS, done(data_dir, set_up)), 1)]
    if placeholders:
        lines += ["", "### Still to decide", "",
                  f"The site shows `[placeholder]` until you set these in `league.yml` (`sports/{sport}/README.md` "
                  "says what each is)."]
        lines += ["", *[f"* {p.text} (`{p.setting}`)" for p in placeholders]]
    return "\n".join(lines) + "\n"


def problem_table(problems) -> str:
    """The problems of a failed run as a table of file, place and message."""
    def cell(text: str) -> str:
        return text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ").replace("<", "&lt;")

    lines = ["## The site was not published", "", "It stays as it was until these are fixed.", "",
             "| File | Place | Problem |", "|---|---|---|"]
    lines += [f"| {cell(p.file)} | {cell(p.at)} | {cell(p.message)} |" for p in problems if p.level == "error"]
    return "\n".join(lines) + "\n"
