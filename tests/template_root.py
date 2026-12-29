"""The template's own league and data for the tests, whatever state the repository's root is in.

The root's league.yml ships "not set up" (no `sport:`, docs/stage-8-spec.md), and a fork that ran the setup form has
other data, so a test that wants a basketball league builds its own from here: `league_text()` is the shipped
league.yml with the showcase's lines filled in, and `copy_data()` writes data/ (the season list, an empty current
season and the two made-up basketball seasons). Only the `shipped` tests read the root's own files."""
from __future__ import annotations

import atexit
import functools
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Lines of the shipped league.yml (each commented out or absent) and what the showcase reads there.
FILLED = {"name": '"Riverside Masters Basketball"', "sport": "basketball", "timezone": "UTC", "sample_data": "true",
          "sport_previews": "true"}


def league_text() -> str:
    """The shipped league.yml as the template's showcase reads it, with `landing_page: true`."""
    text = (ROOT / "league.yml").read_text(encoding="utf-8")
    for key, value in FILLED.items():
        text, found = re.subn(rf"(?m)^(?:# )?{key}: .*$", lambda m: f"{key}: {value}", text, count=1)
        assert found, f"league.yml has no line for {key}"
    return text + "\nlanding_page: true\n"


@functools.lru_cache(maxsize=None)
def _template_root() -> Path:
    from scripts import preview_root
    base = Path(tempfile.mkdtemp(prefix="template-root-"))
    atexit.register(shutil.rmtree, base, ignore_errors=True)
    preview_root.write_root("basketball", base / "root")
    return base / "root"


def copy_data(root: Path) -> None:
    """Write data/ into `root`: the basketball sample seasons and an empty current season."""
    shutil.copytree(_template_root() / "data", root / "data")


def write_league(root: Path, text: str | None = None) -> None:
    (root / "league.yml").write_text(league_text() if text is None else text, encoding="utf-8")
