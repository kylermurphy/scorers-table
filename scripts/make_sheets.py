#!/usr/bin/env python3
"""Make the printable score sheets (docs/score-sheets-spec.md, 4.1): reads `_data/computed/print.json` (written by
scripts/build.py) and writes `score-sheets/` in the site's source folder, wiped and rewritten on every run:

    score-sheets/<date>.pdf      one PDF per game day from today on: the day's games in schedule order, each game's
                                 pages together (two pages are the two sides of one sheet of paper)
    score-sheets/blank.pdf       the blank sheet (one game's pages)
    score-sheets/geometry.json   where every box is, keyed by the sheet's fingerprint (below)

    python scripts/make_sheets.py                 # after scripts/build.py
    python scripts/make_sheets.py --time          # also say how long it took

Without print.json (`score_sheets: false`, or a landing-page root) it removes score-sheets/ and makes nothing. With
no game day left it makes only the blank. Needs reportlab (requirements.txt); without it, one line and exit 2.

geometry.json:

    {"format": 1,
     "units": "points; rect = [x, y, width, height] from the top-left corner of the sheet area",
     "sheets": {"<fingerprint>": {
        "form": "ST-BB1", "title": ..., "orient": "portrait" | "landscape",
        "size": [w, h]                  the sheet area (210 x 279 mm, turned for landscape)
        "papers": {"letter": {"size": [w, h], "offset": [dx, dy]}, "a4": {...}}   where the sheet area sits on each
        "pages": n,                     the pages of one game's sheet
        "corners": [rect, rect, rect, rect]       the black corner squares (the same on every page)
        "header": [{key, page, rect}]   date, time, game_id, venue, surface, type, home, away, scorekeeper, checked_by
        "boxes": [{path, pattern, section, input, page, rect, [cells], [first], [values], [repeat]}]
     }}}

A box's `path` is its path in the game file under `sheet` (`players.home.3.ft`), `pattern` the same with {side},
{row}, {n} or {number} (sheet_spec.box_patterns). `cells` are the small boxes inside one (a side's or a choice's
ticks with their `values`, circles, tally boxes, assist boxes), `first` the number of the first circle when they are
split over pages, `repeat` a box printed again on a later page (the # and name beside the rest of the circles).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.sheets.plan import FILE                                    # noqa: E402

OUT = "score-sheets"
GEOMETRY = "geometry.json"
UNITS = "points; rect = [x, y, width, height] from the top-left corner of the sheet area"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="make_sheets.py", description="Make the printable score sheets.")
    parser.add_argument("--root", type=Path, default=ROOT, metavar="DIR",
                        help="the site's source folder: reads _data/computed/print.json, writes score-sheets/")
    parser.add_argument("--plan", type=Path, metavar="FILE", help="print.json (default: <root>/_data/computed/)")
    parser.add_argument("--out", type=Path, metavar="DIR", help=f"where to write (default: <root>/{OUT})")
    parser.add_argument("--time", action="store_true", help="say how long it took")
    return parser.parse_args(argv)


def make(plan: dict, out: Path) -> list[Path]:
    """Write the PDFs and geometry.json for one plan into `out` (an empty folder). Returns the files."""
    from scripts.sheets.draw import draw
    from scripts.sheets.layout import geometry, layout
    league = plan["league"]["name"]
    title = plan["form"]["title"]
    written = []
    blank = out / plan["blank"]["file"]
    draw([layout(plan)], blank, plan["paper"], f"{league}: {title} (blank)")
    written.append(blank)
    for day in plan["days"]:
        path = out / day["file"]
        draw([layout(plan, game) for game in day["games"]], path, plan["paper"], f"{league}: {title}, {day['date']}")
        written.append(path)
    geo = {"format": 1, "units": UNITS, "sheets": {plan["fingerprint"]: geometry(plan)}}
    path = out / GEOMETRY
    path.write_text(json.dumps(geo, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.root.resolve()
    plan_file = args.plan or root / "_data" / "computed" / FILE
    out = (args.out or root / OUT).resolve()
    started = time.perf_counter()
    if not plan_file.is_file():
        if out.exists():
            shutil.rmtree(out)
        print(f"No {FILE} (score sheets are off, or build.py has not run): no score sheets made.")
        return 0
    try:
        import reportlab  # noqa: F401
    except ImportError:
        print("make_sheets.py needs reportlab: pip install -r requirements.txt", file=sys.stderr)
        return 2
    plan = json.loads(plan_file.read_text(encoding="utf-8"))
    staging = out.parent / (out.name + ".tmp")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        written = make(plan, staging)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if out.exists():
        shutil.rmtree(out)
    staging.rename(out)
    pdfs = [p for p in written if p.suffix == ".pdf"]
    print(f"Made {len(pdfs)} score sheet PDF(s) ({len(plan['days'])} game day(s) and the blank) in {out}.")
    if args.time:
        print(f"Took {time.perf_counter() - started:.1f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
