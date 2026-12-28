"""Every sport in every layout (docs/stage-6-spec.md sections 3 to 5), and the sweep tool that looks at them
(scripts/sweep_layouts.py). The full sweep is not part of pytest; here:

  * every sport builds (build.py --check) in every layout, with each of the sweep's extras;
  * Jekyll links each layout's own stylesheet and no other (one sport, all six);
  * the sweep's own checks, on small test pages: colours Chromium reports as oklab(...) are read, a page served
    without its CSS reports only that, and the tap-target and sideways-scroll rules.
"""
from __future__ import annotations

import json
import re

import pytest

from scripts import build, preview_root, sweep_layouts as sweep
from scripts.check_contrast import layout_ids
from scripts.core.sports import demo_sports
from tests.parity.site import jekyll_command, skip_unless_ci

SPORTS = demo_sports(sweep.ROOT / "sports")
LAYOUTS = layout_ids()


@pytest.fixture(autouse=True)
def not_github(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)


# --- Every sport in every layout -----------------------------------------------------------------------------

@pytest.mark.parametrize("sport", SPORTS)
def test_every_layout_passes_the_data_check(sport, tmp_path, capsys):
    root = sweep.demo_root(tmp_path / "root", sport, LAYOUTS[0], "logo")       # "logo" also copies the file
    # the colour gate is the one extra that differs by layout; the sweep's extras use basketball
    for layout in LAYOUTS:
        for variant in ((None, *sweep.VARIANTS) if sport == "basketball" else (None,)):
            (root / "league.yml").write_text(sweep.league_text(sport, layout, variant), encoding="utf-8")
            argv = ["--root", str(root), "--out", str(tmp_path / "out"), "--check", "--today", sweep.TODAY]
            if variant != "empty":
                argv += ["--sport-preview", sport]
            assert build.main(argv) == 0, f"{sport} x {layout} {variant}: {capsys.readouterr()}"


def test_league_text_sets_the_layout_and_the_extra():
    text = sweep.league_text("curling", "classic", "longname")
    assert "\nlayout: classic\n" in text and sweep.LONG_NAME in text
    assert text.count("\nname:") == 1
    assert "sample_data: false" in sweep.league_text("curling", "classic", "empty")
    assert preview_root.league_text("curling") != sweep.league_text("curling", "classic")


@pytest.mark.jekyll
def test_jekyll_links_each_layouts_own_stylesheet(tmp_path):
    if jekyll_command() is None:
        skip_unless_ci("this test needs Ruby, Bundler and the gems: run `bundle install`")
    source = sweep.copy_source(tmp_path / "src")
    for layout in LAYOUTS:
        site = sweep.build_site(source, tmp_path / "sites", "basketball", layout)
        html = (site / "index.html").read_text(encoding="utf-8")
        assert re.findall(r'href="([^"]*)/layouts/([\w-]+)\.css"', html) == \
            [(f"/basketball-{layout}/assets/css", layout)]
        assert f'data-layout="{layout}"' in html
        assert set(sweep.discover(site)) == set(sweep.PAGE_ORDER)


# --- The report ----------------------------------------------------------------------------------------------

def test_one_cause_is_one_line_in_the_report():
    finding = {"check": "targets", "sig": "a.st-back", "value": "43 × 44 px", "worst": 1892, "page": "player",
               "shot": "a.png", "variant": None, "sport": "hockey"}
    findings = [{**finding, "layout": layout, "theme": theme, "width": 360}
                for layout in ("classic", "curling") for theme in sweep.THEMES]
    jobs = [{"sport": "hockey", "layout": layout, "variant": None} for layout in ("classic", "curling", "hockey")]
    text = sweep.report_text(findings, jobs, {"themes": ["light", "dark"], "widths": [360], "jsoff": False},
                             set(), {"date": "d", "commit": "c", "command": "x", "loads": 1, "minutes": 1})
    assert text.count("### ") == 1
    assert "hockey × classic, curling (light/dark, 360)" in text
    assert "| hockey × classic | 1 | 1 |" in text and "| hockey × hockey | pass | pass |" in text
    assert "## Seen by eye" in text


def test_only_a_full_run_writes_the_committed_report():
    assert sweep.parse_args(["--extras"]).full
    assert not sweep.parse_args(["--sports", "curling"]).full
    assert not sweep.parse_args(["--checks", "overflow,requests", "--widths", "360"]).full


# --- The checks, on test pages -------------------------------------------------------------------------------

PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>t</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="icon" href="data:,"><link rel="stylesheet" href="{css}"></head><body>{body}</body></html>"""

CSS = """
body { margin: 0; background: #fff; color: #000; }
.st-chip { background: color-mix(in oklab, #000 80%, #fff); color: color-mix(in oklab, #fff 95%, #000); }
.st-faint { background: color-mix(in oklab, #000 80%, #fff); color: color-mix(in oklab, #000 60%, #fff); }
.st-wide { width: 500px; height: 10px; }
.st-scroll { overflow-x: auto; }
.st-small { display: inline-block; width: 30px; height: 30px; }
.st-tile { position: relative; height: 60px; }
.st-tile a::after { content: ""; position: absolute; inset: 0; }
"""

GOOD = """<p class="st-chip">chip</p><div class="st-scroll"><div class="st-wide"></div></div>
<p>Read the <a href="#x">rules</a> before you play.</p><div class="st-tile"><a href="#x">Sam K.</a></div>"""
BAD = """<p class="st-faint">faint</p><div class="st-wide"></div><a class="st-small" href="#x">x</a>"""


@pytest.fixture(scope="module")
def browser():
    try:
        from playwright import sync_api
    except ImportError:
        skip_unless_ci("Playwright is not installed: pip install -r requirements-ci.txt; CI always runs this")
    with sync_api.sync_playwright() as pw:
        try:
            chromium = pw.chromium.launch()
        except Exception as err:                                  # pragma: no cover - environment
            skip_unless_ci(f"Chromium is not available (playwright install chromium): {err}")
        yield chromium
        chromium.close()


@pytest.fixture(scope="module")
def pages(tmp_path_factory):
    """Test pages served under a base path, as a built site is."""
    folder = tmp_path_factory.mktemp("sweep-pages")
    (folder / "site.css").write_text(CSS, encoding="utf-8")
    for name, css, body in (("good", "/base/site.css", GOOD), ("bad", "/base/site.css", BAD),
                            ("nocss", "/site.css", BAD)):          # /site.css is outside the base path: a 404
        (folder / f"{name}.html").write_text(PAGE.format(css=css, body=body), encoding="utf-8")
    server, origin = sweep.serve(folder, "/base")
    yield f"{origin}/base"
    server.shutdown()


def _check(browser, url):
    page = browser.new_page(viewport={"width": 360, "height": 800})
    try:
        found, _ = sweep.check_page(page, url)
        colour = page.evaluate("() => getComputedStyle(document.querySelector('p')).backgroundColor")
    finally:
        page.close()
    return found, colour


def test_oklab_colours_are_read_not_skipped(browser, pages):
    found, colour = _check(browser, f"{pages}/good.html")
    assert colour.startswith("oklab("), "the test page no longer proves anything"
    assert found == []          # light text on a dark oklab background: a parser that skips oklab sees 1:1


def test_real_problems_are_found(browser, pages):
    found, _ = _check(browser, f"{pages}/bad.html")
    assert {(f["check"], f["sig"]) for f in found} == {
        ("contrast", "p.st-faint"), ("overflow", "div.st-wide"), ("targets", "a.st-small")}


def test_a_page_without_its_css_reports_only_that(browser, pages):
    found, _ = _check(browser, f"{pages}/nocss.html")
    assert [(f["check"], f["sig"]) for f in found] == [("requests", "/site.css")]
    assert found[0]["broken"] and "no other check was run" in found[0]["value"]


def test_discover_includes_the_entry_page_and_one_open_game(tmp_path):
    """The sweep checks /enter/'s start screen and a sheet: the first game with no file, by ?game=."""
    for page in ("index.html", "enter/index.html"):
        (tmp_path / page).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / page).write_text("x", encoding="utf-8")
    data = tmp_path / "enter" / "data"
    data.mkdir()
    season = {"files": {"games": ["g1"], "drafts": [{"id": "g2"}]},
              "schedule": [{"game_id": "g0", "status": "cancelled"}, *({"game_id": g} for g in ("g1", "g2", "g3"))]}
    (data / "season.json").write_text(json.dumps(season), encoding="utf-8")
    assert "enter" not in sweep.discover(tmp_path)                       # no sheet.json: nothing is drawn
    (data / "sheet.json").write_text("{}", encoding="utf-8")
    pages = sweep.discover(tmp_path)
    assert (pages["enter"], pages["sheet"]) == ("enter/", "enter/?game=g3")
    assert set(sweep.ENTRY_READY) <= set(sweep.PAGE_ORDER) and set(sweep.ENTRY_READY) <= set(pages)
