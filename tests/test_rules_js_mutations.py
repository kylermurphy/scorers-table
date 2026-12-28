"""rules.js against rules.py on broken sheets (docs/stage-7-spec.md 3.2: the port follows the Python line for line).

The shared fixtures (tests/js/sport_fixtures.test.mjs) cover each check once; a port can still differ on a value no
fixture holds (a float, a list where a block belongs, a key deleted). For every sport with a `rules.js`, every
fixture case is broken box by box (each value deleted, or replaced by null, -1, "x", {}, [], 2.5, true, a long
string, a nested block; an unknown key added to each block), the broken sheet written as YAML, and both rules run on
that same text: the problems (level, path, message, in order) and, when `readable` says so, the score `read` gives
must be the same, and rules.js must never throw. A new sport's port is found by itself.

Cases are sampled (a fixed seed, MAX_CASES a sport, of basketball's 81,000) to keep the run to seconds;
`MUTATIONS=all` runs every one (a port's own check before review), in chunks of CHUNK cases, one test each, so no
single test runs for long and `pytest -n auto` spreads them over the cores. Needs Node (CI sets it up before
the tests); without it on a computer the test is skipped, in CI it fails (skip_unless_ci).
"""
from __future__ import annotations

import copy
import functools
import os
import json
import math
import random
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path

import pytest
import yaml

from scripts.core.model import Player, SportContext, Team
from scripts.core.problems import parse_yaml
from scripts.core.sports import SPORTS_ROOT, load_sport, readable
from tests.parity.site import skip_unless_ci

ROOT = Path(__file__).resolve().parent.parent
MAX_CASES = 2500
CHUNK = 2500                                    # cases a test with MUTATIONS=all
ALL = os.environ.get("MUTATIONS") == "all"
VALUES = (("none", None), ("minus", -1), ("text", "x"), ("block", {}), ("list", []), ("float", 2.5), ("true", True),
          ("long", "M" * 30), ("deep", {"a": [1]}))
SPORTS = sorted(p.parent.name for p in SPORTS_ROOT.glob("*/rules.js") if (p.parent / "fixtures" / "context.yml").is_file())


def walk(node, path=()):
    yield path
    if isinstance(node, dict):
        for key, value in node.items():
            yield from walk(value, path + (key,))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from walk(value, path + (i,))


def get(node, path):
    for key in path:
        node = node[key]
    return node


def mutations(sheet):
    """Every way to break `sheet`, as (what, how, path) without building it (there are tens of thousands)."""
    for path in walk(sheet):
        if not path:
            continue
        yield f"delete {path}", "delete", path
        for how, _ in VALUES:
            yield f"{how} {path}", how, path
        if isinstance(get(sheet, path), dict):
            yield f"unknown key under {path}", "zzz", path
    for value in ("hello", None, [], 3, {}):
        yield f"whole sheet {value!r}", value, None


def broken(sheet, how, path):
    if path is None:
        return how                                            # the whole sheet replaced by a value
    out = copy.deepcopy(sheet)
    if how == "delete":
        del get(out, path[:-1])[path[-1]]
    elif how == "zzz":
        get(out, path)["zzz"] = 1
    else:
        get(out, path[:-1])[path[-1]] = copy.deepcopy(dict(VALUES)[how])
    return out


@functools.lru_cache(maxsize=None)
def cases(sport_id):
    """(sport, teams, players, sides, every) with `every` the sport's mutations, shuffled by a fixed seed, as
    (what, sheet, how, path, options, game_type, folder): built lazily by `broken`."""
    sport, _ = load_sport(sport_id, SPORTS_ROOT)
    folder = SPORTS_ROOT / sport_id / "fixtures"
    raw = parse_yaml((folder / "context.yml").read_text(encoding="utf-8"))
    teams = {t["id"]: Team(t["id"], t["name"], t["code"]) for t in raw["teams"]}
    players = {p["id"]: Player(p["id"], p["name"], p["team"], p.get("number"), p.get("sub", False), p.get("position"))
               for p in raw["players"]}
    defaults = {key: opt["default"] for key, opt in sport.spec["options"].items()}
    every = []
    for file in sorted(folder.glob("*.yml")):
        if file.name == "context.yml":
            continue
        case = parse_yaml(file.read_text(encoding="utf-8"))
        fixture = case["fixture"]
        if fixture.get("python_only"):
            continue
        options = {**defaults, **raw.get("options", {}), **fixture.get("options", {})}
        every += [(f"{file.stem}: {what}", case.get("sheet"), how, path, options, fixture["game_type"], fixture["folder"])
                  for what, how, path in mutations(case.get("sheet"))]
    random.Random(sport_id).shuffle(every)
    return sport, teams, players, raw["sides"], every


def chunk_count(total, everything):
    """How many tests a sport's `total` cases make: 1 (the sample), or every case in chunks of CHUNK."""
    return max(1, math.ceil(total / CHUNK)) if everything else 1


def part_of(every, chunk, everything):
    """The cases test number `chunk` runs: the first MAX_CASES, or its chunk of every case."""
    return every[chunk * CHUNK:(chunk + 1) * CHUNK] if everything else every[:MAX_CASES]


def chunks(sport_id):
    return chunk_count(len(cases(sport_id)[4]), ALL) if ALL else 1


PARAMS = [(sport_id, i) for sport_id in SPORTS for i in range(chunks(sport_id))]


@pytest.mark.parametrize("sport_id, chunk", PARAMS, ids=[f"{s}-{i}" if ALL else s for s, i in PARAMS])
def test_rules_js_answers_as_rules_py_does_on_broken_sheets(sport_id, chunk, tmp_path):
    node = shutil.which("node")
    if node is None:
        skip_unless_ci("this test needs Node (node --version)")
    sport, teams, players, sides, every = cases(sport_id)
    part = part_of(every, chunk, ALL)
    found = [(what, broken(sheet, how, path), options, game_type, folder)
             for what, sheet, how, path, options, game_type, folder in part]
    lines, expected = [], []
    for what, bad, options, game_type, folder in found:
        text = yaml.safe_dump(bad, sort_keys=False, allow_unicode=True, width=10_000)
        sheet = parse_yaml(text)                           # both sides read the same text with their strict reader
        ctx = SportContext(sport=sport.spec, options=options, teams=teams, players=players, sides=sides,
                           game_type=game_type, folder=folder)
        problems = sport.rules.check(sheet, ctx)
        score = asdict(sport.rules.read(sheet, ctx).score) if readable(sport.rules, sheet, ctx, problems) else None
        expected.append({"problems": [{"level": p.level, "at": p.at, "message": p.message} for p in problems],
                         "score": score})
        lines.append(json.dumps({"sport": sport_id, "options": options, "game_type": game_type, "folder": folder,
                                 "yaml": text}))
    (tmp_path / "cases.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests" / "js" / "check_cases.mjs"), str(tmp_path / "cases.jsonl")],
                          capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    got = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(got) == len(found)
    differ = []
    for (what, *_), want, have in zip(found, expected, got):
        if have != json.loads(json.dumps(want)):
            differ.append(f"{what}\n  rules.py: {want}\n  rules.js: {have}")
    assert not differ, f"{len(differ)} of {len(found)} broken sheets answered differently; the first ones:\n" + \
        "\n".join(differ[:5])


def test_mutations_all_runs_every_case_once_in_chunks():
    """MUTATIONS=all used to run hockey's quarter of a million cases as one test, past Node's timeout."""
    for sport_id in SPORTS:
        every = cases(sport_id)[4]
        parts = [part_of(every, i, True) for i in range(chunk_count(len(every), True))]
        assert max(map(len, parts)) <= CHUNK
        assert [c[0] for p in parts for c in p] == [c[0] for c in every]
        assert part_of(every, 0, False) == every[:MAX_CASES] and chunk_count(len(every), False) == 1
