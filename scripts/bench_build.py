#!/usr/bin/env python3
"""Time a build of a made-up big league (docs/stage-6-spec.md, section 2). A developer tool: CI does not run it.

    python scripts/bench_build.py --teams 30              # build.py and Jekyll times
    python scripts/bench_build.py --teams 30 --no-patch   # the same without _plugins/, to compare
    python scripts/bench_build.py --teams 30 --keep DIR   # leave the copy and its _site in DIR, for `diff -r`

It copies the repository into a temporary folder, gives the basketball sample that many teams, writes a current and
an archived season (each a finished single round robin with playoffs), then times `build.py` and `jekyll build`.
The repository itself is not changed. Needs what a normal build needs (Ruby with the Gemfile's gems, PyYAML).
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = (".git", "_site", ".jekyll-cache", "vendor", "tests", "docs", "__pycache__", ".pytest_cache", "computed",
        "_games", "_players", "_teams", "_archive", "calendar", "sheets", "_config.mode.yml", "_config.ci.yml")
# The two seasons are made by the sample generator (from `sample: true` entries), then become the league's own.
SAMPLES = {"sample-2026-27": "2026-27", "sample-2025-26": "2025-26"}
GENERATE = ("from pathlib import Path; from scripts import make_sample as m; "
            "m.write_all(Path('.'), m.generate_all(Path('.')))")


def seasons_yml(ids: list[str], sample: bool) -> str:
    return "".join(f'- id: {i}\n  label: "{i[-7:]}"\n  venue: "[Venue]"\n'
                   + ("  sample: true\n" if sample else "  current: true\n" if i == ids[0] else "") for i in ids)


def teams_literal(n: int) -> str:
    teams = ", ".join(f'("team{i:02d}", "Team {i:02d}", "T{i:02d}")' for i in range(1, n + 1))
    return f"TEAMS = [{teams}]\n"


def set_line(path: Path, key: str, value: str) -> None:
    """Set a top-level `key: value` line of a YAML file."""
    text, found = re.subn(rf"^{key}:.*$", f"{key}: {value}", path.read_text(encoding="utf-8"), flags=re.M)
    if not found:
        text += f"\n{key}: {value}\n"
    path.write_text(text, encoding="utf-8")


def make_league(root: Path, teams: int) -> None:
    sample = root / "sports" / "basketball" / "sample.py"
    text, found = re.subn(r"^TEAMS = \[.*?\]\n", teams_literal(teams), sample.read_text(encoding="utf-8"),
                          flags=re.M | re.S)
    if not found:
        raise SystemExit(f"bench_build.py: no TEAMS list in {sample}")
    sample.write_text(text, encoding="utf-8")
    for key, value in (("name", '"Bench League"'), ("timezone", "UTC"), ("sport", "basketball"), ("sample_data", "false"), ("preview", "false"),
                       ("landing_page", "false")):
        set_line(root / "league.yml", key, value)
    for folder in (root / "data").iterdir():
        if folder.is_dir():
            shutil.rmtree(folder)
    (root / "data" / "seasons.yml").write_text(seasons_yml(list(SAMPLES), True), encoding="utf-8")


def write_league(root: Path, env: dict) -> None:
    timed("the sample generator", [sys.executable, "-c", GENERATE], root, env)
    for sample_id, season_id in SAMPLES.items():
        (root / "data" / sample_id).rename(root / "data" / season_id)
    (root / "data" / "seasons.yml").write_text(seasons_yml(list(SAMPLES.values()), False), encoding="utf-8")


def timed(label: str, command: list[str], cwd: Path, env: dict) -> float:
    start = time.monotonic()
    proc = subprocess.run(command, cwd=cwd, capture_output=True, text=True, env=env)
    seconds = time.monotonic() - start
    if proc.returncode != 0:
        raise SystemExit(f"bench_build.py: {label} failed:\n{proc.stdout}{proc.stderr}")
    return seconds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="bench_build.py", description="Time the build of a made-up big league.")
    parser.add_argument("--teams", type=int, default=30, help="teams in the league, at least 4 (default 30)")
    parser.add_argument("--no-patch", action="store_true", help="leave _plugins/ out of the copy")
    parser.add_argument("--keep", type=Path, help="build in this new folder and keep it (default: a temporary one)")
    args = parser.parse_args(argv)
    if args.teams < 4:
        parser.error("--teams must be at least 4 (the playoffs need them)")
    if args.keep and args.keep.exists():
        parser.error(f"{args.keep} already exists")

    with tempfile.TemporaryDirectory() as tmp:
        root = args.keep.resolve() if args.keep else Path(tmp) / "src"
        skip = SKIP + (("_plugins",) if args.no_patch else ())
        shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(*skip))
        make_league(root, args.teams)
        env = dict(os.environ, BUNDLE_GEMFILE=str(ROOT / "Gemfile"), JEKYLL_ENV="production")
        write_league(root, env)
        data = timed("build.py", [sys.executable, "scripts/build.py"], root, env)
        jekyll = timed("jekyll build", ["bundle", "exec", "jekyll", "build"], root, env)
        games = len(list((root / "data").glob("*/games/*.yml")))
        pages = len(list((root / "_site").rglob("*.html")))
    print(f"{args.teams} teams, {games} games, {pages} pages{' (no patch)' if args.no_patch else ''}: "
          f"build.py {data:.1f} s, jekyll {jekyll:.1f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
