"""The entry page with the sports the stub and basketball tests do not draw (docs/stage-7-spec.md, sections 4 and 6),
in Chromium: a site per sport (its made-up sample season, as make_sample.py writes it), built with Jekyll once per
module and served locally.
  * scripts/check_entry.py finds nothing on it (slo-pitch lists the visitors first: the page must start on them);
  * the reading under the sheet shows an extra column (OT, extra innings) with its numbers;
  * the boxes a sport's sheet.yml gives words beside a number (hockey's penalty "Bench") and labelled choices.
Without Ruby or Playwright on a computer the tests are skipped; in CI they fail (skip_unless_ci).
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from tests.parity.site import jekyll_command, skip_unless_ci
from tests.test_entry_page import playwright_browser  # noqa: F401  (the module's Chromium)

pytestmark = pytest.mark.jekyll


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
