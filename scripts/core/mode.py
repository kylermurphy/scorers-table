"""The three states of the same files (docs/stage-8-spec.md, section 2), and the Jekyll overlay that says which:

* **showcase**: the template's own site. `build.py --showcase` (the workflow passes it in the template repository
  only): the landing page at `/`, the sport demos, whatever league.yml leaves out filled with the template's own.
* **setup**: a fresh copy. league.yml has no `sport:` line: the root is the setup guide (scripts/core/guide.py).
* **league**: league.yml names a sport: the league's own site.

(`landing_page: true` in a league.yml still gives the showcase's front page, for a computer.) Every plain build
writes `_config.mode.yml`; Jekyll reads it after `_config.yml`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from scripts.core.problems import read_yaml

OVERLAY_FILE = "_config.mode.yml"
TEMPLATE_REPO = "kylermurphy/scorers-table"
SHOWCASE, SETUP, LEAGUE = "showcase", "setup", "league"

# What the template's own site shows: these fill the lines league.yml leaves out; the two switches are forced.
SHOWCASE_DEFAULTS = {"name": "Riverside Masters Basketball", "sport": "basketball", "timezone": "UTC"}
SHOWCASE_SWITCHES = {"landing_page": True, "sport_previews": True}

# The league's own pages and files at the site root: left out of the root build in the showcase and setup states. A
# page added to the root later must be added here (tests/test_landing.py lists the root and fails on any page it does
# not know). `calendar/` and `sheets/` are folders build.py writes.
LEAGUE_PAGES = ("index.html", "schedule/", "stats/", "teams/", "archive/", "rules/", "calendar/", "sheets/", "enter/")
COLLECTIONS = ("games", "players", "teams", "archive")
# The source folder of a state's own front page, which _config.yml excludes from every other build. (A copy not set up
# has none: its front page is the guide build.py writes.)
FRONT_PAGES = {SHOWCASE: "landing"}


def read_raw(root: Path) -> dict | None:
    """league.yml as a mapping ({} when it holds only comments, as it could in a fresh copy), or None when it is
    missing, broken or not a mapping (load_league says why)."""
    path = root / "league.yml"
    if not path.is_file():
        return None
    raw, problems = read_yaml(path, "league.yml")
    if problems:
        return None
    return {} if raw is None else raw if isinstance(raw, dict) else None


def showcase_raw(raw: Any) -> Any:
    """league.yml as the showcase build reads it."""
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        return raw
    return {**SHOWCASE_DEFAULTS, **raw, **SHOWCASE_SWITCHES}


def is_not_set_up(raw: dict | None) -> bool:
    """A fresh copy: a league.yml that reads fine but names no sport (and does not ask for the landing page)."""
    return raw is not None and "sport" not in raw and raw.get("landing_page") is not True


def game_files(data_dir: Path) -> list[Path]:
    """The finished game files of the league's own seasons (not the made-up sample ones)."""
    return sorted(p for p in data_dir.glob("*/games/*.yml") if not p.parent.parent.name.startswith("sample-"))


def exclude_list(config_yml: Path) -> list[str]:
    """The `exclude` list of _config.yml (Jekyll replaces a list when it merges configs, so the overlay repeats it)."""
    raw, _ = read_yaml(config_yml, config_yml.name) if config_yml.is_file() else (None, [])
    items = raw.get("exclude") if isinstance(raw, dict) else None
    return [str(i) for i in items] if isinstance(items, list) else []


def overlay_text(mode: str, config_yml: Path | None = None) -> str:
    """The text of _config.mode.yml. League: one line. Showcase and setup: a flag the layouts read, `exclude`
    (_config.yml's list plus the league's own pages, minus the state's front page), an empty `include` and no
    output for the four collections, so the root holds the front page and 404.html only."""
    if mode == LEAGUE:
        return "site_mode: league\n"
    front = FRONT_PAGES.get(mode)
    excluded = [e for e in exclude_list(config_yml) if e.rstrip("/") != front] if config_yml else []
    excluded += [p for p in LEAGUE_PAGES if p not in excluded]
    what = ("the landing page (the template's showcase)" if mode == SHOWCASE else
            "the setup guide (league.yml names no sport yet)")
    lines = [f"# Written by scripts/build.py (never edit by hand): the root of the site is {what}",
             "# and 404.html; the league's own pages are left out of this build.",
             f"site_mode: {mode}",
             "landing_page: true" if mode == SHOWCASE else "setup_site: true",
             "exclude:"]
    lines += [f"  - {json.dumps(item)}" for item in excluded]
    lines += ["include: []", "collections:"]
    lines += [f"  {name}:\n    output: false" for name in COLLECTIONS]
    return "\n".join(lines) + "\n"


def write_overlay(out_root: Path, mode: str, config_yml: Path | None = None) -> Path:
    """Write _config.mode.yml into `out_root` (only when the text changed, so its date stays put)."""
    path = Path(out_root) / OVERLAY_FILE
    text = overlay_text(mode, config_yml)
    if not path.is_file() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8", newline="")
    return path
