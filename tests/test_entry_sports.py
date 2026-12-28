"""The entry page with the sports the stub and basketball tests do not draw (docs/stage-7-spec.md, sections 4 and 6),
in Chromium: a site per sport (its made-up sample season, as make_sample.py writes it), built with Jekyll once per
module and served locally.
  * scripts/check_entry.py finds nothing on it (slo-pitch lists the visitors first: the page must start on them);
  * the reading under the sheet shows an extra column (OT, extra innings) with its numbers;
  * the boxes a sport's sheet.yml gives words beside a number (hockey's penalty "Bench") and labelled choices.
Without Ruby or Playwright on a computer the tests are skipped; in CI they fail (skip_unless_ci).
"""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml

from tests.parity.site import jekyll_command, skip_unless_ci
from tests.test_entry_page import playwright_browser  # noqa: F401  (the module's Chromium)

pytestmark = pytest.mark.jekyll
ROOT = Path(__file__).resolve().parent.parent
FIXTURE_GAME = "2026-12-01-1"


def to_sport(sport_id: str):
    def edit(root: Path) -> None:
        from scripts import make_sample
        league = root / "league.yml"
        league.write_text(re.sub(r"(?m)^sport: .*$", f"sport: {sport_id}", league.read_text(encoding="utf-8")),
                          encoding="utf-8")
        for sample in (root / "data").glob("sample-*"):
            shutil.rmtree(sample)
        make_sample.write_all(root, make_sample.generate_all(root))
    return edit


def _site(tmp_path_factory, sport_id):
    command = jekyll_command()
    if command is None:
        skip_unless_ci("the entry page tests need Ruby, Bundler and the gems (bundle install)")
    from scripts.sweep_layouts import serve
    from tests.test_jekyll import make_site
    site = make_site(tmp_path_factory.mktemp(f"entry-{sport_id}"), command, edit=to_sport(sport_id))
    server, origin = serve(site.out)
    return site, origin, server


@pytest.fixture(scope="module")
def slopitch(tmp_path_factory, playwright_browser):  # noqa: F811
    site, origin, server = _site(tmp_path_factory, "slopitch")
    yield site, origin
    server.shutdown()


@pytest.fixture(scope="module")
def hockey(tmp_path_factory, playwright_browser):  # noqa: F811
    site, origin, server = _site(tmp_path_factory, "hockey")
    yield site, origin
    server.shutdown()


def new_page(browser, origin):
    context = browser.new_context(viewport={"width": 390, "height": 844})
    pg = context.new_page()
    pg.route("https://api.github.com/**", lambda route: route.abort())
    errors: list[str] = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text and errors.append(m.text))
    pg.origin = origin
    pg.errors = errors
    return context, pg


@pytest.fixture
def slopitch_page(slopitch, playwright_browser):  # noqa: F811
    context, pg = new_page(playwright_browser, slopitch[1])
    yield pg
    context.close()
    assert not pg.errors, pg.errors


@pytest.fixture
def hockey_page(hockey, playwright_browser):  # noqa: F811
    context, pg = new_page(playwright_browser, hockey[1])
    yield pg
    context.close()
    assert not pg.errors, pg.errors


def paste(pg, text: str, section: str):
    pg.goto(f"{pg.origin}/enter/")
    pg.wait_for_selector("[data-start]:not([hidden])")
    pg.fill("[data-paste]", text)
    pg.click("[data-paste-open]")
    pg.wait_for_selector(f".st-entry-section[data-section={section}]")
    pg.wait_for_timeout(250)


def open_empty(pg):
    """Open an empty sheet for the first schedule game that has no file yet."""
    pg.goto(f"{pg.origin}/enter/")
    pg.wait_for_selector("[data-start]:not([hidden])")
    season = pg.evaluate("() => fetch('data/season.json').then(r => r.json())")
    has_file = set(season["files"]["games"]) | {d["id"] for d in season["files"]["drafts"]}
    game = next(r["game_id"] for r in season["schedule"] if r.get("teams_known", True) and r["game_id"] not in has_file)
    pg.goto(f"{pg.origin}/enter/?game={game}")
    pg.wait_for_selector(".st-entry-section[data-section]")


def open_fixture(pg, sport_id: str, name: str):
    """Open one of the sport's rule fixtures (sports/<id>/fixtures/<name>.yml) on the page as a pasted file: the page is
    given the fixtures' own league (fixtures/context.yml, the case's options and game type) in place of season.json."""
    folder = ROOT / "sports" / sport_id / "fixtures"
    ctx = yaml.safe_load((folder / "context.yml").read_text(encoding="utf-8"))
    text = (folder / f"{name}.yml").read_text(encoding="utf-8")
    fixture = yaml.safe_load(text).get("fixture") or {}
    sides = ctx.get("sides") or {"home": ctx["teams"][0]["id"], "away": ctx["teams"][1]["id"]}

    def fake(route):
        season = json.loads(route.fetch().text())
        season.update(teams=ctx["teams"], files={"games": [], "drafts": []},
                      options={**season["options"], **(ctx.get("options") or {}), **(fixture.get("options") or {})},
                      players=[{"team": None, "number": None, "sub": False, "position": None, **p}
                               for p in ctx["players"]],
                      schedule=[{"game_id": FIXTURE_GAME, "date": "2026-12-01", "time": "19:00", "surface": "1",
                                 "venue": None, "round": None, "week": None, "status": "", "teams_known": True,
                                 "home": sides["home"], "away": sides["away"],
                                 "type": fixture.get("game_type", "regular")}])
        route.fulfill(status=200, content_type="application/json", body=json.dumps(season))
    pg.route("**/enter/data/season.json", fake)
    body = text[text.index("\nsheet:") + 1:]
    pg.goto(f"{pg.origin}/enter/")
    pg.wait_for_selector("[data-start]:not([hidden])")
    pg.fill("[data-paste]", f"game_id: {FIXTURE_GAME}\nhome: {sides['home']}\naway: {sides['away']}\n{body}")
    pg.click("[data-paste-open]")
    pg.wait_for_selector("[data-work]:not([hidden])")
    pg.wait_for_timeout(250)


def score_table(pg) -> list[list[str]]:
    """The reading's score table: the heading row, then one row per side."""
    return pg.eval_on_selector("[data-reading] table", "t => [...t.rows].map(r => [...r.cells].map(c => c.textContent))")


# ---------------------------------------------------------------------------------------------------------------

def test_check_entry_finds_nothing_on_slopitch_and_the_page_starts_on_the_visitors(slopitch, playwright_browser):  # noqa: F811
    from scripts import check_entry
    _, origin = slopitch
    found = check_entry.check_one(playwright_browser, origin, "/enter/", theme="light", width=360)
    assert found == []
    context, pg = new_page(playwright_browser, origin)
    try:
        open_empty(pg)
        pressed = pg.locator(".st-entry-section[data-section=runs] .st-entry-switch__side[aria-pressed=true]")
        assert pressed.get_attribute("data-side") == "away"
        assert pg.locator("#b-sheet-runs-away-0").is_visible()
    finally:
        context.close()


def test_the_reading_shows_extra_innings(slopitch_page):
    open_fixture(slopitch_page, "slopitch", "extra-innings-regular-2")
    assert score_table(slopitch_page) == [
        ["Team", "Inn1", "Inn2", "Inn3", "Inn4", "Inn5", "Inn6", "Inn7", "Inn8", "Inn9", "Final"],
        ["Bravo", "1", "0", "2", "0", "3", "1", "2", "0", "2", "11"],
        ["Alpha", "0", "3", "1", "2", "0", "2", "1", "0", "3", "12"]]


def test_the_reading_shows_overtime_and_the_shootout(hockey_page):
    open_fixture(hockey_page, "hockey", "ot-win")
    table = score_table(hockey_page)
    assert table[0] == ["Team", "P1", "P2", "P3", "OT", "Final"]
    assert [row[4:] for row in table[1:]] == [["1", "3"], ["0", "2"]]
    open_fixture(hockey_page, "hockey", "playoff-shootout")
    table = score_table(hockey_page)
    assert table[0] == ["Team", "P1", "P2", "P3", "OT", "SO", "Final"]
    assert [row[4:] for row in table[1:]] == [["0", "1", "3"], ["0", "0", "2"]]


def test_a_bench_penalty_is_one_press_beside_the_number_box(hockey_page):
    pg = hockey_page
    open_empty(pg)
    pg.click("[data-add-row='sheet.penalties']")
    box = pg.locator("#b-sheet-penalties-0-num")
    assert box.get_attribute("inputmode") == "numeric"
    bench = pg.locator(".st-entry-box[data-at='sheet.penalties.0.num'] button[data-word=bench]")
    assert bench.inner_text() == "Bench" and bench.get_attribute("aria-pressed") == "false"
    bench.press("Enter")                              # a key press: the bar at the foot may cover it
    pg.wait_for_timeout(250)
    assert box.input_value() == "bench" and bench.get_attribute("aria-pressed") == "true"
    assert "- {num: bench}" in pg.evaluate("ST.entryPage.text()")
    box.fill("12")
    pg.wait_for_timeout(250)
    assert bench.get_attribute("aria-pressed") == "false"
    assert "- {num: 12}" in pg.evaluate("ST.entryPage.text()")


def test_a_shootout_shot_is_scored_or_missed(hockey_page):
    pg = hockey_page
    open_empty(pg)
    pg.click("[data-add-row='sheet.shootout.home']")
    buttons = pg.locator(".st-entry-box[data-at='sheet.shootout.home.0.scored'] .st-entry-choice__opt")
    assert buttons.all_inner_texts() == ["Scored", "Missed"]
    buttons.nth(1).press("Enter")
    pg.wait_for_timeout(250)
    assert "home: [{scored: false}]" in pg.evaluate("ST.entryPage.text()")
    buttons.nth(0).press("Enter")
    pg.wait_for_timeout(250)
    assert "home: [{scored: true}]" in pg.evaluate("ST.entryPage.text()")
