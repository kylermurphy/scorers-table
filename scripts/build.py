#!/usr/bin/env python3
"""The build: load -> check -> compute -> write (docs/stage-4-spec.md section 4).

    python scripts/build.py                          # check everything and write _data/computed/, the stub pages, calendar/
    python scripts/build.py --check                  # check only; write nothing
    python scripts/build.py --sample --today 2026-11-20

Nothing is written unless every check passes. Problems print as `<file>: <path>: <message>` (errors first, then
warnings, then "Still to decide"). Exit codes: 0 built (warnings and placeholders are listed), 1 data problems
(all listed, nothing written), 2 usage or internal error (a sport function that raised, a bug; the message
names the file, `--debug` adds the traceback).

Options:
  --sample           show the sample season whatever league.yml says (the /preview/ copy)
  --showcase         the template's own site: the landing page and every demo (scripts/core/mode.py)
  --sport-preview ID a sport's demo copy (/<ID>/): --root is the temporary root scripts/preview_root.py wrote; the
                     banner links to the other previews named by league.yml in --out; no calendar files
  --today DATE       use this date as today (YYYY-MM-DD), for tests and for repeatable builds
  --check            stages 1-4 only: report problems, write nothing
  --json             print problems as JSON lines on stdout (nothing else is printed there)
  --annotations      also print GitHub `::error file=...::` lines on stdout (always on under GitHub Actions)
  --site-url URL     the site's address, for the calendar subscribe links and event URLs
  --github-repo R    "owner/name" of this repository: the entry page's `github:` when league.yml has no such line
  --github-branch B  its branch (default: main)
  --summary FILE     write the run's summary (Markdown) here: the next step, or the problems
  --root DIR         the repository root: league.yml, sports/ and data/ are read from here (default: this repo)
  --data DIR         the data folder (default: <root>/data)
  --out DIR          where _data/, _games/ ... calendar/ are written (default: <root>)
  --debug            show the traceback of an internal error
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import make_sample                                                   # noqa: E402
from scripts.core import guide, mode, progress                                    # noqa: E402
from scripts.core.compute import BuildOutput, compute                                # noqa: E402
from scripts.core.config import LEAGUE_KEYS, load_league, resolve_sample             # noqa: E402
from scripts.core.entry_data import entry_files                                      # noqa: E402
from scripts.core.fmt import parse_date                                              # noqa: E402
from scripts.core.loader import load_data                                            # noqa: E402
from scripts.core.model import League, Problem                                       # noqa: E402
from scripts.core.sheet_spec import load_sheet_spec                                  # noqa: E402
from scripts.core.problems import (                                                  # noqa: E402
    EXIT_DATA, EXIT_INTERNAL, EXIT_OK, Checker, InternalError, has_errors, report,
)
from scripts.core.sports import SITE_PATHS, demo_sports, preview_entries             # noqa: E402
from scripts.core.writer import write_output                                         # noqa: E402
from scripts.sheets.plan import FILE as PRINT_FILE, sheet_plan                       # noqa: E402


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="build.py", description="Check the data and build the site's data files.")
    parser.add_argument("--sample", action="store_true", help="show the sample season (the /preview/ copy)")
    parser.add_argument("--showcase", action="store_true", help="build the template's own showcase site")
    parser.add_argument("--sport-preview", metavar="ID", help="build a sport's demo copy (/<ID>/); see scripts/preview_root.py")
    parser.add_argument("--today", metavar="YYYY-MM-DD", help="use this date as today")
    parser.add_argument("--check", action="store_true", help="check only; write nothing")
    parser.add_argument("--json", action="store_true", help="print problems as JSON lines on stdout")
    parser.add_argument("--annotations", action="store_true", help="also print GitHub ::error annotations")
    parser.add_argument("--site-url", default="", metavar="URL", help="the site's address (calendar links)")
    parser.add_argument("--github-repo", default="", metavar="OWNER/NAME", help="this repository, for the entry page")
    parser.add_argument("--github-branch", default="main", metavar="BRANCH", help="its branch")
    parser.add_argument("--summary", type=Path, metavar="FILE", help="write the run's summary (Markdown) here")
    parser.add_argument("--root", type=Path, default=ROOT, metavar="DIR", help="the repository root")
    parser.add_argument("--data", type=Path, metavar="DIR", help="the data folder (default: <root>/data)")
    parser.add_argument("--out", type=Path, metavar="DIR", help="where to write (default: <root>)")
    parser.add_argument("--debug", action="store_true", help="show the traceback of an internal error")
    args = parser.parse_args(argv)
    if args.today is not None and parse_date(args.today) is None:
        parser.error(f"--today must be a date like 2026-11-20, not {args.today!r}")
    if os.environ.get("GITHUB_ACTIONS") == "true":          # a volunteer sees the problems on the pull request
        args.annotations = True
    return args


def _say(args: argparse.Namespace, message: str) -> None:
    """A line for the person running the build: on stderr when stdout carries JSON or annotations."""
    print(message, file=sys.stderr if (args.json or args.annotations) else sys.stdout)


def _summary(args: argparse.Namespace, text: str) -> None:
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(text)


def _report(args: argparse.Namespace, problems: list[Problem], league: League | None) -> int:
    code = report(problems, league.placeholders if league else (), json_lines=args.json, annotations=args.annotations,
                  guide=f"sports/{league.sport}/README.md" if league else "")
    if code != EXIT_OK:
        _summary(args, progress.problem_table(problems))
    return code


def _live_previews(out_root: Path, showcase: bool) -> list[str]:
    """The sport previews the live site asks for: `sport_previews` in the league.yml next to the pages (--out)."""
    live, _ = load_league(out_root / "league.yml", sports_root=out_root / "sports", root=out_root, showcase=showcase)
    return list(live.sport_previews) if live else []


def _config_yml(out_root: Path, root: Path) -> Path:
    """The _config.yml whose `exclude` list the landing overlay repeats: the one next to the pages, else the root's."""
    return next((p for p in (out_root / "_config.yml", root / "_config.yml", ROOT / "_config.yml") if p.is_file()),
                ROOT / "_config.yml")


def _paper(league: League) -> str | bool:
    """league.yml `score_sheets`: "letter" (the default, also when it is left out), "a4", or false (no score sheets)."""
    return league.score_sheets


def guide_data(data_dir: Path, state: str, repo: str, branch: str, *, entry_page: bool = True) -> dict:
    """setup.json: the shell of the setup guide (as `league` and `active` on the landing page), its progress box and,
    for a league being set up, the address the sample banner links to."""
    home = {mode.SETUP: [], mode.LEAGUE: [{"label": "Your site", "url": "/", "key": "home"}],
            mode.SHOWCASE: [{"label": "All sports", "url": "/", "key": "home"}]}[state]
    here = {"label": "Setup guide" if state == mode.SHOWCASE else "Set up",
            "url": "/" if state == mode.SETUP else "/setup/", "key": "setup"}
    return {
        "shell": {"name": "scorers-table", "short_name": "scorers-table", "code": "ST", "layout": "classic",
                  "tagline": "Set up your league", "lang": "en", "search_engines": False, "footer_name": "scorers-table",
                  "footer_line": "", "nav": [*home, here], "footer_links": [], "labels": {}},
        "active": {"sample_mode": False, "preview": False},
        "progress": progress.box(data_dir, state != mode.SETUP, repo, branch, entry_page=entry_page,
                                 showcase=state == mode.SHOWCASE),
        "banner_url": "/setup/" if state == mode.LEAGUE else "",
    }


def _guide_text(root: Path, state: str) -> str | None:
    """docs/setup.md of the repository being built. The showcase and a copy not set up need it for a page of their
    own, so they fall back to this repository's; a league without it has no /setup/."""
    for folder in (root, ROOT) if state != mode.LEAGUE else (root,):
        if (folder / guide.FILE).is_file():
            return (folder / guide.FILE).read_text(encoding="utf-8")
    return None


def _guide_repo(args: argparse.Namespace) -> str:
    return args.github_repo or os.environ.get("GITHUB_REPOSITORY", "") or mode.TEMPLATE_REPO


def build_setup(args: argparse.Namespace, raw: dict, root: Path, data_dir: Path, out_root: Path) -> int:
    """A fresh copy (league.yml names no sport): the instructions page only (docs/stage-8-spec.md, section 2)."""
    c = Checker("league.yml")
    c.mapping(raw, "", allowed=LEAGUE_KEYS)              # a mistyped `sport:` must not look like a fresh copy
    games = mode.game_files(data_dir)
    if games:
        c.error("sport", f"is missing, but data/ already has {len(games)} game file(s). Put the line back, like "
                         "'sport: basketball'.")
    code = _report(args, c.problems, None)
    if code != EXIT_OK:
        return code
    if args.check:
        _say(args, "The data is valid. Nothing was written (--check).")
        return EXIT_OK
    repo = args.github_repo or os.environ.get("GITHUB_REPOSITORY", "")
    write_output(out_root, BuildOutput(data={"setup.json": guide_data(data_dir, mode.SETUP, repo, args.github_branch)}))
    text = _guide_text(root, mode.SETUP)
    if text is not None:
        guide.write_page(out_root, text, _guide_repo(args), args.github_branch, "/")
    mode.write_overlay(out_root, mode.SETUP, _config_yml(out_root, root))
    _summary(args, progress.summary(data_dir, False, repo=repo, branch=args.github_branch, site_url=args.site_url))
    _say(args, "league.yml names no sport yet, so the site is the instructions page. Next: Actions > Set up my league "
               "> Run workflow.")
    return EXIT_OK


def build(args: argparse.Namespace) -> int:
    cleanup: list = []                                    # temporary folders to remove when the build is over
    try:
        return _build(args, cleanup)
    finally:
        for holder in cleanup:
            holder.cleanup()


def _why_sample(league: League, data, made_for_sport: str) -> str:
    """The line that says which season the site shows and why."""
    current = next((s for s in data.seasons if s.current), None)
    if not league.sample_data:
        why = ("sample_data: false" if league.sample_setting is False else
               f"sample_data: auto, and the season lists teams" if league.sample_setting == "auto" else "")
        return f"Showing your own season, {data.active}" + (f" ({why})." if why else ".")
    why = (f"sample_data: auto, and {current.id} lists no team yet" if league.sample_setting == "auto" and current
           else "sample_data: true")
    extra = (f" The committed sample is {made_for_sport}'s, so a {league.sport} one was made for this build."
             if made_for_sport else "")
    return f"Showing the made-up sample season, {data.active} ({why}).{extra}"


def _build(args: argparse.Namespace, cleanup: list) -> int:
    root = Path(args.root).resolve()
    data_dir = Path(args.data).resolve() if args.data else root / "data"
    out_root = Path(args.out).resolve() if args.out else root
    plain = not args.sample and not args.sport_preview  # the real site: not the /preview/ or a /<sport>/ copy
    showcase = args.showcase and not args.sport_preview  # a demo's own league.yml is complete
    raw = mode.read_raw(root)
    if not showcase and not args.sport_preview and mode.is_not_set_up(raw):
        return build_setup(args, raw, root, data_dir, out_root)
    league, problems = load_league(root / "league.yml", sports_root=root / "sports", root=root, showcase=showcase)
    if league is None:
        return _report(args, problems, None)
    sport_preview = args.sport_preview
    if sport_preview and (league.sport != sport_preview or sport_preview in SITE_PATHS):
        print(f"--sport-preview {sport_preview}: league.yml in {root} is for the sport {league.sport!r}"
              + (f", and /{sport_preview}/ is a path of the site itself." if sport_preview in SITE_PATHS else "."),
              file=sys.stderr)
        return EXIT_INTERNAL
    if args.github_repo and not sport_preview and not showcase and "github" not in (raw or {}):
        league = replace(league, github={"repo": args.github_repo, "branch": args.github_branch})
    preview = args.sample and not league.sample_data and not sport_preview
    if args.sample or sport_preview:
        league = replace(league, sample_data=True)
    elif args.data:
        league = replace(league, sample_data=resolve_sample(data_dir, league.sample_setting))
    banner_links = []
    if sport_preview:                                   # the other demos, as the live site (--out) names them
        live_sports = out_root / "sports" if (out_root / "sports").is_dir() else root / "sports"
        banner_links = [e for e in preview_entries(_live_previews(out_root, args.showcase), live_sports)
                        if e["id"] != sport_preview]
    elif preview:
        banner_links = preview_entries(league.sport_previews, root / "sports")
    today = parse_date(args.today) if args.today else None
    own_data = data_dir                                 # the league's files, even when a sample is made elsewhere
    words = None
    if league.landing_page and plain and not (ROOT / "scripts" / "landing.py").is_file():
        c = Checker("league.yml")
        c.error("landing_page", "is the template's own showcase, which this copy does not have. Delete the line.")
        return _report(args, problems + c.problems, league)
    if league.landing_page and plain:                    # landing.yml and the sports' blurbs (cheap; --check too)
        from scripts import landing                      # here: a league's copy of the template does not have it
        words, found = landing.read_words(league, root)
        problems = problems + found
    made_for_sport = ""
    if league.sample_data and not sport_preview:        # a `sport:` changed by hand: the committed sample is another's
        made_for_sport = make_sample.foreign_samples(league.sport, data_dir, root / "sports")
        if made_for_sport:
            holder = tempfile.TemporaryDirectory(prefix="sample-")      # lives until the output is written
            cleanup.append(holder)
            try:
                make_sample.make_for(league, data_dir, Path(holder.name) / "data")
            except make_sample.SampleError as exc:
                print(f"The sample season for {league.sport} could not be made: {exc}", file=sys.stderr)
                return EXIT_INTERNAL
            data_dir = Path(holder.name) / "data"
    data = load_data(root, league, league.sport_def, today=today, data_dir=data_dir)
    problems = problems + data.problems
    output = BuildOutput()
    if not has_errors(problems):
        output, found = compute(league, data, data_dir=data_dir, site_url=args.site_url, preview=preview,
                                sport_preview=league.sport_def.name if sport_preview else "",
                                sport_previews=banner_links)
        problems = problems + found
    if league.entry_page and not (plain and league.landing_page) and not has_errors(problems):
        output.entry, found = entry_files(league, data, root=root, data_dir=data_dir, demo=bool(sport_preview))   # enter/data/ (stage 7)
        problems = problems + found
    paper = _paper(league)
    if paper and not (plain and league.landing_page) and not has_errors(problems):        # print.json (score sheets)
        sheet, found = load_sheet_spec(league.sport_def.folder, f"sports/{league.sport_def.id}", league.sport_def.spec)
        if output.entry is None:                         # else entry_files has reported them already
            problems = problems + found
        if sheet is not None:
            output.data[PRINT_FILE] = sheet_plan(league, data, sheet, paper=paper, demo=bool(sport_preview) or preview)
    if words is not None and not has_errors(problems) and not args.check:      # each demo league, about 2 s each
        page, found = landing.build_page(league, words, root, today=today)
        problems = problems + found
        if page is not None:
            output.data["landing.json"] = page
    code = _report(args, problems, league)
    if code != EXIT_OK:
        return code
    if args.check:
        _say(args, "The data is valid. Nothing was written (--check).")
        return EXIT_OK
    # /setup/: always on the showcase; in a league until its first game file; never in a preview copy.
    state = mode.SHOWCASE if league.landing_page else mode.LEAGUE
    text = None
    if plain and (state == mode.SHOWCASE or not mode.game_files(own_data)):
        text = _guide_text(root, state)
    if text is not None:
        repo = args.github_repo or os.environ.get("GITHUB_REPOSITORY", "")
        output.data["setup.json"] = guide_data(own_data, state, repo, args.github_branch, entry_page=league.entry_page)
    write_output(out_root, output, photos=league.photos)
    if text is not None:
        guide.write_page(out_root, text, _guide_repo(args), args.github_branch, "/setup/")
    else:
        guide.remove_page(out_root)
    if plain:                                            # the Jekyll overlay for the root (a league: one line)
        mode.write_overlay(out_root, state, _config_yml(out_root, root))
    _say(args, f"Built {len(output.seasons)} season(s); the site shows {output.active}. "
               f"Wrote {len(output.data)} data files, {sum(len(p) for p in output.pages.values())} pages and "
               f"{len(output.calendars)} calendar files to {out_root}.")
    if plain:
        _say(args, _why_sample(league, data, made_for_sport))
    if plain and not league.landing_page:
        if len(demo_sports(root / "sports")) > 1:
            _say(args, "The other sports are still in this repository. Actions > Set up my league removes them "
                       "(docs/setup.md, step 3).")
        _summary(args, progress.summary(own_data, True, repo=args.github_repo, branch=args.github_branch,
                                        site_url=args.site_url, placeholders=league.placeholders, sport=league.sport))
    if plain and league.landing_page:
        _say(args, landing.NOTE)
        _say(args, landing.SERVE_HINT)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return build(args)
    except InternalError as exc:
        if args.debug:
            raise
        print(f"Internal error: {exc}\n(a bug in the sport's files, not in your data; run with --debug for details)",
              file=sys.stderr)
        return EXIT_INTERNAL
    except Exception as exc:                      # a bug here, or a disk problem: never a raw traceback
        if args.debug:
            raise
        print(f"Internal error: {type(exc).__name__}: {exc}\n(run with --debug for the traceback)", file=sys.stderr)
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
