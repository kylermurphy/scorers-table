"""A game file opened on the entry page and saved unchanged keeps its keys in order (docs/stage-7-spec.md 2.4).

The page writes a sheet's keys in its sheet.yml's order, so a sport's `sheet.yml` must list its boxes in the order
its files are written: the README's examples and the sample generator's (a row `{player, num, ...}` saved as
`{num, player, ...}` makes every row of an edited game a changed line on GitHub). For every sport with a `sheet.yml`
and a `sample.py`, the sample season's game files (as make_sample.py writes them, with the sport's default options)
are read and written again by the page's writer (tests/js/dump_cases.mjs), and every block of `sheet:` must come
back with the same keys in the same order. The samples do not have every block, so the rule fixtures in EXTRAS (a
shootout with `first` beside the sides, extra innings, extra ends, a spare, a concession) are saved the same way, each
with its own options. (Flow or block style and the envelope's order may differ: the page's
writer and make_sample.py's differ there, a line or two of a diff, not every row.) Needs Node; skipped without it
on a computer, fails in CI (skip_unless_ci).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts import make_sample
from scripts.core.config import sport_standings_defaults
from scripts.core.problems import parse_yaml
from scripts.core.sports import SIDES_ORDER, SPORTS_ROOT, load_sport
from tests.parity.site import skip_unless_ci

ROOT = Path(__file__).resolve().parent.parent
SPORTS = sorted(p.parent.name for p in SPORTS_ROOT.glob("*/sheet.yml") if (p.parent / "sample.py").is_file())
# Rule fixtures (sports/<id>/fixtures/<name>.yml) with blocks the samples lack, written in the README's key order
# (the fixtures with `called:` or `bats_first:` put those after the rest, so they are not here).
EXTRAS = {
    "hockey": ["playoff-shootout", "shootout-win", "shootout-sudden-death", "ot-win", "bench-penalty", "two-ot-goals"],
    "slopitch": ["extra-innings-regular-2", "extra-innings-playoff", "batting-order"],
    "curling": ["two-extra-ends", "extra-end-playoff", "spare-for-regular", "conceded", "time-called"],
    "basketball": ["flagrant-in-overtime"],
}


@pytest.mark.parametrize("sport_id", SPORTS)
def test_a_game_file_saved_unchanged_by_the_page_is_the_same_file(sport_id, tmp_path):
    node = shutil.which("node")
    if node is None:
        skip_unless_ci("this test needs Node (node --version)")
    sport, _ = load_sport(sport_id, SPORTS_ROOT, with_sample=True)
    options = {key: opt["default"] for key, opt in sport.spec["options"].items()}
    made = make_sample.generate_season(sport, {"id": "sample-2026-27", "as_of": "2026-11-20"}, rules=options,
                                       standings=sport_standings_defaults(sport.spec))
    files = {name: (options, text) for name, text in sorted(made.items()) if name.startswith(("games/", "drafts/"))}
    assert files
    folder = SPORTS_ROOT / sport_id / "fixtures"
    context = yaml.safe_load((folder / "context.yml").read_text(encoding="utf-8"))
    for name in EXTRAS.get(sport_id, []):
        text = (folder / f"{name}.yml").read_text(encoding="utf-8")
        fixture = yaml.safe_load(text).get("fixture") or {}
        files[f"fixtures/{name}.yml"] = ({**options, **(context.get("options") or {}), **(fixture.get("options") or {})},
                                         text[text.index("\nsheet:") + 1:])
    sides = list(SIDES_ORDER[sport.spec["display"]["matchup"]])          # as the page saves: season.json sides_order
    (tmp_path / "files.jsonl").write_text("".join(
        json.dumps({"sport": sport_id, "options": opts, "sides": sides, "text": text}) + "\n"
        for opts, text in files.values()), encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests" / "js" / "dump_cases.mjs"), str(tmp_path / "files.jsonl")],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr
    differ = []
    for (name, (_, text)), line in zip(files.items(), proc.stdout.splitlines()):
        got = json.loads(line)
        if "crash" in got:
            differ.append(f"{name}: {got['crash']}")
            continue
        want, have = (json.dumps(parse_yaml(t).get("sheet")) for t in (text, got["text"]))   # json.dumps keeps key order
        if want != have:
            first = next(i for i, (a, b) in enumerate(zip(want, have)) if a != b)
            differ.append(f"{name}: written ...{want[max(0, first - 60):first + 40]}\n"
                          f"{' ' * len(name)}    saved   ...{have[max(0, first - 60):first + 40]}")
    assert not differ, "saving these files unchanged reorders their keys (list sheet.yml's boxes in the files' " \
        "key order):\n" + "\n".join(differ[:3])
