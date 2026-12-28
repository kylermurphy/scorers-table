"""The site's strict YAML reader on the traps a volunteer can fall into (tests/fixtures/yaml/, see its README): the
entry page's reader in JavaScript is held to the same expected files (tests/js/core.test.mjs).

`UPDATE_FIXTURES=1 python -m pytest tests/test_yaml_fixtures.py` rewrites the expected files; read the diff.
"""
import json
import os
from pathlib import Path

import pytest

from scripts.core.problems import read_yaml_text

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "yaml"
CASES = sorted(p.stem for p in FIXTURES.glob("*.yml"))
UPDATE = bool(os.environ.get("UPDATE_FIXTURES"))


def typed(value):
    """The value with its type spelled out (README)."""
    if value is None:
        return {"null": True}
    if isinstance(value, bool):
        return {"bool": value}
    if isinstance(value, int):
        return {"int": value}
    if isinstance(value, float):
        return {"float": repr(value)}
    if isinstance(value, str):
        return {"str": value}
    if isinstance(value, list):
        return {"seq": [typed(v) for v in value]}
    if isinstance(value, dict):
        return {"map": [[typed(k), typed(v)] for k, v in value.items()]}
    raise TypeError(f"the strict reader gave a {type(value).__name__}: {value!r}")


def result(name):
    text = (FIXTURES / f"{name}.yml").read_bytes().decode("utf-8")
    data, problems = read_yaml_text(text, "")
    if not problems:
        return {"value": typed(data)}
    message = problems[0].message
    if message.startswith("This file is not valid YAML"):
        return {"error": "invalid"}
    return {"error": "duplicate", "problems": [{"level": p.level, "at": p.at, "message": p.message} for p in problems]}


def test_there_are_cases():
    assert len(CASES) >= 20
    if not UPDATE:
        assert {p.name[:-len(".expected.json")] for p in FIXTURES.glob("*.expected.json")} == set(CASES)


@pytest.mark.parametrize("name", CASES)
def test_yaml_case(name):
    got = result(name)
    path = FIXTURES / f"{name}.expected.json"
    if UPDATE:
        path.write_text(json.dumps(got, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return
    assert got == json.loads(path.read_text(encoding="utf-8"))


def test_the_error_cases_are_errors_and_the_rest_read():
    for name in CASES:
        assert ("error" in result(name)) == (name.startswith(("invalid-", "duplicate-")) or name == "number-and-text-key"), name
