"""The manifest (manifest.yml): which files a league's copy keeps, and the sport sections of the two docs."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

MANIFEST = Path(__file__).resolve().parent / "manifest.yml"
CUT_DOCS = ("docs/data.md", "docs/entry.md")
BLOCK_RE = re.compile(r"<!-- (?:sport: (?P<sports>[a-z, ]+)|(?P<template>template)) -->")
END_RE = re.compile(r"<!-- /(?P<kind>sport|template) -->")
LINE_RE = re.compile(r"[ \t]*<!-- only: (?P<names>[a-z, ]+) -->[ \t]*$")


def load(path: Path = MANIFEST) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def classify(path: str, manifest: dict) -> str | None:
    """"keep", "replace", "template", "sport:<id>", or None for a file the manifest does not know. The most exact
    entry wins."""
    entries = [(e, "keep") for e in manifest["keep"]] + [(e, "replace") for e in manifest["replace"]]
    entries += [(e, "template") for e in manifest["template"]]
    entries += [(e, f"sport:{sport}") for sport, items in manifest["sport"].items() for e in items]
    found = [(len(e), kind) for e, kind in entries if path == e or (e.endswith("/") and path.startswith(e))]
    return max(found)[1] if found else None


class CutError(ValueError):
    """A marker in a document does not pair up."""


def cut_sections(text: str, sport: str) -> str:
    """The text of a document for one sport's copy: the sections of other sports and the template's own are taken
    out, and every marker with them. A block is `<!-- sport: a, b -->` ... `<!-- /sport -->` or
    `<!-- template -->` ... `<!-- /template -->`, each marker on its own line; a single line ends with
    `<!-- only: a, b -->` (a name is a sport id, or `template`)."""
    def names(value: str) -> set[str]:
        return {n.strip() for n in value.split(",")}

    out: list[str] = []
    stack: list[tuple[str, bool, int]] = []                  # (kind, kept, line number)
    for number, line in enumerate(text.split("\n"), 1):
        if (m := BLOCK_RE.fullmatch(line.strip())):
            kind = "template" if m["template"] else "sport"
            stack.append((kind, kind == "sport" and sport in names(m["sports"]), number))
            continue
        if (m := END_RE.fullmatch(line.strip())):
            if not stack or stack[-1][0] != m["kind"]:
                raise CutError(f"line {number}: <!-- /{m['kind']} --> closes nothing")
            stack.pop()
            continue
        if not all(kept for _, kept, _ in stack):
            continue
        if (m := LINE_RE.search(line)):
            if sport not in names(m["names"]):
                continue
            line = line[:m.start()]
        out.append(line)
    if stack:
        raise CutError(f"line {stack[-1][2]}: the {stack[-1][0]} section is never closed")
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out))
