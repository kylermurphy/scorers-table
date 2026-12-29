#!/usr/bin/env python3
"""Set up a league's copy of the template (docs/stage-8-spec.md, section 3). Run by Actions > Set up my league.

    python scripts/setup/setup_league.py --sport Hockey --name "Northside Old-Timers" \\
        --timezone America/Toronto --season 2027 --look "The sport's own" --paper Letter [--commit]

In order: check every answer (nothing changes until all are good), remove what the sport does not use
(manifest.yml), fill league.yml, name the current season, write the sport's sample seasons and, with --commit,
commit. Run again, it changes the name, time zone, look and paper; another sport is allowed until the first game
file (the other sports come back from the copy's own first commit). Exit codes: 0 done, 1 a bad answer (one line
each), 2 usage or an unexpected failure.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import make_sample                                                      # noqa: E402
from scripts.core import mode                                                        # noqa: E402
from scripts.core.config import build_league, check_timezone                         # noqa: E402
from scripts.core.model import LAYOUTS                                               # noqa: E402
from scripts.core.problems import ID_RE, Checker, format_problem, read_yaml          # noqa: E402
from scripts.setup import files                                                      # noqa: E402

SPORTS = {"basketball": "Basketball", "curling": "Curling", "hockey": "Hockey", "slopitch": "Slo-pitch"}
OWN_LOOK = "The sport's own"
PAPERS = {"letter": "letter", "a4": "a4", "none": False}
SHIPPED_SEASON = "2026-27"
NAME_MAX = 100


class Refused(Exception):
    """One plain sentence per problem; nothing has been changed."""

    def __init__(self, *problems: str):
        super().__init__("; ".join(problems))
        self.problems = list(problems)


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


# ------------------------------------------------------------------ the answers

def check_answers(args: argparse.Namespace) -> dict:
    problems: list[str] = []
    sport = next((s for s, n in SPORTS.items() if _key(args.sport) in (_key(s), _key(n))), None)
    if sport is None:
        problems.append(f"Sport '{args.sport}' is not one of: {', '.join(SPORTS.values())}.")
    name = args.name.strip()
    if not name:
        problems.append("League name is empty. Type your league's name.")
    elif len(name) > NAME_MAX or not name.isprintable():
        problems.append(f"League name must be one line of at most {NAME_MAX} characters.")
    zone = args.timezone.strip()
    c = Checker("league.yml")
    check_timezone(c, zone)
    if c.problems:
        message = c.problems[0].message
        hint = re.search(r"Did you mean '([^']+)'", message)
        problems.append(f"Time zone '{zone}' is not a time zone name. "
                        + (f"Did you mean {hint[1]}?" if hint else "Use a name like America/Toronto or Europe/London."))
    season = args.season.strip() or SHIPPED_SEASON
    if not ID_RE.fullmatch(season) or season.startswith("sample") or len(season) > 30:
        problems.append(f"Season '{season}' can't be a folder name. Write it like 2027 or 2026-27.")
    layout = None
    if _key(args.look) not in ("", _key(OWN_LOOK)):
        layout = next((i for i in LAYOUTS if _key(i) == _key(args.look)), None)
        if layout is None:
            problems.append(f"Look '{args.look}' is not one of: {OWN_LOOK}, {', '.join(LAYOUTS)}.")
    paper_key = _key(args.paper) or "letter"
    if paper_key not in PAPERS:
        problems.append(f"Paper '{args.paper}' is not one of: Letter, A4, none.")
    if problems:
        raise Refused(*[p + " Run the form again." for p in problems])
    return {"sport": sport, "name": name, "timezone": zone, "season": season, "layout": layout,
            "paper": PAPERS[paper_key]}


# ------------------------------------------------------------------ git

def git(root: Path, *args: str, binary: bool = False):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=not binary)
    if proc.returncode != 0:
        err = proc.stderr if not binary else proc.stderr.decode(errors="replace")
        raise RuntimeError(f"git {' '.join(args)} failed: {err.strip()}")
    return proc.stdout


def first_commit(root: Path) -> str:
    return git(root, "rev-list", "--max-parents=0", "HEAD").split()[-1]


def restore(root: Path, commit: str, paths: list[str], dest: Path) -> None:
    """Write `paths` (files or folders) as they were in `commit` into `dest`."""
    blob = git(root, "archive", "--format=tar", commit, "--", *paths, binary=True)
    with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
        tar.extractall(dest, filter="data")


def tracked(root: Path, commit: str | None = None) -> list[str]:
    out = git(root, "ls-tree", "-r", "-z", "--name-only", commit) if commit else git(root, "ls-files", "-z")
    return [p for p in out.split("\0") if p]


# ------------------------------------------------------------------ league.yml and the season

def set_line(text: str, key: str, value: str | None, example: str = "") -> str:
    """league.yml with its top-level `key:` line (on or commented out) saying `value`; None comments it out.
    Every other line, comments included, stays."""
    pattern = re.compile(rf"(?m)^(?:# )?{key}:.*$")
    line = f"# {key}: {example}" if value is None else f"{key}: {value}"
    if value is None and not re.search(rf"(?m)^{key}:", text):
        return text
    on = re.search(rf"(?m)^{key}:.*$", text)
    if on:
        return text[:on.start()] + line + text[on.end():]
    if pattern.search(text):
        return pattern.sub(lambda m: line, text, count=1)
    return text.rstrip("\n") + f"\n\n{line}\n"


def _quoted(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def league_yml(text: str, answers: dict) -> str:
    text = set_line(text, "name", _quoted(answers["name"]))
    text = set_line(text, "sport", answers["sport"])
    text = set_line(text, "timezone", answers["timezone"])
    text = set_line(text, "layout", answers["layout"], "classic")
    paper = answers["paper"]
    return set_line(text, "score_sheets", "false" if paper is False else paper)


def current_season(root: Path) -> dict | None:
    seasons, problems = read_yaml(root / "data" / "seasons.yml", "data/seasons.yml")
    if problems or not isinstance(seasons, list):
        raise Refused("data/seasons.yml could not be read. Fix it (docs/data.md), then run the form again.")
    return next((s for s in seasons if isinstance(s, dict) and s.get("current") is True), None)


def has_team(root: Path, season_id: str) -> bool:
    path = root / "data" / season_id / "teams.yml"
    if not path.is_file():
        return False
    teams, problems = read_yaml(path, "teams.yml")
    return bool(problems) or bool(teams)


def rename_season(root: Path, old: str, new: str) -> None:
    """data/<old>/ becomes data/<new>/, with its lines in seasons.yml (and the sample that stands in for it)."""
    path = root / "data" / "seasons.yml"
    text = path.read_text(encoding="utf-8")
    label = re.sub(r"^(\d{4})-(\d{2})$", "\\1\u2013\\2", new)
    blocks = re.split(r"(?m)^(?=- )", text)
    for i, block in enumerate(blocks):
        if re.match(rf"- id: [\"']?{re.escape(old)}[\"']?[ \t]*(#.*)?$", block.split("\n", 1)[0]):
            block = re.sub(r"\A- id: [^\n#]*?([ \t]*#[^\n]*)?\n", lambda m: f'- id: "{new}"{m[1] or ""}\n', block)
            blocks[i] = re.sub(r"(?m)^  label: .*$", lambda m: f'  label: "{label}"', block)
    text = "".join(blocks)
    text = re.sub(rf"(?m)^(  stands_in_for: )[\"']?{re.escape(old)}[\"']?(?=[ \t]*(#|$))", rf'\g<1>"{new}"', text)
    (root / "data" / old).rename(root / "data" / new)
    path.write_text(text, encoding="utf-8", newline="")


# ------------------------------------------------------------------ the whole run

def plan(root: Path, answers: dict, scratch: Path) -> dict:
    """Everything that must be true before anything changes."""
    sport = answers["sport"]
    raw = mode.read_raw(root)
    if raw is None:
        raise Refused("league.yml could not be read. Fix it, then run the form again.")
    before = raw.get("sport")
    games = mode.game_files(root / "data")
    if before and before != sport and games:
        count = f"{len(games)} {before} game file{'s' if len(games) != 1 else ''}"
        raise Refused(f"This season has {count}. A league that changes sport starts a new copy from the template "
                      "(docs/setup.md, 'Changing sport').")

    season = current_season(root)
    old = str(season.get("id")) if season else None
    rename = bool(old) and old != answers["season"] and not has_team(root, old)
    if rename and (root / "data" / answers["season"]).exists():
        raise Refused(f"data/{answers['season']}/ already exists. Choose another season name and run the form again.")

    restore_from = None
    sports_root = root / "sports"
    if not (sports_root / sport / "sport.yml").is_file():
        try:
            restore_from = first_commit(root)
            restore(root, restore_from, [f"sports/{sport}"], scratch)
        except RuntimeError:
            raise Refused(f"The {SPORTS[sport]} files are no longer in this copy. Start a new copy from the template "
                          "(docs/setup.md, 'Changing sport').") from None
        sports_root = scratch / "sports"

    old_text = (root / "league.yml").read_text(encoding="utf-8")
    new_text = league_yml(old_text, answers)
    check = scratch / "league.yml"
    check.write_text(new_text, encoding="utf-8", newline="")
    new_raw, found = read_yaml(check, "league.yml")
    if not found:
        _, found = build_league(new_raw, sports_root=sports_root, root=root)
    errors = [format_problem(p) for p in found if p.level == "error"]
    if errors:
        raise Refused(*errors)
    return {"before": before, "restore_from": restore_from, "old_season": old, "rename": rename,
            "league_text": new_text}


def run(root: Path, answers: dict) -> dict:
    """Do it. Returns what changed, for the summary."""
    manifest = files.load(root / "scripts" / "setup" / "manifest.yml")
    sport = answers["sport"]
    with tempfile.TemporaryDirectory(prefix="setup-") as scratch:
        todo = plan(root, answers, Path(scratch))
    done = {"removed": [], "restored": [], "renamed": None, "season": todo["old_season"], "kept_season": False}
    if todo["restore_from"]:                                   # another sport: its files and the uncut docs
        commit = todo["restore_from"]
        back = [p for p in tracked(root, commit)
                if files.classify(p, manifest) == f"sport:{sport}" or p in files.CUT_DOCS]
        restore(root, commit, back, root)
        done["restored"] = back

    present = sorted(set(tracked(root)) | set(done["restored"]))
    for path in present:
        kind = files.classify(path, manifest)
        if kind == "template" or (kind and kind.startswith("sport:") and kind != f"sport:{sport}"):
            if (root / path).is_file():
                (root / path).unlink()
                done["removed"].append(path)
    for path in done["removed"]:                               # empty folders, and caches left in removed ones
        folder = (root / path).parent
        while folder != root and folder.is_dir():
            if any(p.is_file() and p.suffix != ".pyc" for p in folder.rglob("*")):
                break
            shutil.rmtree(folder)
            folder = folder.parent

    for name, source in manifest["replace"].items():
        target = root / name
        if target.is_file() and target.read_text(encoding="utf-8").startswith(("# scorers-table", "# Masters")):
            target.write_text((root / source).read_text(encoding="utf-8"), encoding="utf-8", newline="")
    for name in files.CUT_DOCS:
        doc = root / name
        if doc.is_file():
            doc.write_text(files.cut_sections(doc.read_text(encoding="utf-8"), sport), encoding="utf-8", newline="")

    (root / "league.yml").write_text(todo["league_text"], encoding="utf-8", newline="")
    if todo["rename"]:
        rename_season(root, todo["old_season"], answers["season"])
        done["renamed"] = (todo["old_season"], answers["season"])
        done["season"] = answers["season"]
    else:
        done["kept_season"] = done["season"] != answers["season"]
    made = make_sample.generate_all(root)
    make_sample.write_all(root, made)
    done["samples"] = sorted(made)
    return done


def summary(done: dict, answers: dict, repo: str, branch: str, site_url: str) -> str:
    sport = SPORTS[answers["sport"]]
    lines = [f"## Set up: {answers['name']} ({sport})", ""]
    lines.append(f"* Removed {len(done['removed'])} files this league does not use."
                 if done["removed"] else "* No files to remove.")
    if done["restored"]:
        lines.append(f"* Brought back the {sport} files from this copy's first commit.")
    lines.append(f"* Wrote `league.yml`, and the made-up sample season for {sport}.")
    if done["renamed"]:
        lines.append(f"* The season `data/{done['renamed'][0]}/` is now `data/{done['renamed'][1]}/`.")
    elif done["kept_season"]:
        lines.append(f"* The season stays `{done['season']}`: it already has a team. To start a new season, see "
                     "`docs/data.md`, \"Start a new season\".")
    if site_url:
        lines.append(f"* Your site: {site_url}")
    teams = f"data/{done['season']}/teams.yml"
    link = f"[edit teams.yml](https://github.com/{repo}/edit/{branch}/{teams})" if repo else f"`{teams}`"
    lines += ["", f"**Step 3 of 5 done. Next: your teams** ({link}).", ""]
    return "\n".join(lines)


def commit(root: Path, answers: dict) -> bool:
    """Commit everything the run changed (the run starts from a clean checkout). False when nothing changed."""
    git(root, "add", "--all")
    if subprocess.run(["git", "-C", str(root), "diff", "--cached", "--quiet"]).returncode == 0:
        return False
    git(root, "-c", "user.name=github-actions[bot]",
        "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-q", "-m", f"Set up the league: {answers['sport']}, {answers['name']}")
    return True


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="setup_league.py", description="Set up a league's copy of the template.")
    parser.add_argument("--sport", required=True, help="Basketball, Curling, Hockey or Slo-pitch")
    parser.add_argument("--name", required=True, help="the league's name")
    parser.add_argument("--timezone", required=True, help="like America/Toronto")
    parser.add_argument("--season", default=SHIPPED_SEASON, help="like 2027 or 2026-27")
    parser.add_argument("--look", default=OWN_LOOK, help="the sport's own, or a layout id")
    parser.add_argument("--paper", default="letter", help="letter, a4 or none")
    parser.add_argument("--root", type=Path, default=ROOT, metavar="DIR")
    parser.add_argument("--commit", action="store_true", help="commit what changed")
    parser.add_argument("--summary", type=Path, metavar="FILE", help="also write the summary here (Markdown)")
    parser.add_argument("--site-url", default="", metavar="URL")
    parser.add_argument("--branch", default="main")
    return parser.parse_args(argv)


def _write_summary(args: argparse.Namespace, text: str) -> None:
    print(text)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.root.resolve()
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    try:
        if repo == mode.TEMPLATE_REPO:
            raise Refused("This is the template repository: make your own copy with Use this template.")
        answers = check_answers(args)
        done = run(root, answers)
        if args.commit:
            commit(root, answers)
    except Refused as exc:
        for problem in exc.problems:
            print(f"::error::{problem}" if os.environ.get("GITHUB_ACTIONS") == "true" else problem, file=sys.stderr)
        _write_summary(args, "## Nothing was changed\n\n" + "\n".join(f"* {p}" for p in exc.problems) + "\n")
        return 1
    _write_summary(args, summary(done, answers, repo, args.branch, args.site_url))
    return 0


if __name__ == "__main__":
    sys.exit(main())
