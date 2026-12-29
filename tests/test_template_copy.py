""""Use this template", simulated (docs/stage-8-spec.md, section 6): the committed files (`git archive HEAD`) in a
temporary folder with one commit of their own, then what a league does: nothing, "Set up my league" for each sport,
its first team, its first game, another sport before and after that game. So a change to the setup script, the
manifest or a file a copy keeps must be committed before these tests see it.

The Jekyll parts need Ruby and the gems (skipped without them; CI always runs them)."""
from __future__ import annotations

import ast
import functools
import hashlib
import http.server
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import threading
from pathlib import Path

import pytest
import yaml

from scripts.setup import files, setup_league
from tests.parity.site import jekyll_command, skip_unless_ci

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = "kylermurphy/scorers-table"
SPORTS = ("basketball", "curling", "hockey", "slopitch")
NAME = "Northside Old-Timers"
REFUSAL = ("This season has 1 {sport} game file. A league that changes sport starts a new copy from the template "
           "(docs/setup.md, 'Changing sport').")

pytestmark = pytest.mark.shipped


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          check=True, capture_output=True, text=True).stdout


@pytest.fixture(scope="session")
def archive() -> bytes:
    if not (ROOT / ".git").exists():
        skip_unless_ci("needs the repository's git history")
    return subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", "HEAD"], check=True,
                          capture_output=True).stdout


def new_copy(archive: bytes, dest: Path) -> Path:
    """A copy as "Use this template" makes it: the files, and one commit."""
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")
    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "Initial commit")
    return dest


def environment() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GITHUB_")}
    env["BUNDLE_GEMFILE"] = str(ROOT / "Gemfile")          # the gems of the repository (the copy's Gemfile is the same)
    return env


def script(root: Path, *command: str, ok: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(list(command), cwd=root, capture_output=True, text=True, env=environment())
    if ok:
        assert proc.returncode == 0, f"{command}:\n{proc.stdout}{proc.stderr}"
    return proc


def build(root: Path, *flags: str) -> str:
    return script(root, sys.executable, "scripts/build.py", *flags).stdout


def setup(root: Path, sport: str, ok: bool = True, **answers) -> subprocess.CompletedProcess:
    values = {"name": NAME, "timezone": "America/Toronto", "season": "2027", "look": "The sport's own",
              "paper": "A4", **answers}
    command = [sys.executable, "scripts/setup/setup_league.py", f"--sport={sport}", "--commit"]
    return script(root, *command, *[f"--{k}={v}" for k, v in values.items()], ok=ok)


def jekyll_chain(root: Path) -> None:
    """The workflow's build steps after build.py, then the link check."""
    if jekyll_command() is None:
        skip_unless_ci("needs Ruby, Bundler and the gems")
    script(root, sys.executable, "scripts/make_sheets.py")
    script(root, "bundle", "exec", "jekyll", "build", "--config", "_config.yml,_config.mode.yml", "--quiet")
    script(root, "bash", "scripts/build_preview.sh")
    script(root, "bash", "scripts/check_links.sh")


def page(root: Path, path: str) -> str:
    return (root / "_site" / path / "index.html").read_text(encoding="utf-8")


# The text of a page against what is painted behind it (WCAG AA), and how far the page scrolls sideways.
MEASURE = """() => {
  const ctx = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgb = s => { ctx.clearRect(0, 0, 1, 1); ctx.fillStyle = s; ctx.fillRect(0, 0, 1, 1);   // any CSS colour
    return [...ctx.getImageData(0, 0, 1, 1).data]; };
  const lum = c => c.slice(0, 3).map(v => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const behind = e => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor);
    if (c[3] > 0) return c; } return [255, 255, 255]; };
  const low = [];
  for (const e of document.querySelectorAll('.st-main *')) {
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const s = getComputedStyle(e), a = lum(rgb(s.color)), b = lum(behind(e));
    const large = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.66 && +s.fontWeight >= 700);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < (large ? 3 : 4.5)) low.push(e.textContent.trim().slice(0, 40) + ' ' + ratio.toFixed(2));
  }
  const small = [...document.querySelectorAll('.st-progress a, .st-guide #contents + ul a')]
    .filter(a => a.getBoundingClientRect().height < 44).map(a => a.textContent);
  return {over: document.documentElement.scrollWidth - document.documentElement.clientWidth, low, small};
}"""


def check_on_a_phone(site: Path, path: str) -> None:
    """The guide page in Chromium at 360 px in both themes: no sideways scroll, readable text, 44 px targets."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        skip_unless_ci("needs Playwright")
    handler = functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,),
                                     {"log_message": lambda *a: None}), directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch()
            except Exception as exc:
                skip_unless_ci(f"needs Chromium ({exc})")
            for theme in ("light", "dark"):
                tab = browser.new_page(viewport={"width": 360, "height": 800}, color_scheme=theme)
                tab.goto(f"http://127.0.0.1:{server.server_port}/{path}")
                found = tab.evaluate(MEASURE)
                assert found == {"over": 0, "low": [], "small": []}, (path, theme, found)
                tab.close()
            browser.close()
    finally:
        server.shutdown()


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts:
            digest.update(p.relative_to(root).as_posix().encode() + b"\0" + p.read_bytes())
    return digest.hexdigest()


# ------------------------------------------------------------------ the manifest

def tracked() -> list[str]:
    return [p for p in git(ROOT, "ls-files", "-z").split("\0") if p]


def test_every_tracked_file_is_in_the_manifest():
    manifest = files.load()
    unknown = [p for p in tracked() if files.classify(p, manifest) is None]
    assert not unknown, f"add these to scripts/setup/manifest.yml (keep, template or a sport): {unknown}"
    assert set(manifest["sport"]) == set(setup_league.SPORTS)
    workflows = [p for p in tracked() if p.startswith(".github/")]
    assert workflows and all(files.classify(p, manifest) == "keep" for p in workflows)     # see the switch test


def test_no_file_a_copy_keeps_imports_one_it_removes():
    manifest = files.load()
    removed = {p[:-3].replace("/", ".") for p in tracked()
               if p.endswith(".py") and files.classify(p, manifest) == "template"}
    # Imported inside a function that a copy never needs: the showcase (build.py), and the example colours of the
    # contrast report, which has a fallback (check_contrast.py).
    lazy = {("scripts/build.py", "scripts.landing"), ("scripts/check_contrast.py", "scripts.design_system.sample"),
            ("scripts/check_contrast.py", "scripts.design_system.sample.ALT_LEAGUE_COLOURS"),
            ("scripts/check_contrast.py", "scripts.build_css_fallbacks")}     # its --fallbacks report, not the build
    for path in tracked():
        if not path.endswith(".py") or files.classify(path, manifest) != "keep":
            continue
        for node in ast.walk(ast.parse((ROOT / path).read_text(encoding="utf-8"))):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module, *[f"{node.module}.{a.name}" for a in node.names]]
            for name in names:
                assert name not in removed or (path, name) in lazy, f"{path} imports {name}, which a copy removes"


@pytest.mark.parametrize("sport", SPORTS)
@pytest.mark.parametrize("doc", files.CUT_DOCS)
def test_each_sports_pruned_doc_has_no_markers_and_no_broken_link(doc, sport):
    manifest = files.load()
    text = files.cut_sections((ROOT / doc).read_text(encoding="utf-8"), sport)
    assert "<!--" not in text
    others = [name for s, name in setup_league.SPORTS.items() if s != sport]
    assert not [f"sports/{s}/" for s in SPORTS if s != sport and f"sports/{s}/" in text], others
    anchors = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-")
               for h in re.findall(r"(?m)^#{1,6} (.*)$", text)}
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith("http"):
            continue
        path, _, anchor = target.partition("#")
        if not path:
            assert anchor in anchors, target
            continue
        found = os.path.normpath(os.path.join(os.path.dirname(doc), path))
        assert (ROOT / found).is_file() and files.classify(found, manifest) in ("keep", "replace"), target


def test_a_marker_that_does_not_pair_up_is_an_error():
    for bad in ("<!-- sport: hockey -->\nx", "x\n<!-- /sport -->", "<!-- template -->\n<!-- /sport -->"):
        with pytest.raises(files.CutError):
            files.cut_sections(bad, "hockey")


# ------------------------------------------------------------------ a copy nobody has set up

def test_a_new_copy_with_no_edits_is_the_instructions_site(archive, tmp_path):
    root = new_copy(archive, tmp_path / "copy")
    assert "league.yml names no sport yet" in build(root)
    jekyll_chain(root)
    home = page(root, "")
    assert "Step 2 of 5 done" in home and 'href="/enter/"' not in home and "st-banner" not in home
    assert 'content="noindex, nofollow"' in home and 'data-layout="classic"' in home
    assert 'id="step-5-your-first-game"' in home
    assert sorted(p.name for p in (root / "_site").iterdir()) == ["404.html", "assets", "index.html"]
    assert not (root / "score-sheets").exists()
    check_on_a_phone(root / "_site", "")


# ------------------------------------------------------------------ set up, for each sport

@pytest.mark.parametrize("sport", SPORTS)
def test_set_up_keeps_one_sport_and_builds_then_the_season_fills_in(archive, tmp_path, sport):
    root = new_copy(archive, tmp_path / "copy")
    before = (root / "league.yml").read_text(encoding="utf-8")
    result = setup(root, setup_league.SPORTS[sport])
    assert "Step 3 of 5 done. Next: your teams" in result.stdout

    assert sorted(p.name for p in (root / "sports").iterdir()) == [sport]
    for gone in ("tests", "landing", "landing.yml", "docs/design-system", "scripts/design_system", "PLAN.md",
                 "scripts/landing.py", "requirements-ci.txt", "docs/stage-8-spec.md"):
        assert not (root / gone).exists(), gone
    assert (root / ".github" / "workflows" / "setup.yml").is_file()
    assert not (root / "sports" / sport / "fixtures").exists()                       # test cases only
    assert len(git(root, "ls-files").split()) < 330, "a copy keeps only what it needs (stage 8: about 400 files)"
    assert (root / "README.md").read_text(encoding="utf-8").startswith("# Your league's website")
    league = (root / "league.yml").read_text(encoding="utf-8")
    values = yaml.safe_load(league)
    assert (values["name"], values["sport"], values["timezone"], values["score_sheets"]) == \
        (NAME, sport, "America/Toronto", "a4")
    assert "layout" not in values and "landing_page" not in values and "sport_previews" not in values
    assert len(league.splitlines()) == len(before.splitlines())                       # every comment stays
    seasons = yaml.safe_load((root / "data" / "seasons.yml").read_text(encoding="utf-8"))
    assert seasons[0]["id"] == "2027" and seasons[0]["current"] and seasons[1]["stands_in_for"] == "2027"
    assert (root / "data" / "2027" / "teams.yml").is_file() and not (root / "data" / "2026-27").exists()
    assert git(root, "log", "-1", "--format=%s").strip() == f"Set up the league: {sport}, {NAME}"
    assert not git(root, "status", "--porcelain").strip()

    out = build(root)
    assert "Showing the made-up sample season, sample-2026-27" in out and "other sports are still" not in out
    jekyll_chain(root)
    assert "Sample data." in page(root, "") and NAME in page(root, "")
    assert 'href="/setup/">See the next step</a>' in page(root, "")
    guide_page = page(root, "setup")
    assert "Step 3 of 5 done" in guide_page and 'content="noindex, nofollow"' in guide_page
    assert "st-banner" not in guide_page and 'data-layout="classic"' in guide_page
    if sport == "hockey":                                  # the guide is the same for every sport: once is enough
        check_on_a_phone(root / "_site", "setup/")
    assert not (root / "_site" / "preview").exists()

    # one team: the real season shows; step 4 is half done
    sample, season = root / "data" / "sample-2026-27", root / "data" / "2027"
    shutil.copy(sample / "teams.yml", season / "teams.yml")
    summary = tmp_path / "summary.md"
    out = build(root, "--summary", str(summary))
    assert "Showing your own season, 2027" in out
    text = summary.read_text(encoding="utf-8")
    assert "Step 3 of 5 done" in text and "players.yml" in text and "teams.yml`" not in text
    progress_box = json.loads((root / "_data" / "computed" / "setup.json").read_text(encoding="utf-8"))["progress"]
    assert "teams.yml" not in progress_box["next"]["text"] and "players.yml" in progress_box["next"]["text"]

    shutil.copy(sample / "players.yml", season / "players.yml")
    shutil.copy(sample / "schedule.csv", season / "schedule.csv")
    summary.unlink()
    build(root, "--summary", str(summary))
    assert "Step 4 of 5 done" in summary.read_text(encoding="utf-8")

    game = sorted((sample / "games").glob("*.yml"))[0]
    shutil.copy(game, season / "games" / game.name)
    summary.unlink()
    build(root, "--summary", str(summary))
    assert "All five steps done." in summary.read_text(encoding="utf-8")
    jekyll_chain(root)
    assert (root / "_site" / "games" / game.stem).is_dir() and (root / "_site" / "preview").is_dir()
    assert not (root / "_site" / "setup").exists() and not (root / "setup").exists()
    assert not (root / "_site" / "preview" / "setup").exists() and "See the next step" not in page(root, "")

    # another sport after the first game file is refused, and nothing changes
    other = SPORTS[(SPORTS.index(sport) + 1) % len(SPORTS)]
    before_hash = tree_hash(root)
    refused = setup(root, other, ok=False)
    assert refused.returncode == 1 and REFUSAL.format(sport=sport) in refused.stderr
    assert tree_hash(root) == before_hash


def test_running_the_form_again_changes_the_answers_and_switches_sport_before_the_first_game(archive, tmp_path):
    root = new_copy(archive, tmp_path / "copy")
    setup(root, "Basketball")
    again = setup(root, "Basketball", name="New Name", look="Classic", paper="none", season="2028")
    values = yaml.safe_load((root / "league.yml").read_text(encoding="utf-8"))
    assert (values["name"], values["layout"], values["score_sheets"]) == ("New Name", "classic", False)
    assert (root / "data" / "2028").is_dir() and "is now `data/2028/`" in again.stdout

    switched = setup(root, "Curling", season="2028")
    assert "Brought back the Curling files" in switched.stdout
    assert sorted(p.name for p in (root / "sports").iterdir()) == ["curling"]
    assert not (root / "sports" / "curling" / "fixtures").exists()
    # The setup run pushes with the workflow's own token, which GitHub refuses for any commit that changes a file in
    # .github/workflows/ (that needs the `workflows` permission, which the token cannot have): no run may touch them.
    first = git(root, "rev-list", "--max-parents=0", "HEAD").strip()
    assert not git(root, "diff", "--name-only", first, "HEAD", "--", ".github").strip()
    assert "layout" not in yaml.safe_load((root / "league.yml").read_text(encoding="utf-8"))
    entry = (root / "docs" / "entry.md").read_text(encoding="utf-8")
    assert "**Curling:**" in entry and "**Basketball:**" not in entry and "<!--" not in entry
    with open(root / "league.yml", "a", encoding="utf-8") as f:      # the colour gate must work in a pruned copy
        f.write('colour: "#2F6B3A"\n')
    build(root)
    jekyll_chain(root)

    # the season has a team: the box is ignored, and the summary says so
    shutil.copy(root / "data" / "sample-2026-27" / "teams.yml", root / "data" / "2028" / "teams.yml")
    git(root, "commit", "-qam", "teams")          # the colour line too
    kept = setup(root, "Curling", season="2030")
    assert "The season stays `2028`" in kept.stdout and (root / "data" / "2028").is_dir()


@pytest.mark.parametrize("bad, message", [
    ({"timezone": "America/Torono"}, "Time zone 'America/Torono' is not a time zone name. Did you mean "
                                     "America/Toronto? Run the form again."),
    ({"name": "  "}, "League name is empty. Type your league's name. Run the form again."),
    ({"season": "2027/28"}, "Season '2027/28' can't be a folder name."),
])
def test_a_bad_answer_stops_before_any_file_changes(archive, tmp_path, bad, message):
    root = new_copy(archive, tmp_path / "copy")
    before = tree_hash(root)
    refused = setup(root, "Hockey", ok=False, **bad)
    assert refused.returncode == 1 and message in refused.stderr and "Nothing was changed" in refused.stdout
    assert tree_hash(root) == before


def test_the_template_itself_is_never_set_up(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("GITHUB_REPOSITORY", TEMPLATE)
    code = setup_league.main(["--sport", "Hockey", "--name", "x", "--timezone", "UTC", "--root", str(tmp_path)])
    assert code == 1 and "template repository" in capsys.readouterr().err
